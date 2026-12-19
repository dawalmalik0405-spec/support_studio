"""Validate tool inputs separately from permission to dispatch reads."""
from datetime import date
import ipaddress
import math
import re
from urllib.parse import quote, urlencode, urlsplit

from fastapi import HTTPException


def destination(base):
    if not base or not re.fullmatch(r"https://[a-zA-Z0-9.-]+(?::443)?(?:/[\w~-]+)*/?", base, re.ASCII):
        raise HTTPException(403, "An approved HTTPS destination is required.")
    url = urlsplit(base)
    host = url.hostname
    if (len(host) > 253 or "." not in host or not host.split(".")[-1].isalpha()
            or any(not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
                   for label in host.split("."))):
        raise HTTPException(403, "Invalid destination.")
    return host, url.path.rstrip("/")


def public_address(address):
    ip = ipaddress.ip_address(address)
    if (not ip.is_global or ip.is_multicast or ip.is_reserved or ip.is_loopback or ip.is_link_local
            or ip.is_private or ip.is_unspecified or "%" in address
            or (ip.version == 6 and (ip.ipv4_mapped or ip.sixtofour or ip.teredo
                                     or ip in ipaddress.ip_network("64:ff9b::/96")))):
        raise HTTPException(403, "Destination address denied.")
    return str(ip)


def api_key_header(name):
    if (not isinstance(name, str) or not re.fullmatch(r"(?:X-)?(?:[A-Z0-9]+-)*(?:APIKEY|KEY|TOKEN)", name, re.I | re.ASCII)
            or len(name) > 64 or name.lower().startswith(("proxy-", "sec-", "x-forwarded-"))):
        raise HTTPException(422, "Use an API key header such as X-API-Key or X-Service-Token.")
    return name


def credential_header(doc, op):
    security = op["security"]
    if not security or security == [{}]:
        return ""
    if len(security) == len(security[0]) == 1:
        scheme = doc["securitySchemes"][next(iter(security[0]))]
        if scheme.get("scheme") == "bearer":
            return "Authorization"
        if scheme.get("in") == "header":
            return api_key_header(scheme["name"])
    raise HTTPException(403, "Unsupported credential scheme.")


def supported_schema(s):
    if not s.get("type") or "pattern" in s or s.get("format") not in (None, "date", "int32", "int64", "float", "double"):
        return False
    if s["type"] == "object":
        return bool(s["properties"]) and all(supported_schema(v) for v in s["properties"].values())
    if s["type"] == "array":
        return not s.get("uniqueItems") and supported_schema(s["items"])
    return True


def missing_output(op):
    response = op["responses"].get("200")
    return response is not None and not response["content"].get("application/json", {}).get("schema")


def input_contract(op):
    body = None
    if op["deprecated"] or op["method"] not in ("GET", "POST", "PUT", "PATCH", "DELETE"):
        raise HTTPException(403, "Deprecated or unsupported operation.")
    if op["requestBody"]:
        body = op["requestBody"]["content"].get("application/json", {}).get("schema", {})
        if (op["method"] == "GET" or body.get("type") != "object"
                or len(body["properties"]) > 64 or not supported_schema(body)):
            raise HTTPException(403, "Expected a supported JSON object body on a non-GET operation.")
    if ("//" in op["path"] or not op["path"].isascii()
            or any(p in (".", "..") for p in op["path"].split("/"))):
        raise HTTPException(403, "Unsafe path template.")
    if len(op["parameters"]) > 64:
        raise HTTPException(403, "Too many input parameters.")
    for p in op["parameters"]:
        if (p["in"] not in ("path", "query") or p["schema"].get("type") in ("object", "array")
                or not supported_schema(p["schema"]) or p["schema"].get("nullable")
                or not re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", p["name"])):
            raise HTTPException(403, "Unsupported parameter contract.")
    return body


# Reviewed read-only POSTs. A server, operation name or flag in an upload cannot grant access.
READ_POSTS = {
    ("https://api.tavily.com", "/search"): {
        "type": "object", "required": ["query"], "properties": {
            "query": {"type": "string", "minLength": 1},
            "max_results": {"type": "integer", "minimum": 1, "maximum": 5},
        },
    },
}


def check_read_post(base, op, header):
    policy = READ_POSTS.get((base, op["path"]))
    body = input_contract(op)
    if (not policy or not body or op["parameters"] or header != "Authorization"
            or not op["requestBody"]["required"] or not set(policy["required"]) <= set(body["required"])
            or any(policy["properties"].get(k, {}).get("type") != s["type"]
                   or s.get("nullable") or s.get("writeOnly") or s.get("readOnly")
                   for k, s in body["properties"].items())):
        raise HTTPException(403, "This POST is not registered as a read. Preview only.")


def validate_read_payload(host, path, header, payload):
    policy = READ_POSTS.get(("https://" + host, path))
    if not policy or header != "Authorization":
        raise HTTPException(403, "Unapproved POST destination or credentials.")
    try:
        project(payload, policy, sending=True)
        if any(isinstance(v, str) and not v.strip() for v in payload.values()):
            raise ValueError
    except (ValueError, OverflowError):
        raise HTTPException(422, "Body does not match the approved read policy.") from None


def check_contract(doc, op, tool=None, *, allow_missing=False):
    input_contract(op)
    header = credential_header(doc, op)
    if op["method"] == "POST":
        base = tool.approved_base if tool is not None else None
        if base:
            check_read_post(base, op, header)
        else:
            for server in op["servers"]:
                if (server.rstrip("/"), op["path"]) in READ_POSTS:
                    check_read_post(server.rstrip("/"), op, header)
                    break
            else:
                raise HTTPException(403, "This POST is not registered as a read. Preview only.")
    elif op["method"] != "GET":
        raise HTTPException(403, "Write operation. Preview only.")
    output = op["responses"].get("200", {}).get("content", {}).get("application/json", {}).get("schema")
    if missing_output(op) and tool is not None:
        output = tool.response_schema
    if tool is not None and tool.api_key_header:
        if tool.api_key_header == "Authorization" and not header:
            header = "Authorization"
        elif header == "Authorization":
            raise HTTPException(403, "Bearer security cannot be overridden.")
        else:
            header = api_key_header(tool.api_key_header)
    if allow_missing and missing_output(op) and not output:
        return header, None
    if not output or not supported_schema(output):
        raise HTTPException(403, "A supported JSON 200 response contract is required.")
    return header, output


def project(value, schema, *, sending=False):
    """Validate recursively and return only declared readable fields."""
    if value is None and schema.get("nullable"):
        return None
    kind = schema["type"]
    types = {"string": (str,), "integer": (int,), "number": (int, float), "boolean": (bool,),
             "object": (dict,), "array": (list,)}
    if type(value) not in types[kind] or ("enum" in schema and not any(
            type(v) is type(value) and v == value for v in schema["enum"])):
        raise ValueError
    if kind == "string":
        if not schema.get("minLength", 0) <= len(value) <= min(4096, schema.get("maxLength", 4096)):
            raise ValueError
        if schema.get("format") == "date" and date.fromisoformat(value).isoformat() != value:
            raise ValueError
    elif kind in ("number", "integer"):
        if not math.isfinite(value) or not schema.get("minimum", value) <= value <= schema.get("maximum", value):
            raise ValueError
        bits = {"int32": 32, "int64": 64}.get(schema.get("format"))
        if bits and not -(2 ** (bits - 1)) <= value < 2 ** (bits - 1):
            raise ValueError
    elif kind == "array":
        if not schema.get("minItems", 0) <= len(value) <= min(100, schema.get("maxItems", 100)):
            raise ValueError
        return [project(item, schema["items"], sending=sending) for item in value]
    elif kind == "object":
        props = schema["properties"]
        if (sending or schema.get("additionalProperties") is False) and value.keys() - props.keys():
            raise ValueError
        if sending:
            if any(props[k].get("readOnly") or props[k].get("writeOnly") for k in value):
                raise ValueError
            if any(k not in value and not props[k].get("readOnly") for k in schema["required"]):
                raise ValueError
            return {k: project(v, props[k], sending=True) for k, v in value.items()}
        if any(k not in value and not props[k].get("writeOnly") for k in schema["required"]):
            raise ValueError
        return {k: project(value[k], s) for k, s in props.items() if k in value and not s.get("writeOnly")}
    return value


def request_body(op, value):
    schema = input_contract(op)
    if value is None and (not schema or not op["requestBody"]["required"]):
        return None
    try:
        if not schema:
            raise ValueError
        return project(value, schema, sending=True)
    except (ValueError, OverflowError, RecursionError):
        raise HTTPException(422, "Body does not match the operation contract.") from None


def request_path(prefix, op, arguments):
    path = op["path"]
    query = {}
    try:
        remaining = dict(arguments)
        for p in op["parameters"]:
            key = p["in"] + "." + p["name"]
            if not p["required"] and key not in remaining:
                continue
            value = project(remaining.pop(key), p["schema"])
            raw = str(value).lower() if type(value) is bool else str(value)
            if len(raw) > 512 or not raw.isprintable() or "://" in raw:
                raise ValueError
            if p["in"] == "path":
                if not re.fullmatch(r"[\w.~-]+", raw, re.ASCII) or raw in (".", ".."):
                    raise ValueError
                path = path.replace("{" + p["name"] + "}", quote(raw, safe=""))
            else:
                query[p["name"]] = raw
        target = prefix + path + ("?" + urlencode(query) if query else "")
        if remaining or len(target) > 2048 or any(v in (".", "..") for v in target.split("?")[0].split("/")):
            raise ValueError
        return target
    except (KeyError, ValueError, OverflowError):
        raise HTTPException(422, "Arguments do not match the operation contract.") from None
