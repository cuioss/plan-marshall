# Landing Analysis: PLAN-LB-226 — a quality gate that activates a Maven profile counts as the gate

epic: live-blockers
workstream: WS-02
pr: #2194 (https://github.com/cuioss/plan-marshall/pull/2194)

> Landing record for one shipped plan. Lives at `landings/PLAN-LB-226.md`. Written by the
> `analyze` verb after verifying claims against ground truth (actual code, artifacts,
> PR state) — a pasted claim is a lead, never a fact.

PR #2194 is merged: merge commit `3fff3a207ee0da12bf3dd62a4c9c2d6ba0052c65`, parent `1b896acc9` (#2188). `git show --stat` reads 5 files, +612/-60, against 4 declared: the reader `_freshness_crosscheck.py` was touched; two new test files stand in place of edits to the three declared ones; `manage-tasks/SKILL.md` and a docstring in `_ledger_core.py` follow from deliverable 1. `_cmd_mark_step.py` is unchanged, as the spec demands. PR checks: `verify / conclusion` SUCCESS, CodeRabbit and Sourcery SKIPPED by the `skip-bot-review` label. `review-gate --pr-number 2194` re-read after the merge: 0 threads, 0 body findings, `merge_allowed: true`. The missing bot review is the operator's instruction for this batch and is not a gap.

`inbox landing-check` reports `complete: false` on `total_tokens`, `model` and `effort`, all `unknown` because the harness measured none: no defect (ruling 2026-10-23 item 4). The `surface_delta` is `unmeasured`, so the comparison above is the orchestrator's own `git show --stat`.

**Halt-answer provenance:** none to read; a runbook lane has no halt store and the message records no operator question.

## Deliverable Fidelity vs Spec

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| 1. Read a declared profile row | shipped | `_freshness_crosscheck.py` § `parse_row_scope`, § `_declares_quality_gate`, § `_maven_profile_activation`, § `_tests_refusal` (diff re-read) |
| 2. Prove it at the consumer | shipped | `test_mark_step_done_build_verdict_profile.py`; the pin that a plain `verify` does not clear a red undeclared profile row is unchanged |

Both spec hypotheses confirmed. The second (a plain `verify` could clear a red profile row) is solved in the reader: the profiles join the goal tokens.

## Three-Layer Analysis

Read on three layers by one read-only `execution-context-level-5` leaf for this landing alone. By reading: no build, no test run, no write. The orchestrator re-read the whole code diff and the points marked below at `16affe78c`.

- **Verdict:** no blocker, no major. Layer 3: 2 minors, 4 infos.

| Id | Layer | Severity | Finding | Evidence |
|----|-------|----------|---------|----------|
| L3-1 | 3 | minor | A command that starts with the profile (`-Ppre-commit verify`) stays unreadable on a real row, because the executor records no command value that starts with `-`. One test case shows it as readable, on a row shape the executor never writes. The resolved command starts with `verify` and is not affected | `execute-script.py.template` § `_command_args_value`, `test_freshness_maven_profile_row.py` (re-read) |
| L3-2 | 3 | minor | The remedy for `build_scope_unreadable_for_whole_tree_change` does not say that declaring the quality gate makes a profile row readable | `manage-tasks/SKILL.md:694` (re-read) |
| L3-3 | 3 | info | The declaration is trusted for any profile name, so a hand-typed `verify -Pfast --canonical quality-gate` counts as the gate. The spec's design; the resolved command cannot produce it | `_declares_quality_gate` (re-read) |
| L3-4 | 3 | info | A declared `clean verify -Ppre-commit` reports `clean` and is no gate arm, as a plain `clean verify` was before | leaf |
| L3-5 | 3 | info | The docstring of `_build_row_identity` is a third outdated comment beside the two the lane disclosed | leaf |
| L3-6 | 3 | info | `-P +x`, a valid activation, is refused and named in no list. Fails closed | `_MAVEN_PROFILE_ID` (re-read) |

Confirmed by the leaf: the resolved Maven gate command satisfies the tie, routed or not; red then green on a new tree and on the same tree both pass; a row with other profiles, or without them, never clears a red one; no other consumer of the reader changes meaning; the new test-credit rule cannot block a push in an ordinary Maven project, because the required coverage is not derived there.

**Not shown by reading:** the lane's run results; no real Maven build was run (disclosed).

### Conformance to the Project's Own Rules

| Rule source | Verdict | Evidence |
|-------------|---------|----------|
| ADR-019 | conforms | unknown flags, a profile not plainly activated and an unmeasured test count give no credit |
| CLAUDE.md Documentation Standards | conforms | the documents state the current rule and point to the reader |
| CLAUDE.md Commit Trailer | deviates | not added, because the session's system instructions forbid attribution lines; disclosed by the lane |

## Metrics and Anomalies

- Tokens unknown. Three self-review rounds; the last docstring fix was not reviewed again (round limit). Up to 1383 s in the build queue for a run of about 25 s, with four lanes running beside each other.

## Collisions with plans in flight

- None.

## Reconciliation Actions

- [x] row `shipped`; `pr` 2194; `landing`; `plan_marshall_plan_id`
- [x] epic.md Decisions entry; inbox message archived; row and spec archived; view and anchor updated

## Follow-Ups

- Nothing staged (default profile).
- OWED: `/apply-changes`.
