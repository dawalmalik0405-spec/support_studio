"""Private agent drafts and immutable revision snapshots. No tool dispatch here."""
from collections import defaultdict
import re
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import and_, func, select

from data_connection.db_models import Agent, AgentDriveSource
from studio.models import AgentRevision, ApiConnection, Tool, ToolCredential
from studio.tools.service import describe


def latest(db, agent):
    return db.scalar(select(AgentRevision).where(
        AgentRevision.company_id == agent.company_id, AgentRevision.agent_id == agent.id
    ).order_by(AgentRevision.revision.desc()).limit(1))


def current_agents(db, company):
    heads = select(AgentRevision.agent_id, func.max(AgentRevision.revision).label("number")).where(
        AgentRevision.company_id == company).group_by(AgentRevision.agent_id).subquery()
    return db.execute(select(Agent, AgentRevision).outerjoin(heads, Agent.id == heads.c.agent_id)
                      .outerjoin(AgentRevision, and_(AgentRevision.agent_id == Agent.id,
                                 AgentRevision.company_id == company, AgentRevision.revision == heads.c.number))
                      .where(Agent.company_id == company).order_by(Agent.created_at)).all()


def sources(db, company, agent_id=None):
    query = select(AgentDriveSource).join(Agent).where(
        Agent.company_id == company, AgentDriveSource.item_type == "file",
        AgentDriveSource.sync_status.in_(("indexed", "unchanged")))
    if agent_id is not None:
        query = query.where(Agent.id == agent_id)
    return db.scalars(query.order_by(AgentDriveSource.name)).all()


def tools(db, company, ids=None, *, lock=False):
    query = select(Tool, ApiConnection, ToolCredential).join(ApiConnection).outerjoin(
        ToolCredential, and_(ToolCredential.company_id == company, ToolCredential.tool_id == Tool.id)
    ).where(Tool.company_id == company, ApiConnection.company_id == company,
            Tool.deleted.is_(False)).order_by(Tool.id)
    if ids is not None:
        query = query.where(Tool.id.in_(ids))
    if lock:
        query = query.with_for_update(of=Tool)
    catalogs = {}
    result = {}
    for tool, api, credential in db.execute(query):
        if api.id not in catalogs:
            catalogs[api.id] = {op["operationId"]: op for op in api.definition["operations"]}
        op = catalogs[api.id][tool.operation_id]
        state = describe(tool, api.definition, op, credential)
        if not state["eligible"]:
            continue
        reason = state["blocked"] or ("Local testing only" if state["local_only"] else "")
        if not tool.enabled and not reason:
            reason = "Off in API Hub"
        result[str(tool.id)] = dict(id=str(tool.id), name=tool.name, revision=tool.revision,
            api=api.title, api_revision=api.revision, connection_id=str(api.id), path=op["path"],
            method=op["method"], blocked=reason, tags=op.get("tags", []))
    return result


def suggestions(catalog):
    groups = defaultdict(list)
    for tool in catalog.values():
        segments = [p for p in tool["path"].split("/") if p and not p.startswith("{")
                    and not re.fullmatch(r"api|v[0-9]+", p, re.I)]
        group = (tool["tags"] or segments or ["general"])[0]
        groups[tool["connection_id"], group].append(tool)
    drafts = []
    for (_, group), items in groups.items():
        label = group.replace("-", " ").replace("_", " ").strip()[:80]
        api = items[0]["api"]
        drafts.append(dict(name=f"{api} · {label.title()}"[:255],
            description=f"Answer questions about {label} using {api}.",
            responsibilities=f"Handle {label} enquiries. Ask for missing details before looking up records.",
            instructions="Use only assigned sources and tools. Report missing information and avoid guessing.",
            tone="helpful", tool_versions={t["id"]: t["revision"] for t in items}, source_ids=[],
            api_revision=items[0]["api_revision"]))
    return sorted(drafts, key=lambda d: (d["name"], d["api_revision"]))


def view(agent, head, available):
    data = head.snapshot if head else {}
    assigned = data.get("source_ids")
    return dict(id=str(agent.id), revision=head.revision if head else 0,
                status=agent.status if head else "draft", name=agent.name,
                description=agent.description, tone=agent.tone, instructions=agent.instructions,
                responsibilities=data.get("responsibilities", ""), tool_versions=data.get("tool_versions", {}),
                source_ids=assigned if assigned is not None else [str(s.id) for s in available])


def catalog(db, company):
    pool = tools(db, company)
    files = defaultdict(list)
    for source in sources(db, company):
        files[source.agent_id].append(source)
    agents = [view(a, h, files[a.id]) for a, h in current_agents(db, company)]
    return dict(agents=agents, tools=list(pool.values()), suggestions=suggestions(pool),
                sources=[dict(id=str(s.id), name=s.name, agent_id=str(s.agent_id))
                         for group in files.values() for s in group])


def record(db, agent, revision, *, responsibilities="", tool_versions=None, source_ids=None):
    snapshot = dict(name=agent.name, description=agent.description, tone=agent.tone,
                    instructions=agent.instructions, status=agent.status, responsibilities=responsibilities,
                    tool_versions=tool_versions or {}, source_ids=source_ids)
    row = AgentRevision(company_id=agent.company_id, agent_id=agent.id,
                        revision=revision, snapshot=snapshot)
    db.add(row)
    return row


def locked(db, company, agent_id, revision):
    agent = db.scalar(select(Agent).where(Agent.company_id == company, Agent.id == agent_id)
                      .with_for_update())
    if not agent:
        raise HTTPException(404, "Agent not found.")
    head = latest(db, agent)
    if revision != (head.revision if head else 0):
        raise HTTPException(409, "Agent changed. Reload Agent Studio before continuing.")
    return agent, head


def validate(db, agent, versions, selected, *, publishing):
    pool = tools(db, agent.company_id, [UUID(k) for k in versions], lock=True) if versions else {}
    if set(versions) - pool.keys():
        raise HTTPException(422, "Unknown or unsupported tool.")
    for key, version in versions.items():
        if pool[key]["revision"] != version:
            raise HTTPException(409, "Tool changed. Reload and review its assignment.")
        if publishing and pool[key]["blocked"]:
            raise HTTPException(409, "Enable assigned tools in API Hub or remove them before publishing.")
    if selected:
        allowed = {str(s.id) for s in sources(db, agent.company_id, agent.id)}
        if set(selected) - allowed:
            raise HTTPException(422, "Choose indexed files linked to this agent.")


def save(db, company, draft, agent_id=None):
    if agent_id is None:
        if draft.revision:
            raise HTTPException(409, "New drafts must start at revision zero.")
        agent = Agent(company_id=company)
        db.add(agent)
    else:
        agent, _ = locked(db, company, agent_id, draft.revision)
    agent.name, agent.description = draft.name, draft.description
    agent.instructions, agent.tone, agent.status = draft.instructions, draft.tone, "draft"
    db.flush()
    versions = {str(k): v for k, v in draft.tool_versions.items()}
    selected = sorted({str(k) for k in draft.source_ids})
    validate(db, agent, versions, selected, publishing=False)
    head = record(db, agent, draft.revision + 1, responsibilities=draft.responsibilities,
                  tool_versions=versions, source_ids=selected)
    result = view(agent, head, [])
    db.commit()
    return result


def transition(db, company, agent_id, action):
    agent, head = locked(db, company, agent_id, action.revision)
    if not head or (action.action == "pause") != (agent.status == "published"):
        raise HTTPException(409, "Save and review the draft before changing its status.")
    data = head.snapshot
    if action.action == "publish":
        if not data["responsibilities"] or not data["instructions"] or data["source_ids"] is None:
            raise HTTPException(422, "Save responsibilities and instructions before publishing.")
        validate(db, agent, data["tool_versions"], data["source_ids"], publishing=True)
    agent.status = "published" if action.action == "publish" else "paused"
    row = record(db, agent, head.revision + 1, responsibilities=data["responsibilities"],
                 tool_versions=data["tool_versions"], source_ids=data["source_ids"])
    result = view(agent, row, [])
    db.commit()
    return result


def published_agents(db, company):
    """Resolve current permissions on each call. Never resurrect a stale grant."""
    pool = tools(db, company)
    files = defaultdict(list)
    for source in sources(db, company):
        files[source.agent_id].append(str(source.id))
    agents = []
    for agent, head in current_agents(db, company):
        if head and agent.status == head.snapshot["status"] == "published":
            item = view(agent, head, [])
            item["tool_versions"] = {k: v for k, v in item["tool_versions"].items()
                                     if k in pool and not pool[k]["blocked"] and pool[k]["revision"] == v}
            item["source_ids"] = sorted(set(item["source_ids"]).intersection(files[agent.id]))
            agents.append(item)
    return agents


def knowledge_scope(db, agent, head):
    if not head or head.snapshot["source_ids"] is None:
        return None
    selected = set(head.snapshot["source_ids"])
    return [f"{agent.id}:gdrive:{s.drive_item_id}" for s in sources(db, agent.company_id, agent.id)
            if str(s.id) in selected]
