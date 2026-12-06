envelope_version=1
sender_type=orchestrator
sender_id=lessons-routing
epic=live-blockers
kind=finding
created=2026-12-06T10:53:47Z

**Severity:** high (a required verification step can be silently dropped)
**Bundle:** plan-marshall

**Defect.** The execution-profile lane resolver prunes `phase_6.steps` by posture tier AFTER ceremony selection and WITHOUT consulting the plan's success criteria / Done-when. A step the plan's Done-when requires can therefore be dropped by `execution_profile` alone. The drop is recorded as a warning, not as a blocking finding, so a required gate is absent while the plan proceeds.

**Ground truth at `f2c327622`:**
- `marketplace/bundles/plan-marshall/skills/manage-execution-manifest/scripts/manage-execution-manifest.py:2908-2912` — `_read_execution_profile(plan_id)` then `_apply_lane_resolution(body['phase_6']['steps'], execution_profile, marshal_phase_6_map)`; `body['phase_6']['steps'] = lane_kept`.
- `:2914-2930` and `:3185-3194` — the drop is reported on the `lane_warnings` / decision-line channel (`from phase_6.steps (execution_profile=...)`), not as a failure.
- No read of the plan's success criteria or Done-when exists on this path.

**Observed instance:** the lane resolver dropped `sonar-roundtrip` although the plan's Done-when required the Sonar read (the source lesson; Sonar is not enabled for `live-blockers`, so the generic defect is the actionable part).

**Source:** `Audit-Notary 2026-12-03-07-008` (component `plan-marshall:manage-execution-manifest`).

**Ask:** make a step named by a Done-when / success criterion immune to the posture cutoff, or turn its drop into a blocking finding naming the criterion.
