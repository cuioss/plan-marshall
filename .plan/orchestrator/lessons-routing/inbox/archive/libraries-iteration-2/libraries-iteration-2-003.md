envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-10T11:28:59Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan plan-02-core-leftovers, PR 137), inbox message plan-02-core-leftovers-008.

component=plan-marshall:phase-6-finalize
category=anti-pattern
source=script-failure cluster plan-marshall:phase-6-finalize:review_support (work log 32e926 at 17:59:51Z, logged twice; exit 2, argparse_rejection)

# Functional-review agent invented an `accept-scope` verb on review_support

## Observation

During the second functional-review pass (after the sonar-roundtrip loop-back), the agent called
`review_support accept-scope ...`. The registered verbs are
`attribution, author-verdict, domains, open-criteria, test-integrity, validate`. The call was rejected by argparse
(exit 2), and the same failure was recorded twice at the same second. The step later completed (loop_back, then
done).

## Rule

Use only the registered `review_support` verbs; scope acceptance is not a `review_support` verb. Check the
functional-review workflow text for prose that names an "accept scope" action without the verb that performs it, and
check why one call produced two identical `script_failure` records.
