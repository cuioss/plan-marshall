envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-10T07:37:22Z
revision=1
amended=2026-12-10T07:44:16Z

component=plan-marshall:phase-6-finalize
category=bug

# The finalize test-integrity check counts import static assertion lines, so an import rewrite reads as a weakened test

The finalize test-integrity check counts assertions with a pattern that also matches `import static ...Assertions.assertAll` lines, so an import rewrite reads as a weakened test; make the counter skip import lines, and until then carry an operator's acceptance across the two reviews and unchanged heads.

## What happened

In plan discovery-cache-verifier-hardening (PR #912), `CachingDiscoveryResolverTest::invalidDurations` got a `weakened_test` row from both the functional review and the code review, at every new head: five accepted rows in one plan, one cause. The check's pattern `\.assert[A-Z]\w*` (`ASSERTION_PATTERNS` in `skills/phase-6-finalize/scripts/_review_support_integrity.py`, plugin 0.1.2114) also matches `Assertions.assertAll` inside `import static` lines. main had seven explicit static assertion imports; an OpenRewrite wildcard-import rewrite left one. Re-count from the merge: assertion call sites (`assert[A-Z]\w*(` outside imports) 49 on main and 60 on the branch, lines matching the gate pattern 9 on main and 2 on the branch. The operator accepted the row by hand at each review round and each new head, because the acceptance does not carry from one review to its sibling or to an unchanged head.

## Why it matters

- The number of manual acceptances for one measurement artifact grows with reviews times heads.
- A row accepted that often stops being read: the one real weakening (a dropped row) would look like the same row.
- Any later plan that lets `-Ppre-commit` or OpenRewrite touch the imports of a test file meets it again.

## Rule

- The counter skips `import` lines, or counts only call sites. That removes the whole set.
- Fallback if the counter cannot change: an acceptance keyed on file, test method and evidence carries to the sibling review at the same head and to a later head whose evidence is unchanged (same explanation, call-site count not lower).
- Until then a plan that rewrites test imports expects this row and records the call-site counts for main and the branch in the acceptance.

## Recurrence

- In plan plan-11-final-residuals-sweep (PR #921) five `weakened_test` blocking findings (test splits, moves and parameterizations; the lane's verifiers confirmed no assertion was lost) were raised again at every HEAD advance, and the operator's close could not record the test identities it closed (the validator emitted `accepted_removals_warning`), so the close did not stick: four operator overrides for the same five findings. This is the fallback rule above asked a second time, with a different cause (split and move, not import rewrite): an accepted finding is keyed on a stable test identity (class and method, or a moved-file mapping), never on the HEAD it was graded at, and the close verb persists the identities it is given instead of warning. Source: inbox message plan-11-final-residuals-sweep-002 of epic api-sheriff-seams, 2026-11-18; the lane's count of overrides and the `accepted_removals_warning` were not re-run.

- Plan implement-plan-14-closing-sweep (PR #938): a third cause. About twenty tests were renamed, names only, and the test-integrity check read eleven of the renamed-test rows as lost assertions (a rename is scored as a deletion plus an addition); the operator closed both reviews by override at each of three heads (`c157a844`, `d21fb040`, `132e969d`) on the same rows, because the acceptance is not remembered across heads (the lane's account, not re-run). The orchestrator's three-layer leaf read the diff of the renamed files and found every hunk changing only a name (`@DisplayName`, a parameterized name or a method name) and no assertion line, so the rows are counter false positives; the orchestrator did not re-read each of the twenty files. Ask: match a renamed method (same body or the same assertion set under a new name) as a move, and key an accepted verdict on the lost-assertion set so a later head re-prompts only for a new loss. Source: inbox message implement-plan-14-closing-sweep-004 and the landing message's residue of epic api-sheriff-seams, 2026-11-20.


- Plan plan-15-final-fix-sweep (PR #940): a fourth cause, the same rename scored as a loss. Deliverable 3 renamed test methods in about 49 files and moved two classes by `git mv`, with no assertion changed; the functional review's `weakened_test` check, which keys assertions by method and class name, filed one `error` finding per renamed name (19 rows: 17 required renames, one deliberate inversion of the checked-cause test, one merge of a runtime-failure test into the parameterised test), the two class moves reading "gone from every file the branch carries", and the operator accepted all 19 in one decision (`2026-11-21T08:31:22Z`, the lane's account). The orchestrator counted the changed assertion lines of the squash diff (`git diff -M -U0 5e1fb2f6 a433e990`, 51 changed test files): only seven files carry any, and those are the files a deliverable owns or the operator's probe decision touched (`RawHttpServerTest`, `BackChannelClientExchangeFailureTest`, `BackChannelHttpExchangeFailureMappingTest`, `BackChannelHttpExchangeTest`, `BackChannelHttpBodyPhaseTest`, `JwksParserConfigBootTest`, `BearerScopeValidationVetoedPackageBuildStepTest`), so the renamed files changed names only (the PR body's per-file counts, 465 files and 43 to 43 and 23 to 23 for the two moved classes, are the lane's and were not re-run). The ask is the same: compare per-file totals or use git rename detection (`-M`) so a pure rename is not a removal. Source: inbox message plan-15-final-fix-sweep-001 of epic api-sheriff-seams, 2026-11-21.

- Plan plan-16-statements-and-fixture-residuals (PR #945): the tenth plan, with two more causes. (1) A removal the outline approved on purpose: a checked-cause case of `BackChannelHttpExchangeTest` was removed as an exact duplicate of `BackChannelHttpExchangeFailureMappingTest`'s row, and the functional review still filed `weakened_test` (4 assertions gone; finding `eb4197`), so the operator was asked to accept a removal already approved at the outline. (2) A class rename (`JwtTokenTamperingUtilReproductionTest` to `JwtTokenTamperingUtilDecodedSignatureTest`, R089) read as 2 assertions gone under the old `class::function` identity (`e2c1cb`); the orchestrator's `git diff -M -U0` over the validation test tree shows no changed assertion line. A third form: the code review re-raised both at the same head, minutes after the functional review's acceptance (`101529`, `3620ab`), and each was closed by pointing at the other review's acceptance, so one removal costs two findings and two loop-back rounds. The asks add two: carry an outline-time approval of a removal into the audit, and let the code review read an acceptance already recorded at the head. Source: inbox messages plan-16-statements-and-fixture-residuals-001 to -004 of epic api-sheriff-seams, 2026-11-22 (the lane's account of the findings; the squash diff read by the orchestrator).

## Context

- Component: `plan-marshall:phase-6-finalize` (`review_support`, `_review_support_integrity.py`); a recurrence class of the carry-forward ask in the PLAN-07 drain (split-without-rename `weakened_test` rows), with a different cause.
- Source: inbox messages discovery-cache-verifier-hardening-001 to -005 of epic api-sheriff-seams, 2026-11-16. The orchestrator re-read the pattern at the plugin path above and re-counted both numbers from the merge (49 to 60 call sites, 9 to 2 gate-pattern lines). The lane's "55 at an earlier head" was not re-checked.

## Provenance

Routed 2026-12-10 from the TokenSheriff repository, epic `client-framework-aspects`. TokenSheriff lesson `2026-11-17-06-001` (created 2026-11-17, status active); removed there once this message is on main.
Possibly related, for dedup: client-framework-aspects-022 (test-integrity); recurred on plan sanitiser-hardening-and-json-escaping (a test-class rename).

## Review note

Sourcery on PR #2127: the fallback rule above is too weak as written. An equal call-site count does not prove an equal test, because a test body can change its assertion semantics. Carry an acceptance forward only while the accepted lost-assertion evidence is unchanged, and require a new review when the test body changes.
