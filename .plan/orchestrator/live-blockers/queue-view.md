<!-- GENERATED FILE — never hand-edit. Rendered from this epic's ledger (status.json, resume_anchor.md, queue/*.json) by `orchestrator regenerate-view --slug live-blockers`. On a merge conflict in this file, do not merge it by hand: merge the source files, run `orchestrator regenerate-view --slug live-blockers`, and `git add` the result. -->

# Queue view: Live Blockers

## START HERE

**Resume anchor**: RUNNING: PLAN-LB-197 verify-links-unexamined-inputs (runbook lane, WS-06), launched and running on the operator's word; its landing arrives in the inbox as rb-lb-197-verify-links-unexamined-inputs. STAGED: PLAN-LB-198 next-gates-fail-closed (runbook lane, WS-03): the three PLAN-LB-196 layer-3 majors (emit-state absent log, append-deliverable line separator, dependency reader heading). Next action on a fresh session: run resume, then wait for the 197 landing; when it arrives run analyze (drain), land, then next. cleanup ran 2026-12-05 with nothing to apply (epic.md 101 KB above the 80000 knob, condense is the operator's call). Still REPORTED, NOT STAGED (a fix plan only on the operator's word, one plan per surface): the 195 landing documents and profile-verb minors, the 189 mark-step-done majors, the 190 relocation-detector majors, all in Open Defects. The staged lessons-routing specs PLAN-LR-08 and PLAN-LR-09 are that epic's to launch.
**Phase**: orchestrating
**Archived**: 196 rows in queue/archive/, 196 files in plans/archive/ and 5 charters in workstreams/archive/
**Running**:
- PLAN-LB-197 (WS-06)
**Queue** (staged, in order):
1. PLAN-LB-198 (WS-03)

## Ordered Queue

| # | Plan | Workstream | Status | Surface (expected) | Lane |
|---|------|------------|--------|--------------------|------|
| 1 | PLAN-LB-197 | WS-06 | running | marketplace/bundles/pm-documents/skills/ref-asciidoc/SKILL.md; marketplace/bundles/pm-documents/skills/ref-asciidoc/scripts/_cmd_classify_links.py; marketplace/bundles/pm-documents/skills/ref-asciidoc/scripts/_cmd_stats.py; marketplace/bundles/pm-documents/skills/ref-asciidoc/scripts/_cmd_verify_links.py; marketplace/bundles/pm-documents/skills/ref-asciidoc/workflow/link-verification.md; marketplace/bundles/pm-documents/skills/ref-documentation/references/repository-documentation-guidebook.md; test/pm-documents/ref-asciidoc/fixtures/link-verify/; test/pm-documents/ref-asciidoc/test_asciidoc.py | runbook |
| 2 | PLAN-LB-198 | WS-03 | staged | marketplace/bundles/plan-marshall/skills/plan-orchestrator/SKILL.md; marketplace/bundles/plan-marshall/skills/plan-orchestrator/scripts/orchestrator.py; marketplace/bundles/plan-marshall/skills/plan-orchestrator/workflow/orchestrate.md; marketplace/bundles/plan-marshall/skills/script-shared/scripts/epic_spec_parser.py; test/plan-marshall/plan-orchestrator/test_orchestrator_append_deliverable.py; test/plan-marshall/plan-orchestrator/test_orchestrator_queue_view.py; test/plan-marshall/script-shared/test_epic_spec_parser.py | runbook |
