"""M0: the installed packages match the exact pins in pyproject.toml, and the network is blocked."""
from __future__ import annotations

import re
import socket
import tomllib
from importlib.metadata import version

import pytest

from conftest import ROOT, NetworkBlocked


def _pins():
    data = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    deps = data["project"]["dependencies"] + data["project"]["optional-dependencies"]["test"]
    for dep in deps:
        m = re.fullmatch(r"([A-Za-z0-9_.-]+)==([A-Za-z0-9_.+-]+)", dep)
        assert m, f"dependency not pinned exactly: {dep}"
        yield m.group(1), m.group(2)


@pytest.mark.parametrize("name,pinned", list(_pins()))
def test_installed_version_matches_pin(name, pinned):
    assert version(name) == pinned


def test_network_is_blocked():
    with pytest.raises(NetworkBlocked):
        socket.create_connection(("pypi.org", 443), timeout=1)


def test_lynxtrace_import_needs_no_network():
    import importlib

    import lynxtrace

    importlib.reload(lynxtrace)
