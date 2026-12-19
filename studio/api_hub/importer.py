"""Normalize supported OpenAPI 3.0 and 3.1 operations into inert metadata."""
import re
from urllib.parse import urlsplit

from .reader import InvalidSpec, read_document

METHODS = "get put post delete options head patch trace"
TYPES = ("integer", "number", "boolean", "string", "object", "array")


def check(condition, path, reason):
    if not condition:
        raise InvalidSpec(path, reason)


def mapping(value, path, fields=None):
    check(isinstance(value, dict), path, "expected object")
    if fields is not None:
        for key in value:
            if key not in fields.split() and not key.startswith("x-"):
                raise InvalidSpec(path + "." + key[:64], "unsupported field")
    return value


def sequence(value, path):
    check(isinstance(value, list), path, "expected list")
    return value


def text(value, path):
    check(isinstance(value, str) and value.strip() and len(value) <= 256 and value.isprintable(),
          path, "expected short non-empty text")
    return value


def flag(obj, field, path):
    value = obj.get(field, False)
    check(isinstance(value, bool), path + "." + field, "expected boolean")
    return value


def schema(obj, path):
    mapping(obj, path)
    if "anyOf" in obj:
        mapping(obj, path, "anyOf description title default example")
        choices = sequence(obj["anyOf"], path + ".anyOf")
        check(2 <= len(choices) <= 8, path, "unsupported union")
        if len(choices) == 2 and {"type": "null"} in choices:
            other = choices[1] if choices[0] == {"type": "null"} else choices[0]
            return {**schema(other, path + ".anyOf"), "nullable": True}
        return {"anyOf": [schema(choice, f"{path}.anyOf[{i}]") for i, choice in enumerate(choices)]}
    if isinstance(obj.get("type"), list):
        kinds = obj["type"]
        check(len(kinds) == 2 and "null" in kinds, path, "expected a nullable type pair")
        obj = {**obj, "type": next((t for t in kinds if t != "null"), None), "nullable": True}
    if set(obj) <= {"title", "description", "example", "default"}:
        return {}
    fields = ("type properties required items enum format nullable additionalProperties readOnly writeOnly "
              "minimum maximum minLength maxLength minItems maxItems pattern uniqueItems")
    mapping(obj, path, fields + " description example default title")
    result = {k: v for k, v in obj.items() if k in fields.split()}
    kind = obj.get("type", "object" if "properties" in obj else None)
    check(kind in TYPES, path + ".type", "expected supported schema type")
    result["type"] = kind
    for field in ("nullable", "readOnly", "writeOnly", "uniqueItems"):
        flag(obj, field, path)
    for field in ("format", "pattern"):
        if field in obj:
            text(obj[field], path + "." + field)
    for field in ("minimum", "maximum", "minLength", "maxLength", "minItems", "maxItems"):
        if field in obj:
            n = obj[field]
            check(type(n) in (int, float) if field in ("minimum", "maximum") else type(n) is int and n >= 0,
                  path + "." + field, "invalid bound")
    if "enum" in obj:
        values = sequence(obj["enum"], path + ".enum")
        check(values and all(type(v) in (bool, str, int, float) for v in values),
              path + ".enum", "expected non-empty scalar enum")
    if kind == "array":
        result["items"] = schema(obj.get("items"), path + ".items")
    else:
        check("items" not in obj, path + ".items", "requires array")
    if kind == "object":
        props = mapping(obj.get("properties", {}), path + ".properties")
        result["properties"] = {k: schema(v, f"{path}.properties.{k}") for k, v in props.items()}
        required = sequence(obj.get("required", []), path + ".required")
        check(all(isinstance(k, str) and k in props for k in required) and len(set(required)) == len(required),
              path + ".required", "expected distinct declared properties")
        result["required"] = sorted(required)
        extra = obj.get("additionalProperties", True)
        if not isinstance(extra, bool):
            result["additionalProperties"] = schema(extra, path + ".additionalProperties")
    else:
        check(not {"required", "properties", "additionalProperties"}.intersection(obj), path, "requires object")
    return result


def content(obj, path, *, response=False):
    media = mapping(obj, path)
    check(set(media) == {"application/json"}, path, "only application/json is supported")
    entry = mapping(media["application/json"], path + ".application/json", "schema example examples")
    return {"application/json": {"schema": schema(entry.get("schema", {} if response else None),
                                                 path + ".application/json.schema")}}


def parameters(values, path):
    result = {}
    for i, obj in enumerate(sequence(values, path)):
        p = f"{path}[{i}]"
        mapping(obj, p, "name in required schema description example examples")
        name = text(obj.get("name"), p + ".name")
        location = obj.get("in")
        check(location in ("path", "query", "header", "cookie"), p + ".in", "invalid location")
        key = (location, name.lower() if location == "header" else name)
        check(key not in result, p, "duplicate parameter")
        required = flag(obj, "required", p)
        check(location != "path" or required, p + ".required", "path parameters must be required")
        result[key] = {"in": location, "name": name, "required": required,
                       "schema": schema(obj.get("schema"), p + ".schema")}
    return result


def servers(values, path):
    result = []
    for i, obj in enumerate(sequence(values, path)):
        p = f"{path}[{i}].url"
        url = text(mapping(obj, p, "url description").get("url"), p)
        check(re.fullmatch(r"(?:https?://[A-Za-z0-9.-]+(?::[0-9]{1,5})?(?:/[\w./~-]*)?|/(?!/)[\w./~-]*)", url),
              p, "expected plain HTTP(S) or root-relative URL without credentials or variables")
        try:
            urlsplit(url).port
        except ValueError:
            raise InvalidSpec(p, "invalid port") from None
        result.append(url)
    return result


def security_schemes(values):
    result = {}
    for name, obj in mapping(values, "$.components.securitySchemes").items():
        p = "$.components.securitySchemes." + name
        mapping(obj, p, "type description scheme bearerFormat name in")
        if obj.get("type") == "apiKey":
            check(obj.get("in") in ("header", "query", "cookie"), p + ".in", "invalid key location")
            result[name] = {"type": "apiKey", "name": text(obj.get("name"), p + ".name"), "in": obj["in"]}
        else:
            check(obj.get("type") == "http" and obj.get("scheme") in ("bearer", "basic"), p,
                  "only HTTP basic, bearer and apiKey declarations are supported")
            result[name] = {"type": "http", "scheme": obj["scheme"]}
            if "bearerFormat" in obj:
                result[name]["bearerFormat"] = text(obj["bearerFormat"], p + ".bearerFormat")
    return result


def security(values, schemes, path):
    for requirement in sequence(values, path):
        for name, scopes in mapping(requirement, path).items():
            check(name in schemes and scopes == [], path, "unknown security scheme or unsupported scopes")
    return values


def responses(values, path):
    result = {}
    for code, obj in mapping(values, path).items():
        p = path + "." + code
        check(re.fullmatch(r"default|[1-5](?:[0-9]{2}|XX)", code), p, "invalid response code")
        mapping(obj, p, "description content")
        check(isinstance(obj.get("description"), str), p + ".description", "expected response description")
        result[code] = {"content": content(obj["content"], p + ".content", response=True) if "content" in obj else {}}
    check(result, path, "expected at least one response")
    return result


def normalize(raw: bytes, media: str) -> dict:
    doc = mapping(read_document(raw, media), "$")
    version = doc.get("openapi")
    check(isinstance(version, str) and re.fullmatch(r"3\.[01]\.[0-9]+", version), "$.openapi", "expected OpenAPI 3.0.x or 3.1.x")
    mapping(doc, "$", "openapi info servers components paths security tags externalDocs")
    info = mapping(doc.get("info"), "$.info")
    components = mapping(doc.get("components", {}), "$.components",
                         "schemas responses parameters requestBodies securitySchemes examples")
    schemes = security_schemes(components.get("securitySchemes", {}))
    auth = security(doc.get("security", []), schemes, "$.security")
    hosts = servers(doc.get("servers", []), "$.servers")
    operations = []
    ids, routes = set(), set()
    for route, item in sorted(mapping(doc.get("paths"), "$.paths").items()):
        path = "$.paths." + route
        check(re.fullmatch(r"/(?!/)(?:[\w./~-]|\{[\w.-]+\})*", route), path, "invalid API path")
        signature = re.sub(r"\{[^}]+\}", "{}", route)
        check(signature not in routes, path, "ambiguous templated path")
        routes.add(signature)
        variables = set(re.findall(r"\{([^}]+)\}", route))
        mapping(item, path, METHODS + " parameters servers summary description")
        base = parameters(item.get("parameters", []), path + ".parameters")
        local = servers(item["servers"], path + ".servers") if "servers" in item else hosts
        for method in METHODS.split():
            if method not in item:
                continue
            p = path + "." + method
            op = mapping(item[method], p, "operationId parameters requestBody responses security servers "
                         "summary description tags deprecated externalDocs")
            check(len(operations) < 100, p, "maximum 100 operations")
            identity = text(op.get("operationId", method.upper() + " " + route), p + ".operationId")
            check(identity not in ids, p + ".operationId", "duplicate operation ID")
            ids.add(identity)
            params = base | parameters(op.get("parameters", []), p + ".parameters")
            check({name for loc, name in params if loc == "path"} == variables, p + ".parameters",
                  "path variables must exactly match declared path parameters")
            body = None
            if "requestBody" in op:
                b = p + ".requestBody"
                request = mapping(op["requestBody"], b, "description required content")
                media = mapping(request.get("content"), b + ".content")
                if method != "get" and set(media) == {"multipart/form-data"}:
                    body = {"required": flag(request, "required", b),
                            "content": {"multipart/form-data": {"unsupported": "Upload execution is disabled."}}}
                else:
                    body = {"required": flag(request, "required", b), "content": content(media, b + ".content")}
            tags = sequence(op.get("tags", []), p + ".tags")
            check(len(tags) <= 32, p + ".tags", "too many tags")
            operations.append({
                **({"tags": [text(tag, p + ".tags") for tag in tags]} if tags else {}),
                "operationId": identity, "method": method.upper(), "path": route,
                "parameters": [params[k] for k in sorted(params)], "requestBody": body,
                "responses": responses(op.get("responses"), p + ".responses"),
                "security": security(op.get("security", auth), schemes, p + ".security"),
                "servers": servers(op["servers"], p + ".servers") if "servers" in op else local,
                "deprecated": flag(op, "deprecated", p),
            })
    check(operations, "$.paths", "no operations found")
    return {"title": text(info.get("title"), "$.info.title"), "version": text(info.get("version"), "$.info.version"),
            "openapi": doc["openapi"], "servers": hosts, "securitySchemes": schemes,
            "security": auth, "operations": operations}
