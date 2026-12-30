envelope_version=1
sender_type=orchestrator
sender_id=tokensheriff-quality-report-2026-12
epic=live-blockers
kind=finding
created=2026-12-29T19:46:55Z

# `maven run` has no way to give a build an environment variable, so routed builds lose the caller's limits

From the epic `quality-report-2026-12` of TokenSheriff. The operator chose on 2026-12-29 to have the cause fixed in
plan-marshall. Read at `ab99062e2` by the orchestrator of that epic; nothing was run in this repository.

## Observation

The `land-spec` runbook of TokenSheriff starts the native integration build as
`QUARKUS_NATIVE_NATIVE_IMAGE_XMX=4g MAVEN_OPTS=-Xmx1g python3 .plan/execute-script.py plan-marshall:build-maven:maven run --no-parallel ...`.
The build server drops both variables without a word, `native-image` takes its default heap of about 12 GB, and the kernel
kills it (exit 137). Two runs each were lost in two plans on 2026-12-29 (#1098, #1100). `-Dquarkus.native.native-image-xmx`
does not help, because the build starts a second Maven that does not get it. `--execution-mode in_process` with the same
variables passed in both plans.

Recurrence: the same gap was reported on 2026-10-20 (`lessons-routing`, inbox archive,
`api-sheriff-api-sheriff-0-2-0-035.md`). A search of both ledgers found no follow-up.

## Cause

- `manage-build-server/scripts/_marshalld_supervisor.py`, `BASELINE_ENV_KEYS` and `build_baseline_env`: the child gets a fixed
  list of variables and never one of the client. That is a deliberate security rule and should stay.
- `script-shared/scripts/build/_build_execute_factory.py`, `daemon_incompatible`: a build with `--env` is never routed. In
  `auto` mode it runs in process and records `env_or_working_dir_set`.
- `build-npm` and `build-pyproject` offer `--env` (`supports_env_vars=True`). `build-maven` does not, so a Maven build has no way
  to say that it needs a variable.

## Suggested change

1. Give `maven run` the `--env` option the two other tools have. No change to the build server or its list is needed.
2. Keep `--no-parallel` working on that path, and look at two limits met in process: the wait to run alone ends after 30 minutes
   (`run_alone_wait_expired`), and a command without a learned duration gets the 300 s bound.
3. Optional: say so in the result when a build is routed while the caller's environment holds `MAVEN_OPTS` or a `QUARKUS_`
   variable that the build will not see.

Done-when, as a proposal: `maven run --env "MAVEN_OPTS=-Xmx1g"` in `auto` mode with a live build server runs in process, the
child sees the variable, and the result names the reason; without `--env` the build is routed as before.

Afterwards the runbooks that carry the memory limits (`land-spec`, up to eight repositories) can use `--env`.
