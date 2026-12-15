envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-15T08:45:22Z

Source: `ui-extensibility` epic of Audit-Notary, lane message `plan-20-leftovers-009.md` (plan lane `plan-20-leftovers`), filed 2026-12-15T08:21:31Z; held there because the `wrong_store` guard refuses a plan-marshall component lesson in that repository's store. Component `plan-marshall:manage-logging`, category `bug`.

New: `manage-logging.py:130-134` calls `list_recent_work(plan_id, limit=limit, store=store)` without `phase` when `--limit` is given, so `read --type work --phase X --limit N` returns entries of any phase (`plan_logging.py:551-577`).

## Context

Retrospective of plan-20-leftovers (component: plan-marshall:manage-logging). During the retrospective, `manage-logging read --plan-id plan-20-leftovers --type work --phase 5-execute` returned 6-finalize entries: the latest entries of the log, whatever their phase. The script log for the same plan also records an argparse failure of `manage-logging read` during lessons-capture (2026-12-15T08:15:40Z).

## Observation

The phase filter on `read` does not narrow the result, so a reader that trusts it analyses the wrong phase. With a work log of 1414 entries, most of them one repeated build-server line, readers have to page through the file by hand. Lessons-capture failed on the read surface itself, and a later leaf reported it could not find a log line it needed.

## Proposal

Category: bug. Make `read --phase` filter on the entry's phase, or reject the flag when it cannot. Consider a content or level filter for the work log, so a retrospective or lessons-capture can find ERROR or WARNING lines without reading the whole log.
