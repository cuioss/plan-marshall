envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-07T07:19:42Z

# Candidate lesson: `corpus spec-skills` fails with `No module named 'extension_base'` through the executor

Source: client-framework-aspects inbox drain, 2026-12-07, with plan-marshall 0.1.2250 installed, run in TokenSheriff through `.plan/execute-script.py`.

Observation: `orchestrator corpus spec-skills --slug client-framework-aspects --plan PLAN-02` returned `status: error`, `error: internal_error`, `message: No module named 'extension_base'`. The verb is what `decompose` Step 4 uses to fill `Skills:`/`Persona:` and what `next` reads `emit_allowed` from, so with it broken a skills declaration cannot be checked at all.

Where: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/scripts/orchestrator.py` (around line 6481 on main `e5424ceb8`) does a lazy `from extension_base import filter_skill_map`. The module lives at `script-shared/scripts/extension/extension_base.py`, in the `extension/` SUBDIRECTORY. The executor apparently puts each skill's `scripts/` directory on the import path but not that subdirectory. The import is lazy, so the module loads cleanly and only this code path fails. A test that imports the module directly with its own `sys.path` would not catch it.

Corrective rule: an import inside a script that the executor runs must resolve on the executor's import path. Either import through the path every other script uses for `extension/` modules, or move the shared filter beside its callers. Add a test that runs `corpus spec-skills` through the executor (or the generated path set), not only the function. A lazy import is a deferred failure: keep it at module top level unless the deferral is deliberate and tested.

Transferability: any lazy import of a module that lives under a subdirectory of `script-shared/scripts/`.

---
Routed by the client-framework-aspects orchestrator (TokenSheriff), 2026-12-07. The emit verdict for that epic's PLAN-02 and PLAN-04 could not be read; the specs were left declaring skills already declared elsewhere in them.
