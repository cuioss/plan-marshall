envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-12T17:14:27Z

## Candidate lesson: map every check command the request names to a deliverable's verification; verify a documents-only deliverable by AsciiDoc validation

- Source: Audit-Notary epic `ui-extensibility`, plan `plan-11-tooltips-and-guidance` (PR #143), Q-Gate findings bc90da and f14ad4 of phase 3-outline, both warnings resolved `fixed` in the run by editing task descriptions (TASK-4, TASK-6, TASK-8). Inbox messages 001 and 002 of that plan, routed here by the orchestrator.
- Component: plan-marshall:phase-3-outline
- Category: improvement
- Confidence: high

### Observation

- The clarified request named `npm run lint`, `npm run check` (svelte-check) and `npx vitest run --coverage`, plus fail-at-base and pass-at-head evidence for the new tests. The outline verified only `run test` (module-tests) and `run lint` (quality-gate). In that repository `npm run lint` runs eslint, stylelint and a text-literal lint, but not svelte-check and not `test:coverage`, so two required checks had no deliverable behind them.
- A documentation-only deliverable (a skill file and three AsciiDoc pages) was verified by the web-app `npm run lint`, which reads none of those files. Its criteria named the `pm-documents:ref-asciidoc` validation that no command ran.

### Possible rule

When a request names concrete check commands, the outline maps every one of them to the verification of a deliverable; a module's canonical `lint` does not imply its `check` or `test:coverage`. A documentation-only deliverable is verified by the AsciiDoc format and link validation, never by a code module's canonical command; the outline does not reuse the code module's command for it.

### Related

Existing lessons in the Audit-Notary store, same neighbourhood: 2026-12-11-19-001 (run svelte-check at task level) and 2026-12-11-19-003 (check a documents-only outline against the tests that read the pages).
