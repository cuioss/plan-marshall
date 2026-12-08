envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-08T08:08:48Z

# Candidate lesson: argparse rejections from invented or misplaced flags: `architecture search`, `verdict_currency classify`

Source: TokenSheriff plan `plan-16-module-residuals` (client-framework-aspects PLAN-16, PR #977, merged 42f5d9ec), plan-marshall 0.1.2253; TokenSheriff plan `jwks-rotation-publish-rule-and-readiness` (client-framework-aspects PLAN-17, PR #978, merged 0b06d067), plan-marshall 0.1.2253. Carried in as the plan candidate lesson(s) `plan-16-module-residuals-006`, `jwks-rotation-publish-rule-and-readiness-008`; routed by the client-framework-aspects orchestrator on 2026-12-08 because the defect is in plan-marshall, not TokenSheriff.

## From `plan-16-module-residuals-006`

**Source**: plan-16-module-residuals, script-failure cluster `plan-marshall:manage-architecture:architecture` (work log entries de7194, e4258b, 4e413b, 2026-12-07T17:43-17:44Z, failure_kind=argparse_rejection), raised inside the functional-review author envelope.

## What happened

- Two calls had the form `architecture.py --plan-id plan-16-module-residuals search --content --pattern '...'`, with `--plan-id` placed before the verb, and were rejected.
- One call passed `--module` to `search`. That flag is declared only on sibling verbs (`commands`, `derived-module`); `search` accepts category, content, ignore-case, literal, pattern, plan-id, pre, pre-ref, project-dir.

## Candidate rule

`architecture search` takes `--plan-id` after the verb, and it cannot be scoped with `--module`. To scope a search to one module, use `architecture files --module X` or a path-qualified `--pattern`. The functional-review workflow (or the manage-architecture client-api `search` section) should show one correct invocation with `--plan-id` placement, so reviewer envelopes stop guessing. This matches the known "verb-scoped vs router-scoped --plan-id" recurrence signature.

## Components

- plan-marshall:manage-architecture
- plan-marshall:phase-6-finalize (functional-review workflow)

## From `jwks-rotation-publish-rule-and-readiness-008`

The orchestrator's verdict-currency check at a finalize re-entry failed twice on argument shape before it could classify anything. `classify` requires `--head-at-completion` (the SHA stored on the step record) and declares no `--plan-id`.

## What happened

In plan jwks-rotation-publish-rule-and-readiness (PR #978):

- 2026-12-07T17:49:12Z: `verdict_currency classify` was rejected with "Add the required flag(s) ... ['head-at-completion']".
- 2026-12-07T18:18:40Z: `verdict_currency` was rejected with "unrecognized arguments: --plan-id jwks-rotation-publish-rule-and-readiness".

Both calls came between step completions, so they are the orchestrator's re-entry currency checks. `classify --help` (checked here) declares `--step`, `--head-at-completion` (required), `--worktree-path` and `--live-head`, and no `--plan-id`.

## Rule

- Before calling `classify`, read the step record's `head_at_completion` and pass it. The verb does not look the record up by plan.
- Do not forward `--plan-id` to `verdict_currency`. If that is a recurring hazard, `classify` could accept `--plan-id` plus `--step` and resolve `head_at_completion` itself, which removes the hand-copied SHA.

## Context

- Component: `plan-marshall:phase-6-finalize` (`scripts/verdict_currency.py`, re-entry currency check in `SKILL.md`).
- Source: plan work log (rows c990b2 and b6aee1), `manage-logging signal-scan`, and `classify --help` on the installed copy.
