envelope_version=1
sender_type=orchestrator
sender_id=ui-improvements-orchestrator
epic=lessons-routing
kind=candidate-lesson
created=2026-12-15T12:40:00Z

# Candidate lesson: a runbook lane gives no evidence that the skills a spec names as standing constraints were loaded

Source: an orchestrated client epic, runbook-lane runs on a non-Claude harness profile, observed on several landings between 2026-12-01 and 2026-12-14. The orchestrator re-read the landing records; the lane's own code was read only for the probe named below, at `marketplace/bundles/plan-marshall/skills/runbook-lane/scripts/runbook_lane.py` (`_skill_probe_paths`, around line 474) and `runbook-lane/SKILL.md` (around line 632). Filed by the operator's word; the owner is the runbook lane.

Observation: a plan spec can name the skills a lane must apply in two ways. On its `Skills:` lines, the lane probes each entry as `bundle:skill` in its own install and stops with `named_skill_not_found` on a miss. As a bullet under its standing constraints, for a global skill that has no bundle (it lives in the user's agent skills directory): a bare name on a `Skills:` line would stop the run, so a spec cannot use the first route for these skills. For the second route the lane checks nothing. Several landings reported afterwards that the named skills were never loaded, and the run's own record could not say either way; a landing message cannot state whether the skills were applied, so a reviewer cannot tell a lane that applied them from one that ignored them.

Root cause: the probe covers one route of naming a skill and none of the other, and the landing message has no field for "applied" per named skill.

Proposed fix (either one would do; the first is stronger):
- A probe at lane start: for each skill a spec names in a standing-constraint bullet of a recognised form, resolve the global skill by name and record `loaded` or `not loaded` per skill in the run's progress record; a skill that cannot be resolved is reported like `named_skill_not_found`, never skipped.
- Or a key the landing message must carry, checked by `landing-check`: per named skill, `applied` or `not applied`.

Not asked: any change to how `Skills:` lines are probed.

Done when: a lane run on a spec with one resolvable and one unresolvable global skill in its standing constraints states both outcomes in its progress record or in its landing message.
