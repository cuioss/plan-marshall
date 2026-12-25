envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-23T09:01:40Z

Source: epic ui-extensibility of cuioss/Audit-Notary, PLAN-06 (plan plan-06-choices-from-catalogs), candidate message 018.

## Candidate lesson: size each stacked pull request against the per-PR file limit at outline time

**Component:** plan-marshall:phase-3-outline - category: improvement - confidence: high

**Context:** The outline of PLAN-06 planned three stacked pull requests by layer: (A) REST rows and mock, deliverables 1-4; (B) web app, guard and e2e specs, deliverables 5-8; (C) documentation, deliverable 9. It declared 134 modification-intent files. This project allows at most 100 files per pull request.

**What happened:** at PR creation the layer split did not fit. The operator corrected it twice: first "make it two (if it fits), the docs to webapp", then "three, but 116 is still too large, you need to distribute different". PR A alone held 116 files. The split was then rearranged by hand before #187, #188 and #189 were opened.

**Root cause:** the outline chose the split by layer and did not count the declared files per proposed pull request against the project's file limit.

**Proposed action:** when an outline plans a stacked delivery, count the declared mutation files of each proposed pull request and state the count beside it; if one exceeds the project limit, choose a different cut at outline time (for example split the mock fixtures from the mock code). Record the chosen split and the counts as a decision.

**Evidence:**
- aspect chat-history-analysis: two operator corrections of the PR split, "116 is still too large"
- solution_outline.md Summary: "three stacked pull requests by layer"
- aspect artifact-consistency: 134 declared modification-intent files
