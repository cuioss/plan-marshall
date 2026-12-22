envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-19T18:11:44Z

## Candidate lesson: build-maven script failure, plus build-server long-poll log flooding

Source: script-failure cluster `plan-marshall:build-maven:maven` (plan plan-24-incident-report-leftovers). The
signal scan counted it under the `[ERROR] ... script_failure` marker class (3 clusters in total, 0 `[FAILED]`,
0 no-progress reclassifications; boundary causes: 2 verification_handback, 1 budget_yield, 1
voluntary_checkpoint, 1 clean_exit_queue_empty).

### What is known

- The `[ERROR] ... script_failure notation=plan-marshall:build-maven:maven` line itself was not located: the
  plan work log has 1,667 entries (280 KB), this leaf has no content search over the plan log, and the part read
  (the last ~430 entries, phase 5 end through finalize) holds no maven error. The failing call is earlier in
  phase 5. Read it with `manage-logging read --plan-id plan-24-incident-report-leftovers --type work` and look
  for `script_failure notation=plan-marshall:build-maven:maven` to get the exit code and the failure kind.
- Every later maven build in the read part succeeded through the build server (`job_status=success`), and the
  run went on to merge PR #178.

### Related observation (same notation, worth a separate look)

While a build-server job is running, each long-poll return writes the same
`build-server wait result: job_id=... job_status=running elapsed=N eta=...` line about 60 to 120 times within one
second, with the same hash (examples: job 330d4005 at 13:01:54Z, job c9e212ca at 13:08:31Z, job 9699bb32 at
13:27:42Z). These duplicates make up most of the 280 KB work log and push the real `[ERROR]` lines out of view;
they made this very candidate harder to source.

### Candidate rule

The build-server wait loop logs one line per poll return, not one line per internal iteration, so the plan
work log stays readable and the script-failure lines can be found.

### Classification hint

plan-marshall improvement, component `plan-marshall:build-server-client` (or `plan-marshall:build-maven`) for
the log flooding; the maven failure itself needs its log line before it can be classified. Classification is
left to the orchestrator.
