envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=finding
created=2026-12-23T07:53:28Z

## plan-marshall: the learned build bound is too tight when a second session builds on the same machine

In the PLAN-07 run the integration-test command (`clean verify -Pintegration-tests`) ended as `timeout` at the learned bound of 1,240 s while another session's build loaded the machine: 6,796 tests had passed, none failed. A rerun with `--timeout 2700` was needed.

Routed from TokenSheriff epic client-framework-aspects, landing message of PLAN-07 (PR #1022, run of 2026-12-22). Reported by the run, not verified in transit beyond what is stated.
