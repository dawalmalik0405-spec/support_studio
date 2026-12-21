"""One planning decision, at most two reads, then evidence selection without tools."""
import json
import re
from dataclasses import dataclass
from time import monotonic
from uuid import UUID, uuid4

from anyio import from_thread
from fastapi import HTTPException
import httpx
from sqlalchemy import select, text

from data_connection.db_models import WhatsAppConnection
from data_connection.secret_encryption import decrypt_secret, encrypt_secret
from rag.greetings import greet, introduction
from studio.agents.service import knowledge_scope, locked, published_agents, sources
from studio.terminal import event
from studio.models import Conversation, Run, WebsiteDeployment
from studio.tools.routes import execute_read
from . import model
from .catalog import authorize, catalog, check_link, safe_field

CHANNEL = "private-dashboard"
SENSITIVE = re.compile(r"(?i)\b(?:bearer\s+|(?:password|secret|token|authorization|api[_ -]?key)\s*[:=]|(?:tvly|sk)-[\w-]{8,})")


class Stop(Exception):
    def __init__(self, status, message):
        self.status = status
        self.message = message


def conversation(db, company, conversation_id, channel=CHANNEL, sender_key=None):
    if channel in ("whatsapp", "website"):
        # Serialize first contact so concurrent deliveries reuse one conversation.
        if db.get_bind().dialect.name == "postgresql":
            db.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": int(sender_key[:15], 16)})
        conversation_id = db.scalar(select(Conversation.id).where(
            Conversation.company_id == company, Conversation.channel == channel,
            Conversation.channel_key == sender_key))
    if conversation_id is None:
        row = Conversation(company_id=company, channel=channel, channel_key=sender_key)
        db.add(row)
        db.flush()
        return row.id, ""
    row = db.scalar(select(Conversation).where(Conversation.company_id == company,
                    Conversation.id == conversation_id, Conversation.channel == channel))
    if not row:
        raise HTTPException(404, "Conversation unavailable.")
    previous = db.scalar(select(Run).where(Run.company_id == company,
                         Run.conversation_id == row.id).order_by(Run.started.desc()).limit(1))
    if previous and previous.status == "clarify":
        try:
            return row.id, json.loads(decrypt_secret(previous.encrypted_turn))["question"][-1200:]
        except (ValueError, KeyError, TypeError):
            pass
    return row.id, ""


def arguments(route, choice, question):
    fields = route.inputs
    values = {}
    for arg in choice.arguments:
        key, raw = arg.name, arg.value.strip()
        if key in values or key not in fields:
            raise Stop("denied", "The proposed arguments were not permitted.")
        kind = fields[key]["type"]
        if not raw or not re.search(r"(?<!\w)" + re.escape(raw) + r"(?!\w)", question, re.I):
            if not fields[key]["required"]:
                continue  # Never invent a default on behalf of the API.
            raise Stop("clarify", f"Please provide {key} explicitly.")
        try:
            values[key] = raw if kind == "string" else json.loads(raw.lower())
        except ValueError:
            raise Stop("clarify", f"Please provide {key} as a {kind}.") from None
    missing = [k for k, spec in fields.items() if spec["required"] and k not in values]
    if missing:
        raise Stop("clarify", "Please provide " + ", ".join(missing) + ".")
    return values


def evidence(value, path=""):
    if isinstance(value, dict):
        for key, item in value.items():
            if safe_field(key):
                yield from evidence(item, (path + "." + key).lstrip("."))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from evidence(item, f"{path}[{index}]")
    elif value is not None and str(value).strip() and not SENSITIVE.search(str(value)):
        yield f"{path or 'Result'}: {str(value)[:900]}"


def reply(manager, question, capability, result, deadline):
    lines = []
    size = 0
    for line in evidence(result):
        size += len(line.encode())
        if size > 8500 or len(lines) >= 40:
            break
        lines.append(line)
    if not lines:
        return "The read returned no usable results."
    if len(lines) == 1:
        return lines[0]
    # Give the CPU model short previews for ranking, then return the original selected fields.
    previews = {
        i: line[:240] + "..." if len(line) > 240 and re.match(r"results\[\d+\]\.(?:raw_)?content: ", line) else line
        for i, line in enumerate(lines, 1)
    }
    data = dict(question=question, instructions=capability.agent["instructions"][:600],
                tone=capability.agent["tone"], lines=previews)
    try:
        selection = from_thread.run(model.propose, manager, model.Selection, model.SELECT, data, deadline)
    except (TimeoutError, httpx.TimeoutException):
        # A completed web search can still provide links without another API call.
        links = [line for line in lines if re.fullmatch(r"results\[\d+\]\.(?:title|url): .+", line)]
        if not links:
            raise
        event("[Supervisor] Ranking timed out, returning search references")
        return "I couldn't rank the results in time. Here are the first search references.\n" + "\n".join(links[:4])
    if not selection.evidence:
        return "I couldn't identify a direct answer. The API returned these fields.\n" + "\n".join(lines[:4])
    if not all(1 <= i <= len(lines) for i in selection.evidence):
        raise ValueError
    return "\n".join(lines[i - 1] for i in dict.fromkeys(selection.evidence))


def dispatch(db, company, route, values, prior, step):
    capability = route.second if prior is not None else route.first
    prefix = "next." if prior is not None else ""
    selected = {k[len(prefix):]: v for k, v in values.items() if k.startswith("next.") == bool(prefix)}
    if db.get_bind().dialect.name == "postgresql":
        db.execute(text("SET LOCAL lock_timeout = '2s'"))
    if route.link:
        check_link(db, company, route)
    if prior is not None:
        authorize(db, company, route.first)
        if not isinstance(prior, dict) or prior.get(route.field) is None or SENSITIVE.search(str(prior[route.field])):
            raise Stop("incomplete", "The first read did not return the approved field. The second read was skipped.")
        selected[route.argument] = prior[route.field]
    record = authorize(db, company, capability)
    params = {k: v for k, v in selected.items() if not k.startswith("body.")}
    body = {k[5:]: v for k, v in selected.items() if k.startswith("body.")}
    response = execute_read(*record, params, body or None)
    step.update(status="success", trace_id=str(response["trace_id"]))
    return response["result"]


@dataclass(frozen=True)
class WebsiteBinding:
    deployment: UUID
    revision: int


def check_binding(db, company, binding):
    if isinstance(binding, WebsiteBinding):
        if not db.scalar(select(WebsiteDeployment.id).where(
                WebsiteDeployment.company_id == company, WebsiteDeployment.id == binding.deployment,
                WebsiteDeployment.revision == binding.revision, WebsiteDeployment.enabled.is_(True)).with_for_update()):
            raise Stop("denied", "Website permissions changed.")
        return
    if binding and not db.scalar(select(WhatsAppConnection.id).where(
            WhatsAppConnection.company_id == company, WhatsAppConnection.id == binding[0],
            WhatsAppConnection.updated_at == binding[1],
            WhatsAppConnection.routing_mode == "supervisor").with_for_update()):
        raise Stop("denied", "WhatsApp permissions changed.")


FILE_REFERENCE = re.compile(r"\w\.(?:txt|pdf|docx|png|jpe?g)(?![\w-]|\.\w)", re.I)


def mentions_filename(question, name):
    pattern = r"(?<![\w.-])" + re.escape(name) + r"(?![\w-]|\.\w)"
    return re.search(pattern, question, re.IGNORECASE)


def named_document(db, company, knowledge, question):
    """Resolve names only inside published channel grants. Never send a file miss to search."""
    assignments = {(a["id"], source_id): a for a in knowledge for source_id in a["source_ids"]}
    exact, variants = [], []
    for source in sources(db, company) if assignments else ():
        agent = assignments.get((str(source.agent_id), str(source.id)))
        if not agent or not source.name:
            continue
        match = (agent, f"{source.agent_id}:gdrive:{source.drive_item_id}")
        if mentions_filename(question, source.name):
            exact.append(match)
            continue
        stem, dot, extension = source.name.rpartition(".")
        if dot and len(stem) >= 4 and stem[-1].isalpha():
            alternate = stem[:-1] if stem.lower().endswith("s") else stem + "s"
            if mentions_filename(question, alternate + dot + extension):
                variants.append(match)
    matches = exact or variants
    if len(matches) > 1:
        raise Stop("unavailable", "Multiple documents match. Please give one unique, exact filename.")
    if matches:
        return matches[0]
    if FILE_REFERENCE.search(question):
        raise Stop("unavailable", "I couldn't find that document here. Please check the filename and try again.")
    return None


def answer_documents(db, company, binding, rag, specialist, question, steps, deadline, document_id=None):
    start = monotonic()
    step = dict(agent_id=specialist["id"], agent_revision=specialist["revision"],
                kind="knowledge", status="denied")
    steps.append(step)
    try:
        check_binding(db, company, binding)
        agent, head = locked(db, company, UUID(specialist["id"]), specialist["revision"])
        if not head or agent.status != "published" or head.snapshot["status"] != "published":
            raise Stop("denied", "This agent is unavailable.")
        documents = knowledge_scope(db, agent, head)
        if document_id is not None:
            documents = [document_id] if documents and document_id in documents else []
        if not documents:
            raise Stop("denied", "The assigned documents are unavailable.")
        if deadline - start < 12:
            raise TimeoutError
        event("[Knowledge] agent=%s documents=%d", agent.id.hex[:8], len(documents))
        result = rag.ask_agent(agent_id=str(agent.id), document_ids=documents, question=question,
                               k=4, agent_instructions=agent.instructions, agent_tone=agent.tone, max_tokens=300)
        if not result.get("sources") or any(source.get("document_id") not in documents
                                            for source in result["sources"]):
            step["status"] = "unavailable"
            raise Stop("unavailable", "I could not find an answer in the assigned documents.")
        event("[Knowledge] Retrieved %d sources", len(result["sources"]))
        answer = "".join(result["answer"]).strip()
        if monotonic() > deadline:
            raise TimeoutError
        if not answer or SENSITIVE.search(answer):
            raise Stop("denied", "I could not provide a document answer.")
        step["status"] = "success"
        return answer[:4096]
    except HTTPException:
        raise Stop("denied", "This agent is unavailable.") from None
    except RuntimeError:
        step["status"] = "unavailable"
        raise Stop("unavailable", "Document lookup is unavailable.") from None
    finally:
        step["elapsed_ms"] = int((monotonic() - start) * 1000)
        db.rollback()


def available_lookups(db, company, allowed_agents, rag):
    routes, _ = catalog(db, company)
    knowledge = [a for a in published_agents(db, company) if a["source_ids"]] if rag is not None else []
    if allowed_agents is not None:
        def permitted(agent):
            return agent["id"] in allowed_agents and allowed_agents[agent["id"]] in (None, agent["revision"])

        routes = [r for r in routes if permitted(r.first.agent) and (not r.second or permitted(r.second.agent))]
        knowledge = [a for a in knowledge if allowed_agents.get(a["id"]) == a["revision"]]
    return routes, knowledge


def describe_lookups(routes, knowledge):
    # Only pass public descriptions to the model, never credentials or internal tool names.
    abilities = ["answer questions using my support documents"] if knowledge else []
    if any(r.first.op["path"] == "/search" and r.first.op["method"] == "POST"
           and "https://api.tavily.com" in r.first.op.get("servers", []) for r in routes):
        abilities.append("search the web for current information")
    elif routes:
        abilities.append("look up information using connected services")
    return abilities


def coordinate(db, company, manager, question, steps, deadline, *, allowed_agents=None, binding=None, rag=None):
    routes, knowledge = available_lookups(db, company, allowed_agents, rag)
    match = named_document(db, company, knowledge, question)
    db.rollback()
    if match:
        specialist, document_id = match
        return answer_documents(db, company, binding, rag, specialist, question, steps, deadline, document_id)
    options = [r.prompt(i) for i, r in enumerate(routes, 1)]
    for agent in knowledge:
        options.append(dict(route=len(options) + 1, agent=agent["name"][:100],
                            role=agent["responsibilities"][:220], description=agent["description"][:140],
                            operation="Search assigned knowledge documents", inputs={}))
    if not options:
        raise Stop("unavailable", "No matching lookup is currently available.")
    if len(options) > 32 or len(json.dumps(options).encode()) > 11500:
        raise Stop("limit", "Too many published operations for this model. Reduce the active tool set.")
    data = dict(question=question, routes=options)
    choice = from_thread.run(model.propose, manager, model.Choice, model.PLAN, data, deadline)
    if choice.route == 0:
        raise Stop("unsupported", "No published lookup matches that request.")
    if choice.route == -1:
        raise Stop("clarify", "Which lookup do you want? Please include the details to search for.")
    if not 1 <= choice.route <= len(options):
        raise Stop("denied", "The proposed operation was not authorized.")
    if choice.route > len(routes):
        # Discard model arguments. Retrieval uses the original question and server-resolved scope.
        return answer_documents(db, company, binding, rag, knowledge[choice.route - len(routes) - 1],
                                question, steps, deadline)
    route = routes[choice.route - 1]
    values = arguments(route, choice, question)
    result = None
    for capability in (route.first, route.second):
        if capability is None:
            break
        start = monotonic()
        if deadline - start < 12:
            raise TimeoutError
        step = dict(agent_id=capability.agent["id"], agent_revision=capability.agent["revision"],
                    tool_id=str(capability.tool_id), tool_revision=capability.version, status="denied")
        steps.append(step)
        try:
            check_binding(db, company, binding)
            event("[Supervisor] API agent=%s tool=%s", step["agent_id"][:8], capability.tool_id.hex[:8])
            result = dispatch(db, company, route, values, result, step)
        except HTTPException as exc:
            if exc.status_code == 422:
                step["status"] = "invalid"
                raise Stop("clarify", "Please check the input values and supply the required details.") from None
            if exc.status_code in (429, 502, 504):
                step["status"] = "timeout" if exc.status_code == 504 else "upstream"
                raise Stop(step["status"], "The upstream read failed. No further steps were attempted.") from None
            raise Stop("denied", "Access changed or the operation is unavailable. Review the agent and tools.") from None
        finally:
            step["elapsed_ms"] = int((monotonic() - start) * 1000)
            db.rollback()
        if capability is route.first and route.second and result is None:
            raise Stop("incomplete", "There was no result to pass to the second tool.")
    return reply(manager, question, route.second or route.first, result, deadline)


def run(db, company, manager, request, *, allowed_agents=None, channel="private-dashboard", sender_key=None,
        binding=None, rag=None, selected_agent=None):
    start = monotonic()
    if SENSITIVE.search(request.message):
        raise HTTPException(422, "Remove credentials from your question.")
    if channel != CHANNEL and (channel not in ("whatsapp", "website") or not sender_key or not binding or not allowed_agents):
        raise HTTPException(403, "Channel unavailable.")
    conversation_scope = channel
    if selected_agent is not None:
        if channel != CHANNEL or allowed_agents is not None:
            raise HTTPException(403, "Agent selection unavailable.")
        allowed_agents = {a["id"]: a["revision"] for a in published_agents(db, company)
                          if a["id"] == str(selected_agent)}
        if not allowed_agents:
            raise HTTPException(404, "Published agent unavailable. Refresh Agent Studio.")
        # Each private specialist has a distinct conversation namespace.
        conversation_scope = selected_agent.hex
    conversation_id, context = conversation(db, company, request.conversation_id, conversation_scope, sender_key)
    question = (context + "\n" + request.message).strip()
    run_id = uuid4()
    db.add(Run(id=run_id, company_id=company, conversation_id=conversation_id,
               status="running", elapsed_ms=0, steps=[]))
    db.commit()
    event("[Supervisor] Started channel=%s", channel)
    steps = []
    try:
        intro = introduction(request.message)
        if intro:
            if binding:
                check_binding(db, company, binding)
                active = any(
                    agent["id"] in allowed_agents and allowed_agents[agent["id"]] in (None, agent["revision"])
                    for agent in published_agents(db, company)
                )
                if not active:
                    raise Stop("unavailable", "No matching lookup is currently available.")
            capabilities = None
            if intro == "help":
                routes, knowledge = available_lookups(db, company, allowed_agents, rag)
                capabilities = describe_lookups(routes, knowledge)
            db.rollback()
            answer = greet(manager, request.message, capabilities=capabilities)
        else:
            answer = coordinate(db, company, manager, question, steps, start + 100,
                                allowed_agents=allowed_agents, binding=binding, rag=rag)
        status = "success"
    except Stop as exc:
        status, answer = exc.status, exc.message
    except (TimeoutError, httpx.TimeoutException):
        status, answer = "timeout", "The supervisor timed out."
    except (httpx.HTTPError, ValueError, TypeError, KeyError, IndexError, RecursionError, OverflowError):
        status, answer = "invalid", "The local model did not return a usable decision. Please rephrase."
    elapsed = int((monotonic() - start) * 1000)
    row = db.scalar(select(Run).where(Run.company_id == company, Run.id == run_id))
    row.status, row.elapsed_ms, row.steps = status, elapsed, steps
    row.encrypted_turn = encrypt_secret(json.dumps(dict(question=request.message if channel == "website" else question,
                                                       answer=answer)))
    db.commit()
    event("[Supervisor] %s steps=%d %dms", status, len(steps), elapsed)
    return dict(conversation_id=conversation_id, run_id=run_id, status=status,
                answer=answer, elapsed_ms=elapsed, steps=steps)
