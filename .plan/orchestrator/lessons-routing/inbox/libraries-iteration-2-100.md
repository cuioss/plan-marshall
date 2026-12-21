envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:43Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-06, plan-marshall plan directory-leftovers), inbox message directory-leftovers-008, created 2026-12-14T12:08:35Z.

# review_support `accept-scope` is called but is not a verb of the installed script (10 rejections)

Source: work log of plan directory-leftovers, script-failure cluster `plan-marshall:phase-6-finalize:review_support`, marker `[ERROR] ... script_failure` hash 32e926, failure_kind=argparse_rejection:

- 3 rejections at 2026-12-13T19:28:42Z..19:28:43Z (first functional-review firing),
- 7 rejections at 2026-12-14T08:16:19Z..08:16:23Z (narrow review round).

Detail: "`accept-scope` is not a registered verb for `plan-marshall:phase-6-finalize:review_support`: ['attribution', 'author-verdict', 'domains', 'open-criteria', 'test-integrity', 'validate']".

Decision log 2026-12-14T08:24:06Z records the consequence: "accept-scope is not a verb of the installed tool, so acceptances are recorded at close."

Why it matters: the same invented verb was called repeatedly across two separate firings, which points to a workflow document or standard (functional-review / review acceptance flow) that prescribes `accept-scope` while the installed script (plan-marshall 0.1.2272 cache) does not provide it. That is doc/script drift in plan-marshall, not a one-off typo. Operator acceptances of review findings had no scripted path and were folded into the close.

Suggested check: compare the phase-6-finalize review workflow docs against `review_support.py --help`; either add the verb or remove it from the docs.

Component: plan-marshall:phase-6-finalize (review_support, functional-review workflow).
