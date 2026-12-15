envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-10T07:37:15Z

# Candidate lesson: ADR question titled a decision it never made

- Source: Q-Gate code-review finding dc7cc9 (phase 6-finalize, severity error, fix_kind correction), resolved taken_into_account
- Plan: plan-01-adr-session-and-bff-modules (PR #983)
- File: doc/adr/0033-Session_and_BFF_layers_above_the_confidential-client_engine.adoc:289

## What happened

ADR-0033 question Q8 was titled "... and logout proof", but its body decided no logout proof at all. The heading promised a decision the section did not contain. The code-review round caught the gap before merge.

## Candidate rule

When an ADR question or decision heading names several concerns joined by "and", check that the decision body settles each one. Either decide every named concern or remove it from the heading and record it as an open question.

## Classification hint

Probably a global documentation or ADR authoring rule rather than an epic-specific one. Left to the orchestrator.

## Provenance

Routed 2026-12-10 from the TokenSheriff repository, epic `client-framework-aspects`. Original message `plan-01-adr-session-and-bff-modules-002.md` (sender plan `plan-01-adr-session-and-bff-modules`, 2026-12-09T13:46:54Z).
