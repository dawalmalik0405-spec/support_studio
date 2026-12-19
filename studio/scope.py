"""Workspace ownership comes only from the server-signed browser session."""
import os
from uuid import UUID

from fastapi import HTTPException, Request
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from data_connection.db_models import Agent, Company, WhatsAppConnection
from data_connection.secret_encryption import encrypt_secret

DASHBOARD_ORIGIN = "http://localhost:5173"


def workspace_for_request(request: Request, db: Session) -> Company:
    try:
        workspace_id = UUID(str(request.session.get("workspace_id")))
    except ValueError:
        raise HTTPException(401, "Initialize the workspace first.") from None
    workspace = db.get(Company, workspace_id)
    if workspace is None:
        raise HTTPException(401, "Workspace session is no longer valid.")
    return workspace


def bootstrap_workspace(request: Request, db: Session) -> Company:
    if "workspace_id" in request.session:
        workspace = workspace_for_request(request, db)
    else:
        workspace = Company(company="My Workspace")
        db.add(workspace)
        db.flush()

    _import_legacy_whatsapp(workspace, db)
    db.commit()
    request.session["workspace_id"] = str(workspace.id)
    return workspace


def _import_legacy_whatsapp(workspace: Company, db: Session) -> None:
    """Preserve the optional single-demo import without mutating configuration on GET."""
    try:
        agent_id = UUID(os.getenv("WHATSAPP_AGENT_ID", ""))
    except ValueError:
        return
    phone = os.getenv("WHATSAPP_PHONE_NUMBER_ID", "").strip()
    access = os.getenv("WHATSAPP_ACCESS_TOKEN")
    secret = os.getenv("META_APP_SECRET")
    verify = os.getenv("WHATSAPP_WEBHOOK_VERIFY_TOKEN")
    if not all((phone, access, secret, verify)):
        return
    if db.scalar(select(WhatsAppConnection.id).where(or_(
        WhatsAppConnection.company_id == workspace.id, WhatsAppConnection.phone_number_id == phone,
    ))):
        return
    if db.scalar(select(Agent.id).where(Agent.id == agent_id, Agent.company_id == workspace.id)):
        config = WhatsAppConnection(
            company_id=workspace.id,
            agent_id=agent_id,
            phone_number_id=phone,
            encrypted_access_token=encrypt_secret(access),
            encrypted_app_secret=encrypt_secret(secret),
            encrypted_verify_token=encrypt_secret(verify),
        )
        try:
            with db.begin_nested():
                db.add(config)
                db.flush()
        except IntegrityError:
            # Another request may have claimed the workspace or phone first.
            if not db.scalar(select(WhatsAppConnection.id).where(or_(
                WhatsAppConnection.company_id == workspace.id, WhatsAppConnection.phone_number_id == phone,
            ))):
                raise HTTPException(409, "Could not import WhatsApp settings.") from None
