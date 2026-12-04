envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-11-30T21:30:50Z
revision=1
amended=2026-12-01T09:09:14Z

# Candidate lesson (improvement): give leaves a sanctioned line-locate path when `Grep` is denied

Component: `plan-marshall:execution-context`.
Source: libraries-initial-implementation, plan-25-git-store-pinned-release-007 (plan retrospective, confidence high).

## What happened

The harness denied `Grep` to the dispatched leaves of the run. Three leaves needed the line numbers of a symbol or a heading inside a file they already knew. One execute envelope ran an inline `python3 -I` line filter through Bash, code review ran one Bash `grep`; both break the no-Bash-search rule. Functional review cited line numbers taken from diff hunk positions and called them approximate.

## Root cause

The documented fallback for a missing `Grep` is `architecture search --content` (which files contain X) plus `Read`. Neither returns the line positions of a pattern inside one known file. Without a line-locate path a leaf pages through the whole file with `Read` or breaks the rule.

## Candidate rule

Add a read-only verb that returns the line numbers of a pattern inside one named file (for example on the architecture or tools-file-ops surface) and name it in the "Runtime tool availability" section of the execution-context agent as the fallback for in-file search. Until it exists, state explicitly that the fallback is paged `Read` and that a Bash `grep` or `python` filter is never acceptable, even for one call.

## Recurrence (plan-29-forms-hardening-2-014)

The harness denied `Grep` to dispatched leaves again. Three leaves reported it in their hand-backs: the second refine pass ran one `grep` through Bash to list the headings of `request.md`, and the round-2 code review ran two plain `grep` calls through Bash before switching to `architecture search --content`. The leaf learns of the denial only when a call fails, and its first reflex is the shell `grep`. Addition to the candidate rule: state the denial up front, where a leaf reads it before its first search (the execution-context Step 2 load or a one-line reminder in the dispatch prompt: "Grep/Glob may be denied; search with `architecture search --content` / `architecture find`, and `Read` inside a known file"), and optionally let the Bash-blocking hook return that hint in its refusal message.
