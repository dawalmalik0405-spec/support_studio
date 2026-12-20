"""Ephemeral route numbers refer to pinned, published workspace capabilities."""
from dataclasses import dataclass
import re
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select

from studio.agents.service import published_agents, locked
from studio.models import ApiConnection, Handoff, Tool
from studio.policy.reads import check_contract, input_contract
from studio.tools.service import owned

PRIVATE = re.compile(r"password|passwd|secret|token|api[-_]?key|credential|cookie|authorization|private[-_]?key|session", re.I)


def safe_field(key):
    return bool(re.fullmatch(r"[a-zA-Z0-9_.-]{1,80}", key) and not PRIVATE.search(key))


@dataclass(frozen=True)
class Capability:
    agent: dict
    tool_id: UUID
    version: int
    name: str
    api_label: str
    op: dict
    inputs: dict
    outputs: dict

    @property
    def key(self):
        return f"{self.agent['id']}:{self.agent['revision']}:{self.tool_id}:{self.version}"

    def summary(self):
        return {"key": self.key, "agent": self.agent["name"], "tool": self.name,
                "api": self.api_label, "operation": self.op["method"] + " " + self.op["path"],
                "inputs": {k: v["type"] for k, v in self.inputs.items()}, "outputs": self.outputs}

    def prompt(self):
        return dict(agent=self.agent["name"][:100], role=self.agent["responsibilities"][:220],
                    description=self.agent["description"][:140], tool=self.name[:110],
                    operation=self.op["method"] + " " + self.op["path"])


@dataclass(frozen=True)
class Route:
    first: Capability
    second: Capability | None = None
    field: str = ""
    argument: str = ""
    link: UUID | None = None

    @property
    def inputs(self):
        fields = dict(self.first.inputs)
        if self.second:
            fields.update({"next." + k: v for k, v in self.second.inputs.items() if k != self.argument})
        return fields

    def prompt(self, number):
        info = self.first.prompt()
        if self.second:
            info["then"] = self.second.prompt()
            info["mapped"] = self.field + " -> " + self.argument
        return dict(route=number, **info, inputs=self.inputs)


def capabilities(db, company):
    agents = published_agents(db, company)
    keys = {UUID(key) for agent in agents for key in agent["tool_versions"]}
    if not keys:
        return {}
    records = db.execute(select(Tool, ApiConnection).join(ApiConnection).where(
        Tool.company_id == company, ApiConnection.company_id == company, Tool.id.in_(keys),
        Tool.enabled.is_(True), Tool.deleted.is_(False)))
    capabilities = {}
    for tool, api in records:
        op = next(o for o in api.definition["operations"] if o["operationId"] == tool.operation_id)
        body = input_contract(op)
        _, output = check_contract(api.definition, op, tool)
        fields = [(p["in"], p["name"], p["schema"], p["required"]) for p in op["parameters"]]
        if body:
            fields.extend(("body", k, s, k in body["required"]) for k, s in body["properties"].items())
        inputs = {loc + "." + k: dict(type=s["type"], required=required, **{
            prop: s[prop] for prop in ("minimum", "maximum", "format") if prop in s})
            for loc, k, s, required in fields if safe_field(k) and not s.get("writeOnly")}
        if len(inputs) != len(fields) or len(fields) > 32:
            continue
        outputs = {k: s["type"] for k, s in (output or {}).get("properties", {}).items()
                   if safe_field(k) and not s.get("writeOnly") and s["type"] in ("string", "integer", "number", "boolean")}
        for agent in agents:
            if agent["tool_versions"].get(str(tool.id)) == tool.revision:
                item = Capability(agent, tool.id, tool.revision, tool.name, f"{api.title} v{api.revision}",
                                  op, inputs, outputs)
                capabilities[item.key] = item
    return dict(sorted(capabilities.items(), key=lambda pair: (pair[1].agent["name"], pair[1].name, pair[0])))


def allowed_link(pool, link):
    a, b = pool.get(link.producer), pool.get(link.consumer)
    return bool(a and b and a.tool_id != b.tool_id and link.field in a.outputs and
                link.argument in b.inputs and a.outputs[link.field] == b.inputs[link.argument]["type"])


def catalog(db, company):
    pool = capabilities(db, company)
    links = db.scalars(select(Handoff).where(Handoff.company_id == company).order_by(Handoff.id)).all()
    routes = [Route(c) for c in pool.values()]
    settings = []
    for link in links:
        active = allowed_link(pool, link)
        if active:
            routes.append(Route(pool[link.producer], pool[link.consumer], link.field, link.argument, link.id))
        settings.append(dict(id=str(link.id), producer=link.producer, consumer=link.consumer, field=link.field,
                             argument=link.argument, active=active))
    return routes, dict(tools=[c.summary() for c in pool.values()], links=settings)


def authorize(db, company, capability):
    agent, head = locked(db, company, UUID(capability.agent["id"]), capability.agent["revision"])
    if (not head or agent.status != "published" or head.snapshot["status"] != "published"
            or head.snapshot["tool_versions"].get(str(capability.tool_id)) != capability.version):
        raise HTTPException(403, "Agent grant unavailable.")
    record = owned(db, company, capability.tool_id, capability.version)
    if not record[0].enabled:
        raise HTTPException(403, "Tool disabled.")
    return record


def check_link(db, company, route):
    link = db.scalar(select(Handoff).where(Handoff.company_id == company,
                                         Handoff.id == route.link).with_for_update())
    if not link or (link.producer, link.field, link.consumer, link.argument) != (
            route.first.key, route.field, route.second.key, route.argument):
        raise HTTPException(403, "Handoff revoked.")
