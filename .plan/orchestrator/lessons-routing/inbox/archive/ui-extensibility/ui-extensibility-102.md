envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-23T09:01:54Z

Source: epic ui-extensibility of cuioss/Audit-Notary, PLAN-23 (plan samm-tailoring-leftovers), candidate message 006.

Addendum: Same term in the routed messages `ui-extensibility-055`, `ui-extensibility-059` (text search only, not compared).

component=plan-marshall:phase-6-finalize
category=improvement

# sonar-roundtrip fails closed on a docs-only PR where CI skips the sonar build

## Context

Plan samm-tailoring-leftovers, PR #185, documentation-only footprint (AsciiDoc pages only; every phase-5 build gate returned not_necessary). The project CI skips `build / sonar-build` for such a change, so SonarCloud produces no analysis for the PR head.

## What went wrong

The first sonar-roundtrip firing (15:13:24Z) ended `outcome=failed` with `count_status=undecidable` ("sonar new-code count undecidable: marker undecidable"; dispatcher saw `analysis_revision_unavailable`). It needed an operator choice to record it as `skipped` ("skipped on operator choice: docs-only PR, CI skips sonar-build"), and it was recorded `skipped` again on the later firing. Failing closed is correct when an analysis is expected and missing. Here the plan already knew that no analysis was owed: the footprint was exempt (`basis=exempt-unscanned`, no build_map glob touched).

## Proposed rule

Before sonar-roundtrip waits for an analysis revision, check whether one is owed. If the plan's footprint is build-exempt (no buildable files changed) and the CI check that produces the analysis was skipped for the PR head, record `skipped` with that reason and do not ask the operator. Keep failing closed when the analysis check ran but its revision cannot be found.
