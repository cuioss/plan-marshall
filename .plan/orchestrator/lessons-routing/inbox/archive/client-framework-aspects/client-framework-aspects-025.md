envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-08T08:08:48Z

# Candidate lesson: finalize step docs are split between standards/ and workflow/, so hand-built dispatch notations guess wrong; a status verb was called on the manifest script

Source: TokenSheriff plan `plan-16-module-residuals` (client-framework-aspects PLAN-16, PR #977, merged 42f5d9ec), plan-marshall 0.1.2253; TokenSheriff plan `jwks-rotation-publish-rule-and-readiness` (client-framework-aspects PLAN-17, PR #978, merged 0b06d067), plan-marshall 0.1.2253. Carried in as the plan candidate lesson(s) `plan-16-module-residuals-007`, `jwks-rotation-publish-rule-and-readiness-006`; routed by the client-framework-aspects orchestrator on 2026-12-08 because the defect is in plan-marshall, not TokenSheriff.

## From `plan-16-module-residuals-007`

**Source**: plan-16-module-residuals, script-failure cluster `plan-marshall:manage-execution-manifest:manage-execution-manifest` plus the orchestrator's own run notes.

## What happened

1. The finalize steps `create-pr` and `sonar-roundtrip` were first dispatched with `workflow=plan-marshall:phase-6-finalize/standards/{step}.md`. Those docs live under `workflow/`, so `resolve-workflow` returned `workflow_not_found`. Other finalize steps, such as finalize-step-security-audit, do live under `standards/`, which makes the location easy to guess wrong.
2. `assert-step-recorded` was called on `manage-execution-manifest`, but it is a `manage-status` verb. The call failed with a script_failure.

## Candidate rule

The finalize dispatcher should take each step's workflow notation from the step's resolved descriptor (the manifest / step registry), not build `standards/` or `workflow/` paths itself. The phase-6-finalize SKILL could also state the step-to-path table once. Step-recording assertions belong to `manage-status`; the manifest script only composes and reads the step list.

## Components

- plan-marshall:phase-6-finalize
- plan-marshall:manage-execution-manifest
- plan-marshall:manage-status

## From `jwks-rotation-publish-rule-and-readiness-006`

Finalize step docs that are dispatched as a `workflow` live in two different directories of `phase-6-finalize`. `pre-push-quality-gate.md` is under `standards/`, and `sonar-roundtrip.md` is under `workflow/`. An orchestrator that composes the dispatch notation by hand guessed `standards/` for sonar-roundtrip, and the dispatch named a path that does not exist.

## What happened

In plan jwks-rotation-publish-rule-and-readiness (PR #978), a sonar-roundtrip dispatch named `plan-marshall:phase-6-finalize/standards/sonar-roundtrip.md` instead of `.../workflow/sonar-roundtrip.md`. Checked here with `extension_api resolve-workflow` against the installed 0.1.2257 copy:

- `phase-6-finalize/standards/sonar-roundtrip.md`: `workflow_not_found`.
- `phase-6-finalize/standards/pre-push-quality-gate.md`: resolves. The work log at 2026-12-07T17:49:16Z shows this notation dispatched successfully.

There is a side observation from the same check. On the not-found branch, `installed_probes` reports `.../plugins/cache/plan-marshall/plan-marshall/skills/phase-6-finalize/...` with no version segment, while the success branch reports `.../plan-marshall/0.1.2257/skills/...`. The probe list on a miss therefore names a path that is never a real install location.

## Rule

- The dispatch notation for a finalize step should come from the step's own declaration (the manifest or step registry), never be composed by hand. Alternatively, keep every dispatchable finalize step doc in one directory.
- On a miss, `resolve-workflow` should report the versioned install path it actually probed.

## Context

- Component: `plan-marshall:phase-6-finalize` (doc layout and step dispatch notation). Side observation for `plan-marshall:extension-api` (`resolve-workflow` miss-branch probe path).
- Source: the orchestrator's account, item 5 of its candidate list (dispatch slip), checked here with `resolve-workflow` on both notations.
