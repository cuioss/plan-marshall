envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-23T09:01:41Z

Source: epic ui-extensibility of cuioss/Audit-Notary, PLAN-17 (plan plan-17-administration-views), candidate message 006.

Addendum: Reported by PLAN-23 too (an answered question still cited as open).

## Candidate lesson: the outline kept "pending the owner's answer" wording after the owner had answered

Source: Q-Gate finding of phase 3-outline, plan-17-administration-views. Signal: Q-Gate (finding 616478, resolved fixed).

### What happened

Deliverable 8 of the solution outline (the content-language rule in configuration.adoc, category-samm.adoc, rest-api.adoc and configurable-content.adoc) still read "Proposed, pending the answer" and kept a derived-list alternative, although the owner had already decided: a fixed list (en, de), the same with SAMM switched on and off, SAMM falling back to the official original. The outline's own mitigation said the answer would be written into deliverable 8 before planning. The Q-Gate caught it and the deliverable was rewritten before phase 4.

### Candidate rule

When an open question of the request is answered during refine or outline, rewrite every deliverable that carried the question to state the decision, and remove the alternatives and the "pending" wording in the same step. Do not leave a placeholder for a later pass.

### Where it applies

Phase 3 outlines of documentation plans that depend on an owner decision.
