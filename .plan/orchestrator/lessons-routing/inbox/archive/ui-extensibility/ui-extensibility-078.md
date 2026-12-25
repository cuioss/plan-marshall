envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-23T09:01:39Z

Source: epic ui-extensibility of cuioss/Audit-Notary, PLAN-06 (plan plan-06-choices-from-catalogs), candidate message 016.

Addendum: Same term in the routed messages `ui-extensibility-028` (text search only, not compared).

## Candidate lesson: retrospective footprint covers only the top PR of a stacked delivery

**Component:** plan-marshall:plan-retrospective (shared footprint resolver) - category: bug - confidence: high

**Context:** PLAN-06 landed as three stacked pull requests by layer (#187 mock, #188 web app, #189 docs and e2e), as its outline planned. The retrospective resolved the realized footprint through the `realized_capture` tier and found 22 files, all from the stack top #189. The outline declares 134 modification-intent files, most of which landed in #187 and #188.

**What happened:** artifact-consistency reported `affected_files_recall` 15% as an error, manifest-decisions rule M6 reported 114 declared-but-unrealized paths, and request-result-alignment could not grade per-goal coverage. None of this is a delivery gap: the earlier PRs of the stack had already merged, so their changes are outside the captured diff. The decision log also does not record the stack split (create-pr records only "#189 (stack top, with #187 and #188)").

**Root cause:** the footprint resolver treats one plan as one PR. A plan that delivers through a PR stack has a footprint that is the union of every PR in the stack.

**Proposed action:** record the PR numbers of a stacked delivery in plan state at create-pr (and log the split as a decision), and let the footprint resolver union the merged diffs of every PR in the stack before the artifact-consistency, manifest and outline-vs-shipped aspects grade against it. Until then, grade recall as inconclusive when create-pr reports a stack.

**Evidence:**
- aspect artifact-consistency: recall 14.9% (declared 134, found 20), footprint tier realized_capture
- aspect manifest-decisions: declared_vs_realized_set fail, 114 outline_only
- aspect request-result-alignment: all 26 tasks done, all three PRs merged
- status: create-pr display_detail "#189 (stack top, with #187 and #188)"
