"""M4: columns and the proxy rule, beyond the ground-truth values."""
from __future__ import annotations

import pytest

from synthetic_cache import result


def all_columns(doc):
    return [c for st in doc["storeys"] for c in st["columns"]]


def test_ifc_columns_are_high_and_proxies_medium():
    assert {c["confidence"] for c in all_columns(result("S2")[0])} == {"high"}
    cols = all_columns(result("S2_proxy")[0])
    assert len(cols) == 36
    assert {c["confidence"] for c in cols} == {"medium"}
    assert all("proxy rule" in c["method"] for c in cols)


def test_inclined_proxy_fails_the_lean_rule():
    base = all_columns(result("S4")[0])
    proxy = all_columns(result("S4_proxy")[0])
    assert len(proxy) == len(base) - 1
    assert sum(c["inclined"] for c in base) == 1 and sum(c["inclined"] for c in proxy) == 0


def test_mullions_are_not_columns():
    doc, f = result("S4")
    classes = {c["ifc_class"] for c in all_columns(doc)}
    assert classes == {"IfcColumn"}
    w = [w for w in doc["log"]["warnings"] if w["code"] == "PROXY_RULE_MULLIONS_EXCLUDED"]
    n_members = len(f.by_type("IfcMember"))
    assert n_members > 0 and w and w[0]["message"].startswith(f"{n_members} IfcMember")


def test_inclined_column_reports_both_points():
    col = [c for c in all_columns(result("S4")[0]) if c["inclined"]][0]
    assert col["bottom_point"] == pytest.approx([24.0, 14.0, 0.0], abs=0.001)
    assert col["top_point"] == pytest.approx([24.5, 14.0, 3.6], abs=0.001)
    assert col["position"] == pytest.approx([24.25, 14.0], abs=0.001)
    assert col["section"] == pytest.approx([0.4, 0.4], abs=0.001)
    assert col["lean"] == pytest.approx(7.91, abs=0.01)


def test_circular_column_label_and_section():
    cols = [c for c in all_columns(result("S3")[0]) if c["shape"] == "circular"]
    assert len(cols) == 5
    for c in cols:
        assert c["section"] == pytest.approx([0.5, 0.5], abs=0.001)
        assert 0.74 <= c["fill_ratio"] <= 0.80


def test_double_height_column_is_reported_once_with_spans():
    doc = result("S3")[0]
    spanning = [c for c in all_columns(doc) if "spans_storeys" in c]
    assert len(spanning) == 1
    c = spanning[0]
    assert len(c["spans_storeys"]) == 2 and c["top_z"] == pytest.approx(6.4)
    assert c in doc["storeys"][0]["columns"]
