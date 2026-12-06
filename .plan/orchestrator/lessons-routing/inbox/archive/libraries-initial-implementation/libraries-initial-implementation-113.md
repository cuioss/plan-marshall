envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-11-25T08:39:00Z
revision=1
amended=2026-12-01T13:21:24Z

Source: epic libraries-initial-implementation of cuioss/git-document-repository, plan plan-22-store-hardening (PR #76, merged 2026-11-25), inbox message plan-22-store-hardening-022.md, forwarded under the epic's standing routing rule.


Candidate lesson (retrospective: squash message cannot be set on the merge-queue path)

component=plan-marshall:phase-6-finalize
category=improvement
title=Give branch-cleanup a way to set the squash message on the merge queue

## Context

branch-cleanup landed PR #76 through the merge queue (squash). Its § Squash-message composition asks, on the queue path, to note the landing limitation in a PR comment and to set the repository's default merge-commit message through the `ci repo` surface. That surface has no verb for the message, so the leaf did neither half, and c22700ad carries the repository default squash message, which may include PR body text such as the CodeRabbit summary.

## Root cause

The workflow prescribes an action the CI abstraction does not expose.

## Proposed action

Add a `ci repo` verb for the default squash/merge message (or a per-PR merge-message input on the queue route), or rewrite the workflow section to the action that is actually available.

## Evidence

- aspect: chat_history_analysis - branch-cleanup hand-back "One documented step was not done ... That surface has no verb for setting the message"

## Recurrence (plan-15-directory-catalogs-persons-004)

The same limit recurred in the landing of PR #95 (plan-15-directory-catalogs-persons, merged through the merge queue as 3c953fb): the enqueue (`ci pr merge-queue`) takes no message and `ci repo` has no verb for the repository's merge-commit-message default, so the landed commit carries the platform default (PR title and description), not the prescribed title + summary + single-trailer shape. The run did not change the repository setting and recorded the limitation on the PR after the merge, because a comment before the merge re-triggered the review bot's summary edit (see the barrier lesson filed with it). Second landing in this epic with the same limit; the workflow still prescribes an action the CI abstraction does not expose.
