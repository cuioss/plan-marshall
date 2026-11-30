# PLAN-LB-178: The documented `phase-4-plan` Step 8 `qgate add` call is accepted by the script, and a guard test pins every documented `qgate add` call to the script's vocabularies

epic: live-blockers
workstream: WS-01

> Staged plan spec — one shippable unit of work, ready for `/plan-marshall-runbook-lane` hand-off.
> This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.
> Source: inbox messages `lessons-routing-102` (graded high, reproduced) and `lessons-routing-100` (the `-044` recurrence, discarded earlier as not reproduced, now evidenced by `-102`); source lesson `pm-mcp-core-m2-m4-v2-078`.

## Objective

A documented command the script rejects. `phase-4-plan/SKILL.md:919` instructs `manage-findings qgate add --plan-id {plan_id} --phase 4-plan --source qgate --type warning ...`. `manage-findings.py` declares `qgate add --type` with `choices=FINDING_TYPES`, and `FINDING_TYPES` (`tools-file-ops/scripts/constants.py`) does not contain `warning`; `warning` is a member of `FINDING_SEVERITIES`. The documented call fails with an argparse usage error. In a consumer plan the 4-plan leaf followed the text, got exit 2, retried with `--type triage --severity warning` and reported the drift in its hand-back. The warning-only structural-token drift check of Step 8 cannot record its finding by the documented command.

The outcome: Step 8 documents a call the script accepts, and a guard test fails whenever any documented `qgate add` call names a `--type` or `--severity` outside the script's vocabularies, so this drift family is caught at test time and not by a leaf's retry.

## Deliverables

1. The Step 8 call is corrected. The outline settles the intended type (the reporter's retry used `--type triage --severity warning`), corrects `phase-4-plan/SKILL.md:919`, and sweeps every other documented `qgate add` call in `marketplace/` for the same off-vocabulary value, correcting each in the same change.
   - Skills: plan-marshall:ref-code-quality, plan-marshall:phase-4-plan, plan-marshall:manage-findings, pm-documents:ref-documentation
   - Persona: implementer
2. The guard test. A test extracts every documented `manage-findings qgate add` invocation from the marketplace docs and asserts each `--type` is in `FINDING_TYPES` and each `--severity` in `FINDING_SEVERITIES`, importing the constants rather than restating them. It fails if the extraction yields nothing (a reworded fence is a red test, not a silent skip), and it is written against the unfixed tree first so it fails on `SKILL.md:919`. The outline extends an existing canonical-invocation guard if one already covers documented `manage-findings` calls; otherwise it adds the narrowest test file in the existing fixture style. It does not build a generic argparse-conformance framework.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing
   - Persona: module-tester

## Standing Constraints

- The script's vocabularies are the authority; the docs are corrected to them, not the constants widened to `warning`.
- The guard imports the constants, so a vocabulary change updates the guard with no edit.
- The broader claim of `lessons-routing-100` (drift across other documented script surfaces) is not asserted by this plan; the guard covers `qgate add` only, and the outline records whether a second family member turned up in the sweep.
- No change under `.plan/orchestrator/` other than the plan's own inbox message.
- Scope-bloat note: two deliverables, well under the presumptive-split guard.

## Claim Labels

- OBSERVED (re-read at `main` 940ec4b71 on 2026-11-28): `phase-4-plan/SKILL.md:919` is `--type warning \`.
- OBSERVED: `FINDING_TYPES` in `tools-file-ops/scripts/constants.py` (from line 96) lists `bug`, `improvement`, `anti-pattern`, `triage`, `tip`, `insight`, `best-practice`, `build-error`, `test-failure`, `lint-issue`, `sonar-issue` and further entries; `warning` is not among the entries read (confidence 85; the sender reports 14 types and the tail of the tuple was not re-read).
- OBSERVED: the sender reports `manage-findings.py:542` declaring `qgate add --type` with `choices=FINDING_TYPES` (not re-read here).
- HYPOTHESIS: other documented `qgate add` calls carry the same drift (verify-at-outline by the sweep).
- Verify-first clause: the outline settles (a) the intended `--type`; (b) whether a canonical-invocation guard already exists to extend; (c) the sweep result across `marketplace/`.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/phase-4-plan/SKILL.md`
- HYPOTHESIS: a test file under `test/plan-marshall/manage-findings/` or the existing docs-invocation guard (named at outline)

## Dependencies and Sequencing

- Depends on: none.
- Overlaps with: none staged or running.
- Adjacent to: `manage-findings.py` and `constants.py` (read, not edited).

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-178-phase-4-qgate-type-drift-and-guard.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates and edits NO file under `.plan/orchestrator/` other than its own `inbox/{sender}-{seq}` message.
