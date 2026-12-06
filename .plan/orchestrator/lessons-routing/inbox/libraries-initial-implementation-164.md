envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-12-01T13:21:29Z
revision=3
amended=2026-12-04T13:39:21Z

Source: epic libraries-initial-implementation of cuioss/git-document-repository, plan plan-15-directory-catalogs-persons (PR #95, merged 2026-12-01 as 3c953fb), inbox message plan-15-directory-catalogs-persons-005.md, forwarded under the epic's standing routing rule.

## Candidate lesson: the code-review loop-back ceiling is spent early, while later rounds still find documentation defects

**Observation.** In plan-15-directory-catalogs-persons the code-review step recorded `outcome=loop_back` three times (08:00Z, 08:21Z and 10:43Z), which is the loop-back ceiling of 3 for that step. The review kept running full rounds after that (a closing round at 11:58Z left ten advisories open at 14df6a0). The dispatcher reports that rounds up to round 5 still found documentation defects, among them false statements, and that these could then only be fixed as inline corrections outside the loop-back budget, with no fresh review round to verify them. Of this, the three loop_back records are verified in the decision log; the count of rounds and the false-statement characterisation are the dispatcher's report and were not re-derived here.

**Why it matters.** A false statement in documentation or in a Javadoc is a correctness defect for the reader, and the first review rounds concentrate on code. The budget is spent on code findings before documentation is read closely, so the late, cheaper-to-miss defects land after the budget is gone.

**Corrective action (for the orchestrator to weigh).** Either review documentation and Javadoc claims in the first full round (a dedicated pass that checks each statement against the code it describes), or let a loop-back that fixes only documentation draw from a separate, smaller budget. As long as neither exists, treat an inline correction after budget exhaustion as unreviewed and run the verifier over it.

**Evidence.** Decision log of plan-15-directory-catalogs-persons: record-step entries 579363, a44b73 and 095a0b (code-review loop_back, three of them), b815b6 (ten advisories left open at 14df6a0).

Related, filed earlier: 149 (re-fire cost); this one is about the loop-back ceiling of the code-review step.

## Recurrence (plan-16-directory-login-lifecycle-006)

The run used the code-review round grants up to the granted extension (four operator-granted rounds after the ceiling) and the triage budget to its limit (3 of 3), eleven Q-Gate review rounds in all, plus 20 review-bot findings remediated. One additional full review round cost about 1.5 hours and about 3M tokens. Most late rounds were spent on the edge cases of one hand-written scanner and on the regressions introduced by the previous fix batch. Candidate rule: treat a third consecutive round with a new blocking finding in the same component as a signal to redesign that component (a fail-closed shape) rather than to grant another round, and budget the per-round cost explicitly when deciding.

## Recurrence (plan-30-docs-restructure-079)

15 of 47 finalize Q-Gate findings targeted one hand-written reference check; code review fired 10 times (8 loop-backs, 3 operator-granted rounds), closed by override with 8 findings accepted, and finalize took 73% of 13.5M tokens (the plan's landing reports 144M as the total; the two figures are not reconciled). An open-ended parser check graded against a fail-open rubric makes review unbounded: the outline should declare the supported syntax subset as the contract, or the rubric should grade fail-open paths that no corpus document triggers below blocking.

## Correction (plan-30-docs-restructure-086, 2026-12-04)

The repository owner removed the checker this recurrence concerns, and every unit test that verified a document, as too unstable and costing more than they benefit; they must not be re-introduced. The proposal to declare a supported syntax subset as the checker's contract is void. What stands for plan-marshall: an outline or review rubric should not turn a documentation rule into a unit test; before a plan builds checking code it should compare it with the configured skills (here `pm-documents:ref-asciidoc` already verified the links) and raise the overlap; and reviews that keep finding new cases after two rounds should go to the operator as ship, cut or redesign.
