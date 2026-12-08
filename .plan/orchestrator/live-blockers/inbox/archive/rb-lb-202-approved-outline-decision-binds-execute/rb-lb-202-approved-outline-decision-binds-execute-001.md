envelope_version=1
sender_type=plan
sender_id=rb-lb-202-approved-outline-decision-binds-execute
epic=live-blockers
kind=landing
created=2026-12-07T05:43:03Z

```landing-facts
schema=landing-facts/1
plan_id=rb-lb-202-approved-outline-decision-binds-execute
epic=live-blockers
pr=#2112
merge_state=merged
cleanup_owed=false
deliverables_total=3
deliverables_done=3
total_tokens=unknown
harness=opencode
model=deepseek-v4.1-flash/high
effort=high
plugin_version=0.1
executor_version=0.1.2247
steps=setup:done,implement:done,build-gate:done,self-review:clear,pr:done,reviews:done,merge:done
unresolved_review_threads=0
review_body_findings_total=0
review_body_findings_handled=0
sonar_open_new_issues=n/a
step.sonar-roundtrip.open_issue_rules=n/a
```

## PLAN-LB-202 — An operator-approved outline decision binds through execute

PR #2112, merge commit `e5424ceb89c8714b6c33809b5c955a7ef911c63b` (merge queue, base `main`).

### Deliverables

Every Done-when carries evidence order `none` (no clause says "fails at `{sha}`"). The PR body's **Test evidence** section carries the same lines for a reader after the branch is gone.

- **D1 — met.** The rule is stated in `execute-task/SKILL.md` § "Approved-Decision Binding Contract" (binding through execute; a leaf that believes the decision is wrong stops and hands back with the disagreement and its evidence; never re-decides, reverts or works around it) and cross-referenced from `phase-5-execute/standards/workflow.md` § "Approved-Decision Binding". It names where the approved decisions are read from (solution outline, criteria snapshot `authorized_changes`, decision log). The rule text lives once. order: none. commit: `c28a23b31` (refined in `543c8312e`, `02cdf640a`, `340f22348`).
- **D2 — met.** `phase-5-execute/scripts/reversal_check.py` reports a reversal with the decision reference and the path, and makes the four edges visible: no approved decisions; a decision with no checkable form; a diff that touches a decided path without reversing it; a diff that reverses one. A prose-only or unreadable decision is `not_checkable`, never a pass; the check reports and never reverts. order: none. commits: `740930e8d`, `ec8b42333`, `543c8312e`, `02cdf640a`, `a1089bcfe`, `88ce31f7a`, `340f22348`. Artifacts: `d2/edge-runs.log`, `d2/edge-runs-hunk.log`, and the 34-test run at `340f22348`.
- **D3 — met.** `test/plan-marshall/phase-5-execute/test_reversal_check.py` covers the four edges, the three readable forms, determinism, binary/hunk/header edges and the error taxonomy — 34 tests, green locally and in CI at `340f22348`. order: none. commits: `ad6c18947`, `543c8312e`, `a1089bcfe`, `340f22348`.

### Personas and skills

Per deliverable: D1 `persona-documenter`; D2 `persona-implementer`; D3 `persona-module-tester`. Declared skills for all three: `plan-marshall:ref-code-quality`, `pm-dev-python:python-core`, `pm-plugin-development:plugin-architecture`. No surface drift, so no skill was added.

### Hypotheses

- **OBSERVED: no binding-decision rule existed** — confirmed by reading `workflow.md` and `execute-task/SKILL.md` in full; neither carried it.
- **H1 (approved decisions are recorded in an enumerable form) — confirmed, narrowly.** The criteria snapshot (`work/criteria-snapshot.json`) carries `deliverables[].criteria` and the operator's `authorized_changes` (`_criteria_snapshot.py:67,1217-1241,1230`). The raw decision log (`logs/decision.log`) is free text with no enumeration/validation verb, so prose decisions are reported `not_checkable`.
- **H2 (`scope_creep_check.py` / `verify_failure_scope.py` are the natural home) — refuted.** Both are single-purpose (residual drift `scope_creep_check.py:522-630`; error-path-vs-footprint `verify_failure_scope.py:114-186`); the check is a new sibling `reversal_check.py`.

### Findings and dispositions

- **Self-review round 1** — B1 (the check had no producer or invocation point) and N1/N2/N4/N5 fixed in `543c8312e`; N3 (duplicated diff parser) and N6 (single-file test diffs) accepted as non-blocking residuals.
- **Self-review round 2** — B1r (the documented diff excluded uncommitted work) and N1r/N6r fixed in `02cdf640a`.
- **Self-review round 3** — no blocking findings; R3-1 (task-baseline read) and R3-2 (`--no-index` exit trap) fixed in `4c867ce8a`. Self-review clear.
- **CI round 1** — `test_exit_code_convention_population` failed because `workflow.md` now invokes a non-`manage-*` script but kept the narrow convention; widened to the canonical reference in `88ce31f7a`.
- **PR review round 1** — 26 threads. Fixed in `a1089bcfe`: quoted Git paths, binary/deleted-empty files, non-UTF-8 input, duplicate ids, multiline values, marker re-add, unrecognized diffs, executor invocation, closure timing. Declined with a stated reason: omitted-decision completeness (a leaf-supplied document has no machine-complete source for prose decisions), directory invariant (not a tracked path), concurrent-edit atomicity (task ownership, not the check), required duplication (the spec requires the rule in both surfaces), and closing-`finalize-step` enforcement (out of this plan's surface).
- **PR review round 2** — 11 threads. Fixed in `340f22348`: ReDoS regex, binary-changed line decision, truncated/ambiguous-header blocks, ` b/` path splitting, control characters, decoy re-add (now `not_checkable`), raw task-record read, `./` path normalization, first-step baseline. Declined: closing-`finalize-step` enforcement (same out-of-scope reason).

### Reviewers

- **coderabbit** (required) — reviewed `4c867ce8a` (COMMENTED; summary carries `final_review_risk_coverage` naming that head) and re-reviewed `88ce31f7a`; all findings handled; rate-limited at `340f22348` ("next included review available in 25 minutes"), and `review_complete_after_handling=true` with a qualifying review on record makes it exempt from a further trigger.
- **sourcery** (optional) — reviewed `4c867ce8a` and `a1089bcfe` (COMMENTED); then refused on quota ("used your 10,000 reviewed lines for this month; reviews resume on 8 December 2026"). It does not gate the merge.

### Operator questions

None asked; no rule was bent and no reviewer was unobtainable.

### Rule check

- `resolve` reported `guard: present`, but `.plan/temp/guard.log` carries no line for this run's sessions (no `2026-12-07` entry, no `lb-202…` entry). The check below is the run's own actions, not a guard-log count.
- One rule-class deviation: a single `tail -n 5` read of a build log (a shell file operation) instead of the file tools; it was a read-only diagnostic.
- Every script through `python3 .plan/execute-script.py …`; every build through the resolve-supplied `build` commands; every CI action through `ci`. No `gh`/`glab`, no direct `./pw`/pytest/ruff/mypy, no `python3 -c`.
- Spec read from the ledger worktree (`spec_source: ledger_worktree`), no `spec_differ`. `executor-skew: not_applicable` (source checkout), recorded and not asked about.
- `.plan/` reads were read-only (the spec, the progress file, the guard log, and build-result logs the build results named). Writes were `.plan/temp/*` and the `prepare-*` CI body slots.

### Build server

Setup preflight: `down` (reason `unreachable`). Every build ran `in_process_fallback` for that reason — quality-gate (several), scoped `module-tests` (several), and two full `module-tests` runs that hit the 1820s bound at ~90%. No launch-fault retries and no killed jobs.

### Residue

- The local full `module-tests` exceeds this machine's bound; CI's `verify` runs the whole suite and is green on `340f22348`.
- Sourcery is quota-exhausted for the month (optional reviewer).
- Accepted residuals: the check's completeness depends on the leaf enumerating the approved decisions (documented in `workflow.md` § Reversal Check); the diff parser duplicates `phase-6-finalize/scripts/review_commitments.py` (N3); a decision about a directory rather than a file is outside the documented checkable forms.
- The Sonar provider cannot authenticate locally ("HTTPS required when authentication is configured"), so the lane's Sonar read is `not_configured`; SonarCloud (disabled in `.github/project.yml`) still passed on the final head.
