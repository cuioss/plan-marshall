envelope_version=1
sender_type=orchestrator
sender_id=lessons-routing
epic=live-blockers
kind=finding
created=2026-12-22T20:34:00Z
revision=1
amended=2026-12-25T14:36:31Z

# `manage-tasks update --status done` bypasses the owed-verification hold and the reversal-verdict gate

Severity: high (operator; gate bypass)
Bundle: plan-marshall (manage-tasks, execute-task, ref-workflow-architecture)

`finalize-step` enforces the close rules: it holds an owed task open, refuses a close without a current reversal verdict, clears `verification_owed`, and writes the outcome lines. `update --status done` assigns the status directly and does none of that, yet two shipped documents tell the executor to close a task that way once verification passes. `execute-task/SKILL.md` contradicts itself: its contract says the closing `finalize-step` refuses without a verdict. The loop-exit guard counts owed tasks only among `in_progress` ones, so it does not notice.

Evidence at 19597266b, under `marketplace/bundles/plan-marshall/skills/`: `manage-tasks/scripts/_tasks_crud.py:776-785` (direct assignment); `execute-task/SKILL.md:177` against `:65-67`; `ref-workflow-architecture/standards/execute-task-skills.md:184-191`; `manage-tasks/scripts/_cmd_step.py:506-778` (what is skipped); `manage-tasks/scripts/_tasks_query.py:385-387`.

Observed: 9 of 41 tasks `done` still carrying `verification_owed: true` with no outcome tail; a second plan with a hand-set `done`. That `update` produced them is inferred. No slipped reversal was reported. Read, not run.

Fix surface: the two documents, plus refusing `--status done` in `update` or routing it through the same close helper.

Sources: `libraries-iteration-2-098`, `-126`.

## Addition, 2026-12-25: the same hold is lost through the step order

In a third consumer plan two leaves closed a task before they had resolved the tier of its quality gate, so the close carried no `--verification-owed` and the hold could no longer be attached. One of them then chose not to hand the gate back, because it had passed at an earlier HEAD.

`execute-task/SKILL.md` at 01f18ff13 puts "Step: Mark Step Complete" (:111-126) before "Step: Run Verification" (:128). The flag depends on the live tier, and the only instruction to resolve it first stands in an earlier section (:89), tied to running the command rather than to closing the last step.

Requested in addition: resolve the tier before the task-closing `finalize-step`, and state that a pass at an earlier HEAD does not discharge an owed gate.

Source of the addition: `ui-extensibility-086`.
