"""Scoped tool state transitions shared by the dashboard and private operator CLI."""
from fastapi import HTTPException
from sqlalchemy import select

from data_connection.secret_encryption import encrypt_secret
from studio.models import ApiConnection, Tool, ToolCredential
from studio.policy.reads import check_contract, destination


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
    try:
        header, _ = check_contract(doc, op)
        eligible = True
        destination(tool.approved_base)
        if header and not credential:
            reason = "Save a credential first."
    except HTTPException as exc:
        reason = exc.detail
    return dict(id=tool.id, operation_id=tool.operation_id, revision=tool.revision, name=tool.name,
                description=tool.description, enabled=tool.enabled, blocked=reason,
                destination=tool.approved_base, header=header, credential_saved=bool(credential),
                eligible=eligible, scheme=next(iter(op["security"][0])) if header else None)


def connect_catalog(db, company, connection_id, request, verify_host):
    """Confirm the reviewed GET set atomically. Never transfer credentials between destinations."""
    doc = db.scalar(select(ApiConnection.definition).where(
        ApiConnection.company_id == company, ApiConnection.id == connection_id))
    if not doc:
        raise HTTPException(404, "API not found.")
    base = request.base
    if base:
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
            header, _ = check_contract(doc, op)
        except HTTPException:
            continue
        supported[tool] = next(iter(op["security"][0])) if header else None
    if not supported or request.revisions != {str(t.id): t.revision for t in supported}:
        raise HTTPException(409, "Tools changed. Reopen the saved API.")
    if request.credentials and (not base or request.credentials.keys() - set(supported.values())):
        raise HTTPException(422, "Unexpected credential scheme.")
    saved = {c.tool_id: c for c in db.scalars(select(ToolCredential).where(
        ToolCredential.company_id == company, ToolCredential.tool_id.in_([t.id for t in supported])))}
    for tool, scheme in supported.items():
        credential = saved.get(tool.id)
        value = request.credentials.get(scheme)
        if value:
            if not credential:
                credential = ToolCredential(company_id=company, tool_id=tool.id, key_version=1)
                db.add(credential)
            credential.ciphertext = encrypt_secret(value)
        elif credential and (not base or base != tool.approved_base):
            db.delete(credential)
        tool.approved_base = base
        tool.enabled = False
        tool.revision += 1
    db.commit()


def bind(db, company, tool_id, revision, base):
    tool, doc, op, credential = owned(db, company, tool_id, revision)
    if base:
        check_contract(doc, op)
        destination(base)
    if credential:
        db.delete(credential)
    tool.approved_base = base or None
    tool.enabled = False
    tool.revision += 1
    db.commit()


def change(db, company, tool_id, update):
    tool, doc, op, credential = owned(db, company, tool_id, update.revision)
    if update.enabled is not None and update.model_fields_set != {"enabled", "revision"}:
        raise HTTPException(422, "Review edits before switching the tool on.")
    if update.enabled is None and update.name is update.description is update.credential is None:
        raise HTTPException(422, "No tool changes supplied.")
    if update.name is not None:
        tool.name = update.name.strip()
        if not tool.name or not tool.name.isprintable():
            raise HTTPException(422, "Enter a valid tool name.")
    if update.description is not None:
        tool.description = update.description.strip()
    if update.credential is not None:
        header, _ = check_contract(doc, op)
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
