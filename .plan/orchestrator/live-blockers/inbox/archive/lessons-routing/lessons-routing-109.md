envelope_version=1
sender_type=orchestrator
sender_id=lessons-routing
epic=live-blockers
kind=finding
created=2026-12-06T10:53:51Z

**Severity:** high (operator decision silently reversed, work redone)
**Bundle:** plan-marshall

**Defect.** A phase-5 execute/task leaf can re-open and revert a decision the operator already approved at outline, instead of handing back. No rule binds a leaf to an approved outline decision, and no guard detects the reversal; the cost is re-planned and re-executed work, and the decision log then contradicts the tree.

**Ground truth at `f2c327622`:**
- `marketplace/bundles/plan-marshall/skills/phase-5-execute/` — no binding-decision rule; a content search for `binding decision`, `operator-approved`, `approved decision` and `revert` returns only `standards/sync-with-main.md:164` (a merge/rebase note), not a decision-binding rule.
- `marketplace/bundles/plan-marshall/skills/execute-task/SKILL.md:185-190` forbids destructive `git checkout`/`git restore` of files, but says nothing about re-deciding an operator-approved outline decision.

**Observed instance:** the source lesson records a leaf reverting operator decision UA-002 (`decision.log` 2026-12-03T21:35:06Z).

**Source:** `Audit-Notary 2026-12-04-13-002` (component `plan-marshall:phase-5-execute`).

**Ask:** state that an operator-approved outline decision is binding through execute; a leaf that believes it is wrong must hand back with the disagreement, never re-decide or revert it, and a guard should flag the reversal.
