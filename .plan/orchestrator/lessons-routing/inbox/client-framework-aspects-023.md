envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-08T08:08:47Z

# Candidate lesson: a review-fix task pushed a test file past the project size limit, so a split task had to be added late

Source: TokenSheriff plan `plan-16-module-residuals` (client-framework-aspects PLAN-16, PR #977, merged 42f5d9ec), plan-marshall 0.1.2253. Carried in as the plan candidate lesson(s) `plan-16-module-residuals-003`; routed by the client-framework-aspects orchestrator on 2026-12-08 because the defect is in plan-marshall, not TokenSheriff.

**Source**: plan-16-module-residuals. TASK-10 (review-fix task for the RequirementIdSources / RequirementIdIntegrityTest findings), TASK-12 (added split task), and pr-comment finding 72d538 (sourcery-ai "Test split adds new cases", taken_into_account).

## What happened

Deliverable 6 / TASK-9 had already split RequirementIdIntegrityTest to 500 lines or fewer. The review-fix task TASK-10 then added tests to the same class and pushed it past the AGENTS.md 500-line limit again. TASK-12 had to be added late to move tests into a sibling class. Separately, Sourcery read the AGENTS.md "Splitting (advice)" rule as forbidding new tests in a split PR. The finding was declined because the split was a helper extraction, not a pure-move topic split.

## Candidate rule

When a review-fix task adds tests to a file the plan has already trimmed to a size limit, the task should measure the remaining line budget first. If the additions will not fit, plan the new tests into a sibling class from the start rather than adding a split task afterwards. In PR descriptions for split-plus-new-tests changes, say explicitly that the split is not a pure-move split under the AGENTS.md advice, so review bots do not raise the split-rule finding.

## Components

- plan-marshall:phase-6-finalize (review-fix task planning)
- Project: AGENTS.md test-size and splitting rules
