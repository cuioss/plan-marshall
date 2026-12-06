envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-11-30T21:30:50Z
revision=4
amended=2026-12-01T18:56:39Z

# Candidate lesson (improvement): the head-bound gates all re-fire after a finalize loop-back, whatever the fix changed

Component: `plan-marshall:phase-6-finalize`.
Source: libraries-initial-implementation, plan-25-git-store-pinned-release-008 (plan retrospective, confidence high).

## What happened

The plan (multi-module bug fix, 8 deliverables) used 4.0M tokens over the 5 measured phases against an error anchor of 2.0M for its bucket. Finalize was the largest phase, 1.65M tokens (41%), against 1.18M for all of execute. One loop-back for three review-bot findings added two small fix tasks (gitlink paths, a Javadoc wording). After it every head-bound gate fired again on the new head: simplify ran 4 times, functional review, code review, pre-push quality gate, ci-verify and the Sonar roundtrip twice each. One re-fire of code review or functional review costs about 330K to 500K tokens.

## Root cause

The gates are bound to HEAD, so any new commit invalidates every gate's `head_at_completion`, whatever the commit changed. Nothing scales the re-fire to the size or the kind of the delta, so a Javadoc-only follow-up costs a full second review round.

## Candidate rule

After a loop-back compute the delta between the recorded `head_at_completion` and the new head. Let each gate declare an incremental mode (review only the delta files; skip simplify when the delta has no production-code surplus). Keep the full re-fire as the default only when the delta touches files outside the earlier round's scope. Record the incremental or full choice as a fact on the step, so a retrospective can tell the two apart. Different from the candidate on batching corrections before the gates record the head: this one is the cost of the re-fire once a loop-back is unavoidable.

## Recurrence (plan-29-forms-hardening-2-015)

The same cost recurred, larger: plan-29-forms-hardening-2 (multi_module bug fix, 4 deliverables, 28 files) used 7.9M dispatched tokens against the 2.0M error anchor, 6-finalize alone 4.24M (54%). Finalize looped back to execute twice on review-bot findings; after each loop-back eight steps fired again (simplify, functional-review, code-review, pre-push-quality-gate, ci-verify, automatic-review, sonar-roundtrip, push), each ending with `firing_count: 3`. Both later functional and code review rounds ran as `round_kind: full`, although the second loop-back changed one commit (36fd074, 7 files). Addition to the candidate rule: report the delta scope in the step's facts (the commits since the step's recorded `head_at_completion`) so the retrospective can tell a delta round from a full one, and keep a full round for the first firing or an explicit request.

## Recurrence 2 (plan-24-git-core-hardening-002)

A third plan shows the cost with its causes: every commit that moved the head re-ran simplify, functional review, code review, the pre-push quality gate, CI and the review bots (simplify 10 firings, functional-review 9, code-review 7 in plan-24-git-core-hardening, which carries a floor of 36.7M tokens). Late small fixes (an annotation, one Javadoc line) each cost a full cycle, and two rebases onto `main` moved the head again because sibling plans of the epic merged while the plan was in finalize; the operator rejected one CodeRabbit nitpick only to avoid another cycle. Addition to the candidate rule: batch the fixes of one round into one commit before the head moves, and track as a cost the number of finalize head moves per plan and what triggered each one (a bot comment, a rebase, a CI loop-back).

## Recurrence 3 (plan-15-directory-catalogs-persons-007)

The cost recurred a fourth time: in plan-15-directory-catalogs-persons finalize-step-simplify fired 10 times, functional-review 8 and code-review 7 (status.metadata.phase_steps firing_count). Every head move re-ran all three, including a rebase onto origin/main at 11:35Z (head 0cf31f3 to 1f12d7a) that brought in one upstream commit touching only `.github/workflows` (decision log 716f94 classified it no_overlap). The 6-finalize phase holds 73% of the plan's tokens (9.03M recorded, about 8.51M after the invented accumulator values of the accumulate-agent-usage lesson), against a 2.5M-token error anchor for a multi_module feature plan; the plan recorded 12.37M in total. A functional or code review round costs 200K to 430K tokens per dispatch here. Proposed action: classify the head delta before a re-fire: (a) a rebase whose plan diff (`origin/main...HEAD` restricted to the plan footprint) is byte-identical re-fires nothing, (b) a docs-only change re-fires only a review of the changed documentation, (c) a code change re-fires the full set. A small verb that returns the step set for a given delta would keep it deterministic. Evidence: work.log 297-316, 391-397, 483-509, 597-614; metrics.md 6-finalize row.

## Recurrence (plan-27-forms-stages-017)

plan-27-forms-stages spent 7,153,661 tokens against an anchor of 1.5M (warning) and 2.5M (error) for a multi-module feature (6-finalize alone 3.89M, 54%, still a floor because the phase was not closed), 128 minutes worked and 6 h 46 min wall. `finalize-step-simplify` fired 12 times, 11 of them with 0 edits, because every loop-back re-ran it even when only tests or documentation changed; `code-review` fired 9 times and `functional-review` 10 times. 67 `build-maven` calls owned 72% of all script time (about 117 minutes): every implementation and test task ran the full quality gate or a whole-tree `verify` (2541 to 2775 tests each), and the manifest appended the resolved gate command to 10 task verification lists. Candidate rule: run the per-task gate as `-pl <module> -am` for a single-module plan and keep one whole-tree `verify` at the deliverable or phase end; when a loop-back changes only tests or documentation, do not re-fire simplify.
