"""Shared test setup.

Network access is blocked for the whole test session (spec section 12): any attempt to open
a socket connection raises, so a test that imports or runs code needing the network fails.
"""
from __future__ import annotations

import socket
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


class NetworkBlocked(RuntimeError):
    pass


def _blocked(*args, **kwargs):
    raise NetworkBlocked("network access is not allowed in lynxtrace (rule R1)")


@pytest.fixture(autouse=True, scope="session")
def block_network():
    mp = pytest.MonkeyPatch()
    mp.setattr(socket.socket, "connect", _blocked)
    mp.setattr(socket.socket, "connect_ex", _blocked)
    mp.setattr(socket, "create_connection", _blocked)
    mp.setattr(socket, "getaddrinfo", _blocked)
    yield
    mp.undo()


@pytest.fixture(scope="session")
def root() -> Path:
    return ROOT
