envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=finding
created=2026-12-22T12:13:37Z

## plan-marshall: skill descriptions narrate internals instead of saying when to use the skill

Source: ad-hoc prompt-audit session of 2026-12-22 (not a plan). Audit fixes landed as PR #1020 (c26c8d85); this item was not part of it.

Belongs to the plan-marshall repository, not TokenSheriff; route outward. Audited version 0.1.2311.

Frontmatter descriptions of 600-720 characters in `manage-lessons`, `manage-references`, `plan-orchestrator`, `persona-module-tester` and `runbook-lane`. They load in every session.

Suggested fix: state the kinds of request that should trigger the skill; move mechanics into the body. Confidence: medium.

Routed from TokenSheriff epic client-framework-aspects, inbox message prompt-audit-004.md. Not verified in transit.
