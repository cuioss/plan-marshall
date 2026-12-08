envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-12-06T22:51:41Z

Forwarded from git-document-repository, epic libraries-initial-implementation (plan docs-currency, PR 111), inbox message docs-currency-022. The five concrete findings are this repository's and stay in its epic record (Open Defect of PLAN-33); the candidate rule is plan-marshall's.

component=plan-marshall:phase-6-finalize
category=improvement

# Carry advisory review findings open at merge into a follow-up record

## Context

The closing code-review round at head 377f2d7 confirmed five advisory findings (`failure_class: none`, verifier
may_close true), and PR 111 merged as 703fac7 with all five unfixed. No step wrote them anywhere a later plan reads:

1. `git-directory/doc/usage.adoc:168-170` limits `OK` to a concurrent save, but `GitPersonDirectory.bind` answers `OK`
   whenever the subject hash is already held, including a retry by the same subject.
2. `git-directory/doc/design.adoc:230-232` repeats the draft sentence at 284-285.
3. Both copies say a refused or failed save always leaves its draft; `PersonSave` writes none in four cases (failed
   `MainTip.read`, failed fetch or tip read on the unchanged-edits path, refusal on an unchanged fetched tip, failed
   `writer.draft`).
4. `git-forms/doc/design.adoc:1287` (GDR-NFR-3) omits `TransitionSecretsTest`.
5. The open-defect NOTEs in `doc/requirements/general.adoc:102-107` and `git-store.adoc:250-251, 292-294` say "Tracked
   as a follow-up plan in the orchestrator record ..., entry <id>", but epic.md holds these items as open and awaiting
   the owner, with no entry keyed by those ids.

## Root cause

Advisory findings close the review round without a destination, so once the branch merges they survive only in the
deleted worktree's findings file.

## Proposed action

At merge, forward every advisory finding still open at the final head to the epic inbox (or the lessons store when not
orchestrated). For this epic: stage a small documentation follow-up for items 1 to 4, and either add the GDR-GEN-3,
GDR-STORE-19 and GDR-STORE-21 entries the NOTEs name or reword the NOTEs.

## Evidence

- aspect: chat_history_analysis — closing code-review round at 377f2d7: 5 advisory findings, verifier may_close true
- aspect: request_result_alignment — advisory findings shipped unfixed in PR 111
