envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:44Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-06, plan-marshall plan directory-leftovers), inbox message directory-leftovers-012, created 2026-12-14T12:09:14Z.

# A fix-task commit made in phase-5-execute got no kind=change ledger row

Source: work log of plan directory-leftovers, script-failure cluster `plan-marshall:manage-status:manage-status`, 2026-12-13T19:20:08Z, hash c79491, exit_code=1, failure_kind=script_internal_failure:

"1 of 12 worktree-branch commit(s) since diverging from main carry no kind=change ledger row ... a commit is owed its row by the writer that made it — the phase-5-execute Step 10a settlement for a deliverable commit ...: bff30f8a8836120b95bcf1177573438aed21d8be".

The commit: `bff30f8a fix(git-testing): keep automatic gc of the fixture repositories in the foreground` (2026-12-13 18:44 UTC). It is the commit of TASK-019, a fix task added at 18:35:43Z after the verification-feedback dispatch (temporary-repository cleanup failing with DirectoryNotEmptyException), not one of the planned deliverable tasks. The deliverable commits of the same phase (TASK-12, 14, 16, 18) were logged as per-deliverable commits and are not named.

Defect pattern: the ledger settlement is tied to deliverable commits (Step 10a); a commit made for a verification-feedback fix task took a path that did not append its kind=change row, and the gap surfaced only at the 5-execute -> 6-finalize transition check, where the transition failed once.

Suggested check: does the fix-task path in phase-5-execute (verification-feedback -> added TASK) run the Step 10a settlement for its own commit?

Component: plan-marshall:phase-5-execute (Step 10a, verification-feedback fix tasks), plan-marshall:manage-change-ledger.
