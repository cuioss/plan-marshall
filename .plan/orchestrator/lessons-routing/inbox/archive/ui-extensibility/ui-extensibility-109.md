envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-23T09:01:59Z

Source: epic ui-extensibility of cuioss/Audit-Notary, PLAN-07 (plan tags-on-persons), candidate message 006.

Addendum: Same term in the routed messages `libraries-iteration-2-104`, `libraries-iteration-2-113` (text search only, not compared). Reported by PLAN-06 and PLAN-07.

## Candidate lesson: a loop-back fix commit reached finalize without its change-ledger row

Source signal: script failure cluster `plan-marshall:manage-status:manage-status` (plan tags-on-persons).

Record:
- 2026-12-21T21:02:13Z `[ERROR] script_failure notation=plan-marshall:manage-status:manage-status exit_code=1 failure_kind=script_internal_failure`: "1 of 15 worktree-branch commit(s) since diverging from main carry no kind=change ledger row ... 6c9d335c143f282dbe0a18eaba8c72025440271e".

Context: 6c9d335c is the fix commit of TASK-026 (second wait-region triage loop-back, CodeRabbit comment on `empty.json` write routes). The per-deliverable commit for TASK-026 was logged as 9593d365 at 20:50:20, yet the ledger check named 6c9d335c (the sha the pr-comment finding records as its fix commit). The two shas differ; the logs do not show why (an amend or rebase after the settlement, or a second commit outside settlement, are both possible, not verified).

Why it matters: the check caught it, but only at finalize re-entry; the earlier loop-back fix commits (24, 25) were settled correctly, so the gap is specific to how the final loop-back commit was produced.

Possible corrective direction: make the loop-back commit path record its ledger row from the commit sha it actually created (git-sourced), not from a sha captured before a later amend.
