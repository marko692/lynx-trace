"""Open an IFC file and describe its source (spec sections 5 and 6)."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

import ifcopenshell

EXIT_OK = 0
EXIT_USAGE = 1
EXIT_UNREADABLE = 2
EXIT_UNSUPPORTED = 3

SUPPORTED = ("IFC2X3", "IFC4")
BEST_EFFORT = ("IFC4X3", "IFC4X3_ADD1", "IFC4X3_ADD2", "IFC4X3_TC1")


class LynxError(Exception):
    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass
class Source:
    path: Path
    sha256: str
    size: int
    schema: str
    application: str
    details: dict
    best_effort: bool


def _sniff(path: Path) -> None:
    try:
        with open(path, "rb") as fh:
            head = fh.read(4096)
    except OSError as exc:
        raise LynxError(EXIT_UNREADABLE, f"cannot read {path}: {exc.strerror or exc}") from None
    if not head:
        raise LynxError(EXIT_UNREADABLE, f"{path} is empty")
    if b"ISO-10303-21" not in head:
        raise LynxError(EXIT_UNREADABLE, f"{path} is not an IFC-SPF file (no ISO-10303-21 header)")
    with open(path, "rb") as fh:
        fh.seek(0, 2)
        size = fh.tell()
        fh.seek(max(0, size - 4096))
        tail = fh.read()
    if b"END-ISO-10303-21" not in tail:
        raise LynxError(EXIT_UNREADABLE, f"{path} is truncated or incomplete (no END-ISO-10303-21 terminator)")


def _schema_of(path: Path) -> str:
    with open(path, "rb") as fh:
        head = fh.read(65536).decode("latin-1", errors="replace").upper()
    i = head.find("FILE_SCHEMA")
    if i < 0:
        raise LynxError(EXIT_UNREADABLE, f"{path} has no FILE_SCHEMA in its header")
    seg = head[i:i + 200]
    start, end = seg.find("'"), seg.find("'", seg.find("'") + 1)
    if start < 0 or end < 0:
        raise LynxError(EXIT_UNREADABLE, f"{path} has an unreadable FILE_SCHEMA")
    return seg[start + 1:end].strip()


def open_model(path: str | Path):
    """Return (ifcopenshell.file, Source). Raises LynxError with the exit code on bad input."""
    path = Path(path)
    if not path.is_file():
        raise LynxError(EXIT_UNREADABLE, f"{path} does not exist or is not a file")
    _sniff(path)
    declared = _schema_of(path)
    if declared not in SUPPORTED and declared not in BEST_EFFORT:
        raise LynxError(EXIT_UNSUPPORTED, f"unsupported IFC schema {declared!r}; supported: IFC2X3, IFC4 "
                                          "(IFC4X3 best effort)")
    data = path.read_bytes()
    try:
        f = ifcopenshell.open(str(path))
    except Exception as exc:  # ifcopenshell raises several types for broken files
        raise LynxError(EXIT_UNREADABLE, f"{path} could not be parsed as IFC: {type(exc).__name__}: {exc}") from None
    try:
        n_products = len(f.by_type("IfcProduct"))
        project = f.by_type("IfcProject")
    except Exception as exc:
        raise LynxError(EXIT_UNREADABLE, f"{path} could not be read: {exc}") from None
    if not project:
        raise LynxError(EXIT_UNREADABLE, f"{path} has no IfcProject (truncated or not a building model; "
                                         f"{n_products} products read)")
    details = application_details(f)
    app = describe_application(details)
    src = Source(path=path, sha256=hashlib.sha256(data).hexdigest(), size=len(data), schema=f.schema,
                 application=app, details=details, best_effort=f.schema not in SUPPORTED)
    return f, src


def application_details(f) -> dict:
    hdr = f.header.file_name
    apps = []
    for a in f.by_type("IfcApplication"):
        dev = a.ApplicationDeveloper
        apps.append({
            "full_name": a.ApplicationFullName,
            "version": a.Version,
            "identifier": a.ApplicationIdentifier,
            "developer": getattr(dev, "Name", None) if dev else None,
        })
    apps.sort(key=lambda d: tuple(str(d[k]) for k in ("full_name", "version", "identifier", "developer")))
    return {
        "header_originating_system": hdr.originating_system or None,
        "header_preprocessor_version": hdr.preprocessor_version or None,
        "ifc_applications": apps,
    }


def describe_application(details: dict) -> str:
    parts = []
    if details["header_originating_system"]:
        parts.append(f"header: {details['header_originating_system']}")
    for a in details["ifc_applications"]:
        txt = " ".join(x for x in (a["full_name"], a["version"]) if x)
        if txt:
            parts.append(f"IfcApplication: {txt}")
    if details["header_preprocessor_version"]:
        parts.append(f"preprocessor: {details['header_preprocessor_version']}")
    return "; ".join(parts) if parts else "not stated in the file"
