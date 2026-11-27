# Held-out public models (P09, P10)

Two public models kept out of development (addendum 2, B7). The candidates and the human's choice are in `CANDIDATES.md`. The files are fetched with `python tools/fetch_public_models.py --heldout`, which records their hashes in `SOURCES.md` and does not open them. They are never committed, never extracted by `lynxtrace benchmark run`, and extracted only by `lynxtrace benchmark run --final` after the git tag `definitions-frozen` is set. Their empty ground-truth templates are in `benchmark/ground_truth/public_heldout/`.
