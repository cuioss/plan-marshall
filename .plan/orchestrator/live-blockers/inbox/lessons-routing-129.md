envelope_version=1
sender_type=orchestrator
sender_id=lessons-routing
epic=live-blockers
kind=finding
created=2026-12-22T20:34:01Z

# A finalize review step can be recorded `done` at a new HEAD without having run

Severity: high (operator; false green on in-plan review)
Bundle: plan-marshall (phase-6-finalize, manage-status)

In one consumer run simplify, security-audit, functional-review and code-review were marked `done` 1-2 seconds apart in three late correction cycles, with no dispatch, no `Executing step` line and no reason. Those cycles changed production code, which reached main with only the bot's review. The finalize rule forbids leaving a head-dependent verdict green for another HEAD, but no script enforces it for these steps: `mark-step-done` asks only for a SHA that resolves, accepts a re-stamp of `done` at a new head, and ties evidence for `pre-push-quality-gate` alone.

Evidence at 19597266b, under `marketplace/bundles/plan-marshall/skills/`: `phase-6-finalize/SKILL.md:618,633` (the rule, including "do NOT re-stamp") and `:848-855`; `manage-status/scripts/_cmd_mark_step.py:2022-2058`, `:2182`, `:2345-2380`. Read, not run.

Possible fix: require a sealed verdict for the claimed head before functional-review and code-review accept `done`.

Source: `libraries-iteration-2-114` (its cost half is not part of this filing).
