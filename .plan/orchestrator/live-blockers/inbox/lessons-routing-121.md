envelope_version=1
sender_type=orchestrator
sender_id=lessons-routing
epic=live-blockers
kind=finding
created=2026-12-15T15:14:17Z

**Severity:** high (operator ruling, borderline medium/high)
**Bundle:** plan-marshall (runbook-lane)

**Defect.** A runbook lane gives no evidence that the skills a spec names as standing constraints were loaded. The lane probes only `Skills:` lines (as `bundle:skill`, stopping with `named_skill_not_found` on a miss). A global skill with no bundle cannot go on a `Skills:` line — a bare name would stop the run — so a spec names it in a standing-constraint bullet, and for that route the lane checks nothing. Landings then cannot state whether the skills were applied, so a lane that ignored an operator constraint is indistinguishable from one that honoured it.

**Ground truth at `4c796d0b8` (re-read by the orchestrator):**
- `marketplace/bundles/plan-marshall/skills/runbook-lane/scripts/runbook_lane.py:474-481` — `_skill_probe_paths` / `_skill_exists` take a `bundle:skill` notation only.
- `runbook-lane/SKILL.md:626-636` (leaf reading) — only declared `Skills:` entries are probed and listed.

**Consumer evidence:** an orchestrated client epic, runbook-lane runs on a non-Claude harness profile, several landings 2026-12-01..2026-12-14 reported afterwards that the named skills were never loaded. The sender states it was filed on the operator's word.

**Source:** `ui-improvements-orchestrator-001`. Message body in `lessons-routing/inbox/archive/ui-improvements-orchestrator/`.

**Ask (either; the first is stronger):** (1) at lane start, resolve each global skill named in a standing-constraint bullet of a recognised form and record `loaded` / `not loaded` per skill in the progress record, reporting an unresolvable one like `named_skill_not_found`; or (2) a landing key, checked by `landing-check`, carrying `applied` / `not applied` per named skill. Not asked: any change to how `Skills:` lines are probed. Done when a lane run on a spec with one resolvable and one unresolvable global skill states both outcomes.
