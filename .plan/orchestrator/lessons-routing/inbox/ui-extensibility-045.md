envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-15T12:57:56Z

Source: `ui-extensibility` epic of Audit-Notary, lane message `plan-16-samm-tailoring-concept-004.md` (plan lane `plan-16-samm-tailoring-concept`), filed 2026-12-15T12:17:25Z; held there because the `wrong_store` guard refuses a plan-marshall component lesson in that repository's store. Suggested component: the `halt answer` verb that records an operator answer to a leaf's prompt-required envelope.

## Candidate lesson: `halt answer` rejects a label that does not match the agent's recorded labels verbatim

**Signal source:** plan-16-samm-tailoring-concept, phase 6-finalize (operator prompts relayed from dispatched leaves, e.g. the two sonar-roundtrip acceptances). Reported by the main-context orchestrator; the plan logs record the chosen options ("Accept: no Sonar analysis for this docs-only head", "Accept the undecidable Sonar result for this head ...") but not the rejected attempt.
**Suggested component:** the `halt answer` verb that records an operator answer to a leaf's prompt-required envelope.

### What happened

The orchestrator relayed the operator's choice back through `halt answer`. The verb accepted the answer only when the label matched the label the agent had recorded, character for character; a paraphrased or shortened label was refused and the call had to be repeated with the exact text.

### Suggested rule

Either the prompt-required envelope carries a stable option id that `halt answer` takes (so the label is display text only), or the workflow doc states plainly that the answer must quote the recorded label verbatim and the refusal lists the accepted labels.
