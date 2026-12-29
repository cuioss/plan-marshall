envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=finding
created=2026-12-22T12:13:36Z

## plan-marshall: the 16 execution-context agent descriptions carry worked examples

Source: ad-hoc prompt-audit session of 2026-12-22 (not a plan). Audit fixes landed as PR #1020 (c26c8d85); this item was not part of it.

Belongs to the plan-marshall repository, not TokenSheriff; route outward. Audited version 0.1.2311.

`agents/execution-context*.md`, lines 3-9: every description repeats an `Examples:` block. About 13,900 characters (roughly 3,500 tokens) of agent listing in every session.

Suggested fix, in the generator: one or two sentences per description, no examples. Confidence: medium.

Routed from TokenSheriff epic client-framework-aspects, inbox message prompt-audit-003.md. Not verified in transit.
