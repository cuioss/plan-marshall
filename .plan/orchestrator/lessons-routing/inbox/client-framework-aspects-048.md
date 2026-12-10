envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-10T07:37:23Z

component=plan-marshall:phase-6-finalize
category=bug

# review_support validate refuses a .plan/ citation outside the plan's build-results tree with the message for a missing graded-head path

A finalize evidence check that refuses a citation names the rule that refused it; for a `.plan/` citation that rule is the plan's own `build-results` tree, not the graded head, so the refusal text must say so.

## What happened

In plan plan-11-final-residuals-sweep (PR #921) `review_support validate` refused a `.plan/` path cited as evidence with "does not exist at the graded head", although the file is git-tracked and present on disk. The candidate lesson read this as a wrong-root lookup and proposed resolving `.plan/` paths with `git cat-file -e {head}:{path}` like source paths. The orchestrator read the check at plugin 0.1.2133 and it is not a lookup defect:

- `missing_evidence` (`skills/phase-6-finalize/scripts/_review_support_validate.py:236`) deliberately exempts a `.plan/` citation from the graded-head rule and instead requires it to resolve under THIS plan's own `build-results` tree; `.plan/../src/x`, the `.plan/temp/*` scratch area and any tracked `.plan/` file outside that tree are reported missing by design.
- The caller (`_grade_criteria`, `:425`) turns every entry `missing_evidence` returns into the one message "evidence {raw} does not exist at the graded head", whichever rule refused it. A `.plan/` citation refused for scope therefore carries the text of a rule that was never applied to it.

## Why it matters

- The message sends the author to check the git tree, where the file is present, and the real cause (the citation sits outside `build-results`) stays hidden until the source is read.
- The proposed fix (resolve `.plan/` paths against the graded head) would admit the very paths the scope rule exists to refuse.

## Rule

- `missing_evidence` returns the reason with each refused entry (`not in the graded tree`, `outside this plan's build-results tree`, `traversal`), and `_grade_criteria` prints it, so the author sees which root was probed and which rule applied.
- The review workflow doc tells an author to cite plan-local evidence from the plan's `build-results` tree, or to cite the source path the evidence describes.

## Context

- Component: `plan-marshall:phase-6-finalize` (`review_support validate`).
- Source: inbox message plan-11-final-residuals-sweep-005 of epic api-sheriff-seams, 2026-11-18. The orchestrator read the two functions at plugin 0.1.2133; the lane's observation that the refused file was tracked and present, and which `.plan/` path it cited, were not re-run.

## Provenance

Routed 2026-12-10 from the TokenSheriff repository, epic `client-framework-aspects`. TokenSheriff lesson `2026-11-18-12-003` (created 2026-11-18, status active); removed there once this message is on main.
