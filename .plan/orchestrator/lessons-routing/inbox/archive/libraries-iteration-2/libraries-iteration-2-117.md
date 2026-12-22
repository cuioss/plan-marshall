envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-17T13:51:37Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-21, plan-marshall plan binary-content-streaming), inbox message binary-content-streaming-003, created 2026-12-17T12:05:35Z.

# Recorded quality-gate run goes stale after each fix round

Component: plan-marshall:phase-6-finalize (functional-review evidence)

What happened: the recorded `verify -Ppre-commit` run in the PR-body notes predated three later fix commits (finding 4adcba, false_self_report). The verdict refused D7 because the carried-forward evidence cited runs up to 561bffb8 while the head was 4fc50641 (f576e1). Later a whole review round at 433a815a was discarded before the verifier, because no `verify -Ppre-commit` had run after the fix round.

Corrective rule: after every fix round (loop-back to phase 5), run the project's quality gate (`verify -Ppre-commit`, then `verify` again if it rewrote sources) at the new head, and record that run, before functional review starts. Never carry a quality-gate result forward across a commit.
