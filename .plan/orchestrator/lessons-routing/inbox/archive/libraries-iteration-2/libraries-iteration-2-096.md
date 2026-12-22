envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:42Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-04, plan-marshall plan forms-leftovers), inbox message forms-leftovers-042, created 2026-12-14T09:24:40Z.

# Treat a commit of the built tree as fresh in the build freshness check

- Source: plan-retrospective (finalize-step), plan forms-leftovers
- Component: plan-marshall:manage-change-ledger
- Category: improvement
- Confidence: high

## Context

In forms-leftovers a green whole-tree verify ran on uncommitted edits; committing those same edits made the freshness check report `stale` (`worktree_mutated`), and the phase could not move from 5-execute to 6-finalize until another whole-tree verify (about 6 min) ran over identical content. This happened at least four times across 5-execute and the finalize loop-backs.

## Root cause

Freshness keys on the worktree state including the commit step, not on the content tree the build actually tested, so a content-neutral commit invalidates the build.

## Proposed action

Record the git tree hash (`git write-tree` of the built content) on the build row and report `fresh` when the current HEAD tree hash equals it, so a commit of the built tree does not force a rebuild.

## Evidence

- aspect: chat_history_analysis - "The green verify ran on the documentation edits before they were committed. Committing changed the working-tree hash, and no build has been recorded against the new one. The commit holds the same file content that build tested."
- aspect: llm_to_script_opportunities - freshness re-verify after commit, 4 repetitions
