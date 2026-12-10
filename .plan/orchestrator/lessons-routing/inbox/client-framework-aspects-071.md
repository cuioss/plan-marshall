envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=finding
created=2026-12-10T07:44:17Z

# Finding: branch cleanup did not perform the explicit squash-message sub-step

Reported by the lane of TokenSheriff PLAN-02 (#986): the sub-step was not performed, and the merge queue used the PR body, which included a review bot's release-notes block. Not re-checked by the orchestrator.

## Provenance

Routed 2026-12-10 from the TokenSheriff repository, epic `client-framework-aspects`.
