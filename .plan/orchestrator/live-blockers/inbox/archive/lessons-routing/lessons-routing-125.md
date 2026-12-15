envelope_version=1
sender_type=orchestrator
sender_id=lessons-routing
epic=live-blockers
kind=finding
created=2026-12-15T15:14:21Z

**Severity:** low (domain-bundle content)
**Bundle:** pm-dev-java (junit-core / java-core)

**Defect.** Neither `junit-core` nor `java-core` states that javac translates `\uXXXX` sequences before lexing, including inside string literals. A test that asserts an EXPECTED escaped form (the six visible characters `​`) must write it with a doubled backslash (`"\\u200b"`) or build it from a code-point constant; a single backslash puts the raw invisible character back into the assertion and silently inverts the test. Distinct from `lessons-routing-080` (raw bidi characters in `cui-http-testing` attack literals).

**Ground truth at `4c796d0b8`:**
- No rule in `marketplace/bundles/pm-dev-java/skills/junit-core/` or `java-core/`; the only matches are a sanitizer example in `java-security` and `cui-http-testing` (leaf search, not re-read by the orchestrator). The 2026-11-16 sweep archived the same residue (TokenSheriff 2026-11-11-12-005, "junit-core / java-core have no equivalent") as covered by `-080`; this drain grades it separately because `-080` covers a different bundle and a different failure.

**Consumer evidence:** TokenSheriff plan `sanitiser-hardening-and-json-escaping` (outline Q-Gate 446ac6): the expected escapes of U+200B and U+FEFF were written as the raw characters; the second-order note names the Java literal rule. The plan-document half (write invisible characters as visible escapes in plan text) is plan-marshall authoring practice, graded low and not filed.

**Source:** `client-framework-aspects-043`. Message body in `lessons-routing/inbox/archive/client-framework-aspects/`.

**Ask:** add the rule to `junit-core` (test literals for escapes and invisible characters: doubled backslash or a code-point constant, never a single `\u`), with a pointer from `java-core`.
