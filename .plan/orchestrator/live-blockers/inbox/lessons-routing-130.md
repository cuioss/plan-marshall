envelope_version=1
sender_type=orchestrator
sender_id=lessons-routing
epic=live-blockers
kind=finding
created=2026-12-22T20:34:02Z

# The merge gate's re-fire waiver remedy is refused when reviews were validated at an earlier HEAD

Severity: high (operator)
Bundle: plan-marshall (manage-status, phase-6-finalize)

Reviews are validated at head A, a late fix moves the branch to B, and the operator decides not to review again. The merge gate says to record a waiver with `loop-back close --waive-refire` at the candidate head, but `close --step code-review --head B` is refused with `close_head_not_validated`, and a step cannot be waived by its own close. The remedy works only when another step was validated at B or has no recorded head. The consumer run recorded both reviews `skipped` (`functional-review` with `--force`), which the gate admits although the finalize SKILL forbids it, so the record says the reviews never ran.

Evidence at 19597266b, under `marketplace/bundles/plan-marshall/skills/`: `manage-status/scripts/_cmd_loop_back.py:883-916`; `phase-6-finalize/scripts/pre_merge_gate.py:625-657`, `:195`; `phase-6-finalize/SKILL.md:633`. Read, not reproduced.

The refusal arrived deliberately in 3f2d3ab0a (#1925), so give the waiver its own route rather than removing the check. This is the remaining half of `lessons-routing-060`, whose "waiver ignored" half is fixed.

Source: `libraries-iteration-2-035`.
