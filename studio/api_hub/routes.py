import asyncio
from hashlib import sha256
import json
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import delete, func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from data_connection.db import get_db
from data_connection.db_models import Company
from studio.models import ApiConnection, Tool, ToolCredential
from studio.tools.compile_v1 import definitions
from studio.scope import workspace_for_request
from .importer import normalize
from .reader import InvalidSpec, MAX_BYTES

router = APIRouter(prefix="/api-hub")


async def upload(request: Request):
    media = request.headers.get("content-type", "").split(";")[0].strip().lower()
    if media not in ("application/json", "application/yaml") or "content-encoding" in request.headers:
        raise HTTPException(415, "Upload uncompressed JSON or YAML.")
    raw = bytearray()
    try:
        async with asyncio.timeout(10):
            async for chunk in request.stream():
                if len(raw) + len(chunk) > MAX_BYTES:
                    raise HTTPException(413, "Maximum file size is 256 KiB.")
                raw.extend(chunk)
    except TimeoutError:
        raise HTTPException(408, "Upload timed out.") from None
    return bytes(raw), media


def workspace(request: Request, db: Session = Depends(get_db)):
    try:
        company_id = workspace_for_request(request, db).id
        db.rollback()  # Release the read connection before waiting for the upload.
        return company_id
    except SQLAlchemyError:
        raise HTTPException(503, "Workspace unavailable.") from None


def parsed(company_id: UUID = Depends(workspace), file: tuple = Depends(upload)):
    try:
        definition = normalize(*file)
        encoder = json.JSONEncoder(sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        digest = sha256()
        remaining = 4 * MAX_BYTES
        for part in encoder.iterencode(definition):
            chunk = part.encode()
            remaining -= len(chunk)
            if remaining < 0:
                raise InvalidSpec("$", "normalized specification exceeds 1 MiB")
            digest.update(chunk)
        return company_id, definition, digest.hexdigest()
    except InvalidSpec as exc:
        raise HTTPException(422, str(exc)) from None


@router.post("/preview")
def preview(data: tuple = Depends(parsed)):
    return data[1]


def storage(db: Session = Depends(get_db)):
    try:
        yield db
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(503, "Catalog unavailable. Check database connectivity and pending migrations.") from None


def summary(row):
    return {"id": row.id, "title": row.title, "revision": row.revision}


@router.post("/imports")
def save(data: tuple = Depends(parsed), db: Session = Depends(storage)):
    company_id, definition, fingerprint = data
    db.execute(select(Company.id).where(Company.id == company_id).with_for_update())
    owned = ApiConnection.company_id == company_id
    row = db.scalar(select(ApiConnection).where(owned, ApiConnection.fingerprint == fingerprint))
    if row is None:
        title = definition["title"]
        latest = db.scalar(select(func.max(ApiConnection.revision)).where(owned, ApiConnection.title == title))
        row = ApiConnection(company_id=company_id, title=title, revision=(latest or 0) + 1,
                            fingerprint=fingerprint, definition=definition)
        db.add(row)
        db.flush()
        db.add_all(Tool(**fields) for fields in definitions(company_id, row.id, definition))
    result = summary(row)
    db.commit()
    return result


@router.get("/imports")
def catalog(company_id: UUID = Depends(workspace), db: Session = Depends(storage)):
    rows = db.execute(select(ApiConnection.id, ApiConnection.title, ApiConnection.revision)
                      .where(ApiConnection.company_id == company_id)
                      .order_by(ApiConnection.title, ApiConnection.revision.desc()))
    return [summary(row) for row in rows]


@router.get("/imports/{record_id}")
def detail(record_id: UUID, company_id: UUID = Depends(workspace), db: Session = Depends(storage)):
    row = db.scalar(select(ApiConnection).where(ApiConnection.company_id == company_id,
                                               ApiConnection.id == record_id))
    if row is None:
        raise HTTPException(404, "API revision not found.")
    return row.definition


@router.delete("/imports/{record_id}")
def delete_revision(record_id: UUID, company_id: UUID = Depends(workspace), db: Session = Depends(storage)):
    # Serialize with imports and wait for any in-flight tool operations.
    db.execute(select(Company.id).where(Company.id == company_id).with_for_update())
    revision = db.scalar(select(ApiConnection).where(
        ApiConnection.company_id == company_id, ApiConnection.id == record_id
    ).with_for_update())
    if revision is None:
        raise HTTPException(404, "API revision not found.")

    scope = (Tool.company_id == company_id, Tool.connection_id == record_id)
    ids = db.scalars(select(Tool.id).where(*scope).order_by(Tool.id).with_for_update()).all()
    db.execute(delete(ToolCredential).where(
        ToolCredential.company_id == company_id, ToolCredential.tool_id.in_(ids)))
    db.execute(delete(Tool).where(*scope))
    db.delete(revision)
    db.commit()
    return {"deleted": True}
