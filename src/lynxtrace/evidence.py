"""Value objects, warnings and evidence checks (spec sections 6 and 8)."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable

from . import confidence as C


def _ids(evidence: Iterable[str | None]) -> list[str]:
    out: list[str] = []
    for g in evidence:
        if g and g not in out:
            out.append(g)
    return out


def value(v: Any, unit: str, method: str, evidence: Iterable[str | None], confidence: str, **extra) -> dict:
    """A computed value. Evidence must hold at least one GlobalId (R4)."""
    ev = _ids(evidence)
    if not ev:
        raise ValueError(f"value without evidence: {method}")
    if confidence not in C.LEVELS:
        raise ValueError(confidence)
    out = {"value": v, "unit": unit, "method": method, "evidence": ev, "confidence": confidence}
    out.update({k: x for k, x in extra.items() if x is not None})
    return out


def null(reason: str, evidence: Iterable[str | None] = (), **extra) -> dict:
    """A value that could not be computed (R3). Never 0, never a silent default."""
    if not reason:
        raise ValueError("null value needs a reason")
    out = {"value": None, "reason": reason, "evidence": _ids(evidence)}
    out.update({k: x for k, x in extra.items() if x is not None})
    return out


def is_null(vo: dict | None) -> bool:
    return vo is None or vo.get("value") is None


@dataclass
class Log:
    warnings: list[dict] = field(default_factory=list)

    def warn(self, code: str, message: str, global_ids: Iterable[str | None] = ()) -> str:
        w = {"code": code, "message": message, "global_ids": _ids(global_ids)}
        if w not in self.warnings:
            self.warnings.append(w)
        return code


def iter_evidence(doc: Any):
    """Yield (path, GlobalId) for every evidence entry, supporting wall and storey span in a result."""
    def walk(node, path):
        if isinstance(node, dict):
            for key in ("evidence", "supporting_walls", "spans_storeys"):
                if isinstance(node.get(key), list):
                    for g in node[key]:
                        yield f"{path}.{key}", g
            if "global_id" in node and isinstance(node["global_id"], str):
                yield f"{path}.global_id", node["global_id"]
            for k, v in node.items():
                if k in ("evidence", "supporting_walls", "spans_storeys", "log"):
                    continue
                yield from walk(v, f"{path}.{k}")
        elif isinstance(node, list):
            for i, v in enumerate(node):
                yield from walk(v, f"{path}[{i}]")
    yield from walk(doc, "$")


def unresolved_evidence(doc: dict, ifc_file) -> list[tuple[str, str]]:
    """Every GlobalId in an evidence list must resolve in the source file (spec section 8)."""
    bad = []
    for path, g in iter_evidence(doc):
        try:
            ifc_file.by_guid(g)
        except Exception:
            bad.append((path, g))
    return bad
