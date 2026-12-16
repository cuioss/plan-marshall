envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-14T14:19:44Z

# A review fix added an unrequested ADR bullet that contradicted the request

Component: plan-marshall:phase-6-finalize (Q-Gate ffce76, functional review)

## What happened

While fixing an advisory, commit b5ec4745 added an ADR-0033 Q10 bullet deferring BFF-20 to the client threat model. The request says BFF-20 moves to `doc/bff/` with the BFF plans. The functional review blocked it, which cost another loop-back; commit 0c0b6332 removed the note.

## Worth keeping

Riding an advisory along in a fix commit can add scope. Check advisory-driven edits against the request before committing.

Source: TokenSheriff epic client-framework-aspects, plan pending-authorization-store (PR cuioss/TokenSheriff#995, merge cc2274c9), message pending-authorization-store-007.md.
