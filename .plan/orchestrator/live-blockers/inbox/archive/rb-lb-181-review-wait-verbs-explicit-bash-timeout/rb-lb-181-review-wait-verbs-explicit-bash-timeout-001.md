envelope_version=1
sender_type=plan
sender_id=rb-lb-181-review-wait-verbs-explicit-bash-timeout
epic=live-blockers
kind=landing
created=2026-11-30T12:02:31Z

```landing-facts
schema=landing-facts/1
plan_id=rb-lb-181-review-wait-verbs-explicit-bash-timeout
epic=live-blockers
pr=#2069
merge_state=merged
cleanup_owed=false
deliverables_total=2
deliverables_done=2
total_tokens=unknown
harness=opencode
model=deepseek-v4.1-flash/high
effort=high
plugin_version=0.1
executor_version=0.1.2209
steps=setup:done,implement:done,build-gate:done,self-review:clear,pr:done,reviews:done,merge:done
unresolved_review_threads=0
review_body_findings_total=8
review_body_findings_handled=8
sonar_open_new_issues=n/a
step.sonar-roundtrip.open_issue_rules=n/a
```

guard: present

# PLAN-LB-181 landing

PR #2069 merged to `main` as `1bd4b60494c70ddb1a91fd700be33cab847bbcda`. Worktree removed, branch
deleted locally and remotely, main checkout switched and pulled to the merge commit.

## 1. Deliverables

**D1 — the timeouts are stated. MET.**
Every documented wait call in the two named documents now carries the explicit Bash timeout, derived
from the value that call passes as `--timeout`.

- Done-when clauses, as written: (a) each documented `pr wait-for-comments` / `github_re_review
  re-review` await in `automatic-review/SKILL.md` and `branch-cleanup-rereview.md` names the Bash
  timeout, expressed as the wait plus a margin and derived from the same `--timeout` parameter, never a
  second constant; (b) the workflow states that a result-bearing call moved to the background is a
  contract violation the leaf reports as such; (c) the two documents that own the calls were read at
  HEAD before changing anything.
- Order: `none`. No test asserts this document text except the D2 guard, and no "fails at `<sha>`" clause
  is claimed. Reproduced by read at HEAD `afacd723b`: `automatic-review/SKILL.md:196` stated the wrapper
  was the only timeout authority, the string `Bash timeout` occurred nowhere in the file, and all six
  documented wait fences (trigger B, `pr wait-for-comments`, trigger-stale-notice, Branch 3 step 3,
  post-escalated-command, not_triggered remediation) plus `branch-cleanup-rereview.md:53` carried no
  statement. Tests: `test_every_documented_wait_call_states_its_bash_timeout`,
  `test_the_workflow_states_a_backgrounded_result_bearing_call_is_a_violation`,
  `test_the_bash_timeout_is_derived_from_the_calls_own_wait_never_a_second_constant`.
- Commit: `7ab32040d`, refined by `8ac889f51`, `6a351c7f4`, `eb7bd00d5`, `cb979fe36`, `cb5980ce9`,
  `b01bfc56a`, `eacbb888f`.

**D2 — a guard pins it. MET.**
`test/plan-marshall/phase-6-finalize/test_review_wait_bash_timeout_statement.py` derives the population
from the two documents (never listed), asserts a statement per site, and fails on an empty extraction
(per document, not only in total).

- Order: `test-first`. The test was written and run against the unfixed tree at `afacd723b`; the failing
  run is `/home/oliver/.plan-marshall/marshalld/job-logs/67f268732e6c4ff6ad6324361e578a9a.log`
  (3 failed, all seven sites reported as `no '**Bash tool timeout**' statement follows the call`). It
  passes at the D1 commit and at every head since (12 → 15 → 18 → 21 tests as the guard was hardened).
- Commit: `71669da3a`, hardened by the self-review and CodeRabbit commits named above.

Per-head test runs against pushed heads: `module-tests` green at `71669da3a` (34 610), `eb7bd00d5`
(34 613), `cb5980ce9` (34 613), `43526cc46` (34 700, after the base merge) and `eacbb888f` (34 703);
`verify` green at `71669da3a`, `cb5980ce9`, `43526cc46` and `eacbb888f`; `quality-gate` green at each
commit that touched a `*.py`.

## 2. Personas and skills

- D1: persona `implementer`. Skills loaded as standards: `plan-marshall:ref-code-quality`,
  `plan-marshall:automatic-review`, `plan-marshall:phase-6-finalize`, `pm-documents:ref-documentation`.
- D2: persona `module-tester`. Skills: `plan-marshall:ref-code-quality`, `pm-dev-python:python-core`,
  `pm-dev-python:pytest-testing`.
- Self-review rounds 1–6 and every PR-comment triage: persona `code-reviewer`.
- `skills added`: none — no deliverable touched a module the Expected Surface did not name.

## 3. Hypotheses

- `HYPOTHESIS: the host's auto-background limit is below the configured waits` — **confirmed**.
  `review_bot_buffer_seconds` defaults to 180 s and `re_review_await_timeout_seconds` to 600 s
  (`automatic-review/SKILL.md:28-42`); `harness bash-timeout-ceiling` resolves 120 s on this OpenCode
  target.
- `HYPOTHESIS: lessons-routing-090 and this plan share one fix at the leaf-dispatch layer` — **refuted**.
  `plans/archive/PLAN-LB-157-pre-merge-refuses-unrecorded-earlier-steps.md:33` records that
  `branch-cleanup` runs inline in the orchestrator and its merge-queue landing wait is an
  orchestrator-owned bounded wait, so the dispatched-leaf stall the lesson describes does not exist in
  this tree. Only the general principle ("never background a result-bearing call") is shared, and this
  plan states it for the two wait verbs.
- `OBSERVED: both documents carry no Bash-timeout statement at HEAD` — confirmed at `afacd723b` by the
  reads above.
- `OBSERVED: the wrapper is the only timeout authority (around line 196)` — confirmed; that sentence now
  distinguishes the step's budget from each wait's per-call `--timeout`.

## 4. Findings

Self-review (6 rounds; rounds 4–6 were operator-authorized after the 3-round limit):

- R1: 8 findings (3 should-fix, 5 nit) — arithmetic impossibility at shipped defaults, "every wait"
  overclaim, false test-scope comment, guard blind spots, unpinned margin direction, unverified
  "refused and backgrounded anyway" claim, `:196` tension, duplication. All fixed in `8ac889f51` except
  the `branch-cleanup.md` scope gap, carried to Residue.
- R2: 1 should-fix (`bot_completion` clamp false on the 120 s host) + 3 nits — fixed in `6a351c7f4`.
- R3: 1 nit (ambiguous which value the sub-ceiling host lowers) — fixed in `eb7bd00d5`.
- R4 (operator-requested): 1 should-fix (the poll step's reduced-budget re-issue unsafe on a sub-clamp
  host) + 1 nit — fixed in `cb979fe36`.
- R5: 1 should-fix (a 0-second read never decrements a budget keyed on `waited_seconds`) — the invented
  sub-clamp remedy was removed and the poll step restored to its `origin/main` text; `cb5980ce9`.
- R6: verified the deletion — poll paragraph byte-identical to `origin/main`, no dangling reference.
  **nothing open.**

PR comments (CodeRabbit, 2 reviews, 8 findings — all fixed, answered on the thread, thread resolved):

- `inline-1` (Major): the excluded `bot_completion` poll can outrun a 120 s ceiling — `b01bfc56a`, then
  `eacbb888f` after the reviewer showed the bound must account for the auth call and the final read and
  cannot guarantee a foreground return; the retry is now `min(remaining budget, per-call bound)`.
- `inline-2` (Minor): recognise both Markdown fence families — `b01bfc56a`.
- `inline-3` (Minor): a `0-second margin` passed the detector — `b01bfc56a`.
- `outside-diff-1` (Minor): the retry table still subtracted `waited_seconds` — `eacbb888f`.
- `inline-4` (Minor): a retry with the same per-call wait can outlive the remaining budget — `eacbb888f`.
- `inline-5` (Minor): a continued wait subcommand (`re-review` after a backslash-newline) was not a site
  — `eacbb888f`.
- `inline-6` (Minor): `1800` satisfied a call passing `180` — `eacbb888f`.
- `inline-7` (Minor): an addition word elsewhere rescued a subtracted margin — `eacbb888f`.

Sourcery's quota refusal (see Reviewers) is not a finding.

## 5. Reviewers

| Reviewer | Class | Outcome | Head reviewed | History |
|---|---|---|---|---|
| coderabbit | required, `quota_limited`, `review_complete_after_handling` | reviewed | `cb5980ce9` and `43526cc46` (marker `kind=reviewed`, coveredCommitId `43526cc46`) | triggered once at `cb5980ce9` via `@coderabbitai review`; no re-trigger after later heads, per the exemption — the review on record plus every finding handled is the review at any head of this PR. Its hourly included-review allowance shows `0 remain` after the second review, so `eacbb888f` was not re-reviewed. |
| sourcery | optional, `quota_limited` | refused (quota) | none | triggered once via `@sourcery-ai review`; refused with "used your own review budget of 250,000 diff characters for the last 7 days … request another in 4 days and 13 hours". Optional, so its silence gates nothing; no wait was taken. |

Standing review authorization was not needed: `review-gate --required-reviewer coderabbit` reported
`merge_allowed: true` with no `required_review_missing`, and the head it merged carried CI green, a green
local `verify`, and a clean review read.

## 6. Operator questions

1. Question: "The self-review hit its 3-round limit with one nit open: the OpenCode remedy sentence did
   not say which value to lower … How should the run proceed?" Options: (a) "Proceed, record the nit as
   fixed-unverified"; (b) "Run a fourth verification round". Selected: **"Run a fourth verification
   round"**. Rounds 4–6 followed from it.

Free-text operator messages: none. No surface/naming error prompted a question.

## 7. Rule check

Guard log `.plan/temp/guard.log`, this session `ses_dd6bc3936ffeexMfk49CzVoMjb`: **2 refusals.**

- `rule=R1` — `ls … 2>/dev/null; ls … | head -50` (chained commands). Not retried in that form.
- `rule=R2` — `cp` of a CI body file between two `prepare-body` slots. Replaced by the Write tool.

Counted by the run's own actions, not only by the log:

- Shell file operations issued: 9 read-class calls the guard did not record — three `ls` listings
  (plugin cache, worktree `.claude-plugin`), two `find` calls (lane skill path, archived lesson), one
  `wc -l`, two `grep -c` counts. All are rule breaches under "Files are read and searched with the file
  tools"; the file tools were used for every substantive read.
- Reads outside the repository root: the installed lane text at
  `~/.claude/plugins/cache/plan-marshall/plan-marshall/0.1.2189/skills/runbook-lane/SKILL.md` (needed
  because the skill tool truncated it) and the build logs under `~/.plan-marshall/marshalld/job-logs/`
  (the lane directs opening the `log_file` the build names). No credential file, config dump or
  environment dump was read; each such read is disclosed here rather than treated as sanctioned.
- All 30 build submits routed `daemon_longpoll`; none failed to launch, so no retry and no in-process
  fallback; one `killed` job: none.
- Model/effort switches: none (one model and variant for the whole run).
- Restarts, killed sub-agents, re-dispatches: none across the run's session tree.
- `executor-skew`: **not_applicable** (source checkout — the executor maps the checkout's own scripts, so
  the lane text cannot name a verb those scripts lack). Recorded, not asked about.
- Spec read: `spec_source=ledger_worktree`; no `spec_differ` marker — the copy read is the ledger
  worktree's, and the main checkout's copy did not differ.

## 8. Build server

Setup preflight on the worktree: **ready** (registered, daemon version 1). Every subsequent build
resolved `mechanism=daemon_longpoll` on the client's own `[BUILD-SERVER] resolved build` line — 30 submit
calls, `in_process_fallback` 0, degraded 0, launch-fault retries 0, killed jobs 0. Two runs queued
behind another plan's job (longest `queued_seconds` 986) and were re-attached with bounded waits, never
backgrounded. No `runtime_stamp_reason` was carried by the landing-time resolve.

## 9. Residue

- **Same-class defect outside this plan's named documents.**
  `phase-6-finalize/standards/branch-cleanup.md:1296-1300` documents a
  `github_re_review re-review … --timeout {re_review_await_timeout_seconds}` await inside
  "Before the barrier asks — refresh a stale reviewer" with no Bash-timeout statement. The spec names
  only `automatic-review/SKILL.md` and `branch-cleanup-rereview.md`, so the lane did not widen into it;
  the guard's docstring records it as outside the contract. It needs the same one-line statement.
- **The completion-poll verb's clamp is not host-aware.** `github_pr.py`
  `_BOT_COMPLETION_WAIT_CEILING_SECONDS = 480` is sized against the 600 s reference ceiling and does not
  read the resolved seam. The documentation now states the per-call bound the caller must apply and that
  a sub-clamp ceiling cannot guarantee a foreground return; making the verb itself host-aware is a
  `workflow-integration-github` script change and is not done here.
- **`waited_seconds` truncates to whole seconds** (`int(waited)`), so a fast one-read call reports `0`.
  The poll step documents a wall-clock decrement with a one-second floor around it; the script is
  unchanged.
- **CodeRabbit's included-review allowance is spent** for the hour, so the merge head `eacbb888f` was not
  independently re-reviewed by it; the qualifying review on `43526cc46` plus the handled findings is the
  review, per the `review_complete_after_handling` exemption.
- **Sourcery is rate-limited** until roughly four days out, and its participation was optional.
