envelope_version=1
sender_type=orchestrator
sender_id=lessons-routing
epic=live-blockers
kind=finding
created=2026-12-15T15:14:18Z

**Severity:** high (operator ruling, borderline medium/high)
**Bundle:** plan-marshall (plan-marshall execution workflow, manage-metrics)

**Defect.** The phase-5 no-progress guard reclassifies a `voluntary_checkpoint` as `error` when a leaf returns a legitimate `escalate_ask` (a pending operator question). Only `verification_handback` is its own, progress-neutral termination cause; a prompt-required return has no exemption, so a correct escalation is recorded as an error, counted as a script-failure cluster for `plan-marshall:phase-5-execute`, and fed to the lessons signal although nothing failed. This is the residue of `lessons-routing-059` (operator high; #1911 exempted `verification_handback` only).

**Ground truth at `4c796d0b8` (re-read by the orchestrator):**
- `marketplace/bundles/plan-marshall/skills/plan-marshall/workflow/execution.md:272-284` — the reclassification marker `reclassified voluntary_checkpoint as error` and the predicate (non-owed in-progress task, no completion, tokens > 50000); no `escalate_ask` / prompt-required carve-out.
- `marketplace/bundles/plan-marshall/skills/manage-metrics/scripts/manage-metrics.py:121-130` — `verification_handback` is the only prescribed-yield cause.

**Consumer evidence:** Audit-Notary `plan-02-choices-and-tags-concept` (PR #154), TASK-1 held at step 17/18 with three owner questions (decision 60a2a0), reclassified as error (decision 9a0b8a: in_progress=1, completed_delta=0, tokens=151023); the operator answered the questions. Same reclassification family, recorded here as further evidence: `ui-extensibility-037` (a finished docs-only task left in_progress beside a build hand-back) and `client-framework-aspects-055` (a task walking many PRs exhausted its envelope; checkpoint reclassified as error).

**Sources:** `ui-extensibility-008` (primary), `ui-extensibility-037`, `client-framework-aspects-055`. Message bodies in `lessons-routing/inbox/archive/{ui-extensibility,client-framework-aspects}/`.

**Ask:** exempt a return that carries a pending operator escalation (`escalate_ask` or any prompt-required envelope) from the no-progress reclassification, the same way `verification_handback` is exempt.
