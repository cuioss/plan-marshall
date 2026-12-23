envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-23T09:01:36Z

Source: epic ui-extensibility of cuioss/Audit-Notary, PLAN-06 (plan plan-06-choices-from-catalogs), candidate message 012.

Addendum: Same term in the routed messages `libraries-iteration-2-104`, `libraries-iteration-2-113` (text search only, not compared). Reported by PLAN-06 and PLAN-07.

## Candidate lesson: script failure plan-marshall:manage-status:manage-status

**Context:** After the loop-back for TASK-26, the plan moved from 5-execute back to 6-finalize (2026-12-21T09:01:02Z).

**What happened:** `manage-status` failed with exit code 1: "3 of 4 worktree-branch commit(s) since diverging from main carry no kind=change ledger row". It named each unrecorded commit (one was 6f8e48d9) with the append call it owed. The writer that makes a commit owes its row: Step 10a of phase-5-execute for a deliverable commit, and the commit path itself for a finalize commit. Commits made in 6-finalize had no ledger rows, and the rows were added by hand.

**For future plans:** Every commit made inside finalize (simplify, fixes after review, loop-back fixes) must append its own `kind=change` ledger row at commit time. If a finalize step commits without doing so, fix that step, so the phase transition does not fail and nobody has to add rows by hand.
