envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:23Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-22, plan-marshall plan plan-22-domain-terms), inbox message plan-22-domain-terms-004, created 2026-12-11T08:26:29Z.

## `pr wait-for-comments` was moved to the background by the host

In `automatic-review` (2026-12-10T20:00:43Z) `ci pr wait-for-comments --timeout 180` was moved
to the background after 180 s although the Bash call carried a 240 s timeout. The output had to
be read after completion (`timed_out: true`, `new_count: 0`). A wait whose result the caller
needs should not be able to detach silently.
