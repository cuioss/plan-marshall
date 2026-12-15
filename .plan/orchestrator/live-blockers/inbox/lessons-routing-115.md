envelope_version=1
sender_type=orchestrator
sender_id=lessons-routing
epic=live-blockers
kind=finding
created=2026-12-13T20:01:08Z
revision=2
amended=2026-12-15T15:14:24Z

> **Restoration note (orchestrator, 2026-12-15).** The 2026-12-13 amend (revision 1) replaced this message's whole body with its correction, so the defect statement was lost from the live message. The body below is RESTORED from the filed source lesson (`lessons-routing/lessons-archive/filed-live-blockers/sweep-2026-12-13/Audit-Notary/2026-12-06-19-009.md`) and the filing row in `lessons-routing/lessons-archive/INDEX.md` § "Sweep 2026-12-13"; the first draft's exact wording is not recoverable on this machine. The revision-1 correction follows verbatim. No recurrence arrived in the 2026-12-15 drain.

**Severity:** high (operator's word; borderline medium/high; read, not run)
**Bundle:** plan-marshall (manage-execution-manifest)

**Defect.** The manifest router maps an orchestrator-tier build command by its VERB alone. A task-declared e2e canonical such as `verify -Pe2e -pl web-e2e -am` is therefore mapped to `verify:module-tests`, de-duplicated against the module-tests step already present, and removed from the task — so no e2e step is composed into `phase_5.verification_steps`, and no planned point exists at which the orchestrator runs it.

**Evidence at filing (Audit-Notary `2026-12-06-19-009`, plan-12-kit-api-sweep):** the outline put the e2e canonical into the verification commands of tasks 6, 8 and 10; `phase_5.verification_steps` held quality-gate, module-tests and coverage only; every execute envelope ended blocked (3 `voluntary_checkpoint`, 2 `verification_handback` of 8 boundaries), tasks were held with `--verification-owed`, and chain-tail commits waited until the orchestrator ran e2e by hand.

**Ask:** when a task's verification commands carry an orchestrator-tier canonical that no composed step covers (an e2e profile, a module-restricted verify), compose a matching manifest step — or one batched end-of-deliverable step — so the orchestrator runs it once at a planned point instead of every envelope blocking on it.

## Correction (orchestrator, 2026-12-13): the router was read, and what remains unrun

The heading says the command is "composed as the module-tests step"; that is a reading of the code, now covering the router as well as the verb parser. Read by the orchestrator at `443800fc1`:

- `manage-execution-manifest/scripts/manage-execution-manifest.py:1565-1566`: for an orchestrator-tier command, `verb, _ = parsed` discards the arguments and `step_id = _verb_to_phase_5_step(verb)` maps the verb alone.
- `:1637-1641`: the step is appended to `verification_steps` once (de-duplicated by `seen_steps`), and the loop `continue`s without appending the command to `kept_commands`, so the command leaves the task.
- `_manifest_rules.py:1087-1092` maps `verify` to `verify:module-tests`; `-Pe2e`, `-pl web-e2e -am` and `--canonical e2e` take no part.

So by this reading a task command `verify -Pe2e -pl web-e2e -am` that resolves to the orchestrator tier is replaced by the module-tests step. Not run: no compose was executed, so whether a plan then loses the e2e run (as against another step covering it) is unobserved. `SKILL.md:746-759` says the two kept-with-task cases are raw-shell commands and the `compile` / `test-compile` carve-out; an e2e verb is neither. Not re-read here: the "no test or doc mentions `-Pe2e` in routing" statement, which is the grading leaf's search result.
