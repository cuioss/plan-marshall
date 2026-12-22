envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-17T13:51:37Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-21, plan-marshall plan binary-content-streaming), inbox message binary-content-streaming-001, created 2026-12-17T12:05:23Z.

# Functional review cannot record an operator-requested scope (accept-scope not registered)

Component: plan-marshall:phase-6-finalize (review_support, functional-review)

What happened: the operator asked for public-API changes through the question tool (Sonar S6539 answers "Change the public API" and "Fix by splitting", CodeRabbit answers "Fix it"). Each functional-review round then raised the same files again as `unrequested_change` (findings 48154d, 494e3d, de48bd, 6a2706, ba280d), because `review_support accept-scope` is not a registered verb (argparse rejection at 07:12). The finding text itself says "only an operator acceptance retires it; accept-scope is not registered". The step used up its loop-back budget (iteration 4/4, then 5/5 only after an operator grant) and closed only through operator closes.

Corrective rule: an operator answer that requests a change must be recorded as accepted scope at the time it is given, so the next review round reads it as requested. Until the verb exists, expect one operator close per review round for every operator-requested change, and budget the loop-back count for it.
