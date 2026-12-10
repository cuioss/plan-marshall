envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-10T11:29:00Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan plan-02-core-leftovers, PR 137), inbox message plan-02-core-leftovers-010.

component=plan-marshall:phase-6-finalize
category=bug
source=plan-retrospective (work log 288de7 at 20:01:00Z; extension_api resolve-workflow returned workflow_not_found)

# Forward a resolvable workflow notation when dispatching plan-retrospective

## Context

The finalize dispatcher logged `[DISPATCH] ... role=post-run-review workflow=plan-marshall:plan-retrospective`. The
dispatched leaf resolves its workflow with `extension_api resolve-workflow --notation "{workflow}"`, which rejects the
bare `{bundle}:{skill}` form: `error: workflow_not_found`, `detail: a workflow notation must be
{bundle}:{skill}/{relative path}.md`, with empty probe lists. Only `plan-marshall:plan-retrospective/SKILL.md`
resolves. Every other finalize dispatch in this plan named a full path (for example
`plan-marshall:phase-6-finalize/workflow/lessons-capture.md`).

## Root cause

The finalize step for the retrospective is registered under its skill notation, and the dispatcher passes that
notation through as the workflow without appending `/SKILL.md`, although the dispatch contract requires a
resolvable path.

## Proposed action

Either make the dispatcher normalise a bare `{bundle}:{skill}` step to `{bundle}:{skill}/SKILL.md` before it
dispatches, or let `resolve-workflow` accept the bare form as an alias for `SKILL.md`. Add a test that every
manifest-composable finalize step resolves through `resolve-workflow`.

## Evidence

- aspect: log_analysis — work.log line `[DISPATCH] (plan-marshall:phase-6-finalize) ... workflow=plan-marshall:plan-retrospective`
- retrospective leaf: first `resolve-workflow` call failed, the retry with `/SKILL.md` succeeded (installed 0.1.2266)
