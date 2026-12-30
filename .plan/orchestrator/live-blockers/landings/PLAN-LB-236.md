# Landing Analysis: PLAN-LB-236 — a Maven or Gradle build gets the environment variables its caller sets

epic: live-blockers
workstream: WS-02
pr: #2230 (https://github.com/cuioss/plan-marshall/pull/2230)

> Landing record for one shipped plan. Lives at `landings/PLAN-LB-236.md`. Written by the
> `analyze` verb after verifying claims against ground truth (actual code, artifacts,
> PR state) — a pasted claim is a lead, never a fact.

PR #2230 is merged: merge commit `6ba33f20d79485825c52880fc2522c7fdbb2eb41`, parent `5f6265e2c` (#2229). The merge holds 27 files, +1148/-78, against 23 declared. Undeclared are `_build_shared.py` and `_build_result.py`, which carry the new field through the result (disclosed by the run), `build-execution.md`, the test helper `mvnw-no-tests.sh`, three new test modules and `test_build_cli_parser_seam.py`. Four declared test modules were not touched.

`inbox landing-check` reports `complete: false` on `total_tokens` alone: the run could not measure it, no defect (ruling 2026-10-23 item 4). The `surface_delta` is `unmeasured`, so the comparison above is the orchestrator's own.

**Halt-answer provenance:** none to read; a runbook lane has no halt store. The run asked the operator nothing.

## Deliverable Fidelity vs Spec

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| 1. `--env` for Maven and Gradle, declared once | shipped as specified | `_build_cli.py` § `add_run_subparser` (re-read); `auto` runs in process with `env_or_working_dir_set`, `daemon` refuses and starts nothing (leaf, run with a stand-in for Maven) |
| 2. The value is read whole | shipped; three small deviations (L3-2 to L3-4) | `_build_server_protocol.py` § `parse_env_pairs`, `_variant` (re-read); quoted, repeated and later-wins values right, no value in an error text (leaf, run) |
| 3. A routed build names the variables it does not get | shipped as specified | `_build_execute_factory.py` § `_env_not_applied_names`, `_build_shared.py` § `cmd_run_common` (re-read); names in TOON and JSON for every end state, absent in process (leaf, run) |

The variables the server gives to a build are unchanged: no file of `manage-build-server` is in the diff (re-read).

## Three-Layer Analysis

Read on three layers by one read-only leaf (level 5) for this landing alone. No build and no test suite was run. "Run" means the leaf ran the merged code on its own probes; the orchestrator re-read the points marked "re-read".

- **Verdict:** no blocker and no major. The leaf graded L3-1 as major; the orchestrator lowers it to minor, with the reason in the row.

| Id | Layer | Severity | Finding | Evidence |
|----|-------|----------|---------|----------|
| L3-1 | 3 | minor, mechanism not new, now reachable for Maven and Gradle | The value of `--env` is stored in clear text: in the `args` of the change ledger for every build, and in the script log for every call that ends with an error, the refused ones included. The spec says that no value enters a log line. **Lowered because** recording the arguments is a stated choice (`_ledger_core.py` § "Secrets discipline"), both files are git-ignored and stay on the machine, and none of the 53 recorded calls with `--env` here has a secret-like name. One of the three reasons given there does not hold for `--env`: the value is not already in the build log | run; `execute-script.py.template:1265`, `plan_logging.py` § `log_script_execution` (re-read) |
| L3-2 | 3 | minor, new | A backslash is consumed as in a shell: `P=C:\dir\x` becomes `C:dirx`. npm and Python kept it before. The API reference does not say so, and such a pair changes its duration key although it holds no quote | run |
| L3-3 | 3 | minor, new for Maven and Gradle | A value that begins with a dash (`--env "-X"`) is refused by the argument parser and not with `invalid_env`. No build starts, no value is shown | run |
| L3-4 | 3 | minor, not a regression | `_variant` raises on a value that is not valid UTF-8, although it promises not to; such a build ends as `internal_error` | run, both |
| L3-5 | 3 | minor, new | `--env ""` counts as set: the build runs in process and `daemon` refuses it. It was ignored before. It hits a caller that passes an unset shell variable | run; `_build_execute_factory.py` § `cmd_run` (re-read) |
| L3-6 | 3 | minor, reader not changed | The freshness reader does not look at `--env`: a green `verify` with `MAVEN_ARGS='-pl core -DskipTests'` counts as covering the whole tree | run on the reader |
| L2-1 | 2 | minor, new | The tests that go through the executor use the one of the checkout. In a checkout whose executor is older than this merge they should fail until it is regenerated; a lane refreshes its own | leaf, not run |
| L2-2 | 2 | minor | That no build starts beside a flagged one is tested only as "the flag reaches the lock", never together with a build of the server | leaf |

**Infos (leaf):** the list of flags in the freshness check now comes from the parser; it equals the old list, and when the import fails only a hint is missing.

**Not shown:** the failing runs of the tests; a real Maven or Gradle build with `--env`; the behaviour from an installed plugin, as 0.1.2365 does not hold this merge.

### Found beside the plan: three older tests that fail by chance

They turned the required check of this pull request red once (run 52698991357) and one full local run. None belongs to this plan; all came with the build server.

| Test | Why | Evidence |
|------|-----|----------|
| `test_cancel_a_single_build.py` § `test_a_cancel_of_a_build_that_is_not_open_changes_nothing` | waits until the job record says success and then reads the audit line, which the server writes after the record (`marshalld.py:1820-1822`) | CI log and code (read) |
| same module § `test_a_cancelled_build_adds_nothing_to_the_learned_times` | same cause: the learned duration is written last of the three | CI log and code (read) |
| `test_run_alone_processes.py` § `test_no_other_build_runs_beside_a_flagged_one[control-neither-in_process-server]` | expects that a second build starts within one second; on a loaded machine it started after 1.6 | local log and code (read) |

The server is right in all three cases. Remedy: wait for the value that is read, and let the first build run until the second has started.

### Conformance to the Project's Own Rules

| Rule source | Verdict | Evidence |
|-------------|---------|----------|
| Spec: no value in a result, a log line or an error message | deviates in L3-1 | results and messages are clean |
| Spec: the build server does not change; no route from the environment | conforms | diff |
| Spec: the whole `verify` green before the pull request | deviates, disclosed | it hit the limit of 1800 seconds; the lane's split form ran instead and was green, and `verify` passed in CI on the final head |
| Runbook lane, self-review | deviates, disclosed | no second round after the fixes of the first |
| AGENTS.md: no duplication | deviates slightly | the paragraph on `--env` stands in the Maven and the Gradle skill text and in the API reference |

## Metrics and Anomalies

- Tokens unknown. Run on OpenCode with `deepseek-v4.1-flash`. 38 builds, all through the build server, by the run's own count.
- One refusal of the guard, a mistyped script name, corrected.

## Routing and Merge Behavior

- Review: CodeRabbit (required) reviewed `c1f40e0e7` and `c429f4c51` with 5 findings, all Minor, all fixed and resolved. The merged head `bdc85d429` has no review of its own: a note, not a gap (ruling of 2026-10-25). Sourcery refused because of its monthly limit.
- `review-gate` read again after the merge: 0 unresolved, 0 body findings, `all_handled`. All required checks passed.
- Sonar: `n/a`, not enabled here.

## Reconciliation Actions

- [x] row `shipped`; `pr` 2230; `landing`; `plan_marshall_plan_id`
- [x] epic.md: Decisions entry; the entries on PLAN-LB-235 and the staging of 236 moved to `history.md`
- [x] inbox message archived; row, spec and charter archived; view and anchor updated

## Follow-Ups

- Routing: profile `default`; minors stay here. Nothing is high or critical, so no plan is staged. When the operator wants one leftover plan, the three tests go first, because they can turn a merge red, then L3-1, L3-5 and L3-2, then L3-1 and L3-2 of `landings/PLAN-LB-235.md`.
- Owed by the operator: `/apply-changes`, then `upgrade` of the build server, then a restart of the sessions. Until then Maven and Gradle refuse `--env` as an unknown flag.
- Outside this repository: the runbooks of TokenSheriff and the others that set memory limits in front of the command can use `--env` after that.
