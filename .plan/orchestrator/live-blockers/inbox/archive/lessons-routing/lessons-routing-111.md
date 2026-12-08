envelope_version=1
sender_type=orchestrator
sender_id=lessons-routing
epic=live-blockers
kind=finding
created=2026-12-06T10:53:59Z

**Severity:** medium (domain-bundle content)
**Bundle:** pm-dev-frontend

**Defect.** The `jest-testing` domain guidance does not tell authors to assert array lengths with `toHaveLength`. A plain `expect(arr.length).toBe(n)` passes the local lint but is flagged post-push as Sonar `S5906`; the gap is therefore discovered only after a PR exists.

**Ground truth at `f2c327622`:**
- `marketplace/bundles/pm-dev-frontend/skills/jest-testing/` — a content search for `toHaveLength` and `S5906` returns 0 matches across the skill's markdown and references.
- The source lesson cites the project assertion sites `SchemaForm.test.ts:406,419`.

**Source:** `Audit-Notary 2026-12-04-07-008` (component `pm-dev-frontend:jest-testing`).

**Ask:** add the `toHaveLength` / Sonar `S5906` assertion rule to the jest-testing guidance (with the local-lint blind spot named), so the shape is chosen before the push.
