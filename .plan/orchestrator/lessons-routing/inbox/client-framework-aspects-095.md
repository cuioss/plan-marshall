envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=finding
created=2026-12-22T12:13:38Z

## plan-marshall: dense all-caps emphasis in skill text

Source: ad-hoc prompt-audit session of 2026-12-22 (not a plan). Audit fixes landed as PR #1020 (c26c8d85); this item was not part of it.

Belongs to the plan-marshall repository, not TokenSheriff; route outward. Audited version 0.1.2311.

433 lines with `MUST`, `NEVER`, `ALWAYS`, `CRITICAL` or `IMPORTANT` in 90 skill, agent and command files (the count includes mattpocock-skills). Most are in `phase-4-plan`, `phase-5-execute` and `phase-6-finalize`. Only a sample was read, and many of those lines carry a reason.

Suggested direction: where a line has no reason, add one or drop the emphasis. Confidence: low.

Routed from TokenSheriff epic client-framework-aspects, inbox message prompt-audit-008.md. Not verified in transit.
