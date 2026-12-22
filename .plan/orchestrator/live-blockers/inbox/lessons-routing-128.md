envelope_version=1
sender_type=orchestrator
sender_id=lessons-routing
epic=live-blockers
kind=finding
created=2026-12-22T20:34:00Z

# `manage-tasks update --status done` bypasses the owed-verification hold and the reversal-verdict gate

Severity: high (operator; gate bypass)
Bundle: plan-marshall (manage-tasks, execute-task, ref-workflow-architecture)

`finalize-step` enforces the close rules: it holds an owed task open, refuses a close without a current reversal verdict, clears `verification_owed`, and writes the outcome lines. `update --status done` assigns the status directly and does none of that, yet two shipped documents tell the executor to close a task that way once verification passes. `execute-task/SKILL.md` contradicts itself: its contract says the closing `finalize-step` refuses without a verdict. The loop-exit guard counts owed tasks only among `in_progress` ones, so it does not notice.

Evidence at 19597266b, under `marketplace/bundles/plan-marshall/skills/`: `manage-tasks/scripts/_tasks_crud.py:776-785` (direct assignment); `execute-task/SKILL.md:177` against `:65-67`; `ref-workflow-architecture/standards/execute-task-skills.md:184-191`; `manage-tasks/scripts/_cmd_step.py:506-778` (what is skipped); `manage-tasks/scripts/_tasks_query.py:385-387`.

Observed: 9 of 41 tasks `done` still carrying `verification_owed: true` with no outcome tail; a second plan with a hand-set `done`. That `update` produced them is inferred. No slipped reversal was reported. Read, not run.

Fix surface: the two documents, plus refusing `--status done` in `update` or routing it through the same close helper.

Sources: `libraries-iteration-2-098`, `-126`.
