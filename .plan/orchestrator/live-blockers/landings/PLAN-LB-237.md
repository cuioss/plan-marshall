# Landing Analysis: PLAN-LB-237 — three tests stop failing by chance, and the value of `--env` stays out of the records

epic: live-blockers
workstream: WS-02
pr: #2232 (https://github.com/cuioss/plan-marshall/pull/2232)

> Landing record for one shipped plan. Lives at `landings/PLAN-LB-237.md`. Written by the
> `analyze` verb after verifying claims against ground truth (actual code, artifacts,
> PR state) — a pasted claim is a lead, never a fact.

PR #2232 is merged: merge commit `2667087a4158c80c1a3a2d267bc8710c8d958165`, parent `897b2e3d5` (#2231). The merge holds 26 files, +1093/-130, against 15 declared. Twelve files are undeclared; each is explained by a deliverable (skill texts, help texts, two docstrings, `log-format.md`, two test modules for the readers and the masking, and `test_lane_worktree_executor.py`, which follows from a new import of the executor). `test_execute_script.py` was declared and not touched.

`inbox landing-check` reports `complete: false` on `total_tokens` alone: the run could not measure it, no defect (ruling 2026-10-23 item 4). The `surface_delta` is `unmeasured`, so the comparison above is the orchestrator's own.

**Halt-answer provenance:** none to read; a runbook lane has no halt store. The run asked the operator nothing.

## Deliverable Fidelity vs Spec

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| 1. Three tests independent of the speed of the machine | shipped as specified | `_real_server.py` § `Site.settled` waits until the job has left the queue, which the server does last; the control case holds the first build until the second has started (diff, re-read). A fourth place with the same order was corrected too |
| 2. No value of `--env` in the records | shipped; two forms still leave a value (L3-5, L3-6), and it writes a row it should not (L3-1) | `plan_logging.py` § `mask_env_args`, executor template § `_append_build_ledger_record` (re-read, run) |
| 3. Three edges of `--env` | shipped as specified | `_build_execute_factory.py` § `cmd_run`, `_build_server_protocol.py` § `_variant` (re-read); 60 000 random commands keep their key (leaf, run) |
| 4. Two gaps of the review reader | shipped; one narrow new way past the gate (L3-3) | `runbook_lane.py` § `_comment_line_endings`, `_without_html_comments` (re-read, run) |

**The clause that the run reports as not met is an error of the spec.** Deliverable 4 (a) asks to refuse a text that six existing test cases let pass, and the Done-when asks that every existing test passes unchanged. Both cannot hold. The run changed the six cases by the one blank line that Markdown needs, and said so. The leaf ran all six: the change is what (a) asks for and no more. All four deliverables count as shipped.

## Three-Layer Analysis

Read on three layers by one read-only leaf (level 5) for this landing alone. No build and no test suite was run. "Run" means that the merged code ran on probes with the parent as control; the orchestrator re-read or re-ran the points marked "re-read" or "re-run".

- **Verdict:** no blocker. One major of low likelihood (L3-1). The leaf graded L3-2 as major too; the orchestrator lowers it to minor, with the reason in the row.

| Id | Layer | Severity | Finding | Evidence |
|----|-------|----------|---------|----------|
| L3-1 | 3 | **major by effect, low likelihood, new** | A build call with a misspelled script name (`pyproject-build` instead of `pyproject_build`) now writes a red build row for the tree, although no build ran. The check that closes a build-gated step reads it: a misspelled gate call after a green gate refuses the step until the gate runs again; a misspelled `module-tests {bundle}` refuses it until the tree changes or the operator overrides, because a later green row has another script name. It blocks and never lets anything pass. Cause: the Done-when of the spec names the ledger for a call with an unknown script name, where the parent wrote no row. **Likelihood:** 0 misspelled names in 5444 recorded build calls here. It works from the next regeneration of the executor on | executor template § `main`, the branch before `handle_invalid_notation` (re-read); re-run with the real `_build_verdict_at_head` and controls |
| L3-2 | 3 | minor, not new | Many opening tags are read in quadratic time: 40 KB of `<details>` lines take 6.9 s, the parent takes 4.1 to 6.1 s; without an acknowledgement the merge is faster (1.9 to 2.8 s against 4.1 to 4.9 s). **Lowered because** the parent has the same growth, the deliverable speaks of comment lines, and only the comments of a bot are read. Comment lines are linear now | re-run |
| L3-3 | 3 | minor, contrived, new | A refusal can pass again: with backtick runs of different lengths that cross a line break, the reader takes a later sentence for a comment and drops it. The position in the runs of the line is never moved back (`line_run_index`). 7 of 190 697 generated bodies; no normal comment has this form. It breaks the constraint "nothing refused today may pass" | re-run, control with one plain code span; § `_without_html_comments` (re-read) |
| L3-4 | 3 | minor, new, seen in daily use | The value is also replaced in the error output that the caller sees, everywhere it occurs: `--env CI=1` turns "line 1 of 10, exit 1" into "line `***` of `***`0, exit `***`". Nobody asked for that; standard output is not touched | re-run; § `mask_env_text`, executor template § `main` (re-read) |
| L3-5 | 3 | minor, not new | `--command-args --env T=S3CR3T` (the text for `--command-args` is missing) is refused and leaves the value in both records | re-run |
| L3-6 | 3 | minor, not new | A value that begins with a dash and contains a space (`--env "-T=S3CR3T CI=1"`) is accepted and not masked. The spec left such values out because it took them for refused | re-run |
| L3-7 | 3 | minor | An executor from this merge refuses every call when it meets an older `plan_logging.py`, for example after a checkout of an older commit. It says so and names the recovery command. Every new import of the executor does this | leaf, run |
| L3-8 | 3 | minor, not new | Three layouts in which Markdown shows one block and the reader sees two: a tag inside a list item, a lone tag directly under a heading or a closed code fence, a line with a no-break space | leaf, run |
| L1-1 | 1 | minor | The two contradictions of the spec named above: the existing tests of the reader, and the ledger row for an unknown script name | re-read |

**Infos (leaf):** the walk over the arguments is written twice in `plan_logging.py`; an acknowledgement below `</details>`, a comment line and a blank line is refused although Markdown parts it; the rule on the empty option stands in the Maven and Gradle skill texts and in the API reference.

**Checked and in order:** 414 025 generated acknowledgement bodies give no new pass apart from L3-3; the usual layouts of CodeRabbit read as before; only two readers use the recorded arguments, and both answer the same for a masked row.

**Not shown:** the runs with a delay that the report names; the three tests under real load; the routing of an empty `--env` on a live server.

### Conformance to the Project's Own Rules

| Rule source | Verdict | Evidence |
|-------------|---------|----------|
| Spec: the build server does not change | conforms | no file of `manage-build-server` in the diff |
| Spec: nothing refused today may pass | deviates in L3-3 | re-run |
| `manage-change-ledger` § Entry Shapes: a row only after a build that ran | deviates in L3-1 | re-read; the text was not changed |
| Spec: the whole `verify` green before the pull request | conforms | on the final head too, by the report; the required checks passed there |
| Runbook lane, shell rules | deviates, disclosed | four read-only shell commands |

## Metrics and Anomalies

- Tokens unknown. Run on OpenCode with `deepseek-v4.1-flash`. 38 builds, all through the build server, by the run's own count.
- Three rounds of self-review. The first found 7 points, a quadratic scan of the run's own code among them.

## Routing and Merge Behavior

- Review: CodeRabbit (required) reviewed `bb4c33114` with 9 findings, all Minor: 8 fixed, 1 answered with the bound of the spec; all resolved. The merged head `00ad8de9c` has no review of its own: a note, not a gap (ruling of 2026-10-25). Sourcery refused because of its monthly limit.
- `review-gate` read again after the merge: 0 unresolved, 0 body findings, `all_handled`. All required checks passed.
- Sonar: `n/a`, not enabled here.

## Reconciliation Actions

- [x] row `shipped`; `pr` 2232; `landing`; `plan_marshall_plan_id`
- [x] epic.md: Decisions entry, one Open Defect (L3-1); the entries on the staging of 237 and the landing of 236 moved to `history.md`
- [x] inbox message archived; row, spec and charter archived; view and anchor updated

## Follow-Ups

- Routing: profile `default`. L3-1 is an Open Defect and is to be fixed; no plan is staged without the operator's word. When one is opened, L3-3 and L3-4 go with it, then L3-5 and L3-6. The rest stays here.
- Owed by the operator: `/apply-changes`, then `upgrade` of the build server, then a restart of the sessions. Until the first is done, the executor of this checkout still writes the values of `--env` into the change ledger.
