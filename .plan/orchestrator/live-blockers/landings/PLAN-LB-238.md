# Landing Analysis: PLAN-LB-238 — no build row without a build, and the leftovers of the `--env` masking

epic: live-blockers
workstream: WS-02
pr: #2234 (https://github.com/cuioss/plan-marshall/pull/2234)

> Landing record for one shipped plan. Lives at `landings/PLAN-LB-238.md`. Written by the
> `analyze` verb after verifying claims against ground truth (actual code, artifacts,
> PR state) — a pasted claim is a lead, never a fact.

PR #2234 is merged: merge commit `867557136c0b25cd7cd290cf4e02ba118d9e387b`, parent `e02beac45` (#2233). The merge holds 7 files, +921/-121, all declared. The eighth declared file, `manage-logging/standards/log-format.md` (a HYPOTHESIS), was not touched and should have been (L2-1).

`inbox landing-check` reports `complete: false` on `total_tokens` alone: the run could not measure it, no defect (ruling 2026-10-23 item 4). The `surface_delta` is `unmeasured`, so the comparison above is the orchestrator's own.

**Halt-answer provenance:** none to read; a runbook lane has no halt store. The run reports two operator questions on the busy build server; both answers were to wait in the queue.

## Deliverable Fidelity vs Spec

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| 1. No build row for an unknown script name | shipped as specified | executor template § `main` (re-read); through the rendered executor: `pyproject-build`, `pyproject_build.py` and `build-maven:mvn` write no row and one log entry, the parent wrote a red row (re-run) |
| 2. Mask `--env` in the records only, there completely, with one walk | shipped as specified; rarer typing errors still leave a value (L3-3) | every spelling of 2 (b) leaked on the parent and is clean now in ledger, script log and work log; "line 1 of 10" reaches the caller unchanged (re-run) |
| 3. Close the gap of the review reader | shipped; the crafted text is refused, but one narrow new way past the gate (L3-1) | crafted text 42 on the parent, `None` merged; both controls as before; cost linear (re-run) |

One existing test changed, the one the spec names.

## Three-Layer Analysis

Read on three layers by one read-only leaf (level 5) for this landing alone. No build and no test suite was run. "Run" means that the merged code ran on probes with the parent as control; the orchestrator re-read or re-ran the points marked "re-read" or "re-run".

- **Verdict:** no blocker and no major in the merged change. Layer 1 sound, layer 2 with one constraint broken, layer 3 with minors. The one major of this landing is not from this change: see "The test that failed by chance".

| Id | Layer | Severity | Finding | Evidence |
|----|-------|----------|---------|----------|
| L3-1 | 3 | minor, very low likelihood, new | A refusal can pass: a single stray backtick before a comment, later a comment mark quoted as code, and a negation without a full stop before the acknowledgement. The parent refuses, the merged reader finds the acknowledgement. The spec asked for the position in the line to start again at the read point; the merge drops that step for both pairings. Balanced backticks: 0 differences in about 48 000 generated bodies; one stray backtick: 44 of 19 428. It breaks the constraint "nothing refused today may pass" | re-run with the control without the stray backtick; `runbook_lane.py:5409-5430` (re-read) |
| L3-2 | 3 | minor, low likelihood, new for small output | A green build writes a red row when nobody reads the output of the executor any more (reader gone, disk full, output closed): the output is written inside the `try` around the script, so the error of the write becomes the result of the build. The same gate must run again. The same kind of wrong row that deliverable 1 removes | re-run; executor template § `main` (re-read) |
| L3-3 | 3 | minor, not new | Two pairs without quotes, `--env A=1 T=S3CR3T`, leave the value in the records; so do rarer typing errors (`--en=`, `--ENV`, `--env "" T=…`, `-DT…`) | re-run |
| L3-4 | 3 | minor, new | `_derive_failure_detail` has no caller but its tests; the live path repeats its last steps, so the tests no longer guard it. Comments still name the function | searched |
| L3-5 | 3 | minor, drift risk, new | `_BUILD_RUN_OPTIONS` is a second hand-kept list of the run options. Complete today; no test compares it with the parser | leaf, run |
| L2-1 | 2 | minor, new | Texts that no longer hold: `manage-change-ledger/SKILL.md:204` and `_ledger_core.py` call `outcome` verbatim, but it and `command` are masked; `log-format.md` does not name the masking of the output fields | re-read |
| L2-2 | 2 | minor | The new test on the build verdict runs the generated executor of the checkout, not the template: it fails in a checkout whose executor is older than this merge | re-read |
| L1-1 | 1 | info | The word rule of deliverable 2 (a) leaves `-pS3CR3T` and `my_S3CR3T` in the logs, which the parent masked: a consequence of the spec, against its first constraint | leaf, run |

**Infos (leaf):** three branches for text instead of bytes cannot be reached; `--command-args "-h mod"` is recorded as a value; the commit message calls the pairing of #2232 its own; deliverable 2 was shown by reverting the code, not by a failing test first.

**Checked and in order:** no value of `--env` changes the answer of a reader of the ledger; invalid UTF-8 passes through now, where the parent failed the call; 8 MB of output is fine; no path that should write a row lost it.

**Not shown:** the other build wrappers behind the new executor; real bodies of a review bot.

**L3-1 closed without a fix (2027-01-01, when PLAN-LB-239 was grounded).** Judged against what Markdown shows, over 47 816 generated texts with one stray backtick: where the merged reader passes what the parent refused, it is right in 63 and the parent in 27 cases, 6 unclear; where it refuses what the parent passed, the parent is right in 16, 3 unclear. In the example of the table Markdown shows the quoted mark, and the merged reader is the right one. The texts end in a plain acknowledgement, so no real refusal was seen to pass. Three other forms of the step each brought differences of their own. The step dropped by the merge is no defect worth a plan.

### The Test That Failed by Chance

The run saw `test_two_calls_started_together_on_one_checkout_both_succeed[not-configured]` fail once and calls it flaky and unrelated. Unrelated is right; **the failure is a real defect of `switch-and-pull`, not new (the checkout step is from #489, the repeat around it from #2218)**. In the log both calls report success, the head is new, and 150 files are staged.

- Reproduced with the unchanged function on throwaway repositories: 1 of 193 rounds of two calls. The head was new, the staged files held the old content, both calls said `success`. In the trace the `git checkout main` of one call overlaps the pull of the other.
- Cause shown with controls: `git checkout main` beside a fast-forward put the old content back in 10 of 1383 rounds; a second fast-forward beside it 0 of 1166; the fast-forward alone 0 of 1398.
- **Effect:** the main checkout stands at the new commit with the old files staged and nobody is told. The next pull is refused, `/apply-changes` would install the old state, and a commit would take the landed change back. **Major by effect, low likelihood:** two plans must finish within a fraction of a second. The main checkout was clean when this was read.

### Conformance to the Project's Own Rules

| Rule source | Verdict | Evidence |
|-------------|---------|----------|
| Spec: nothing refused today may pass | deviates in L3-1 | re-run |
| Spec: no value of `--env` in a record | deviates in L3-3, as on the parent | re-run |
| Spec: the check of build-gated steps does not change | conforms | no file of `manage-status` scripts in the diff |
| Spec: a failing test before the change | deviates for deliverable 2, disclosed | PR body |
| `AGENTS.md`: current state only | deviates in L2-1 | re-read |
| Runbook lane: gate before the commit | deviates once, disclosed; the gate ran green on that head afterwards | landing message |

## Metrics and Anomalies

- Tokens unknown. Run on OpenCode with `deepseek-v4.1-flash`. All builds through the build server; the run waited for the builds of another project.
- Two rounds of self-review with findings, a third clear.

## Routing and Merge Behavior

- Review: CodeRabbit (required) reviewed five heads, the last `fa3913889`; Sourcery (optional) reviewed once with 7 findings. All handled, two declined with a reason. The merged head `d4ffdb29b` has no review of its own: a note, not a gap (ruling of 2026-10-25).
- `review-gate` read again after the merge: 0 unresolved, 0 body findings, `all_handled`. All required checks passed.
- Sonar: `n/a`, not enabled here.

## Reconciliation Actions

- [x] row `shipped`; `pr` 2234; `landing`; `plan_marshall_plan_id`
- [x] epic.md: Decisions entry; the defect on the misspelled name closed and moved to `history.md`; one new Open Defect (`switch-and-pull`); the entries on the staging of 238 and the landing of 237 moved to `history.md`
- [x] inbox message archived; row, spec and charter archived; view and anchor updated

## Follow-Ups

- Routing: profile `default`. The `switch-and-pull` defect is an Open Defect and is to be fixed; no plan is staged without the operator's word. Staged on that word as PLAN-LB-239 with L3-2, then L2-1 and L3-4; L3-1 is closed above. The rest stays here.
- Owed by the operator: `/apply-changes`, then a restart of the sessions. Until the first is done the executor of this checkout still writes the row for a misspelled name, and the test of L2-2 fails here.
