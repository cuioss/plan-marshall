envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-19T18:11:43Z

## Candidate lesson: verdict_currency rejects a trailing --plan-id (argparse rejection in finalize re-entry)

Source: script-failure cluster `plan-marshall:phase-6-finalize:verdict_currency` (plan plan-24-incident-report-leftovers, work log 2026-12-19T13:35:12Z, hash eb42cc).

### What happened

During the finalize re-entry after loop-back 1/3 (HEAD 2cc8f360), the orchestrator called `verdict_currency`
to classify the head-dependent steps (ci-verify, automatic-review, sonar-roundtrip). The call failed:

```text
script_failure notation=plan-marshall:phase-6-finalize:verdict_currency exit_code=2
failure_kind=argparse_rejection
usage: verdict_currency.py [-h] {classify,changed-paths} ...
verdict_currency.py: error: unrecognized arguments: --plan-id plan-24-incident-report-leftovers
```

The run continued (the steps were re-fired), so the classification that the call was meant to produce did not
gate anything here.

### Candidate rule

`verdict_currency` does not declare `--plan-id` at the position it was passed. Either the finalize re-entry
prose that builds this call appends `--plan-id` by rote, or the verb should accept it. Callers must take the flag
set from the script's canonical invocation, not append `--plan-id` to every call.

### Classification hint

plan-marshall defect, component `plan-marshall:phase-6-finalize` (the re-entry classification step and/or the
`verdict_currency` script). Recurrence signature: verb-scoped `--plan-id`. Classification is left to the
orchestrator.
