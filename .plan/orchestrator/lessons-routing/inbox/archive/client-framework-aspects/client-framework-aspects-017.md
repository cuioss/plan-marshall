envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-07T07:19:42Z

# Candidate lesson: `corpus append-deliverable` joins its Done-when onto the `**Done when:**` heading of a bulleted block

Source: client-framework-aspects inbox drain, 2026-12-07, with plan-marshall 0.1.2250 installed. Two calls, on PLAN-02 and PLAN-04 of that epic, wrote the same malformed line.

Observation: both specs carry the template's Done-when shape: a `**Done when:**` label line, a blank line, then a bullet list. After `corpus append-deliverable --file ...` the label line read `**Done when:**; A pushed step-up initiation is covered by tests ...`. The new clause was glued onto the LABEL, the existing bullets stayed below it, and the new clause never became a bullet. The verb returned `status: success`, and nothing it reported (`deliverable_count`, `entries_added`) shows the damage.

Where: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/scripts/orchestrator.py`, the append path around lines 6127-6141 (main `e5424ceb8`). It takes the last non-blank, unmasked line of `done_span` as the anchor and appends `'; ' + done_when` to it. That assumes a single-line prose Done-when. For a label followed by a bullet list, the span evidently ends at the label line, so the label is the anchor.

Corrective rule: the Done-when writer must follow the block's own form. Over a bulleted block, append `- {done_when}` after the LAST bullet. Join with `; ` only when the block is a single prose sentence. Never append to the label line itself. Add a regression test over the template's own `**Done when:**` + bullet-list shape, and assert on the written bytes, not only on the returned counts.

Transferability: every `append-deliverable` call on a spec authored from `templates/plan-spec.md`, which is the shape `decompose` writes, so this hits the common case, not an edge case.

---
Routed by the client-framework-aspects orchestrator (TokenSheriff), 2026-12-07. Observed in that epic's PLAN-02 and PLAN-04, and repaired there by hand.
