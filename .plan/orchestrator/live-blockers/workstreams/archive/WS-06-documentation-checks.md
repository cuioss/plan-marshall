# WS-06: Documentation Checks

epic: live-blockers

> Charter document for one workstream — a coherent slice of the epic with its own goal
> and surface. Lives at `workstreams/WS-06-documentation-checks.md` and is tracked in the
> `workstreams[]` field of the epic header, `status.json`. See
> `persona-plan-orchestrator/standards/orchestration-model.md` for the tier contract.

## Charter

The checkers that the documentation skills run on demand must not report a clean result over input
they did not examine. This workstream owns the `pm-documents` link and reference checks: what the
checker reads, what it opens, and what it says it skipped. It closes when no documented reference
form and no scanned population reads as verified while it was never looked at.

## Scope

- In scope: `pm-documents:ref-asciidoc` `verify-links` and the documents that describe its result.
- Out of scope: the orchestrator, finalize and build surfaces (WS-01 to WS-05); the plan lifecycle's
  outline and Q-gate rules, which belong to the rewrite; a consumer repository's own tests.

## Plans

| Plan | Status | Notes |
|------|--------|-------|
| PLAN-LB-197-verify-links-unexamined-inputs | staged | image targets and skipped files are examined or named |

## Sequencing and Surface Notes

- No overlap with another workstream's staged plan: the surface is `pm-documents` and its tests.
