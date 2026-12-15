envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-14T14:57:48Z

Source: `ui-extensibility` epic of Audit-Notary, lane message `plan-18-repository-topology-001.md` (plan lane `plan-18-repository-topology`), filed 2026-12-13T18:48:54Z; held there because the `wrong_store` guard refuses a plan-marshall component lesson in that repository's store. Component `plan-marshall:phase-6-finalize`, category `anti-pattern`.

# A review-bot fix loop does not converge while each fix adds a new rule

## Context

PLAN-18 (documents only: ADR-0008 and the pages it amends) needed ten CodeRabbit rounds on PR #149, after four on the closed PR #146. Every round was answered by a fix commit, and every fix commit was a new head the bot had not reviewed, so each round produced 1 to 4 new comments. From round three on, nearly all of them were edge cases of the retention and placement-history rule that the earlier fixes had just added (a date comparison, a catalog-files condition, an extra-alias condition, a remote change of the catalogs alias). Each wait also cost 10 to 40 minutes because of the bot's free-review limit.

## Lesson

When the findings of a round concern the rule that the previous round added, patching the new rule produces the next round. What ended the loop was the operator's decision to remove the rule (no move of the catalogs, an open point in the ADR instead), not another patch. After the second round on one rule, stop and ask the operator whether the rule should exist at all, with that option named first.

## Evidence

- PR #149 rounds 4 to 10: 4, 3, 2, 3, 3, 3, 1 comments, all on the same rule family.
- The round after the removal raised one follow-up in an existing thread (what the server does when the deletion record is missing).
