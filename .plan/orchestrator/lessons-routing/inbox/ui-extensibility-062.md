envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-19T18:11:48Z

## Candidate lesson: declare a conditionally edited file with its condition, not as write-replace

component: plan-marshall:phase-3-outline
category: improvement
confidence: high
source_aspects: artifact-consistency, manifest-decisions (rule M6), request-result-alignment

### Context

Deliverable 4 of plan-24-incident-report-leftovers declared `ReportPreview.svelte` and `AsciiDocView.svelte` as
`(write-replace)`, while its change text said to edit them only if the screenshot critique found a defect. The
critique found none in those two files (its two findings were in `RenderedHtml.svelte` and in a design decision),
so neither file changed. Three aspects then reported the same thing: artifact-consistency recall 85% with both
files missing, manifest rule M6 `declared_vs_realized_set` failed on 2 declared-but-unrealized paths, and
request-result-alignment graded D4 `partial` although D4 did everything it asked for.

### Root cause

The outline's intent vocabulary has no form for "edit only if a check finds a defect", so the author chose
`write-replace`.

### Proposed action

Give the outline a conditional intent (for example `(write-if-defect)`) or tell authors to declare such files
`(read)` with the condition in the change text, and let the coverage checks treat a conditional path as optional.

### Evidence

- artifact-consistency `affected_files_recall`: missing `AsciiDocView.svelte`, `ReportPreview.svelte`
- manifest-decisions: `declared_vs_realized_set,fail` with the same two culprits
- decision.log 09:49:27: `ReportPreview.svelte and AsciiDocView.svelte stay unchanged`
