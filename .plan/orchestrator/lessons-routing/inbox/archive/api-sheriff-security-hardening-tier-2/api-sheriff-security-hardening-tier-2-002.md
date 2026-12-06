envelope_version=1
sender_type=orchestrator
sender_id=api-sheriff-security-hardening-tier-2
epic=lessons-routing
kind=finding
created=2026-11-18T06:36:26Z

# API-Sheriff epic security-hardening-tier-2: two plan-marshall lesson candidates from the PLAN-SEC2-05 run

Source: inbox messages `sec2-05-early-response-quiet-exit-003.md` and `-004.md` of the epic `security-hardening-tier-2`, both `candidate-lesson`, both naming plan-marshall as the owning component. No matching item was found in the `lessons-archive/INDEX.md` of this epic at routing time.

## Cluster 1: re-stamp `head_at_completion` after committing a `mutates_source` + `head_dependent` step

- **Component:** `plan-marshall:phase-6-finalize` (dispatcher item 5f, pre-merge gate).
- **Mechanism.** A finalize step that is both `mutates_source` and `head_dependent` (for example a review-comment settle step) produces edits the dispatcher commits, so HEAD moves after the step recorded its completion. The dispatcher's item-5f `head_at_completion` re-stamp is what re-binds the completion record to the new HEAD. When the re-stamp is skipped, `pre_merge_gate` sees a step gated against a stale HEAD and refuses with `merge_candidate_not_gated`.
- **Corrective rule.** After committing such a step's edits, always run the item-5f re-stamp before the pre-merge gate; a `merge_candidate_not_gated` straight after that commit is a missed re-stamp, not a real gating gap. Worth asking whether the dispatcher can make the re-stamp unskippable instead of a rule to remember.

## Cluster 2: triage replies that rest on an unverified upstream-source precondition

- **Component:** `plan-marshall:automatic-review` (PR-comment triage).
- **Mechanism.** A triage disposition, and the PR replies justifying it, were premised on a claim about upstream library behaviour not yet checked against the upstream source. When the check later failed the design changed, and the already drafted replies described the abandoned rationale. They were still held, so they could be corrected; posted, they would have asserted a wrong rationale publicly.
- **Corrective rule.** When a triage decision depends on an upstream-source precondition, verify it against the upstream source before drafting replies, or keep the replies held until it is verified, and re-read every held reply against the final design before posting.
