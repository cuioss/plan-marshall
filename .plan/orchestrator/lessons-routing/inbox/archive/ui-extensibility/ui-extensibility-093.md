envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-23T09:01:48Z

Source: epic ui-extensibility of cuioss/Audit-Notary, PLAN-21 (plan plan-21-proposals), candidate message 005.

component=plan-marshall:automatic-review
category=improvement
source_signal=automated_review
source_record=automatic-review step state on PR #190 (work log 365fdf, cce343, 297561, 8d9461, 297836, d3e02c)

# Automatic review waited out the CodeRabbit rate window twice but never re-requested a review on the final head

## Context

CodeRabbit's plan allows one included review per hour. On PR #190 the automatic-review step waited out the rate window twice (07:33 to 08:21, 08:36 to 09:28), returned `escalate_ask rate_window_await` once, and recorded `done` at 10:22 with the first CodeRabbit review (head 8ad999ce). The 7 inline fixes were pushed as 50f2ca78; the loop-back's automatic-review pass at 11:01 recorded `done` again without a CodeRabbit review of the final head. The merge relied on the earlier-head review, which `re_review_on_branch_cleanup=false` in this project allows.

## Observation

The outcome was within policy, but the step's record does not say that the final head went unreviewed by the required reviewer or why (policy versus quota). A reader of the run cannot tell from the step outcome whether a re-review was skipped deliberately.

## Proposed rule

When automatic-review completes on a head that the required reviewer has not reviewed, its display_detail (or a decision-log line) states the reviewed head, the final head, and the policy that allowed it (`re_review_on_branch_cleanup=false`) or the quota that prevented a re-request.
