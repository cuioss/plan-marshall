envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:37Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-03, plan-marshall plan plan-03-store-leftovers), inbox message plan-03-store-leftovers-043, created 2026-12-13T12:31:07Z.

# Candidate lesson: refine leaf read the orchestrator ledger with inline python3

- Source: plan-retrospective chat-history aspect (2-refine hand-back), plan plan-03-store-leftovers
- Component: plan-marshall:phase-2-refine and plan-marshall:plan-orchestrator

## Observation

The refine leaf reported a rule deviation: it read the epic's files under `.plan/orchestrator/` and `.plan/archived-orchestrators/` with the Read tool and with inline `python3` reads, because the request names them as its source and it found no `manage-*` script for them. It also used inline `python3` to read and search source and design files, which the project rule against file operations through Bash does not allow. Everything was read-only.

## Possible rule

Give a staged plan's refine step a documented read path for the epic material it is told to use (a `plan-orchestrator` read verb for a staged plan spec and its referenced ledger entries), or state in phase-2-refine that the Read tool is the sanctioned reader for those files, so leaves do not fall back to inline python3.
