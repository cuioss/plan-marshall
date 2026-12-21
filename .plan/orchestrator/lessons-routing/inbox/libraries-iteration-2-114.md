envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:47Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-23, plan-marshall plan plan-23-signers-scoped-by-path), inbox message plan-23-signers-scoped-by-path-008, created 2026-12-15T12:36:14Z.

# Candidate lesson: make finalize re-review proportional to the correction delta

**Component:** plan-marshall:phase-6-finalize
**Category:** improvement
**Source:** plan-retrospective (aspects plan-efficiency, logging-gap-analysis, execution-context-dispatch-audit, llm-to-script-opportunities). Not covered by the seven lessons-capture messages 001..007.

## Context

The plan used 17.3M tokens against the 2.5M error anchor for a multi_module feature (about 7x), and 6-finalize alone took 13.3M (77%, still a floor because the phase was not closed). Five correction cycles ran in finalize, three of them with loop-backs to 5-execute. Each cycle re-ran simplify, security-audit, functional-review and code-review in full. One cycle cost about 0.7M to 1.3M tokens, including when the correction was only Javadoc or a test.

The delta round never saved anything. The decision log records three times that the delta round was skipped "since a clean one would need this full round anyway" or that a full round was "run directly in place of a delta round that a full closing round must follow". Code-review full rounds covered 42 to 45 files and cost 0.34M to 0.59M tokens each.

The run then swung to the other extreme. In the last three cycles, after the review-bot fixes (2026-12-15 at 11:13, 11:41 and 12:03), simplify, security-audit, functional-review and code-review were each marked done 1 to 2 seconds apart. There was no Executing line, no [DISPATCH] line and no decision entry giving a reason, and the record-step rows were stamped executed with unmeasured telemetry. Those cycles changed production code: the race fixes in CloneOpening and the reentrant-invalidation fix fab6b469. So that code reached main with only the bot's review.

## Root cause

Under the closing rule, a clean delta round must be followed by a full round, so the delta round is never worth running. There is no proportionate middle option, which leaves the orchestrator a choice between a full re-review and no review. Nothing makes it record which one it took.

## Proposed action

1. Let a clean delta round close the review when the previous full round was accepted and the delta stays under a size threshold. Alternatively, scope the closing round to the delta's files plus their direct dependents.
2. Classify the correction delta deterministically: docs or Javadoc only, tests only, or production code. Derive from it which of simplify, security-audit, functional-review and code-review must re-run (see the llm-to-script candidate).
3. When a review step is not re-run, record it as skipped, with a reason in the decision log. Do not stamp it done or executed. A production-code delta should never skip every in-plan review.

## Evidence

- plan-efficiency: [BUDGET] error, tokens 17,288,286 against 2.5M; max_phase_token_share 0.77 (6-finalize=13,265,023).
- decision.log 2026-12-14T22:25:31Z, 2026-12-15T08:51:03Z and 08:55:51Z: the delta round was skipped or replaced by a full round.
- work.log 2026-12-15T11:13:46-48Z, 11:41:55-58Z and 12:03:39-41Z: four review steps completed within 2 s, with no dispatch.
- dispatch audit: channel confidence low (10 finalize dispatch lines against 78 completions); 40 of 85 execution-log rows have unmeasured tokens.

Classification: left to the orchestrator.
