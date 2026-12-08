envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-07T13:58:28Z
revision=2
amended=2026-12-08T08:08:50Z

# Candidate lesson: `--plan-id` appended to `manage-change-ledger` inside the functional-review dispatch (argparse rejection, twice)

Source: TokenSheriff plan `renumber-client-requirements` (client-framework-aspects PLAN-14, PR #975), phase 6 `functional-review` author dispatch, 2026-12-07T10:39:18Z and 12:25:48Z (first pass and the loop-back re-entry at HEAD daa67676), plan-marshall 0.1.2253. Carried in as that plan's candidate lesson `renumber-client-requirements-004`. Re-checked against plan-marshall main `562488f29`.

Observation: both calls exited 2 with `failure_kind=argparse_rejection`: `manage-change-ledger.py: error: unrecognized arguments: --plan-id renumber-client-requirements`. The dispatch absorbed the failure both times. It repeated identically on re-entry, so it is systematic, not a one-off.

Where: the documented invocations do NOT carry the flag. `phase-6-finalize/SKILL.md` (around line 1450) and `manage-change-ledger/SKILL.md` (line 266) both show `manage-change-ledger query --kind build` with no `--plan-id`. So the leaf appended the flag by rote: the known "verb-scoped --plan-id" recurrence signature, here inside a dispatched functional-review leaf.

Corrective rule: a dispatched leaf forwards `--plan-id` only to a parser that declares it. Put the canonical `query` block in the functional-review workflow itself with an explicit "no --plan-id" note. Do NOT make `manage-change-ledger` accept and ignore `--plan-id`: `run_query` filters only by `kind` and `exit_code`, so a caller passing `--plan-id` would believe the result is plan-scoped while receiving other plans' build and job records. Rejecting the flag is the safe behaviour; plan scoping, if ever wanted, must actually filter. Add an executor-level check that flags a `--plan-id` on a notation whose parser does not declare it, before the call runs.

Transferability: every plan-scoped leaf that calls a store-global script (the change ledger, lessons, locks).

---
Routed by the client-framework-aspects orchestrator (TokenSheriff), 2026-12-07.

## Recurrence 2026-12-07/08 (client-framework-aspects PLAN-17, TokenSheriff PR #978)

Carried in as `jwks-rotation-publish-rule-and-readiness-007`. Four identical rejections in one plan ("manage-change-ledger.py: error: unrecognized arguments: --plan-id jwks-rotation-publish-rule-and-readiness"), raised before any verb parses: 2026-12-07T13:57:54Z and 16:35:02Z inside functional-review dispatches, 21:33:03Z, and 2026-12-08T06:04:08Z inside a code-review author round (work log hash d0286d; `manage-logging signal-scan` lists it as the most frequent script failure of the plan). So the prompting docs are both `workflow/functional-review.md` and `workflow/code-review.md`; the fix above (quote the canonical invocation, keep rejecting the flag) applies to both.
