#!/usr/bin/env python3
"""Download the four public test models (class P, spec section 9.3) into benchmark/public/.

The files are not committed (benchmark/public/ is git-ignored); benchmark/public/SOURCES.md is.
Each file is checked: it must be an IFC-SPF file, not a Git LFS pointer, and, once its SHA-256
has been pinned below, it must match that hash. No other model is ever substituted: if a
download fails, the script stops with an error and says which model failed.

Usage:
    python tools/fetch_public_models.py            # download missing files, verify all
    python tools/fetch_public_models.py --sources  # rewrite SOURCES.md from the files present
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import shutil
import sys
import tempfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "benchmark" / "public"
USER_AGENT = "lynxtrace-fetch/0.1 (benchmark download)"
GH = "https://media.githubusercontent.com/media/buildingsmart-community/Community-Sample-Test-Files/main/"

MODELS = [
    {
        "id": "P05", "file": "P05_AC20-FZK-Haus.ifc", "title": "KIT FZK-Haus (AC20-FZK-Haus.ifc)", "schema": "IFC4",
        "url": "https://downloads.steptools.com/docs/stpfiles/ifc/AC20-FZK-Haus.ifc",
        "page": "https://downloads.steptools.com/docs/stpfiles/ifc/",
        "licence": "no licence stated (the STEP Tools listing describes them as sample files for use with IFC "
                   "applications; origin Karlsruhe Institute of Technology, KIT)",
        "note": "",
        "sha256": "ea6f04eaf92fac4d7ad0038bc3d2dfea4c094dd3f516ecc33c50bf1835ca108d",
    },
    {
        "id": "P06", "file": "P06_AC20-Institute-Var-2.ifc", "title": "KIT Institute (AC20-Institute-Var-2.ifc)",
        "schema": "IFC4",
        "url": "https://downloads.steptools.com/docs/stpfiles/ifc/AC20-Institute-Var-2.ifc",
        "page": "https://downloads.steptools.com/docs/stpfiles/ifc/",
        "licence": "no licence stated (as P05)",
        "note": "",
        "sha256": "a06b9cf1922cc0a1e200719189054510dd3e1d188292325f66614f7c1fdb37b4",
    },
    {
        "id": "P07", "file": "P07_Duplex_A_20110907.ifc", "title": "Duplex Apartment, architecture model "
        "(Duplex_A_20110907.ifc)", "schema": "IFC2X3",
        "url": GH + "IFC%202.3.0.1%20(IFC%202x3)/Duplex%20Apartment/Duplex_A_20110907.ifc",
        "page": "https://github.com/buildingsmart-community/Community-Sample-Test-Files/tree/main/"
                "IFC%202.3.0.1%20(IFC%202x3)/Duplex%20Apartment",
        "licence": "Creative Commons Attribution 4.0 (CC BY 4.0), stated in the folder README; attribution: "
                   "BSI (2020) \"Duplex Apartment Test Files\", buildingSMART International",
        "note": "The page named in the specification (https://www.wbdg.org/node/9165) returned 404 Page Not Found on "
                "26 Nov 2026 and the WBDG site search found no Duplex files. The buildingSMART community repository "
                "states that these files were hosted by the US National Institute of Building Sciences from 2009 to "
                "2020 and are republished there. Same file name. A human should confirm this provenance "
                "(QUESTIONS.md Q35).",
        "sha256": "b347a2c8aa8fff6db896a4417a9c50c22ac0ccd7c5cfc22b99b8d29336c606ed",
    },
    {
        "id": "P08", "file": "P08_IFC_Schependomlaan.ifc", "title": "Schependomlaan design model "
        "(Design model IFC/IFC Schependomlaan.ifc)", "schema": "IFC2X3",
        "url": GH + "IFC%202.3.0.1%20(IFC%202x3)/Schependomlaan/Design%20model%20IFC/IFC%20Schependomlaan.ifc",
        "page": "https://github.com/buildingsmart-community/Community-Sample-Test-Files/tree/main/"
                "IFC%202.3.0.1%20(IFC%202x3)/Schependomlaan",
        "licence": "dataset README: all data owners have given permission to use the data for scientific and "
                   "academic purposes; repository contributions are published under CC BY 4.0",
        "note": "The repository named in the specification (github.com/openBIMstandards/DataSetSchependomlaan) now "
                "holds only a README saying the dataset moved to the buildingSMART sample-files repository, which in "
                "turn moved user-contributed files to buildingsmart-community/Community-Sample-Test-Files. The file "
                "is stored with Git LFS, so it is fetched from media.githubusercontent.com.",
        "sha256": "2c3565ca1904f2aa61adab92024cf3755b2c5b21a498144d3094d7cb58cebec7",
    },
]


class FetchError(Exception):
    pass


def check_ifc(path: Path) -> str:
    head = path.read_bytes()[:4096]
    if head.startswith(b"version https://git-lfs"):
        raise FetchError(f"{path.name}: received a Git LFS pointer, not the file")
    if b"ISO-10303-21" not in head:
        raise FetchError(f"{path.name}: not an IFC-SPF file")
    text = head.decode("latin-1", errors="replace").upper()
    i = text.find("FILE_SCHEMA")
    seg = text[i:i + 100]
    return seg[seg.find("'") + 1:seg.find("'", seg.find("'") + 1)] if i >= 0 else "?"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def download(m: dict) -> None:
    dest = OUT / m["file"]
    req = urllib.request.Request(m["url"], headers={"User-Agent": USER_AGENT})
    with tempfile.TemporaryDirectory() as tmp:
        part = Path(tmp) / "download.part"
        try:
            with urllib.request.urlopen(req, timeout=120) as resp, open(part, "wb") as fh:
                shutil.copyfileobj(resp, fh)
        except Exception as exc:
            raise FetchError(f"{m['id']}: download from {m['url']} failed: {exc}") from None
        check_ifc(part)
        shutil.move(str(part), dest)


def write_sources(fetched: dict) -> None:
    lines = [
        "# Public test models (class P)",
        "",
        "Downloaded by `tools/fetch_public_models.py`. The IFC files are not committed (this folder is "
        "git-ignored except for this file and README.md).",
        "",
        "No ground truth exists for these models yet. A human architect measures it blind, following "
        "`docs/ground-truth-protocol.md` (rule R6). Until then no accuracy is claimed for them.",
        "",
        "| ID | Model | Schema | File | Bytes | SHA-256 | Downloaded | Licence |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for m in MODELS:
        f = fetched.get(m["id"])
        if f:
            lines.append(f"| {m['id']} | {m['title']} | {f['schema']} | `{m['file']}` | {f['bytes']} | "
                         f"`{f['sha256']}` | {f['date']} | {m['licence']} |")
        else:
            lines.append(f"| {m['id']} | {m['title']} | {m['schema']} | not downloaded | | | | {m['licence']} |")
    lines += ["", "## Download addresses", ""]
    for m in MODELS:
        lines.append(f"- **{m['id']}**: {m['url']}  ")
        lines.append(f"  Source page: {m['page']}")
        if m["note"]:
            lines.append(f"  Note: {m['note']}")
    (OUT / "SOURCES.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


# Held-out models P09 and P10 (addendum 2, B7). Empty until a human picks two candidates in
# benchmark/public_heldout/CANDIDATES.md; each entry then gets id, file, title, url and licence.
HELDOUT = [  # chosen by the project lead on 27 November 2026: candidates C1 and C2
    {"id": "P09", "file": "P09_example_project_location.ifc", "expected_mb": 2.82,
     "sha256": "2c12c00c675e43fb872af8bec583c29e887e75a40c614d8585abcc2baf7590ed",
     "title": "Example project location: sports hall, Amersfoort (IFC4, Revit 2020 per README)",
     "url": GH + "IFC%204.0.2.1%20(IFC%204)/Example%20project%20location/example%20project%20location.ifc",
     "licence": "no folder-specific licence; repository contributions under CC BY 4.0"},
    {"id": "P10", "file": "P10_Clinic_Architectural.ifc", "expected_mb": 12.4,
     "sha256": "2ac970ce065ecac4e0c9e5f453a257169e90d0067f419b7e33533a64ef837880",
     "title": "Medical-Dental Clinic, architectural model (IFC2X3)",
     "url": GH + "IFC%202.3.0.1%20(IFC%202x3)/Medical-Dental%20Clinic/Clinic_Architectural.ifc",
     "licence": "CC BY 4.0, attribution BSI (2020) (folder README)"},
]
HELDOUT_DIR = ROOT / "benchmark" / "public_heldout"


def fetch_heldout() -> int:
    """Download the chosen held-out models and record size and SHA-256 only. The files are not opened:
    no header check, no parsing (B7)."""
    if not HELDOUT:
        print("no held-out model has been chosen yet: see benchmark/public_heldout/CANDIDATES.md", file=sys.stderr)
        return 1
    HELDOUT_DIR.mkdir(parents=True, exist_ok=True)
    lines = ["# Held-out models: sources and hashes", "", "Fetched by `tools/fetch_public_models.py --heldout`; "
             "not opened, extracted or viewed.", "",
             "| ID | Model | File | Bytes | SHA-256 | Downloaded | Licence | Address |",
             "|---|---|---|---|---|---|---|---|"]
    for m in HELDOUT:
        dest = HELDOUT_DIR / m["file"]
        if not dest.exists():
            req = urllib.request.Request(m["url"], headers={"User-Agent": USER_AGENT})
            with tempfile.TemporaryDirectory() as tmp:
                part = Path(tmp) / "download.part"
                with urllib.request.urlopen(req, timeout=300) as resp, open(part, "wb") as fh:
                    shutil.copyfileobj(resp, fh)
                size_mb = part.stat().st_size / 1e6
                if abs(size_mb - m["expected_mb"]) > 0.1 * m["expected_mb"]:  # size only: the file is not read
                    print(f"{m['id']}: got {size_mb:.2f} MB, expected about {m['expected_mb']} MB (a Git LFS pointer?); "
                          "nothing kept", file=sys.stderr)
                    return 1
                shutil.move(str(part), dest)
        digest = sha256(dest)
        if m.get("sha256") and digest != m["sha256"]:
            print(f"{m['id']}: SHA-256 {digest} does not match the pinned {m['sha256']}", file=sys.stderr)
            return 1
        lines.append(f"| {m['id']} | {m['title']} | `{m['file']}` | {dest.stat().st_size} | `{digest}` | "
                     f"{dt.date.today().isoformat()} | {m['licence']} | {m['url']} |")
    (HELDOUT_DIR / "SOURCES.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--sources", action="store_true", help="only rewrite SOURCES.md from the files present")
    ap.add_argument("--heldout", action="store_true", help="fetch the chosen held-out models (hashes only)")
    args = ap.parse_args(argv)
    if args.heldout:
        return fetch_heldout()
    OUT.mkdir(parents=True, exist_ok=True)
    today = dt.date.today().isoformat()
    previous = {}
    meta = OUT / "fetched.tsv"
    if meta.exists():
        for line in meta.read_text(encoding="utf-8").splitlines():
            pid, date = line.split("\t")[:2]
            previous[pid] = date
    fetched, errors = {}, []
    for m in MODELS:
        dest = OUT / m["file"]
        if not dest.exists() and not args.sources:
            print(f"{m['id']}: downloading {m['url']}")
            try:
                download(m)
                previous[m["id"]] = today
            except FetchError as exc:
                errors.append(str(exc))
                print(f"{m['id']}: FAILED: {exc}", file=sys.stderr)
                continue
        if not dest.exists():
            continue
        digest = sha256(dest)
        if m["sha256"] and digest != m["sha256"]:
            errors.append(f"{m['id']}: SHA-256 {digest} does not match the pinned {m['sha256']}")
            continue
        fetched[m["id"]] = {"schema": check_ifc(dest), "bytes": dest.stat().st_size, "sha256": digest,
                            "date": previous.get(m["id"], today)}
        print(f"{m['id']}: {dest.name} {fetched[m['id']]['bytes']} bytes sha256 {digest}")
    meta.write_text("".join(f"{k}\t{v}\n" for k, v in sorted(previous.items())), encoding="utf-8", newline="\n")
    write_sources(fetched)
    if errors:
        print("Some public models are missing. No substitute was used:\n  " + "\n  ".join(errors), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
