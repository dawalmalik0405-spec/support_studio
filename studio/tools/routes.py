import asyncio
from functools import partial
import json
from time import monotonic
from typing import Annotated, Literal
from uuid import UUID, uuid4

from anyio import from_thread
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from data_connection.secret_encryption import decrypt_secret
from studio.api_hub.reader import decode
from studio.api_hub.routes import storage, workspace
from studio.models import ApiConnection, Tool, ToolCredential
from studio.policy.reads import check_contract, destination, project, request_body, request_path
from studio.policy import local
from studio.terminal import event
from . import transport
from .detection import suggest
from .service import change, connect_catalog, describe, owned

router = APIRouter(prefix="/tools")


class Revision(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    revision: int = Field(gt=0)


class Edit(Revision):
    response_schema: str | None = Field(None, max_length=10000)
    name: str | None = Field(None, max_length=256)
    description: str | None = Field(None, max_length=500)
    credential: str | None = Field(None, pattern=r"^[!-~]*$", max_length=4096, repr=False)
    enabled: bool | None = None


class Trial(Revision):
    arguments: dict[str, str | int | float | bool] = Field(max_length=64)
    body: dict | None = Field(None, max_length=64, repr=False)


class Connection(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    base: str | None = Field(min_length=1, max_length=512)
    auth: Literal["public", "api_key", "bearer"] | None = None
    header: str | None = Field(None, max_length=64)
    key: str | None = Field(None, pattern=r"^[!-~]+$", max_length=4096, repr=False)
    revisions: dict[str, Annotated[int, Field(gt=0)]] = Field(min_length=1, max_length=100)
    credentials: dict[str, Annotated[str, Field(pattern=r"^[!-~]+$", max_length=4096)]] = Field(
        default_factory=dict, repr=False)


async def verify_destination(host):
    try:
        async with asyncio.timeout(5):
            await transport.resolve(host)
    except (OSError, ValueError, TimeoutError):
        raise HTTPException(422, "Cannot resolve this server. Check the HTTPS base URL.") from None


def body(model, label="Tool"):
    async def parse(request: Request):
        raw = bytearray()
        try:
            async with asyncio.timeout(8):
                async for chunk in request.stream():
                    if len(raw) + len(chunk) > 16384:
                        raise HTTPException(413, f"{label} input too large.")
                    raw.extend(chunk)
            data = decode(bytes(raw), "application/json")
            serialized = json.dumps(data, ensure_ascii=False, allow_nan=False)
            if "\\u0000" in serialized:
                raise ValueError
            serialized.encode()
            return model.model_validate(data)
        except (ValueError, RecursionError):
            raise HTTPException(422, f"Invalid {label.lower()} fields.") from None
        except TimeoutError:
            raise HTTPException(408, "Request timed out.") from None
    return parse


@router.get("/catalog/{connection_id}")
def catalog(connection_id: UUID, company: UUID = Depends(workspace), db: Session = Depends(storage)):
    doc = db.scalar(select(ApiConnection.definition).where(ApiConnection.company_id == company,
                                                          ApiConnection.id == connection_id))
    if not doc:
        raise HTTPException(404, "API not found.")
    ops = {op["operationId"]: op for op in doc["operations"]}
    rows = db.execute(select(Tool, ToolCredential).outerjoin(ToolCredential).where(
        Tool.company_id == company, Tool.connection_id == connection_id, Tool.deleted.is_(False)
    ).order_by(Tool.operation_id))
    return [describe(t, doc, ops[t.operation_id], credential) for t, credential in rows]


@router.put("/catalog/{connection_id}/connection")
def connect(connection_id: UUID, company: UUID = Depends(workspace),
            request: Connection = Depends(body(Connection)), db: Session = Depends(storage)):
    connect_catalog(db, company, connection_id, request, lambda host: from_thread.run(verify_destination, host))
    return catalog(connection_id, company, db)


@router.patch("/{tool_id}")
def edit(tool_id: UUID, company: UUID = Depends(workspace), update: Edit = Depends(body(Edit)),
         db: Session = Depends(storage)):
    return change(db, company, tool_id, update)


@router.delete("/{tool_id}")
def remove(tool_id: UUID, company: UUID = Depends(workspace), request: Revision = Depends(body(Revision)),
           db: Session = Depends(storage)):
    tool, _, _, credential = owned(db, company, tool_id, request.revision)
    if credential:
        db.delete(credential)
    tool.deleted = True
    tool.enabled = False
    tool.approved_base = None
    tool.revision += 1
    db.commit()
    return {"deleted": True}


@router.post("/{tool_id}/preview")
def preview(tool_id: UUID, company: UUID = Depends(workspace), request: Trial = Depends(body(Trial)),
            db: Session = Depends(storage)):
    _, _, op, _ = owned(db, company, tool_id, request.revision)
    payload = request_body(op, request.body)
    path = request_path("", op, request.arguments)
    return {"method": op["method"], "path": path, "body": payload, "sent": False}


@router.post("/{tool_id}/test")
def trial(tool_id: UUID, company: UUID = Depends(workspace), request: Trial = Depends(body(Trial)),
          db: Session = Depends(storage)):
    return dashboard_read(db, company, tool_id, request, detect=False)


@router.post("/{tool_id}/detect")
def detect_response(tool_id: UUID, company: UUID = Depends(workspace), request: Trial = Depends(body(Trial)),
                    db: Session = Depends(storage)):
    return dashboard_read(db, company, tool_id, request, detect=True)


def dashboard_read(db, company, tool_id, request, *, detect):
    tool, doc, op, credential = owned(db, company, tool_id, request.revision)
    return execute_read(tool, doc, op, credential, request.arguments, request.body, detect=detect, dashboard=True)


def execute_read(tool, doc, op, credential, arguments, body_value, *, detect=False, dashboard=False):
    """Shared read executor. Runtime callers must first lock and verify the published agent grant."""
    if not dashboard and (detect or tool.deleted or not tool.enabled):
        raise HTTPException(403, "Read unavailable.")
    is_local = local.matches(tool.approved_base)
    allow_missing = detect or is_local and op["method"] != "GET"
    header, schema = check_contract(doc, op, tool, allow_missing=allow_missing)
    if detect and schema is not None:
        raise HTTPException(409, "This tool already has a response schema.")
    if is_local:
        if not local.available(op):
            raise HTTPException(403, "Local testing is unavailable for this operation.")
        host, prefix = tool.approved_base, ""
    else:
        host, prefix = destination(tool.approved_base)
    path = request_path(prefix, op, arguments)
    payload = request_body(op, body_value)
    secret = ""
    if header:
        try:
            if not credential or credential.key_version != 1:
                raise ValueError
            secret = decrypt_secret(credential.ciphertext)
        except Exception:
            raise HTTPException(403, "Credential unavailable.") from None
    started = monotonic()
    trace_id = uuid4()
    status_code = 200
    try:
        if is_local:
            request = partial(transport.fetch, host, path, header, secret, payload,
                              method=op["method"], return_status=True, allow_local_write=True,
                              dashboard_test=dashboard)
            status_code, raw = from_thread.run(request)
        else:
            request = partial(transport.fetch, host, path, header, secret, payload,
                              method=op["method"], return_status=True)
            response = from_thread.run(request)
            if isinstance(response, tuple) and len(response) == 2 and type(response[0]) is int:
                status_code, raw = response
            else:
                raw = response
        try:
            if op["method"] != "GET" and schema is None:
                output = {"status_code": status_code, "response": "Request completed; no response schema was declared."}
            else:
                sample = decode(raw, "application/json")
                output = suggest(sample) if detect else project(sample, schema)
            serialized = json.dumps(output, ensure_ascii=False, allow_nan=False)
            if len(serialized.encode()) > 32768 or (secret and json.dumps(secret)[1:-1] in serialized):
                raise ValueError
        except (ValueError, RecursionError, OverflowError):
            if detect:
                raise HTTPException(502, "Could not infer a safe schema. Try a representative response or use Edit.") from None
            raise HTTPException(502, "Response failed output validation.") from None
    except HTTPException as exc:
        event("[Tool] %s tool=%s status=%d %dms", op["method"], tool.id.hex[:8], exc.status_code, (monotonic() - started) * 1000)
        raise
    elapsed = int((monotonic() - started) * 1000)
    event("[Tool] %s tool=%s status=%d %dms", op["method"], tool.id.hex[:8], status_code, elapsed)
    return {("suggestion" if detect else "result"): output, "status_code": status_code,
            "elapsed_ms": elapsed, "trace_id": trace_id}
