envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-10T07:37:19Z

# Candidate lesson: widening a sanitiser's replaced set makes every sibling Javadoc that lists that set stale

**Source:** plan sanitiser-hardening-and-json-escaping, phase 3-outline, Q-Gate finding 31224b (scope_criterion_validator under_coverage, taken_into_account).

**What happened:** Deliverable 1 widened the characters that `ErrorTextSanitizer` replaces or escapes (Unicode format characters and surrogates). It also updated the Javadoc in `JwkKey` and `JweDecryptor` that lists what the replacing `sanitize(String, char, int, String)` variant replaces. Other Javadocs that list the same set were left out of scope: `KeyProcessor#sanitize` (which says it uses "the same form JwkKey and JweDecryptor use"), `HttpJwksLoader#sanitizeFailure` and `TokenSignatureValidator#sanitize` in the validation module, plus `InsufficientScopeChallengeAttackDatabaseTest.isEscaped` in the client tests. After the widening, those Javadocs would have described a smaller set than the code actually handles. The finding was fixed in the outline by adding all four as Javadoc-only changes.

**Observation:** When a change widens or narrows the behaviour of a shared helper, the documentation surface is every comment that lists that behaviour, not only the comments on the callers already in scope. A text sweep for the listed terms (here "line separator", "control character", "bidi") finds them; scoping by caller does not.

**Candidate corrective action (for the orchestrator to classify):** For a change to a shared sanitiser or escaper contract, the outline's scope step should sweep comment and Javadoc text for the old list of characters and include every match, or record why a match is excluded.

## Provenance

Routed 2026-12-10 from the TokenSheriff repository, epic `client-framework-aspects`. Original message `sanitiser-hardening-and-json-escaping-003.md` (sender plan `sanitiser-hardening-and-json-escaping`, 2026-12-09T13:23:51Z).
