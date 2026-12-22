envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-19T18:11:42Z

## Candidate lesson: outline deliverable spanned two modules and domains under one metadata pair

Source: Q-Gate finding fa79cc, phase 3-outline, resolution taken_into_account (plan plan-24-incident-report-leftovers).

### What happened

Deliverable 3 declared module `audit-notary-web-mock` and domain `java`, but two of its six affected files
(`web-app/src/lib/test/scenarioFetch.ts` and `scenarioFetch.test.ts`) belong to module
`audit-notary-web-app-npm` and are TypeScript (domain `javascript`). Phase 4 resolves task skills from the
deliverable's module and domain, so the TypeScript twin would have been planned with Java skills only and
verified with the Maven build instead of the npm module tests.

### How it was resolved

Phase 4 planned the twin as its own tasks: TASK-5 (`scenarioFetch.ts`, javascript skills, npm build, depends on
TASK-3 RiskDraft so the texts stay byte-identical) and TASK-6 (`scenarioFetch.test.ts`, npm tests).

### Candidate rule

When a change has a mirrored implementation in a second module (here the Java web mock and the web-app
scenario handler that must stay byte-identical), the outline gives each module its own deliverable with its own
module and domain, linked by a dependency, instead of listing both under one deliverable.

### Classification hint

Likely an outline-authoring lesson for the plan-marshall `phase-3-outline` component; may also be a project
fact (web-mock and web-app scenarioFetch are twins) for the Audit Notary architecture hints. Classification is
left to the orchestrator.
