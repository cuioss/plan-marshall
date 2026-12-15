envelope_version=1
sender_type=orchestrator
sender_id=lessons-routing
epic=live-blockers
kind=finding
created=2026-12-15T15:14:19Z

**Severity:** high (operator ruling, borderline medium/high)
**Bundle:** plan-marshall (runbook-lane)

**Defect.** `runbook_lane review-gate` reports `merge_allowed: false`, `reason: thread_concern_remains` on a thread the bot itself has discharged by editing its ORIGINAL comment in place to append "Addressed in <sha>" (and approving the head). `_thread_concern_remains` matches the concern markers against the whole body of the last BOT comment of a resolved thread, and only a LATER bot comment is treated as the discharge — an in-place edit creates no later comment and leaves the original defect wording in the body. A false red on the merge gate.

**Ground truth at `4c796d0b8` (re-read by the orchestrator):**
- `marketplace/bundles/plan-marshall/skills/runbook-lane/scripts/runbook_lane.py:4614-4628` — `_thread_concern_remains`: last bot comment, lower-cased body, `any(marker in body for marker in _CONCERN_REMAINS_MARKERS)`; the docstring names "a later bot comment WITHOUT a marker" as the discharge.
- `runbook_lane.py:3157-3165` — the markers (`still applies`, `still present`, `still an issue`, `still unresolved`, `still not addressed`, `not addressed`, `remains unresolved`).
- Not identified: which marker matched in the original Sourcery comment; not reproduced. Reproduce against a resolved thread whose only bot comment was edited in place before the fix.

**Consumer evidence:** TokenSheriff PR #988 (2026-12-10): a Sourcery thread fixed, answered and resolved; Sourcery appended "Addressed in <sha>" to its original comment and approved; the gate stayed red.

**Source:** `client-framework-aspects-066` (kind finding). Message body in `lessons-routing/inbox/archive/client-framework-aspects/`.

**Ask:** treat an in-place bot edit that appends an acknowledgement (the comment's `updated_at` after the resolution, or an acknowledgement pattern in the appended text) as the discharge, or match markers only against text the bot wrote after the thread's last non-bot reply.
