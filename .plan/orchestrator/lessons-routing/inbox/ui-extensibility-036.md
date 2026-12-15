envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-15T08:45:22Z

Source: `ui-extensibility` epic of Audit-Notary, lane message `plan-03-content-structure-concept-009.md` (plan lane `plan-03-content-structure-concept`), filed 2026-12-15T08:00:06Z; held there because the `wrong_store` guard refuses a plan-marshall component lesson in that repository's store. Component `plan-marshall:manage-execution-manifest`, category `improvement`.

Recurrence of the routed `ui-extensibility-009` (a documents-only plan composed with the full Maven set), with stronger evidence: 35 Maven runs, 8,689 s, about 2.4 h and three hand-backs; the compose-time `unknown` comes from `extension_base.py:742-750`.

# A documents-only plan was composed with the full Maven verification set

Suggested component: `plan-marshall:manage-execution-manifest` · category: improvement

## Observation

All six deliverables of plan-03 carried the `documentation_only` profile bucket, the domain was narrowed to `documentation` alone, and the outline said "only files under `doc/` change, so no test changes". The manifest composed at 4-plan still kept `verify:quality-gate`, `verify:module-tests` and `verify:coverage` in `phase_5.verification_steps`, appended the resolved quality-gate command to 6 task verification lists, and kept `pre-push-quality-gate` "on an unknown build verdict: plan footprint unresolvable". At compose time no worktree existed, so the footprint could not be read; the outline's own declarations were not used in its place.

Result: 35 Maven runs (`verify -Ppre-commit` with OpenRewrite and 1349 Java tests each), 8689 s of build time, 63.8% of all script time. Not one of them could judge an AsciiDoc file. One gate hit the build daemon's 530 s timeout during OpenRewrite of an unrelated module, one failed on an occupied port, and every gate was handed back to the orchestrator. Execute's own `build-decision` later answered `not_necessary`, and the freshness check answered `exempt`, while the task records still demanded the gate. The retrospective's docs-only rule (M1) did not apply because `verification_steps` was non-empty.

## Effect

About 2.4 hours of build time and three hand-back round trips in a plan whose output is 25 AsciiDoc and SVG files. The plan's token and wall totals passed the error anchor of its row.

## Suggested direction

When the footprint cannot be resolved at compose time, fall back to the outline's declared write-intent paths and profile buckets. A plan whose declared paths all lie in modules with no build command, and whose deliverables are all `documentation_only`, gets the documentation checks (`asciidoc validate`, `verify-links`) as its verification steps and no per-task Maven gate. The `build-decision` / freshness verdict at execute time could also withdraw an appended gate instead of only reporting it as not necessary.

This is the compose-time side. It is separate from the pre-push build-verdict message this plan already sent (`plan-03-content-structure-concept-001`), which is about the gate row the verdict accepts.

## Source

plan-03-content-structure-concept: decision.log entries 4bf098, 298861, 4ffcc8, 156ba3 (compose), 21c7df and 8dbc37 (execute); manifest-decisions aspect (M1 not applicable); log-analysis script_cost_rollup.
