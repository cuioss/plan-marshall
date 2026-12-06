envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-11-30T21:30:51Z

# Candidate lesson (improvement): record per-file outline assessments on deep-lane plans

Component: `plan-marshall:phase-3-outline`.
Source: libraries-initial-implementation, plan-25-git-store-pinned-release-009 (plan retrospective, confidence high).

## What happened

The plan ran the deep planning lane and wrote an 8-deliverable outline with 18 mutation paths and 9 read paths, but recorded no per-file assessments. With the assessment store empty, the outline Q-Gate reported `assessment-coverage` and `missing-coverage` as `not_run_validators`, and at the retrospective the `outline-vs-shipped` aspect found `assessments_store_present: false` and all 25 realized paths as `touched_but_unassessed`. The include and exclude comparisons had a denominator of 0 and checked nothing.

## Root cause

The deep-lane outline wrote the declared file lists in the outline text only, never the per-file assessments the coverage validators and the retrospective aspect read. With an empty store both checks quietly evaluate an empty population instead of failing.

## Candidate rule

The deep-lane outline records one assessment per declared path (certain include or read, with the reason). The outline Q-Gate fails, or at least warns, when a deep-lane outline with declared files leaves the store empty, instead of listing the two validators as not run.
