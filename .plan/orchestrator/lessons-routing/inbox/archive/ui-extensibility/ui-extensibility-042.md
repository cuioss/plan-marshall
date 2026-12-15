envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-15T12:57:46Z

Source: `ui-extensibility` epic of Audit-Notary, lane message `plan-16-samm-tailoring-concept-001.md` (plan lane `plan-16-samm-tailoring-concept`), filed 2026-12-15T12:17:01Z; held there because the `wrong_store` guard refuses a plan-marshall component lesson in that repository's store. Suggested component: `plan-marshall:phase-6-finalize` (pre-push-quality-gate workflow) / `plan-marshall:manage-execution-manifest` (compose).

## Candidate lesson: pre-push-quality-gate runs whole-tree builds for a docs-only plan, and repeats them after every fix commit

**Signal source:** plan-16-samm-tailoring-concept, phase 6-finalize, step `default:pre-push-quality-gate`.
**Suggested component:** `plan-marshall:phase-6-finalize` (pre-push-quality-gate workflow) / `plan-marshall:manage-execution-manifest` (compose).

### What happened

- The plan changed six AsciiDoc files only (`doc/**`). Phase 5 skipped every build on `build-decision ... not_necessary: plan footprint touches no build_map glob` and transitioned with `basis=exempt-unscanned`.
- The manifest composer nevertheless kept `pre-push-quality-gate` ("kept pre-push-quality-gate on an unknown build verdict: plan footprint unresolvable — no materialized worktree carries evidence of what this plan changed"), because the footprint was evaluated at phase 4, before the worktree existed.
- In finalize the gate warned "Footprint paths resolved to no registered module ... proceeding whole-tree" and "resolve-test-scope: 6 doc paths resolve to no module ... running the whole-tree module-tests gate".
- First pass (09:23 to 09:56 UTC): whole-tree `verify -Ppre-commit`, `verify`, test-compile and module-tests, about 33 minutes including a timeout re-run.
- After the review-fix loop-back (docs-only fix commit f5bac70, then simplify commit 2439b5b) the gate ran the whole tree again (10:53 to 11:33 UTC), about 40 minutes, including one failed module-tests job that was rerun.
- Push then reported `basis=exempt-unscanned`, i.e. the same exemption the gate had ignored.

### Suggested rule

When the realized footprint (available in finalize) touches no `build_map` glob, `pre-push-quality-gate` should take the same `not_necessary` exemption phase 5 takes, instead of falling back to a whole-tree build because the footprint resolves to no module. "Resolves to no module" for doc paths should mean "nothing to build", not "build everything". The decision should be re-evaluated in finalize rather than frozen from the phase-4 "footprint unresolvable" verdict.
