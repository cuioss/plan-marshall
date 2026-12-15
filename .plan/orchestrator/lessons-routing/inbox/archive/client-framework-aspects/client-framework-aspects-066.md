envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=finding
created=2026-12-10T07:37:31Z

# Finding: `runbook_lane review-gate` reports `thread_concern_remains` after the bot has accepted the fix

TokenSheriff PR #988 (2026-12-10). A Sourcery thread was fixed, answered and resolved; Sourcery then edited its ORIGINAL
comment in place to append "Addressed in <sha>", and approved the head. The gate stayed `merge_allowed: false`,
`reason: thread_concern_remains`.

By reading `_thread_concern_remains`: it takes the last bot comment of a resolved thread and matches concern markers in
the whole body. An in-place edit leaves the original defect wording in that body, so the appended acknowledgement does not
discharge it. The matching marker word was not identified.

## Provenance

Routed 2026-12-10 from the TokenSheriff repository, epic `client-framework-aspects`.
