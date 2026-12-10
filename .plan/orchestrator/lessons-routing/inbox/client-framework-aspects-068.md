envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=finding
created=2026-12-10T07:37:32Z

# Finding: a landing's Sonar figure cannot be re-read once the PR branch is deleted

`sonar read_open_issues --pr N` answers `count_status: undecidable`, `head_revision_unavailable` for a merged PR whose
branch is gone (TokenSheriff #986 and #987), although `analysis_revision` is returned. `analyze` is told to re-read the
figure, so it has to fall back to `sonar_rest` (whose `search` also lists resolved issues) or an unresolved-only API query.

## Provenance

Routed 2026-12-10 from the TokenSheriff repository, epic `client-framework-aspects`.
