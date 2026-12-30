# Landing Analysis: PLAN-LB-235 — only a later reply of the reviewer lifts its refusal, and four leftovers of the review reader and the build server

epic: live-blockers
workstream: WS-05
pr: #2229 (https://github.com/cuioss/plan-marshall/pull/2229)

> Landing record for one shipped plan. Lives at `landings/PLAN-LB-235.md`. Written by the
> `analyze` verb after verifying claims against ground truth (actual code, artifacts,
> PR state) — a pasted claim is a lead, never a fact.

PR #2229 is merged through the merge queue: merge commit `5f6265e2cdfa71e48d71688919d19d3a51774a83`, parent `78f0c1758` (#2228). The merge holds 9 files, +946/-121, against 12 declared. One file is undeclared, the new test module `test_handover_job_whose_start_is_unstorable.py`, which belongs to deliverable 4. Four declared files were not touched: `_build_server_handover.py` and `_build_daemon_fixtures.py`, both declared as hypotheses, and two existing test modules.

`inbox landing-check` reports `complete: false` on `total_tokens`, `model` and `effort`: the run could not measure them, no defect (ruling 2026-10-23 item 4). The `surface_delta` is `unmeasured`, so the comparison above is the orchestrator's own.

**Halt-answer provenance:** none to read; a runbook lane has no halt store. The run asked the operator nothing.

## Deliverable Fidelity vs Spec

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| 1. Only a later reply of the reviewer lifts its refusal | shipped as specified | `runbook_lane.py` § `_thread_concern_remains` (re-read and run: an acknowledged opening comment edited after the refusal remains a concern, a later reply lifts it) |
| 2. A line with only an HTML comment ends the statement | shipped; one shape passes that must not (L3-1) | § `_acknowledgement_end`, `_ends_inside_an_element` (run: the reported case passes, five controls refuse) |
| 3. A statement that wraps inside an alert is read | shipped; the condition "an acknowledgement inside an alert discharges nothing" holds only for the tested shapes (L1-1) | § `_without_block_quotes`, `_own_statements` (run: refusal and concern phrase refuse, the plain quote does not) |
| 4. No job of a handover is built twice | shipped as specified | `marshalld.py` § `_admit_ready`, `_end_unstarted_job`, `_end_handover` (re-read) |
| 5. The shutdown test has no fixed wait | shipped as specified | `test_shutdown_of_the_jobs.py` (leaf) |

## Three-Layer Analysis

Read on three layers by one read-only leaf (level 5) for this landing alone, because the merged code has to be read apart from every other landing. No build and no test was run. The orchestrator ran the points marked "run" against the merged reader and its parent, each with a control, and re-read the others at `5f6265e2c`.

- **Verdict:** no blocker and no major; layer 3 has six minors, layer 1 and layer 2 one minor each.

| Id | Layer | Severity | Finding | Evidence |
|----|-------|----------|---------|----------|
| L1-1 | 1 | minor, not a regression | An acknowledgement inside an alert is read when it follows a sentence end on the same line (`> The first caller is done. Addressed in commit …`), and it discharges a concern above it. The spec, the lane text and a docstring say that it discharges nothing. The words are the reviewer's own | run: passes in the merge and in the parent; the control alone on its line refuses |
| L3-1 | 3 | minor, regression | A stated concern passes in one contrived shape: a closed HTML block such as `<details>…</details>`, directly below it without a blank line an unended sentence with `not`, then a line with only a comment, then the acknowledgement. Markdown shows this as one run. No ordinary text of the reviewer has this form | run: passes in the merge, refuses in the parent; the control without the comment line refuses |
| L3-2 | 3 | minor, regression | The gate gets slow on a crafted comment, because the element check reads the whole text again for every line with only a comment: 1 KB takes 0.05 s, 2 KB 0.4 s, 4 KB 4 s. It hangs and never passes. Remedy: one forward pass, and only when an acknowledgement was found | run, with the parent at 0.01 s |
| L3-3 | 3 | minor, not a regression | A tag that the finding names in inline code (`` `<details>` ``) counts as an open element, so deliverable 2 has no effect in that comment and a handled thread stays refused. One more reply clears it | run: refused; the control without the tag passes |
| L3-4 | 3 | minor, not a regression | "✅ Confirmed as addressed by @user" is not read as an acknowledgement. CodeRabbit wrote it under 2 of 8 threads here and under none of 10 on TokenSheriff #1022. It costs one more reply when the finding holds a concern phrase; below a refusal it lifts it | run, both |
| L3-5 | 3 | minor, not a regression | A concern phrase that the reviewer only quotes counts as its own. It refused the merge of this very pull request until the reviewer replied once more | run |
| L3-6 | 3 | minor | The wait for that additional reply has no bound: the lane text does not say what the run does when the reviewer never answers in a resolved thread | `runbook-lane/SKILL.md:331-336` (re-read) |
| L2-1 | 2 | minor | Two places in the lane text and one docstring still say that only the last bot comment decides; an earlier refusal of another bot counts too | `runbook-lane/SKILL.md:283-286` (re-read), `:1184-1185` and the docstring (leaf) |

**Infos (leaf, not chased):** the flag for a handover that stays is never reset, so a later job can end as `handover_void` although it could run; its session builds it once. A job without a record would not be told to anyone by a later server, so ending it was not needed; harmless. A body with a null character is read with the alert marks kept. **Both hypotheses of deliverable 4 hold by reading.** No way was found to build a job twice, to lose one, or to leave a slot, a directory or a waiting client behind.

**Not shown:** the failing runs, the run with the added second and the green `verify`, which lie in logs or need a run; whether the reviewer always answers a question in a resolved thread. How GitHub shows the shape of L3-1 comes from the Markdown rules, not from a page.

### Conformance to the Project's Own Rules

| Rule source | Verdict | Evidence |
|-------------|---------|----------|
| Spec: in doubt the merge is refused | deviates in L3-1 | contrived shape |
| Spec: the gate opens on the reviewer's own words only | conforms | only comments of a bot are read (re-read) |
| Spec: `github_pr.py` unchanged, nothing out of scope | conforms | 9 files |
| AGENTS.md: current state only, no history | conforms | leaf |
| AGENTS.md: no duplication | deviates slightly | the reason about the edit time stands in three places (leaf) |
| Runbook lane, self-review budget | deviates, disclosed | the limit of three rounds was reached and not put to the operator; nothing was known open |
| AGENTS.md Hard Rules | deviates, disclosed | shell `grep` calls, two tool outputs read outside the repository |

## Metrics and Anomalies

- Tokens, model and effort unknown. Three self-review rounds. About 35 builds and 4 cancelled ones, all through the build server, by the run's own count; not checked against the server's journal.
- The builds waited 5 to 31 minutes for builds of other sessions.

## Routing and Merge Behavior

- Review: CodeRabbit (required) left two formal reviews, on `78b645b4e` and `f5cef7dbf`, with 8 threads, all Minor, all fixed and resolved. The merged head `4c760967e` has no review: a note, not a gap (ruling of 2026-10-25). Sourcery refused because of its monthly limit.
- `review-gate` read again after the merge: 0 unresolved, 0 body findings, `all_handled`. All required checks passed.
- **Deliverable 1 shown live:** the gate refused the run's own merge until the reviewer had answered once more.
- Sonar: `n/a`, not enabled here.

## Reconciliation Actions

- [x] row `shipped`; `pr` 2229; `landing`; `plan_marshall_plan_id`
- [x] epic.md: Decisions entry; the Open Defect L3-1 of PLAN-LB-234 closed and moved to `history.md`
- [x] inbox message archived; row and spec archived; view and anchor updated

## Follow-Ups

- Routing: profile `default`; minors stay here. No plan: nothing is high or critical (operator, 2026-12-30). When a later plan edits this reader, L3-1 and L3-2 go first, then L1-1 and L3-3 to L3-6.
- Owed by the operator, best after PLAN-LB-236 has landed: `/apply-changes`, then `upgrade` of the build server, then a restart of the sessions.
