envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-12T17:14:27Z

## Candidate lesson: manage-status transition exited 1 with an internal error at a loop-back re-entry auto-override

- Source: Audit-Notary epic `ui-extensibility`, plan `plan-11-tooltips-and-guidance` (PR #143), retrospective aspect script-failure-analysis; inbox message 020 of that plan, routed here by the orchestrator.
- Component: plan-marshall:manage-status
- Category: bug
- Confidence: medium (the cause was not read)

### Observation

The plan's `script-execution.log` held 12 script failures, 9 unique. Eight are the known class of invented or misplaced verbs and flags at a call site: `build-npm resolve-test-scope` (argparse, exit 2), `manage-status step-status` (argparse, exit 2), `manage-execution-manifest record-step` (a required flag missing, exit 2), `orchestrator inbox` (argparse, exit 2), and a `manage-build-server` notation whose third part was a subcommand instead of the script name `manage_build_server`, followed by a retry that passed `build_server` as a verb.

One is not of that class: `plan-marshall:manage-status:manage-status transition` exited 1 with a script-internal error at 2026-12-12T15:03:51Z. It coincides with the plan's third loop-back re-entry into 5-execute, where the run applied an automatic override (decision 39c8ab).

### Possible rule

Read that `transition` failure in the plan's script-execution log before the plan directory is archived. Decide whether the loop-back auto-override path calls `transition` in a state the script refuses, and either make the call valid or turn the refusal into a stated outcome instead of an internal error. The other eight failures need the call site checked against the script's canonical block, not a new rule.

### Related

Call-form class, already filed: invented `query` verb on manage-findings, `--plan-id` after the verb on architecture, and step docs that do not carry the accepted call form.
