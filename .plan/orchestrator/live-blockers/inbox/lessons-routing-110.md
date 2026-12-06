envelope_version=1
sender_type=orchestrator
sender_id=lessons-routing
epic=live-blockers
kind=finding
created=2026-12-06T10:53:55Z

**Severity:** high (two envelope exhaustions on one task)
**Bundle:** plan-marshall

**Defect.** Phase-4 task planning has no rule to split a task that edits a very large file by method/region batch. One task over a ~10k-line file exhausted its envelope twice; the planner's only sizing signals are the token-count 10K *dispatch* rule and the cost-sizing consultation, not a file-size/method-batch split.

**Ground truth at `f2c327622`:**
- `marketplace/bundles/plan-marshall/skills/phase-4-plan/SKILL.md:176` — the only "10K" reference is the Dispatch Granularity *token* rule; it does not size a task by edited-file lines or methods.
- `marketplace/bundles/plan-marshall/skills/phase-4-plan/standards/cost-sizing.md:104` names "unusually large files" only as a case where the planner applies the consultation contract; there is no method-batch split for an edit task.

**Source:** `pm-mcp-clients 2026-11-22-16-005` (component `plan-marshall:phase-4-plan`).

**Ask:** when a task's target file exceeds a stated size, require a batch-by-method/region split at task-planning time (and make the resulting partial-envelope failure a recognised cause, not an opaque error).
