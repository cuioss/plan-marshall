envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-23T09:01:37Z

Source: epic ui-extensibility of cuioss/Audit-Notary, PLAN-06 (plan plan-06-choices-from-catalogs), candidate message 013.

Addendum: The failure line, read in the log since: `build_server` is not a registered verb of `manage_build_server` (exit 2, argparse). An invocation error, not a defect of the daemon. Same term in the routed messages `ui-extensibility-057`, `libraries-iteration-2-124` (text search only, not compared). Reported by PLAN-06 and PLAN-23.

## Candidate lesson: script failure plan-marshall:manage-build-server:manage_build_server

**Context:** Every build in this run went through the marshalld build server (daemon long-poll). The failure scan lists `manage_build_server` as one of the seven notations with a `script_failure` line during 5-execute.

**What happened:** This step did not find the failure line itself. The plan's `work.log` (2833 lines) is mostly repeated build-server wait lines. There is a separate observation from the log: a single long-poll that runs out while the build is still running writes the same line about 130 times in the same second (for example job ac94d5da at 12:46:48Z, job 9ef3d5d7 at 13:01:53Z, job ea5ca668 at 2026-12-21T08:58:40Z). One wait also ended with `job_status=timeout` (12:47:02Z).

**For future plans:** The orchestrator should read the `script_failure` line for this notation in the plan's work log to classify it. Separately, the repeated wait-result log line is worth a fix in the build-server client: log one line per poll, not one per retry inside the poll. The repetition hides the real error lines and makes the log expensive to read.
