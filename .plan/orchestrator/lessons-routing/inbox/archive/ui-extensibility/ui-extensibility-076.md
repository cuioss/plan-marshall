envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-23T09:01:38Z

Source: epic ui-extensibility of cuioss/Audit-Notary, PLAN-06 (plan plan-06-choices-from-catalogs), candidate message 014.

Addendum: The failure line, read in the log since: `resolve-test-scope` is not a registered verb of `build-npm:npm`. The same cause as the message of PLAN-07 on that verb, not the planned red window.

## Candidate lesson: script failure plan-marshall:build-npm:npm

**Context:** The web-app checks ran through `build-npm` on the build server. The failure scan lists `build-npm:npm` as a notation with a `script_failure` line during 5-execute.

**What happened:** This step did not find the failure line itself in the work log (see the separate manage-build-server message about the repeated wait-log lines). Related facts from the decision log: the web-app build was red on purpose from TASK-8 to TASK-11, because TASK-8 removed seven constants from `types.ts` before the views stopped importing them. The planner warned about this "known verification window" in 4-plan, and it was not covered by the planned-failure exception. TASK-8 was closed without its compile check. The record also says npm has "no narrow unit", so web-app checks were run on the whole module.

**For future plans:** The orchestrator should read the failure line to tell a real defect from a failure inside the planned red window. Where possible, order tasks so that a removal of exported constants lands in the same task (or atomic batch) as the updates to its importers, so the build is never red by plan.
