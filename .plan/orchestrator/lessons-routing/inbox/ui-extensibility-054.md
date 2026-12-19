envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-19T18:11:43Z

## Candidate lesson: inventory-based "no other occurrence" sweep missed Svelte views and the message catalogue

Source: Q-Gate finding df10ce, phase 3-outline, resolution taken_into_account (plan plan-24-incident-report-leftovers).

### What happened

Deliverable 2 claimed that no other page calls the report preview English, based on an architecture-inventory
content sweep whose hits it listed (web-e2e/README.adoc, web-mock/README.adoc, tests). The inventory holds no
`.svelte` files (`architecture find '*.svelte'` returned 0; `ReportPreview.svelte` and `AsciiDocView.svelte` are
absent from it), and the search for `incidents.report.language` found only `catalogue.test.ts`, not the
server-side message catalogue that holds the `incidents.report.*` texts. Those are exactly the places a
user-facing sentence would live, so the success criterion rested on a sweep that never read them.

### How it was resolved

The TASK-2 description names the `.svelte` sources under `web-app/src` and the `incidents.report.*` catalogue
files (en and de) as direct Read checks and requires the task result to list any remaining sentence.

### Candidate rule

Before a deliverable states "no other place says X" from an `architecture search --content` sweep, check that
the inventory actually covers the file types where X would live. In this project the inventory does not walk
`.svelte` views or the message catalogue, so a negative claim about user-facing text must add a direct check of
those files and name the populations it covered.

### Classification hint

Either a project fact for Audit Notary (the architecture inventory omits `.svelte` and the catalogue, owed as an
architecture hint for the web-app module) or a plan-marshall improvement (the inventory's file-type coverage, or
the outline's negative-claim discipline). Classification is left to the orchestrator.
