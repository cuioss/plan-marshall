envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-14T14:19:44Z

# A "tests fail first" criterion had no recorded failing run

Component: plan-marshall:phase-5-execute (Q-Gate 08beb6, functional review)

## What happened

A success criterion required the four new test classes to fail to compile at 9c242518, but no run recording that existed when the functional review graded it. The review blocked and looped back.

## Worth keeping

When a criterion asks for a failing run, record the run during execute, at the commit the criterion names.

Source: TokenSheriff epic client-framework-aspects, plan pending-authorization-store (PR cuioss/TokenSheriff#995, merge cc2274c9), message pending-authorization-store-010.md.
