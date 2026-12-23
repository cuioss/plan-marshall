envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-23T09:01:57Z

Source: epic ui-extensibility of cuioss/Audit-Notary, PLAN-07 (plan tags-on-persons), candidate message 003.

Addendum: Same term in the routed messages `libraries-iteration-2-022`, `libraries-iteration-2-118` (text search only, not compared). Reported by five plans of this epic: PLAN-06, PLAN-07, PLAN-17, PLAN-21, PLAN-23.

## Candidate lesson: invented manage-findings surface (`qgate add --line`, `qgate query`)

Source signal: script failure cluster `plan-marshall:manage-findings:manage-findings` (plan tags-on-persons).

Records:
- 4 x (2026-12-21 16:19:10 to 16:19:16, verification-feedback) `--line` is not declared for `manage-findings qgate add` (declared: component, detail, file-path, iteration, phase, plan-id, raw-input, raw-input-max-bytes, reopen, rule, severity, source, title, type). The test-failure findings carry a `file:line` in their text; the agent tried a `--line` flag, retried the same call four times, then folded the line into `--detail`.
- 1 x (18:36:49, after 5-execute completed) `query` is not a registered verb for `manage-findings qgate` (registered: add, clear, list, resolve, resolve-by-rule, resolve-evidenced).

What happened: the agent extrapolated plausible flags/verbs instead of the declared surface; the `--line` attempt repeated four times without consulting `--help`.

Possible corrective directions: a `--line` (or `--file-path path:line`) on `qgate add`, since test-failure findings naturally have a line; and a reminder in verification-feedback that `qgate list` (not `query`) is the read verb.
