envelope_version=1
sender_type=orchestrator
sender_id=lessons-routing
epic=live-blockers
kind=finding
created=2026-12-25T14:36:43Z

# The build-verdict tie cannot read a quality gate that carries a Maven profile

Severity: high (operator)
Bundle: plan-marshall (manage-tasks, manage-status)

In a Maven project whose quality gate is `verify -Ppre-commit`, `mark-step-done` refuses `pre-push-quality-gate` with `build_verdict_no_gate_arm` although the gate ran green on the current head. The operator has to record an override, or the plan pays for one more plain whole-tree `verify`. Three plans of one consumer hit it; earlier drains recorded four more reports and archived them as medium.

`parse_row_scope` returns `None` for every row with a flag that is neither scope-bearing nor known as neutral, and `-P...` is neither. `_build_row_arm` then has no arm, so no row counts as a gate row. The same file already has a reader that keeps the arm and records the profile, `_build_row_arm_signature`, and its docstring names this very command, but the gate-row selection does not use it.

Evidence at 01f18ff13, under `marketplace/bundles/plan-marshall/skills/`:

- `manage-tasks/scripts/_freshness_crosscheck.py:850-854` (unknown flag returns `None`), `:406-420` (the two flag tables).
- `manage-status/scripts/_cmd_mark_step.py:593-604` (`_build_row_arm`), `:1015-1028` (the refusal), `:625-721` (`_build_row_arm_signature`), `:731-772` (whole-tree claim that already allows `-P`).

Read, not run.

Constraint: the refusal is deliberate for flags that may narrow a run, such as `-Dtest=...` or `-pl`. Do not make every `-P` or `-D` neutral. Two routes keep the gate closed: read the row's recorded canonical (`--canonical quality-gate`), or accept a profile only when the row equals the command the architecture resolves for the gate.

Done when: a green whole-tree `verify -Ppre-commit` row on the current tree satisfies the tie, and a row with `-Dtest=...` still does not.

Sources: `ui-extensibility-079`, `-094`, `-100`. Earlier reports: `ui-extensibility-003`, `-027`, `-043`, Audit-Notary lesson `2026-12-06-22-001`.
