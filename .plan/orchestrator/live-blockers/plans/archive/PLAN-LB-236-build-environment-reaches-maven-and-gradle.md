# PLAN-LB-236: A Maven or Gradle build gets the environment variables its caller sets

epic: live-blockers
workstream: WS-02

> Staged plan spec — one shippable unit of work, ready for runbook-lane hand-off.
> Queued as `queue/PLAN-LB-236.json` in the epic ledger. The orchestrator EMITS the command below; it never launches
> the plan inline. This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.

## Objective

A caller that starts a Maven build with `MAVEN_OPTS=-Xmx1g` or `QUARKUS_NATIVE_NATIVE_IMAGE_XMX=4g` in front of the command loses
both without a word as soon as the build server takes the build. The server gives a build a fixed list of variables and never one
of the client; that is a security rule and stays. `native-image` then takes its default heap, and the kernel kills the build. Two
runs each were lost that way in two plans of TokenSheriff.

npm and Python builds have the option `--env` for this: such a build is not given to the server and runs in process with the
variables. Maven and Gradle builds do not have it. After this plan all four build tools take `--env`, a value with a space in it
arrives whole, and a build that goes to the server names the variables of its caller that it does not get.

## Deliverables

1. Give `maven run` and `gradle run` the option `--env`. It means what it means for npm and Python: the pairs are set for the build
   tool in addition to the environment of the caller; in the mode `auto` the build is not given to the build server and runs in
   process with the reason `env_or_working_dir_set`; in the mode `daemon` it is refused with that reason. A build without `--env`
   is routed as today. As every build tool then has the option, it is declared once with the shared `run` options, and the
   per-tool switch `supports_env_vars` goes if nothing else needs it.
   `--no-parallel` works together with it: the build waits until it is alone, and no other build starts beside it, whichever route
   the others take. The truth checks of Maven on a test run without tests still see the result of such a build.
   The API reference and the skill texts of Maven and Gradle name the option, say that such a build runs in process, and say what
   that means for a heavy build: pass `--no-parallel`, pass `--timeout` when the command has no learned duration, and expect
   `run_alone_wait_expired` after 30 minutes of waiting.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-script-architecture, pm-plugin-development:plugin-architecture
   - Persona: implementer
2. Read the value of `--env` without losing a part of it. The value is split at every space, so `MAVEN_OPTS=-Xmx1g -Xss4m` sets
   only `-Xmx1g`, and the rest is dropped with a log line that no caller sees. A value may be quoted inside the option, as in a
   shell: `--env "MAVEN_OPTS='-Xmx1g -Xss4m' CI=true"`. The option may be given several times; all pairs count and the later one of
   a name wins.
   A part that is no `NAME=VALUE` pair, a name that is empty and a quote that is not closed refuse the call before any build
   starts, in every execution mode, with the error `invalid_env`. The message says what is wrong and how to quote a value, and
   shows no value, because a value can be a secret.
   The reader that tells two builds apart by their environment (`_variant`) uses the same function, so the two cannot differ. It
   never raises: it also reads commands that others submitted. A command whose pairs hold no quote keeps the key its durations are
   stored under.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
3. Say when the build server drops a variable of the caller. When a build is given to the server and the environment of the caller
   holds a variable that steers this build tool, the result carries `env_not_applied` with the names, and the text beside it names
   `--env` as the way to set them. The names are, for Maven, `MAVEN_OPTS`, `MAVEN_ARGS` and every name that starts with `QUARKUS_`;
   for Gradle, `GRADLE_OPTS`, `JAVA_OPTS` and every name that starts with `QUARKUS_`. The list belongs to the configuration of the
   build tool; npm and Python have none.
   Only names are shown, never a value. The field is in the TOON and in the JSON output, for a build that succeeded, failed, was
   killed or is still running. It is absent when no such variable is set, when a variable is set but empty, and when the build ran
   in process, where the variables arrive. It changes neither the status nor the exit code nor the route.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-script-architecture, pm-plugin-development:plugin-architecture
   - Persona: implementer

Done when: `maven run --env "MAVEN_OPTS=-Xmx1g"` in the mode `auto` with a build server that answers runs in process, the started Maven process sees the variable, and the recorded resolution names `env_or_working_dir_set`; the same call in the mode `daemon` is refused with that reason and starts no build; the same call without `--env` is given to the server as before; the three statements hold for `gradle run` as well; with `--no-parallel` such a build does not start while a build of the server runs, and a build of the server does not start while it runs; `--env "MAVEN_OPTS='-Xmx1g -Xss4m' CI=true"` sets both variables whole, and `--env A=1 --env B=2` sets both, for all four build tools; an unquoted second word, an empty name and an open quote answer `invalid_env`, start no build in any of the three modes, and the output holds no value; the durations of a build whose pairs hold no quote are found under the key they had, and a submitted command with an unreadable `--env` is described without an exception; a routed Maven build whose caller has `MAVEN_OPTS` and `QUARKUS_NATIVE_NATIVE_IMAGE_XMX` set carries both names and no value in `env_not_applied`, in TOON and in JSON, for a finished and for a still running build; the field is absent for the same build without the variables, with an empty one, and in process; the list of variables the server gives to a build is unchanged; each test of a changed behaviour of an existing option fails without the change and has a matched control that differs in the one variable.

## Standing Constraints

- The build server does not change. It gives a build its own fixed variables and none of the client, and no value of a client's
  variable is sent to it, stored by it or logged.
- No value of a variable enters a result, a log line or an error message of this plan, only names.
- No route is chosen from the environment of the caller. Only `--env` keeps a build away from the server.
- Not part of this plan: the 30 minutes a build in process waits to run alone, and the 300 seconds of a command without a learned
  duration. Both end with a named result, and `--timeout` sets the second one.
- Not part of this plan: `--working-dir` for Maven and Gradle.
- A new flag of `run` needs a regenerated executor before a caller can use it. The API reference states this rule already; refer
  to it.
- The whole `verify` runs green before the pull request is opened: it type-checks the test tree, which `quality-gate` does not.
- Documentation follows the repository standards: current state only, no duplication, cross-reference instead of restating.

## Claim Labels

The code was read on main at `78f0c1758`. Nothing was run. The two lost runs are the report of the orchestrator of the TokenSheriff
epic `quality-report-2026-12`, filed as `tokensheriff-quality-report-2026-12-001`; an earlier report of the same gap is
`api-sheriff-api-sheriff-0-2-0-035` in the archive of `lessons-routing`.

- OBSERVED: the server builds the environment of a job from ten fixed names; `MAVEN_OPTS` and `QUARKUS_*` are not among them — read at
  `marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/_marshalld_supervisor.py` § `BASELINE_ENV_KEYS`,
  `build_baseline_env`.
- OBSERVED: a build with `--env` or `--working-dir` is never routed; `auto` runs it in process with the reason
  `env_or_working_dir_set`, `daemon` refuses it — read at
  `marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_execute_factory.py` § `cmd_run`.
- OBSERVED: only npm and Python set `supports_env_vars` and declare `--env` — read at
  `marketplace/bundles/plan-marshall/skills/build-npm/scripts/npm.py` § `_npm_extra_args`,
  `marketplace/bundles/plan-marshall/skills/build-pyproject/scripts/pyproject_build.py` § the extra arguments of `run`,
  `marketplace/bundles/plan-marshall/skills/build-maven/scripts/_maven_execute.py` § `_CONFIG` and
  `marketplace/bundles/plan-marshall/skills/build-gradle/scripts/_gradle_execute.py` § `_CONFIG`.
- OBSERVED: the Maven wrapper of the execution already hands `env_vars` on — read at
  `marketplace/bundles/plan-marshall/skills/build-maven/scripts/_maven_execute.py` § `_selector_miss_guard`.
- OBSERVED: the child in process gets the environment of the caller plus the pairs — read at
  `marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_execute.py` § `execute_direct_base`, step 4.
- OBSERVED: the pairs are split at whitespace, and a part without `=` is skipped with a warning of the logger — read at
  `marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_execute_factory.py` § `cmd_run`.
- OBSERVED: `_variant` splits the same text a second time with its own code and joins several `--env` flags, while the command line
  keeps only the last one — read at
  `marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_server_protocol.py` § `_variant`, `describe_command`.
- OBSERVED: every in-process build takes the directory lock, and the same call applies the run-alone rule with the jobs of the
  server; it waits at most 1800 seconds — read at
  `marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_queue_slot.py` § `directory_lock`,
  `_DIRECTORY_WAIT_SECONDS`.
- OBSERVED: a field that is not in `EXTRA_FIELDS` is missing from the TOON output without a word — read at
  `marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_format.py` § `EXTRA_FIELDS`.
- HYPOTHESIS: moving `--env` to the shared options breaks no other user of `add_run_subparser`; several test modules call it with
  their own extra arguments — confirm/refute at `test/plan-marshall/manage-tasks/test_freshness_notation_crosscheck.py` and
  `test/plan-marshall/script-shared/test_build_cli.py` (verify-at-outline).
- HYPOTHESIS: the freshness check needs a changed comment only. It strips `--env` and the pairs after it from old records whose
  arguments were joined without quotes, and new records carry the arguments of the build tool in their own field — confirm/refute
  at `marketplace/bundles/plan-marshall/skills/manage-tasks/scripts/_freshness_crosscheck.py` § `_MULTI_TOKEN_VALUE_FLAGS`
  (verify-at-outline).
- HYPOTHESIS: the running hand-back, the terminal result and the killed result of a routed build pass one place in `cmd_run`, so
  the field is set once — confirm/refute at
  `marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_execute_factory.py` § `cmd_run`, the routed branch
  (verify-at-outline).
- Verify-first clause: show with failing tests that a value with a space is cut and that the first of two `--env` options is lost
  before changing code.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_cli.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_execute_factory.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_server_protocol.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_format.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/build-maven/scripts/_maven_execute.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/build-gradle/scripts/_gradle_execute.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/build-npm/scripts/npm.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/build-npm/scripts/_npm_execute.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/build-pyproject/scripts/pyproject_build.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/build-pyproject/scripts/_pyproject_execute.py`
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/manage-tasks/scripts/_freshness_crosscheck.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/extension-api/standards/build-api-reference.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/build-maven/SKILL.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/build-gradle/SKILL.md`
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/build-npm/SKILL.md`
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/build-pyproject/SKILL.md`
- OBSERVED: `test/plan-marshall/build-server/test_build_execute_routing.py`
- OBSERVED: `test/plan-marshall/build-server/test_build_estimate_variants.py`
- OBSERVED: `test/plan-marshall/build-maven/test_maven_run.py`
- OBSERVED: `test/plan-marshall/build-gradle/test_gradle_run.py`
- OBSERVED: `test/plan-marshall/build-npm/test_npm_execute.py`
- HYPOTHESIS: `test/plan-marshall/manage-tasks/test_freshness_notation_crosscheck.py`
- HYPOTHESIS: `test/plan-marshall/script-shared/test_build_cli.py`

## Dependencies and Sequencing

- Depends on: none
- Overlaps with: none. PLAN-LB-235 runs beside it and works on `runbook_lane.py`, `marshalld.py` and
  `_build_server_handover.py`; the two share no file.
- Adjacent to: the run-alone rule and the build server, which stay as they are.
- Order: 2 before 1, so that Maven and Gradle get the option with its final reading; 3 stands alone.
- Afterwards, outside this repository: the runbooks that set memory limits in front of the command (`land-spec`, up to eight
  repositories) can use `--env`.

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-236-build-environment-reaches-maven-and-gradle.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. The inbox exception's qualifiers and the
sole sanctioned write mechanism are stated in
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
