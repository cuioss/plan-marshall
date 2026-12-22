envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:45Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-06, plan-marshall plan directory-leftovers), inbox message directory-leftovers-016, created 2026-12-14T12:13:44Z.

# finalize-step-simplify asks its leaf to hand the review to another agent, which a leaf cannot do

Source: plan-retrospective of directory-leftovers, session transcript, hand-back of the finalize-step-simplify leaf at head 225a95c1 (2026-12-14, before 07:06): "How it ran: the workflow's step 3 hands the review to another agent, which this agent cannot do, so I did the review myself."

Defect: the finalize-step-simplify workflow is dispatched as an execution-context leaf, and a leaf cannot dispatch a subagent (execution-context contract: "You are a leaf — no Task: dispatch"). Its step 3 still prescribes a hand-off to another agent. The leaf silently degraded to a self-review, which the step record does not show: the step was marked done with no note that the separate reviewer never ran. The same leaf also reviewed only the new commit plus part of the branch diff ("The rest of the tests and documentation was not re-read in this pass").

Why it matters: simplify fired 10 times in this plan. If its design relies on a second agent checking the edits, that check did not happen in at least this firing, and possibly in all of them.

Suggested check: compare the finalize-step-simplify workflow's step 3 with the leaf contract; either make the second review a return signal the main context dispatches, or drop it and say so. A leaf that cannot run a prescribed step should return that as a status, not mark the step done.

Component: plan-marshall:phase-6-finalize (finalize-step-simplify workflow), plan-marshall:execution-context.
