"""Suggest a bounded schema from one GET, without retaining sample values."""
import json
import re

from studio.policy.reads import project


def infer(values, depth=0):
    if depth > 8 or len(values) > 1000:
        raise ValueError
    present = [v for v in values if v is not None]
    kinds = {type(v) for v in present}
    if not kinds or (len(kinds) > 1 and not kinds <= {int, float}):
        raise ValueError
    result = {}
    if len(present) != len(values):
        result["nullable"] = True
    if dict in kinds:
        keys = sorted(set().union(*(v.keys() for v in present)))
        if len(keys) > 64:
            raise ValueError
        props, required = {}, []
        for key in keys:
            # Avoid dynamic identifiers, prototype names and common secret fields.
            if (not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,63}", key)
                    or re.search(r"password|passwd|secret|token|api[-_]?key|credential|cookie|authorization|"
                                 r"private[-_]?key|constructor|prototype", key, re.I)):
                continue
            samples = [v[key] for v in present if key in v]
            if all(v is None for v in samples):
                continue
            props[key] = infer(samples, depth + 1)
            if len(samples) == len(present):
                required.append(key)
        if not props:
            raise ValueError
        result.update(type="object", properties=props, required=required)
    elif list in kinds:
        if any(len(v) > 100 for v in present):
            raise ValueError
        result.update(type="array", items=infer([item for v in present for item in v], depth + 1))
    else:
        result["type"] = ("number" if float in kinds else
                          {str: "string", bool: "boolean", int: "integer"}[type(present[0])])
    return result


def suggest(sample):
    contract = infer([sample])
    if len(json.dumps(contract, indent=2)) > 10000:
        raise ValueError
    # The suggestion must accept the sample under the real executor's limits.
    projected = project(sample, contract)
    if len(json.dumps(projected, ensure_ascii=False, allow_nan=False).encode()) > 32768:
        raise ValueError
    return contract
