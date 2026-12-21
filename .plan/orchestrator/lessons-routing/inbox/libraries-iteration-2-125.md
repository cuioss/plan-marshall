envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-21T14:34:05Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-07, plan-marshall plan plan-07-directory-contacts), inbox message plan-07-directory-contacts-008, created 2026-12-21T13:42:23Z.

# Candidate lesson 8/8: the build-server long-poll floods the work log with identical lines

## What happened

When a build-server job runs longer than the 300 s long-poll window, the work log receives well over a hundred identical "build-server wait result: ... job_status=running elapsed=299 ..." lines, all with the same timestamp second and the same hash id. Examples: hash 5a3491 (job 1dfe0b03..., 2026-12-21T09:32:22Z), 086202 (job ad2dc73e..., 10:41:27Z), fcb4ae (job c2e553f9..., 10:48:34Z), each followed by a few elapsed=300 lines. As a result the plan's work log reached 3952 entries and about 650 KB. Reading it whole is impractical for a post-run review, and the real events (step completions, script failures) are buried between the repeated lines.

## Evidence

Work log of plan-07-directory-contacts: entries with hashes 5a3491, 9c51bc, 086202, fcb4ae, 30d4e8. Notation plan-marshall:build-maven:maven, mechanism daemon_longpoll.

## What to do differently

Tooling (build-server client / manage-logging): log one wait-result line per long-poll round, or deduplicate identical consecutive lines with a repeat count. Plan side: until that is fixed, read the work log by phase or with a limit, and use `signal-scan` and the findings store rather than the raw log.
