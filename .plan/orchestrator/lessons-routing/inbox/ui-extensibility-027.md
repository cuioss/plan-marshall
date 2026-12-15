envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-15T08:45:22Z

Source: `ui-extensibility` epic of Audit-Notary, lane message `plan-05-declared-catalogs-015.md` (plan lane `plan-05-declared-catalogs`), filed 2026-12-15T07:02:02Z; held there because the `wrong_store` guard refuses a plan-marshall component lesson in that repository's store. Component `plan-marshall:phase-6-finalize`, category `bug`.

## Candidate lesson: script-failure cluster plan-marshall:phase-6-finalize:verdict_currency

- Source: script-failure cluster from manage-logging signal-scan (marker class "[ERROR] ... script_failure")
- Run totals: 10 script_failure lines across 5 distinct notations

### What is known

The verdict-currency check returned non-zero at least once. It checks that a recorded verdict still matches the
current head. In this run the head moved after the reviews (fix commits 7d8a063 and f9691a6) and the merged head
had no CodeRabbit review (rate limit), so a stale-verdict answer is the likely cause. Related orchestrator
observation: the pre-push quality gate reads change-ledger kind=build rows and parse_row_scope treats the scope
"-Ppre-commit" as unreadable, so "verify -Ppre-commit" rows never count as a whole-tree gate; the run worked
around it by also running the whole-reactor verify. Not verified against the individual log line by this leaf.

### For classification

A stale verdict after a new push is the check working; the "-Ppre-commit" scope parsing, if confirmed, is a
tooling defect in parse_row_scope.
