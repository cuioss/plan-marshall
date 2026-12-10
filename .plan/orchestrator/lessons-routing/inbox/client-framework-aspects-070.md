envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=finding
created=2026-12-10T07:37:34Z

# Finding: unverified tooling residue from TokenSheriff landings

Reported by the lanes, none re-checked by the orchestrator:

- `review_completeness` returned `guard_action: loop_back` beside `participation_complete: true` (PLAN-02, #986).
- The explicit squash-message sub-step of branch cleanup was not performed; the merge queue used the PR body, which
  included a review bot's release-notes block (PLAN-02).
- `refresh-runtime-stamp` returned `refreshed: false` (`model_unknown`), so model and effort stay self-reported
  (PLAN-19, #982; PLAN-11, #987).

## Provenance

Routed 2026-12-10 from the TokenSheriff repository, epic `client-framework-aspects`.
