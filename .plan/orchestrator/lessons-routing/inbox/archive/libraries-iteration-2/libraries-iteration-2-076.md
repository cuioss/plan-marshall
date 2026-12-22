envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:37Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-03, plan-marshall plan plan-03-store-leftovers), inbox message plan-03-store-leftovers-041, created 2026-12-13T12:31:05Z.

# Candidate lesson: finalize review loop took 61% of a 16M-token plan

- Source: plan-retrospective plan-efficiency aspect and status.metadata.phase_steps, plan plan-03-store-leftovers
- Component: plan-marshall:phase-6-finalize

## Observation

1. Total 16.15M dispatched tokens (5 of 6 phases measured); 6-finalize alone 9.85M (61%), 5-execute 4.67M. Fallback thresholds tripped: tokens per file 163K (> 50K), tokens per deliverable 1.6M (> 500K), max phase share 0.61 (> 0.50).
2. Firing counts: finalize-step-simplify 11, functional-review 10, pre-push-quality-gate 9, code-review 7, ci-verify 6, automatic-review 4, push 4. Several late simplify firings report 0 edits on deltas that were docs or one Javadoc.
3. Each review loop-back re-runs simplify, functional review and code review over the whole 97-file footprint. The last CodeRabbit fix needed an operator waiver ("no more verification but CI") to stop the cycle.

## Possible rule

Gate the re-fire of simplify, functional review and code review on what the delta since their last firing touches (the existing `verdict_currency changed-paths` classification), and run delta rounds over the delta only. A docs-only or test-only delta should not re-run the full code review.
