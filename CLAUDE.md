# LYNX TRACE proof of concept: rules for every session

This repository is the LYNX TRACE v0.1 proof of concept for Lynxcraft d.o.o. Its measured results will be quoted in a grant application (AMALTEA open call, Challenge 1). Evaluators check claims. A wrong or inflated number can get the application rejected.

The full build specification is `SPEC.md` (copied from the brief). The plan and progress are in `PLAN.md`. Open questions and the choices made are in `QUESTIONS.md`.

Priorities, in this order: 1. correct and honest results, 2. clear failure reporting, 3. feature count.

## Hard rules (spec section 3)

- **R1. Deterministic.** The same input file gives the same output. No randomness, no network, no AI at run time.
- **R2. Geometry first.** Compute every dimension from element geometry. Use property sets and quantity sets only as a cross-check.
- **R3. Never guess.** A value that cannot be computed is returned as `null` with a `reason`. Never return 0 or a silent default. The one permitted default is true north (spec 7.6), and it is flagged.
- **R4. Evidence on every value.** Each non-null value lists at least one GlobalId that resolves in the source file.
- **R5. Separate the three classes of test model.** Synthetic (S), authored (A) and public (P) models are stored, evaluated and reported separately. Never merge them into one headline number.
- **R6. You do not produce ground truth for real models.** For authored and public models create empty templates only. A human architect measures those values without seeing the extractor's output. Never fill them in, and never derive them from the extractor.
- **R7. Independent ground truth for synthetic models.** `tools/make_fixtures.py` writes ground truth from its own input parameters. It must not import or call any `lynxtrace` code.
- **R8. No tuning to the answers.** Extractor code never reads a ground-truth file. (Only `lynxtrace.evaluate` reads ground truth.)
- **R9. No hidden failures.** Do not skip, xfail or delete a test to get a green run. A case that fails stays visible in `results/FAILURES.md` with its cause.
- **R10. Honest documents.** README and REPORT state only what the evaluation script measured. No accuracy claim about real models until human ground truth exists.
- **R11. Stay inside the repository.** Do not push, create a remote, publish a package or open a pull request. Ask before installing system packages or contacting any host other than PyPI and the three public-model sources (steptools.com, wbdg.org, github.com/openBIMstandards).
- **R12. Check the documentation.** The IfcOpenShell API changed between 0.7, 0.8 and 0.9. Before using a function, check docs.ifcopenshell.org for the installed version (0.9.0.post1) or its docstring. Do not rely on memory. The same holds for Rhino 8 scripting (developer.rhino3d.com).
- **R13. Record open questions.** If a definition is ambiguous, apply the conservative reading, record the question and the choice in `QUESTIONS.md`, and continue.

## Facts established in M0 (see PLAN.md for evidence)

- IfcOpenShell 0.9.0.post1. `ifcopenshell.api.run(...)` is deprecated: call `ifcopenshell.api.<module>.<function>(file, ...)`.
- The geometry engine returns vertices in metres whatever the project length unit (`convert-back-units` is false by default). Proven by `tests/test_units.py` on the `S2_mm` fixture.
- `settings.set("use-world-coords", True)` bakes the object placement into the vertices.
- `ifcopenshell.api.unit.assign_unit(file)` with no arguments assigns MILLIMETRES. Fixtures always pass explicit units.
- Authoring helpers (`add_slab_representation`, `edit_object_placement(is_si=True)`) take SI input and convert to project units.

## Working conventions

- Python 3.12 virtual environment in `.venv` (`.venv/Scripts/python.exe` on Windows). Install with `pip install -e .`.
- Prose in British English. Identifiers in ASCII (`facade`, not `façade`).
- All tolerances live in `src/lynxtrace/tolerances.py`. Do not hard-code them elsewhere.
- Commit at the end of each milestone, with all tests passing. Branch `main`. Never push.
- Run the tests: `.venv/Scripts/python.exe -m pytest -q`.
