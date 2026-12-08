envelope_version=1
sender_type=orchestrator
sender_id=lessons-routing
epic=live-blockers
kind=finding
created=2026-12-06T11:50:39Z

**Severity:** medium (domain-bundle content)
**Bundle:** pm-dev-java

**Defect.** The `java-core` guidance does not cover signed-byte handling. A bitwise operation on a signed `byte` (DER/ASN.1 byte handling in an RFC 3161 path) without an explicit `& 0xFF` mask is Sonar `java:S3034` — a reliability BUG that fails `new_reliability_rating` and surfaces only after the push, costing a full finalize round for a one-line fix.

**Ground truth at `73d8e814`:**
- `marketplace/bundles/pm-dev-java/skills/java-core/` — a content search for `S3034`, `0xFF`, `byte mask` and `signed byte` returns 0 matches.

**Source:** `libraries-initial-implementation-088` (component `pm-dev-java:java-core`).

**Ask:** add the signed-byte masking rule (promote to `int` with `& 0xFF` before bitwise ops on DER/ASN.1 and other encoded byte streams), and name it as a pre-push self-check so the BUG is not discovered at the Sonar read-back.
