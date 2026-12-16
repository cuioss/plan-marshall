# PLAN-LB-214: The bot-completion poll and the CI-complete wait are sized against the foreground window, and an unreadable seam never lifts the wait

epic: live-blockers
workstream: WS-04

> Staged plan spec — one shippable unit of work, ready for runbook-lane hand-off.
> Lives at `plans/PLAN-LB-214-window-sized-bot-completion-and-ci-complete-waits.md` and is queued as one row file,
> `queue/PLAN-LB-214.json`, in the epic ledger. The orchestrator EMITS the command below; it never launches the
> plan inline. This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.

## Objective

PLAN-LB-208 (#2139, merge `138cee3cb`) made the platform seam state the foreground window (`foreground_window_seconds`,
180 s on the Claude target against a 600 s ceiling) and sized the two `automatic-review` waits against it. Its landing
analysis (`landings/PLAN-LB-208.md`, layer 1) found two result-bearing waits still sized to the ceiling, so a call between
the window and the ceiling still leaves the synchronous path the workflows rely on: the completion-aware
`github_pr bot_completion` poll holds each call for a fixed 480 s, and the CI-complete precondition waits up to
`ceiling − 30 − 1` = 569 s per call. The same file reads a seam answer of `status: error` (a refused window/ceiling pair)
as "the target imposes no ceiling" and falls back to a 600 s inner wait, a 630 s outer bound above even the ceiling. This
plan sizes both waits against the window, re-issues a budget larger than one call as the verbs already do, and makes an
unreadable seam fail closed to a bound the window can hold instead of lifting the wait.

## Deliverables

1. Size the `bot_completion` per-call hold against the window. In `github_pr.py`, replace the fixed
   `_BOT_COMPLETION_WAIT_CEILING_SECONDS = 480` with a bound derived from the window the seam states beside the ceiling
   (the window minus the read-and-serialisation margin the constant's comment already names), so one call returns inside
   the window; a budget larger than one call keeps being spent by re-issuing the same call. Settle at outline how the verb
   reads the window (the seam read `ci_complete_precondition.py` and `_cmd_client_build.py` already make, or a value the
   caller passes), and that the 60 s `run_gh` timeout still fits inside the per-call hold on the Claude window. Consumer-
   visible fields with one criterion each: `timed_out` and `waited_seconds` of the return for a wait longer than the
   per-call bound; the edges are a `--wait-seconds` below, at and above the bound, a target whose window equals its ceiling
   (OpenCode 120 s), a window too small to hold one read (one read per call, never a negative hold) and a seam that cannot
   be read (a bound the smallest window can hold, never the old 480 s).
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
2. Size the CI-complete wait against the window and fail closed on an unreadable seam. In `ci_complete_precondition.py`,
   derive `_MAX_INNER_WAIT_SECONDS` from the window (window − `CI_WAIT_OUTER_BUFFER_SECONDS` − 1) instead of the ceiling,
   and keep the total CI time the `MAX_PENDING_REWAITS` bound covers (about 38 minutes today: three re-waits, four waits
   of about 569 s) — settle at outline whether the re-wait count follows the window or the bound is expressed as a total
   budget. A seam read with `status: error` is NOT read as "no ceiling": the wait takes the bound an unknown window gets
   (the same fail-closed answer as deliverable 1), never the 600 s fallback and its 630 s outer bound. Consumer-visible
   fields with one criterion each: the clamped inner wait, the outer subprocess bound and the `wait_pending` /
   `ci_final_status` fields over a still-running CI; the edges are a requested wait below, at and above the clamp, a
   target with no ceiling at all (`status: no-op`, unchanged), a seam `status: error` (bounded by the unknown-window answer,
   with the outer bound strictly below the ceiling), a persisted `ci:wait` value larger than the clamp and the lapse count
   at and past its bound.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
3. Bring the documents in line, once and by cross-reference. In `automatic-review/SKILL.md` § "Completion-aware poll", drop
   the 480 s statement and the claim that the call "returns before the host's per-call limit" on the reference target and
   state the per-call hold the verb now owns by cross-referencing § "Result-bearing wait calls and the Bash timeout"
   (which owns the window and the margin); update the `github_pr.py` and `ci_complete_precondition.py` docstrings and
   comments that state 480 s, 569 s or "a target with a 600-second Bash ceiling", and the `ci-verify.md` statement of the
   wait bound if it carries one. The lines `automatic-review/SKILL.md:200` (the sentence that scopes the poll out of the
   window rule) must still read true or be corrected in the same edit. Consumer-visible fields with one criterion each: the
   per-call hold sentence, the cross-reference and the re-issue rule; the edges are the Claude window (180 s), a target
   whose window equals its ceiling and a target with no ceiling.
   - Skills: plan-marshall:ref-code-quality, pm-documents:ref-documentation, pm-plugin-development:plugin-architecture
   - Persona: documenter
4. Cover deliverables 1 and 2 with tests that fail when the behaviour is removed, each with a matched control that differs
   in the one variable: the `bot_completion` hold over a window of 180 against one of 600 with everything else equal, the
   CI-complete clamp over the same pair, and the seam-error read against the seam-no-op read (bounded against unbounded). A
   test whose assertion the change alters (the 480 s and 569 s figures, and the test that pins the error read to the 600 s
   fallback at `test_consumer_ceiling_via_seam.py`) is rewritten with the reason stated, never deleted; a refusal branch the
   change adds has a test that reaches it.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:pytest-testing
   - Persona: module-tester

## Standing Constraints

- The window and the ceiling keep their names, values and meanings; this plan only reads the window, it does not change the
  seam. A window that could not be established is reported as unknown and fails closed to the smallest bound, never assumed
  equal to the ceiling (the PLAN-LB-208 contract).
- The 60 s teardown margin of `automatic-review/SKILL.md` § "Result-bearing wait calls and the Bash timeout" is stated once
  there and cross-referenced; it is not restated.
- A budget larger than one call is spent by re-issuing the same call, never by a longer call; the CI total the re-wait bound
  covers today is kept, not shortened.
- The runbook-lane Sonar CE budget (`runbook_lane.py`, sized at ceiling minus the margin) is the third wait the PLAN-LB-208
  lane named; it is NOT in this plan, because `runbook_lane.py` is in the declared surface of the running PLAN-LB-211 and
  the two would collide on one file. A follow-up after PLAN-LB-211 lands carries it.
- Documentation follows the repository standards: current state only, no duplication, cross-reference instead of restating.

## Claim Labels

- OBSERVED: `_BOT_COMPLETION_WAIT_CEILING_SECONDS = 480`, a fixed per-call clamp whose comment sizes it to the 600 s
  ceiling (`workflow-integration-github/scripts/github_pr.py:3078-3086`, re-read at `138cee3cb`), and
  `automatic-review/SKILL.md:421` says the call "returns before the host's per-call limit" on the reference target
  (re-read at `138cee3cb`).
- OBSERVED: `_MAX_INNER_WAIT_SECONDS = ceiling − CI_WAIT_OUTER_BUFFER_SECONDS − 1` (569 s on Claude), and
  `_resolve_harness_bash_ceiling` returns `None` for any seam read whose `status` is not `success`, which includes
  `status: error`; `None` selects `NO_CEILING_FALLBACK_INNER_SECONDS` (600 s)
  (`phase-6-finalize/scripts/ci_complete_precondition.py:200-234`, re-read at `138cee3cb`), and the test
  `test_ci_wait_clamp_bounded_when_the_seam_read_is_an_error` pins that behaviour
  (`test/plan-marshall/manage-architecture/test_consumer_ceiling_via_seam.py:263-275`, re-read at `138cee3cb`).
- OBSERVED: the seam states `foreground_window_seconds` beside `ceiling_seconds`, 180 for Claude and equal to the ceiling
  for the other targets (`claude_runtime.py:101`, `_claude_runtime_impl.py:352-369`, shipped in PLAN-LB-208).
- OBSERVED: `_cmd_client_build.py:109-146` already resolves ceiling and window together from one seam read and fails closed
  to `(None, None)`; it is the precedent for how a script reads both (re-read at `138cee3cb`).
- HYPOTHESIS: the host backgrounds a synchronous result-bearing call at about 180 s on the Claude target — the consumers'
  report, never measured here (PLAN-LB-208 claim 4 is recorded `unverifiable`); confirm/refute at outline by a measured call
  or the consumer `result_bearing_wait_backgrounded` records, and let a measurement that contradicts it re-scope the plan.
- HYPOTHESIS: a CI-complete call between about 180 s and 569 s is backgrounded in a real session — confirm/refute at outline
  from a consumer record or a measured call; not run by the orchestrator.
- Verify-first clause: reproduce the two defects with failing tests (the `bot_completion` hold above the window, and the
  seam-error read lifting the CI wait to a 630 s outer bound) before changing code; a defect that does not reproduce
  re-scopes the deliverable rather than proceeding on the report.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/workflow-integration-github/scripts/github_pr.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/phase-6-finalize/scripts/ci_complete_precondition.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/automatic-review/SKILL.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/phase-6-finalize/standards/ci-verify.md`
- OBSERVED: `test/plan-marshall/workflow-integration-github/test_github_pr_bot_completion.py`
- OBSERVED: `test/plan-marshall/phase-6-finalize/test_ci_complete_precondition_checks.py`
- OBSERVED: `test/plan-marshall/manage-architecture/test_consumer_ceiling_via_seam.py`

## Dependencies and Sequencing

- Depends on: none
- Overlaps with: PLAN-LB-211 shares `github_pr.py` (one file; it edits `fetch_findings`, this plan edits the
  `bot_completion` constants and wait — different regions, the lane rebases over whichever lands first). No other live or
  staged spec declares these files.
- Adjacent to: `runbook_lane.py` (the Sonar CE budget, left out on purpose, see the Standing Constraints) and
  `_cmd_client_build.py` (the seam-read precedent, read and not changed).

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-214-window-sized-bot-completion-and-ci-complete-waits.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. The inbox exception's qualifiers and the
sole sanctioned write mechanism are stated in
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
