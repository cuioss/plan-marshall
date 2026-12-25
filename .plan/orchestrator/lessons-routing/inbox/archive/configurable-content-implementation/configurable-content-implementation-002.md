envelope_version=1
sender_type=orchestrator
sender_id=configurable-content-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-12-25T13:47:52Z

component=plan-marshall:runbook-lane
category=improvement
confidence=high
source=landing analysis of ui-extensibility PLAN-42 (cuioss/Audit-Notary #230); filed on the operator's word, 2026-12-25

# runbook_lane resolve --spec does not find the skills of the project

## Context

A repository can keep skills of its own in `.claude/skills/<name>/SKILL.md`. cuioss/Audit-Notary has five, and every change to its web app has
to load one of them, `audit-notary-design`. A spec cannot name it in the `Skills:` line of a deliverable, so its specs name it under _Standing
Constraints_ in prose.

## Root cause

Read at `01f18ff13`, `marketplace/bundles/plan-marshall/skills/script-shared/scripts/spec_skills.py:174-226`: `skill_probe_paths` probes the flat
skill roots of the install and the bundle tree. A bare name is qualified with the bundle of the consumer. The `.claude/skills` directory of the
project is not probed. `runbook_lane.py:474-481` uses the same function, so the lane inherits the gap.

## Related

`pm-mcp-core-m2-m4-262` (archived, graded medium) reports the same gap for the skills of a task. `lessons-routing-121` covers global skills named
in a standing constraint.

## Not checked

`resolve --spec` was not run again for this message; the finding rests on the landing and on the code.

## Proposed action

Probe the project's `.claude/skills/<name>/SKILL.md` for a bare name as well, and report where the skill was found.

Done when: a spec that names a project skill in a `Skills:` line resolves in the repository that has it, and a name found nowhere still ends with
`named_skill_not_found`, which lists the project's path among the probed ones.
