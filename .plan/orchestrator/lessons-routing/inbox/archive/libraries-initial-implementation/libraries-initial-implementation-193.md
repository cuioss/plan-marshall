envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-12-06T22:28:44Z

Forwarded from git-document-repository, epic libraries-initial-implementation (plan docs-currency, PR 111), inbox messages docs-currency-003, docs-currency-004, docs-currency-005, docs-currency-006, docs-currency-007, docs-currency-008.

# Candidate lesson: functional-review rubric has no rule for an operator-sanctioned scope extension

Signal source: Q-Gate finding ebf71f (6-finalize, functional-review, unrequested_change at git-directory/doc/usage.adoc),
resolution accepted.

## Observation

At the round-2 review question the operator chose "Also fix the verified guide items" (decision log b9ec3e), so
commit 923253b edited three guides that PR 109 had added and that no outline deliverable declared. The functional
review then graded each of those edits as a blocking unrequested_change (verifier decision 4a1262: may_close=false,
"3 blocking unrequested-change findings (the three guides the operator chose to fix)"). The closing full round did the
same again (decision 8f240e: "blocking under the rubric, which has no rule for an operator-sanctioned scope
extension"), and the step could only close by accepting the findings on the operator decision (93bbdf), i.e. an
operator close.

## Candidate rule

The functional-review rubric (and its verifier) should read operator scope decisions recorded for the run and grade an
edit that stays inside a recorded operator-sanctioned scope extension as in-scope (or advisory), instead of blocking;
alternatively the scope decision should amend the outline deliverables so the edit is declared. Without that, every
later round re-grades the accepted items blocking and each closure needs the operator.

## Evidence

- Q-Gate findings ebf71f, 6fafd5, b49ad6 (round 2 delta) and ad2762, 794cd2, 534999 (closing full round), all accepted
  on the operator decision.
- Decision log b9ec3e, 4a1262, 8f240e, 93bbdf.

### Further record: unrequested_change 6fafd5 (git-timestamp/doc/extending.adoc)

Signal source: Q-Gate finding 6fafd5 (6-finalize, functional-review, round 2 delta), resolution accepted.

Commit 923253b edits a guide added by PR 109 that no outline deliverable declares; the edit agrees with the code; the
operator chose this scope extension on 2026-12-06. Graded blocking by the rubric, accepted on the operator decision.

### Further record: unrequested_change b49ad6 (git-timestamp/doc/usage.adoc)

Signal source: Q-Gate finding b49ad6 (6-finalize, functional-review, round 2 delta), resolution accepted.

Commit 923253b edits a guide added by PR 109 that no outline deliverable declares; the edit agrees with the code; the
operator chose this scope extension on 2026-12-06. Graded blocking by the rubric, accepted on the operator decision.

### Further record: unrequested_change ad2762 (git-directory/doc/usage.adoc)

Signal source: Q-Gate finding ad2762 (6-finalize, functional-review, closing full round), resolution accepted.

Edited by 923253b and 377f2d7 (the attach step and the subscription the application closes), a guide of
plan-34-module-docs the outline does not list. The closing full round re-graded this already-accepted, operator-chosen
edit blocking again (decision 8f240e); the step needed an operator close (93bbdf).

### Further record: unrequested_change 794cd2 (git-timestamp/doc/extending.adoc)

Signal source: Q-Gate finding 794cd2 (6-finalize, functional-review, closing full round), resolution accepted.

Edited by 923253b and 377f2d7 (registration of the configured instance and the limit of the duplicate-id refusal to
the selected id), a guide the outline does not list. The closing full round re-graded this already-accepted,
operator-chosen edit blocking again (decision 8f240e); the step needed an operator close (93bbdf).

### Further record: unrequested_change 534999 (git-timestamp/doc/usage.adoc)

Signal source: Q-Gate finding 534999 (6-finalize, functional-review, closing full round), resolution accepted.

Edited by 923253b, 7482407 and 377f2d7 (from takes the root of the configuration, and the select sentence), a guide
the outline does not list. The closing full round re-graded this already-accepted, operator-chosen edit blocking again
(decision 8f240e); the step needed an operator close (93bbdf).
