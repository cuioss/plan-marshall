envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-17T13:51:38Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-21, plan-marshall plan binary-content-streaming), inbox message binary-content-streaming-007, created 2026-12-17T12:10:18Z.

# Point dispatched leaves to architecture search --content instead of git grep

Component: plan-marshall:execution-context (dispatched leaves doing content search)
Category: anti-pattern
Source: plan-retrospective of binary-content-streaming (not one of lessons-capture candidates 001-006)

## Context

At least four dispatched leaves in this plan ran a read-only content search through Bash against the no-grep rule, and each said so in its hand-back: the refine leaf used `find` to locate the JGit jar; two functional-review leaves ran `git grep` and a `python3 -I -c` scan of a test file for test names; one verifier ran `git grep`. Each cited that `Grep` was not granted to it. The searches were needed (call sites of `readBlob` / `instanceof Put`, test names), and the results were correct, but each one broke a hard rule and was reported as a protocol slip.

## Root cause

The leaves treat a missing `Grep` grant as a gap they have to work around. The execution-context envelope already names `architecture search --content --pattern P` as the first-class content search for a leaf, but the reviewing workflows (functional review, verifier) do not prompt for it at the point where a search is needed, so the leaf falls back to the shell.

## Proposed action

At the search-shaped steps of the functional-review and verifier workflows (and the refine research step), name `architecture search --content` (and `architecture find` for paths) as the tool to use, and state that a shell `grep` / `find` / `git grep` / ad-hoc `python -c` scan is not a fallback. Where the inventory cannot answer (a JAR, a path outside the inventory), the leaf returns the gap to the orchestrator.

## Evidence

- aspect: chat_history_analysis - four hand-backs self-report a read-only `git grep`, `find` or `python3 -I -c` scan with "Grep not available" as the reason
- aspect: llm_to_script_opportunities - the needed search already exists as `architecture search --content`; the gap is discovery, not a missing script
