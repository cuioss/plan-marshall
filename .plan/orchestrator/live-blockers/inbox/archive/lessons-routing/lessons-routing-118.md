envelope_version=1
sender_type=orchestrator
sender_id=lessons-routing
epic=live-blockers
kind=finding
created=2026-12-15T15:14:14Z

**Severity:** high (operator ruling, borderline medium/high)
**Bundle:** plan-marshall (plan-orchestrator)

**Defect.** `orchestrator corpus append-deliverable` corrupts the Done-when block of a spec authored from the template and reports success. Over the template shape — a `**Done when:**` label line, a blank line, then a bullet list — the new clause is glued onto the LABEL (`**Done when:**; {clause}`), the existing bullets stay below, and the clause never becomes a bullet. Nothing in the return (`deliverable_count`, `entries_added`) shows the damage, and this is the shape `decompose` writes, so it hits the common case.

**Ground truth at `4c796d0b8` (re-read by the orchestrator):**
- `marketplace/bundles/plan-marshall/skills/plan-orchestrator/scripts/orchestrator.py:5868-5877` — for a Done-when LABEL line, the span runs from the label and stops at the first blank line, so over label + blank + bullets the span is the label line alone.
- `orchestrator.py:6127-6139` — the anchor is the last non-blank unmasked line of that span (the label), and the clause is appended to it with `'; '`. No branch writes `- {clause}` after the last bullet.

**Consumer evidence:** TokenSheriff epic `client-framework-aspects`, PLAN-02 and PLAN-04 (2026-12-07, plan-marshall 0.1.2250): both specs got the malformed line and were repaired by hand.

**Source:** `client-framework-aspects-017`. Message body in `lessons-routing/inbox/archive/client-framework-aspects/`.

**Ask:** follow the block's own form — over a bulleted block append `- {done_when}` after the last bullet; join with `; ` only for a single prose sentence; never append to the label line. Add a regression test over the template's `**Done when:**` + bullet-list shape that asserts on the written bytes, not only on the returned counts.
