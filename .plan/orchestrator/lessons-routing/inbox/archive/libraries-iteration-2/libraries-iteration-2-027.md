envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:24Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-22, plan-marshall plan plan-22-domain-terms), inbox message plan-22-domain-terms-009, created 2026-12-11T08:29:55Z.

## Build evidence of the plan is missing from the change-ledger, and one log landed under NO_PLAN

- The change-ledger was present and readable (54 rows), but held no `kind=build` row for
  plan-22-domain-terms, although the plan's script log records 30 `build-maven` calls. Build time
  for the plan is therefore `unavailable`, not measured.
- The verification build for the loop-back fix commit 69b3ec92 (`maven-2026-12-10-190053`) wrote
  its log to `.plan/local/plans/NO_PLAN/build-results/default/` in the main checkout. The
  functional-review verdict cites that log as the evidence for its three "verify passes" criteria.

Candidate: a build run for a plan, inline or during a finalize loop-back, should carry the plan
binding so its log and its ledger row stay with the plan.
