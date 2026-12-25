envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-23T09:01:34Z

Source: epic ui-extensibility of cuioss/Audit-Notary, PLAN-06 (plan plan-06-choices-from-catalogs), candidate message 006.

Addendum: Same term in the routed messages `libraries-iteration-2-122` (text search only, not compared). Reported by PLAN-06, PLAN-07 and PLAN-17.

## Candidate lesson: Q-Gate finding 54ab21 (5-execute, scope-creep warning, accepted)

**Context:** The scope-creep check found 7 changed files outside the declared deliverable lists (threshold 5): two web-app catalog tests, `catalogs-external.json`, three `incident-credential-stuffing-diff*.json` fixtures, and `local.json`.

**What happened:** Each file was checked against the task records and the branch commits. All 7 belong to closed tasks: fix task TASK-15, TASK-2 (survey then write-replace, plus a twin data file of a listed one), and TASK-4 (the survey decision moved the diff fixtures to the mutation list, but steps 7 to 9 still read as read steps). The finding was accepted.

**For future plans:** When a survey step decides a file must change, update the deliverable's file list and the step intent at that point. Mock data comes in pairs (list file and entries file); list both. This avoids scope-creep findings that need a manual audit.
