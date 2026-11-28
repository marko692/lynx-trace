#!/usr/bin/env python3
"""Find the values of one model that a tiny change in the geometry engine's output can move (addendum 3, C4).

Usage:
    python tools/perturb_check.py MODEL.ifc [--noise 1e-9] [--seeds 5] [--out report.md]

Two systems give vertices that differ in the last bits. This script imitates that: it extracts the model once as
it is, then again with every mesh vertex moved by a random amount of at most NOISE metres in x, y and z (a fixed
seed per run, so each run can be repeated), and compares the results with `compare --tolerance`. A value that
changes by more than its tolerance under such noise is decided by a threshold, not by the building.

This is a diagnostic only. The extractor never adds noise (rule R1); the script patches the mesh loader in its own
process. To check an older version, run it with PYTHONPATH pointing at that version's `src` folder.
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

import numpy as np

from lynxtrace import extract as X
from lynxtrace import geometry as G
from lynxtrace.tolerant import compare_tolerant


def run(path: Path, noise: float = 0.0, seed: int = 0) -> dict:
    """Extract once; with noise, every raw vertex of the geometry engine is moved before anything else sees it."""
    if noise <= 0:
        return X.extract(path, deterministic=True)[0]
    rng = np.random.default_rng(seed)
    if hasattr(G, "canonical_vertices"):  # since v0.2.1 the raw vertices pass through this function first
        original = G.canonical_vertices
        G.canonical_vertices = lambda raw: original(raw + rng.uniform(-noise, noise, raw.shape))
        try:
            return X.extract(path, deterministic=True)[0]
        finally:
            G.canonical_vertices = original
    original = G.load_meshes  # older versions: move the vertices of the loaded meshes

    def noisy(f, elements, threads=None):
        meshes = original(f, elements, threads)
        for guid in sorted(meshes):
            m = meshes[guid]
            m.verts = m.verts + rng.uniform(-noise, noise, m.verts.shape)
        return meshes

    G.load_meshes = noisy
    try:
        return X.extract(path, deterministic=True)[0]
    finally:
        G.load_meshes = original


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("model", type=Path)
    ap.add_argument("--noise", type=float, default=1e-9)
    ap.add_argument("--seeds", type=int, default=5)
    ap.add_argument("--out", type=Path)
    a = ap.parse_args(argv)
    base = run(a.model)
    lines = [f"# Perturbation check: `{a.model.name}`", "",
             f"Every mesh vertex moved by at most {a.noise:g} m; {a.seeds} seeds; compared with `compare --tolerance` "
             "(1 mm, 0.01 degrees, 0.01 m²; counts, labels and nulls exact).", ""]
    total = 0
    for seed in range(1, a.seeds + 1):
        items = compare_tolerant(base, run(a.model, a.noise, seed))
        total += len(items)
        kinds = Counter(i["kind"] for i in items)
        lines += [f"## Seed {seed}: {len(items)} difference(s) " + ", ".join(f"{k} {n}" for k, n in sorted(kinds.items())),
                  ""]
        if items:
            lines += ["| Where | Without noise | With noise | Kind |", "|---|---|---|---|"]
            lines += [f"| {i['path']} | {i['a']} | {i['b']} | {i['kind']} |" for i in items]
            lines.append("")
    md = "\n".join(lines) + "\n"
    if a.out:
        a.out.write_text(md, encoding="utf-8", newline="\n")
    print(md)
    return 0 if total == 0 else 4


if __name__ == "__main__":
    sys.exit(main())
