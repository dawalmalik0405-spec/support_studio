"""Bounded, data-only decoding. No constructors from documents or external resolution."""
import json
import math
import re
from urllib.parse import unquote

import yaml

MAX_BYTES = 256 * 1024
MAX_DEPTH = 32
MAX_NODES = 12000


class InvalidSpec(ValueError):
    def __init__(self, path, reason):
        super().__init__(f"{path}: {reason}")


class Loader(yaml.SafeLoader):
    def compose_node(self, parent, index):
        event = self.peek_event()
        if event.anchor or event.tag:
            raise InvalidSpec(f"line {event.start_mark.line + 1}", "YAML aliases, anchors and tags are unsupported")
        self.remaining -= 1
        self.depth += 1
        if self.depth > MAX_DEPTH or self.remaining < 0:
            raise InvalidSpec("$", "document exceeds nesting or node limit")
        node = super().compose_node(parent, index)
        self.depth -= 1
        return node

    depth = 0
    remaining = MAX_NODES

    def construct_mapping(self, node, deep=False):
        result = {}
        for key, value in node.value:
            if not isinstance(key, yaml.ScalarNode) or key.value in result or key.value == "<<":
                raise InvalidSpec(f"line {key.start_mark.line + 1}", "invalid or duplicate mapping key")
            result[key.value] = self.construct_object(value, deep=deep)
        return result


# Resolve JSON-style literals only. Keep timestamps and words like 'on' as strings.
Loader.yaml_implicit_resolvers = {}
for kind, pattern in (
    ("bool", r"^(?:true|false)$"), ("null", r"^(?:null|)$"),
    ("int", r"^-?(?:0|[1-9]\d*)$"),
    ("float", r"^-?(?:0|[1-9]\d*)(?:\.\d+([eE][+-]?\d+)?|[eE][+-]?\d+)$"),
):
    Loader.add_implicit_resolver("tag:yaml.org,2002:" + kind, re.compile(pattern), None)


def unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise InvalidSpec("$", "duplicate JSON key")
    return result


def decode(raw, media):
    if not raw or len(raw) > MAX_BYTES:
        raise InvalidSpec("$", "expected 1 to 262144 bytes")
    try:
        source = raw.decode("utf-8")
        if not source.strip() or source.startswith("\ufeff") or "\x00" in source:
            raise InvalidSpec("$", "expected non-empty UTF-8 without BOM")
        if media == "application/json":
            return json.loads(source, object_pairs_hook=unique)
        if media == "application/yaml":
            return yaml.load(source, Loader=Loader)
        raise InvalidSpec("$", "unsupported file type")
    except InvalidSpec:
        raise
    except (ValueError, yaml.YAMLError, RecursionError, OverflowError) as exc:
        line = getattr(exc, "lineno", None)
        if getattr(exc, "problem_mark", None):
            line = exc.problem_mark.line + 1
        raise InvalidSpec(f"line {line}" if line else "$", "malformed or excessively nested UTF-8 input") from None


def read_document(raw, media):
    root = decode(raw, media)
    remaining = MAX_NODES
    chars = MAX_BYTES * 4

    def visit(value, path, depth, stack):
        nonlocal remaining, chars
        remaining -= 1
        if depth > MAX_DEPTH or remaining < 0 or chars < 0:
            raise InvalidSpec(path, "reference expansion, nesting or node limit exceeded")
        if isinstance(value, dict):
            if "$ref" in value:
                ref = value["$ref"]
                if len(value) != 1 or not isinstance(ref, str) or not ref.startswith("#/components/") or len(ref) > 512:
                    raise InvalidSpec(path, "only standalone local component references are supported")
                if ref in stack:
                    raise InvalidSpec(path, "cyclic reference")
                target = root
                for key in unquote(ref[2:]).split("/"):
                    key = key.replace("~1", "/").replace("~0", "~")
                    if not isinstance(target, dict) or key not in target:
                        raise InvalidSpec(path, "unresolved reference")
                    target = target[key]
                return visit(target, path, depth + 1, stack + (ref,))
            result = {}
            for key, item in value.items():
                if not key or len(key) > 256 or not key.isprintable():
                    raise InvalidSpec(path, "invalid mapping key")
                chars -= len(key)
                label = key if re.fullmatch(r"[\w./{}$-]{1,80}", key) else "<field>"
                result[key] = visit(item, f"{path}.{label}", depth + 1, stack)
            return result
        if isinstance(value, list):
            return [visit(v, f"{path}[{i}]", depth + 1, stack) for i, v in enumerate(value)]
        if isinstance(value, str):
            chars -= len(value)
            if len(value) > 8192 or "\x00" in value or re.search(r"[\ud800-\udfff]", value):
                raise InvalidSpec(path, "invalid or oversized string")
        if isinstance(value, int) and value.bit_length() > 1024:
            raise InvalidSpec(path, "integer exceeds supported range")
        if isinstance(value, float) and not math.isfinite(value):
            raise InvalidSpec(path, "expected finite number")
        return value

    return visit(root, "$", 0, ())
