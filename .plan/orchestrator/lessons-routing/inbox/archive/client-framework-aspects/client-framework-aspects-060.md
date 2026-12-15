envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-10T07:37:29Z

component=plan-marshall:phase-4-plan
category=improvement

# A documentation module that declares no `module_testing` skills gets a Javadoc-only task planned with the persona's base skills, and the gap is a finding the plan resolves by hand

A documentation module that declares no `module_testing` skills gets a Javadoc-only task planned with the persona's base skills, and the gap is a finding the plan resolves by hand.

## What happened

In plan plan-13-final-finalize, the 4-plan phase recorded a warning (decision log 09b785, a Q-Gate finding 98c4df, resolution `taken_into_account`): module `documentation` has an undeclared-empty `skills_by_profile.module_testing`, and the persona resolver reported `module_status` unreadable for it. TASK-8, the Javadoc and comment corrections in Java files, was created with persona-derived skills only. The plan added `pm-dev-java:javadoc` and `pm-dev-java:java-core` to the task by hand and left the module's profile undeclared. The same routing put the production-file task under the `module_testing` profile beside a documentation implementation task, so `module_mapping_validator` flagged the pairing (inbox -012, accepted as intentional).

## Why it matters

A task that carries only the persona's base skills has none of the documentation or Java rules loaded unless someone notices the finding and adds them. The next Javadoc-only plan meets the same gap again.

## Rule

- Declare `skills_by_profile.module_testing` (or a profile for documentation-only work) for the `documentation` module in the project's architecture data, or route a Javadoc-only task to the module that owns the Java files, so the planner resolves skills instead of recording an unresolved finding.
- A plan that records an unresolved `skills_by_profile` finding checks the created task's skills before execute.

## Context

- Component: `plan-marshall:phase-4-plan` skill resolution and the project's module data (`manage-architecture`).
- Source: inbox message plan-13-final-finalize-010 of epic api-sheriff-seams, 2026-11-19. The orchestrator re-read decision-log entry 09b785 and the `module_mapping_validator` finding text of message -011/-012 in the same plan; whether the empty profile is a project-data gap or a resolver defect (the log says "undeclared-empty" and "module_status unreadable") was not read in the architecture data.

## Provenance

Routed 2026-12-10 from the TokenSheriff repository, epic `client-framework-aspects`. TokenSheriff lesson `2026-11-19-21-003` (created 2026-11-19, status active); removed there once this message is on main.
