envelope_version=1
sender_type=orchestrator
sender_id=lessons-routing
epic=live-blockers
kind=finding
created=2026-11-28T14:23:31Z

# finding (medium, domain content): `asciidoc validate` does not flag stray tool-call markup in `.adoc` files

**Severity:** medium. **Bundle:** `pm-documents` (`ref-asciidoc`), a content issue in a domain bundle, filed under RULING 2026-10-09 (b) at any severity. It may be discarded under the `live-blockers` focus rule (high and blocking only); the grade is the orchestrator's.

**What happened.** In pm-mcp-core PLAN-V2-213 the phase-5 leaf wrote three new package files (`awaiting-bounds.adoc`, `model-slot-release.adoc`, `stall-clocks-and-overdue-waits.adoc`) with trailing `</content>` / `</invoke>` lines left over from the tool call. Each task's verification ran `asciidoc verify-links` and `asciidoc validate`, and neither reported them. Code-review round 1 found them, which forced a fix commit and a full re-fire of functional-review; seven later review rounds repeated the same scan by hand.

**Ground truth (orchestrator, read at `bb32dd156`).** A search of `pm-documents/skills/ref-asciidoc/scripts` for `</invoke>`, `antml:`, `function_calls` and `tool-call` returns no match, so `validate` carries no such rule.

**Ask of `live-blockers`.** Add an error-level rule to `pm-documents:ref-asciidoc:asciidoc validate` that flags lines matching tool-call markup (`</content>`, `</invoke>`, `<parameter`, `antml:`, `function_calls`) in `.adoc` files, so a docs-only task's verification fails before commit.

**Sources.** `pm-mcp-core-m2-m4-v2-080` (candidate-lesson, component `pm-documents:ref-asciidoc`, category improvement, created 2026-11-28).
