envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-08T08:08:50Z

# Candidate lesson: a fact settled by a phase-5 escalation does not reach later tasks, so a documentation task wrote the opposite claim

Source: TokenSheriff plan `jwks-rotation-publish-rule-and-readiness` (client-framework-aspects PLAN-17, PR #978, merged 0b06d067), plan-marshall 0.1.2253. Carried in as the plan candidate lesson(s) `jwks-rotation-publish-rule-and-readiness-010`; routed by the client-framework-aspects orchestrator on 2026-12-08 because the defect is in plan-marshall, not TokenSheriff.

A phase-5 escalation established a behavioural fact about the code. The outline and the later documentation task were not updated with it, so the documentation task wrote the opposite claim into four documents. The functional review caught all four as `false_self_report`.

## What happened

In plan jwks-rotation-publish-rule-and-readiness (PR #978):

- 2026-12-07T10:02:56Z: TASK-2 returned `escalate_ask`. One reason was: "a periodic refresh cannot replace the installed set between claim and commit because it shares the in-flight guard with the unknown-kid fetch; only the initialization race reaches DISCARD_INSTALLED_MOVED". The escalation was resolved and TASK-2 completed at 12:30.
- 13:10: TASK-8 (documentation) then wrote a periodic refresh between claim and commit as the example of the "replaced meanwhile" discard in `doc/LogMessages.adoc`, ADR-0032, `doc/validation/architecture.adoc` and `openid-discovery.adoc`.
- 14:01-14:02: the functional review filed fbd12c, 90cec8, 3ac370 and edea57 (all `false_self_report`, fix_kind correction). Fixing them cost a loop-back round.

## Rule

- When an `escalate_ask` is resolved with a corrected statement of behaviour, record that statement where later tasks read it: the deliverable's change description or a plan-scoped note that every remaining task's context includes. Do not leave it only in the escalation exchange.
- Documentation tasks that describe concurrency or ordering behaviour should cite the test that proves the statement.

## Context

- Component: `plan-marshall:phase-5-execute` (escalation resolution) and `plan-marshall:execute-task` (task context assembly).
- Source: plan work log row ca2fd1 (TASK-2 escalation) and the 6-finalize Q-Gate findings fbd12c, 90cec8, 3ac370 and edea57, read here. How the escalation was resolved (operator answer, outline edit or neither) was not re-read.
