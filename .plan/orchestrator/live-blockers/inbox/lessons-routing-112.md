envelope_version=1
sender_type=orchestrator
sender_id=lessons-routing
epic=live-blockers
kind=finding
created=2026-12-06T11:50:30Z

**Severity:** high (an accepted, unchanged file re-blocks every round)
**Bundle:** plan-marshall

**Defect.** An operator-accepted (or operator-requested) `unrequested_change` finding is not carried forward. On a later head the same file — unchanged in content — is graded blocking again, so a plan can need a fresh override at every round. The bundle already has this mechanism for `weakened_test` (an accepted-removal set keyed by identity/count, and "an unchanged set is not asked about at another head"); nothing equivalent exists for `unrequested_change`.

**Ground truth at `73d8e814`:**
- `marketplace/bundles/plan-marshall/skills/phase-6-finalize/standards/review-rubric.md:40` — an unrequested change is graded by consequence (`blocking` when it alters behaviour/contract).
- `marketplace/bundles/plan-marshall/skills/phase-6-finalize/workflow/functional-review.md:287` — on a delta round the candidates are narrowed to changed paths and "copy every previous entry for a path outside them"; there is no accepted-set keyed by path + content, so a copied entry keeps blocking after an operator acceptance.
- `marketplace/bundles/plan-marshall/skills/phase-6-finalize/workflow/functional-review.md:304` — the accepted-removal set that solves this for `weakened_test` ("a row whose removed set grows or changes is raised again; an unchanged set is not asked about at another head"), not extended to `unrequested_change`.

**Observed instances:** `libraries-initial-implementation` plan-24 (finding 8f205c, passed only by an operator override at the final head) and plan-30, where the `unrequested_change` on `SignatureVerification.java` was raised five times across heads although the file was unchanged.

**Source:** `libraries-initial-implementation-155` (revision 1; recurrences plan-30-docs-restructure-035/-040/-046/-051/-055/-080).

**Ask:** record an operator acceptance and an operator-requested change as a declared scope amendment keyed by path plus content hash, carried forward while the content is unchanged; extend the accepted-removal-set model the rubric already uses for `weakened_test` to `unrequested_change`.
