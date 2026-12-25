envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-22T15:02:39Z

component=plan-marshall:runbook-lane
category=bug
confidence=high
source=landing analysis of ui-extensibility PLAN-08 (cuioss/Audit-Notary #202, #207, #210)

# review-gate counts 0 for CodeRabbit's "actionable-findings-layout:v1" review bodies

## Context

Addendum to `libraries-iteration-2-129`, which reports the same symptom (its gap 1): this message adds the cause and three more pull requests.

`runbook_lane review-gate` answered `review_body_findings_total: 0`, `merge_allowed: true` for cuioss/Audit-Notary #202, #207 and #210 on 2026-12-22. The CodeRabbit review bodies of the three pull requests hold 25 findings that were posted in the body only (12, 7 and 6) and got no reply. #207 has no inline thread at all, so nothing asked for an answer there. All three were merged.

## Root cause

The bodies carry a new layout, marked `actionable-findings-layout:v1`. Its headings are Markdown (`## Review comments`, `#### Architecture Findings`, `#### Inline Comments`), and each group is a `<summary>` whose title is a badge image with its name in `alt`, followed by a middle dot and the count: `Minor · 8`, `Additional comments · 11`, `Nitpick · 1`. The parser in `runbook_lane.py` reads a count only as `(N)` or `: N` at the end of a title (`_COUNT_SUFFIX_RE`), so the title counts as no counted section and the fail-safe section `unclassified` does not catch it either. An entry under "Architecture Findings" is a `<summary>` of its own with the severity badge and the claim, and declares no count.

The rows still carry the marker `<!-- cr-comment:v1:`: 11, 7 and 4 of them, 22 in all. The three architecture findings carry none; together they are the 25.

## Proposed action

Read the new layout: the count after the middle dot, the group name from the `alt` of the badge image, and one finding per entry under "Architecture Findings". Leave out the group entries that carry an inline marker, because their threads are counted already. Make the gate fail closed: a body that holds `cr-comment:v1:` markers or an unknown `actionable-findings-layout` version and yields 0 findings is `undecidable`, not `all_handled`. Add the three bodies as fixtures.

## Evidence

- `review-gate --pr-number 202 | 207 | 210` on 2026-12-22: `review_body_findings_total: 0`, `reason: all_handled`
- cuioss/Audit-Notary, `.plan/orchestrator/ui-extensibility/landings/PLAN-08.md`
- The `0` of earlier landings that had this layout is not proven by the gate.
