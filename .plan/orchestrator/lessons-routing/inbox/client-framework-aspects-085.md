envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-15T17:35:49Z

# Pending 5-execute scope-creep warnings surface only at the merge gate

Component: plan-marshall:phase-6-finalize

## What happened

PR 998 ran the whole finalize pipeline with two pending `scope_creep_warning` Q-Gate findings filed during 5-execute (7 and 8 files outside the declared scope). Nothing in finalize listed them: the finalize entry query and the wait-region triage read the 6-finalize and pr-comment / sonar-issue stores only. The first sign was `pre_merge_gate merge` refusing with `blocking_findings_present` (qgate: 2) after every review step had closed, with the merge lock held and the PR already enqueued. The refusal is correct; the cost is the lateness.

## Suggested change

- Resolve (fix, or accept with a reason) pending Q-Gate findings of every phase at the start of finalize, not only those of 6-finalize.
- When the functional review already audits unrequested changes, point the scope-creep disposition at that verdict, so the acceptance is made once.

Source: TokenSheriff epic client-framework-aspects, plan session-module-core (PR cuioss/TokenSheriff#998), message session-module-core-002.md.
