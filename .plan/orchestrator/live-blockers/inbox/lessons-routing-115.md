envelope_version=1
sender_type=orchestrator
sender_id=lessons-routing
epic=live-blockers
kind=finding
created=2026-12-13T20:01:08Z
revision=1
amended=2026-12-13T20:02:50Z

## Correction (orchestrator, 2026-12-13): the router was read, and what remains unrun

The heading says the command is "composed as the module-tests step"; that is a reading of the code, now covering the router as well as the verb parser. Read by the orchestrator at `443800fc1`:

- `manage-execution-manifest/scripts/manage-execution-manifest.py:1565-1566`: for an orchestrator-tier command, `verb, _ = parsed` discards the arguments and `step_id = _verb_to_phase_5_step(verb)` maps the verb alone.
- `:1637-1641`: the step is appended to `verification_steps` once (de-duplicated by `seen_steps`), and the loop `continue`s without appending the command to `kept_commands`, so the command leaves the task.
- `_manifest_rules.py:1087-1092` maps `verify` to `verify:module-tests`; `-Pe2e`, `-pl web-e2e -am` and `--canonical e2e` take no part.

So by this reading a task command `verify -Pe2e -pl web-e2e -am` that resolves to the orchestrator tier is replaced by the module-tests step. Not run: no compose was executed, so whether a plan then loses the e2e run (as against another step covering it) is unobserved. `SKILL.md:746-759` says the two kept-with-task cases are raw-shell commands and the `compile` / `test-compile` carve-out; an e2e verb is neither. Not re-read here: the "no test or doc mentions `-Pe2e` in routing" statement, which is the grading leaf's search result.
