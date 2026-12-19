"""Scoped tool state transitions shared by the dashboard and private operator CLI."""
from fastapi import HTTPException
from sqlalchemy import select

from data_connection.secret_encryption import encrypt_secret
from studio.models import ApiConnection, Tool, ToolCredential
from studio.api_hub.importer import schema
from studio.api_hub.reader import read_document
from studio.policy import local
from studio.policy.reads import (api_key_header, check_contract, check_read_post, destination,
                                 input_contract, missing_output, supported_schema)


def owned(db, company, tool_id, revision):
    tool = db.scalar(select(Tool).where(Tool.company_id == company, Tool.id == tool_id,
                                       Tool.deleted.is_(False)).with_for_update())
    if not tool:
        raise HTTPException(404, "Tool not found.")
    if tool.revision != revision:
        raise HTTPException(409, "Tool changed. Reopen the saved API.")
    doc = db.scalar(select(ApiConnection.definition).where(ApiConnection.company_id == company,
                                                          ApiConnection.id == tool.connection_id))
    op = next(o for o in doc["operations"] if o["operationId"] == tool.operation_id)
    credential = db.scalar(select(ToolCredential).where(ToolCredential.company_id == company,
                                                      ToolCredential.tool_id == tool.id))
    return tool, doc, op, credential


def describe(tool, doc, op, credential):
    reason = ""
    header = ""
    eligible = False
    previewable = False
    can_detect = False
    try:
        input_contract(op)
        previewable = op["method"] != "GET"
        header, output = check_contract(doc, op, tool, allow_missing=True)
        eligible = True
        if local.matches(tool.approved_base):
            if not local.available(op) or header:
                raise HTTPException(403, "Operation not allowed for local testing.")
        else:
            destination(tool.approved_base)
        if header and not credential:
            reason = "Save a credential first."
        elif output is None:
            can_detect = True
            reason = "Detect the response or define its schema in Edit before testing."
    except HTTPException as exc:
        reason = exc.detail
    return dict(id=tool.id, operation_id=tool.operation_id, revision=tool.revision, name=tool.name,
                description=tool.description, enabled=tool.enabled, blocked=reason,
                destination=tool.approved_base, header=header, credential_saved=bool(credential),
                eligible=eligible, can_detect=can_detect, previewable=previewable and not eligible,
                scheme=next(iter(op["security"][0]), None) if header and op["security"] else None,
                local_base=local.available(op) if eligible else None, local_only=local.matches(tool.approved_base),
                needs_schema=eligible and missing_output(op), response_schema=tool.response_schema,
                declared_header=check_contract(doc, op, allow_missing=True)[0] if eligible else "")


def connect_catalog(db, company, connection_id, request, verify_host):
    """Confirm reviewed reads atomically. Never transfer credentials between destinations."""
    doc = db.scalar(select(ApiConnection.definition).where(
        ApiConnection.company_id == company, ApiConnection.id == connection_id))
    if not doc:
        raise HTTPException(404, "API not found.")
    base = request.base
    is_local = local.matches(base)
    if base and not is_local:
        host, _ = destination(base)
        verify_host(host)
        base = base.rstrip("/")
    tools = db.scalars(select(Tool).where(
        Tool.company_id == company, Tool.connection_id == connection_id, Tool.deleted.is_(False)
    ).order_by(Tool.id).with_for_update()).all()
    ops = {o["operationId"]: o for o in doc["operations"]}
    supported = {}
    for tool in tools:
        op = ops[tool.operation_id]
        try:
            header, _ = check_contract(doc, op, allow_missing=True)
        except HTTPException:
            continue
        if is_local and not local.available(op):
            continue
        if base and op["method"] == "POST":
            check_read_post(base, op, header)
        supported[tool] = next(iter(op["security"][0])) if header else None
    if is_local and (not supported or request.auth != "public"):
        raise HTTPException(403, "Only explicitly allowed public local GETs can be tested.")
    if not supported or request.revisions != {str(t.id): t.revision for t in supported}:
        raise HTTPException(409, "Tools changed. Reopen the saved API.")
    if request.credentials and (not base or request.credentials.keys() - set(supported.values())):
        raise HTTPException(422, "Unexpected credential scheme.")
    if request.auth is not None and (request.credentials or not base):
        raise HTTPException(422, "Invalid authentication settings.")
    if ((request.auth != "api_key" and request.header)
            or (request.auth not in ("api_key", "bearer") and request.key)):
        raise HTTPException(422, "Invalid credential settings.")
    custom = api_key_header(request.header) if request.auth == "api_key" else None
    if request.auth == "bearer":
        custom = "Authorization"
    saved = {c.tool_id: c for c in db.scalars(select(ToolCredential).where(
        ToolCredential.company_id == company, ToolCredential.tool_id.in_([t.id for t in supported])))}
    for tool, scheme in supported.items():
        credential = saved.get(tool.id)
        declared = check_contract(doc, ops[tool.operation_id], allow_missing=True)[0]
        if request.auth == "public" and declared:
            raise HTTPException(422, "The specification requires a credential.")
        if custom == "Authorization" and declared:
            raise HTTPException(422, "Use the credential scheme declared by this API.")
        if custom and declared == "Authorization":
            raise HTTPException(422, "A bearer requirement cannot be changed to an API key.")
        value = request.key if custom else request.credentials.get(scheme)
        changed = base != tool.approved_base or custom != tool.api_key_header
        if custom and not value and (changed or not credential):
            raise HTTPException(422, "Enter the credential for this destination and header.")
        if value:
            if not credential:
                credential = ToolCredential(company_id=company, tool_id=tool.id, key_version=1)
                db.add(credential)
            credential.ciphertext = encrypt_secret(value)
        elif credential and (not base or changed):
            db.delete(credential)
        tool.api_key_header = custom
        tool.approved_base = base
        tool.enabled = False
        tool.revision += 1
    db.commit()


def bind(db, company, tool_id, revision, base):
    tool, doc, op, credential = owned(db, company, tool_id, revision)
    if base:
        header, _ = check_contract(doc, op)
        destination(base)
        if op["method"] == "POST":
            check_read_post(base, op, header)
    if credential:
        db.delete(credential)
    tool.approved_base = base or None
    tool.api_key_header = None
    tool.enabled = False
    tool.revision += 1
    db.commit()


def change(db, company, tool_id, update):
    tool, doc, op, credential = owned(db, company, tool_id, update.revision)
    if update.enabled is not None and update.model_fields_set != {"enabled", "revision"}:
        raise HTTPException(422, "Review edits before switching the tool on.")
    if update.enabled is True and local.matches(tool.approved_base):
        raise HTTPException(403, "Local connections are for dashboard tests only.")
    if update.enabled is None and update.name is update.description is update.credential is update.response_schema is None:
        raise HTTPException(422, "No tool changes supplied.")
    if update.response_schema is not None:
        check_contract(doc, op, tool, allow_missing=True)
        if not missing_output(op):
            raise HTTPException(422, "This operation already declares a response schema.")
        try:
            raw = update.response_schema.encode()
            reviewed = schema(read_document(raw, "application/json"), "$.response")
            if not supported_schema(reviewed):
                raise ValueError
        except (ValueError, RecursionError):
            raise HTTPException(422, "Enter a supported JSON schema with explicit field types.") from None
        tool.response_schema = reviewed
    if update.name is not None:
        tool.name = update.name.strip()
        if not tool.name or not tool.name.isprintable():
            raise HTTPException(422, "Enter a valid tool name.")
    if update.description is not None:
        tool.description = update.description.strip()
    if update.credential is not None:
        header, _ = check_contract(doc, op, tool, allow_missing=True)
        destination(tool.approved_base)
        if not header:
            raise HTTPException(422, "This tool does not use credentials.")
        if update.credential:
            if not credential:
                credential = ToolCredential(company_id=company, tool_id=tool.id, key_version=1)
                db.add(credential)
            credential.ciphertext = encrypt_secret(update.credential)
        elif credential:
            db.delete(credential)
            credential = None
    tool.enabled = update.enabled is True
    payload = describe(tool, doc, op, credential)
    if tool.enabled and payload["blocked"]:
        raise HTTPException(403, payload["blocked"])
    tool.revision += 1
    payload["revision"] = tool.revision
    db.commit()
    return payload
