envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-15T08:45:22Z

Source: `ui-extensibility` epic of Audit-Notary, lane message `plan-05-declared-catalogs-019.md` (plan lane `plan-05-declared-catalogs`), filed 2026-12-15T07:06:54Z; held there because the `wrong_store` guard refuses a plan-marshall component lesson in that repository's store. Component `plan-marshall:phase-6-finalize`, category `bug`.

Related to the routed harness-backgrounding reports (`libraries-initial-implementation-196`, `client-framework-aspects-026`).

component=plan-marshall:phase-6-finalize
category=bug
confidence=high
source=plan-retrospective (chat-history-analysis)

# Emit the {skill}/SKILL.md workflow notation when dispatching finalize steps

## Context

The finalize dispatcher passed `workflow: plan-marshall:automatic-review` (no path part). `resolve-workflow` rejected it with `workflow_not_found`, and the leaf fell back to `plan-marshall:automatic-review/SKILL.md` on its own initiative. The retrospective dispatch for this same plan used the same bare form (`workflow: plan-marshall:plan-retrospective`).

## Root cause

The dispatcher builds the workflow field from the step's skill notation, while the execution-context contract requires a bundle-prefixed path (`{bundle}:{skill}/SKILL.md` or a `workflow/` or `standards/` file).

## Proposed action

Have the finalize dispatcher emit `{bundle}:{skill}/SKILL.md` for skill-backed steps, or make `resolve-workflow` accept a bare `{bundle}:{skill}` as the SKILL.md body. Leaves should not have to repair the notation.

## Evidence

- aspect: chat_history_analysis: automatic-review hand-back "workflow: plan-marshall:automatic-review has no path part, so resolve-workflow rejected it with workflow_not_found"
- this retrospective dispatch: "workflow: plan-marshall:plan-retrospective"
