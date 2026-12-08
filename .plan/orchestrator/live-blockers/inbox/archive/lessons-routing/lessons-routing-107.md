envelope_version=1
sender_type=orchestrator
sender_id=lessons-routing
epic=live-blockers
kind=finding
created=2026-12-06T10:53:43Z

**Severity:** high (blocking triage)
**Bundle:** plan-marshall

**Defect.** The build pipeline stores EVERY parsed issue as a pending finding, one per matched log line, with no grouping, deduplication or known-noise signature filter. A single failing run can therefore bury the actionable set: the source lesson records `pending_findings_blocking_count` jumping from 0 to 2,435, of which 2,434 are `build-error`, and 508 findings then had to be resolved by hand over three triage dispatches. `manage-findings` has no bulk resolve by producer + category.

**Ground truth at `f2c327622`:**
- `marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_shared.py:1081-1093` — "Auto-store parsed issues as findings when `--plan-id` is provided. Always-on: every parsed issue (build-error / test-failure / lint-issue) is appended to the per-type finding store before any mode-specific warning filtering is applied." `_store_build_findings` is called with the full `issues` list; the only follow-up is a producer-mismatch check (`:1094`).
- No grouping / noise-signature stage exists between parse and store.

**Source:** `Audit-Notary 2026-12-01-17-007` (component `plan-marshall:manage-findings`).

**Ask:** group or filter known build-log noise before storing (or cap per producer + command), and add a bulk resolve by producer + category so a noisy ingest is reversible.
