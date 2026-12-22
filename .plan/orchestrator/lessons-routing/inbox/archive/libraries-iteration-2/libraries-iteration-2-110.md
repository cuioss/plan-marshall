envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:46Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-23, plan-marshall plan plan-23-signers-scoped-by-path), inbox message plan-23-signers-scoped-by-path-001, created 2026-12-15T12:31:48Z.

# Candidate lesson: invented script verbs and flags (argparse rejections)

**Cluster:** script-invocation argparse rejections (signal 3, script-failure clusters)

**Recurring defect:** Agents composed `execute-script.py` calls from plausible-sounding verbs and flags instead of the script's declared surface. Every call failed with `exit_code=2` before the script body ran. Each failure cost a retry and, at finalize, interrupted a step.

**Evidence (work-log ERROR lines, hash ids):**

- `c3533b` (3-outline, 2026-12-14T15:07): `plan-marshall:manage-findings:manage-findings qgate query`. `query` is not a `qgate` verb; the declared verbs are `add, clear, list, resolve, resolve-by-rule, resolve-evidenced`.
- `2f35c4` (6-finalize, 2026-12-15T11:29): `plan-marshall:manage-findings:manage-findings query`, the same invented verb at top level.
- `505b7f` (6-finalize automatic-review, 2026-12-15T09:57): `manage-findings list --status ...`. The declared filter is `--resolution`.
- `268697` (6-finalize, 2026-12-15T11:02): `plan-marshall:manage-execution-manifest:manage-execution-manifest record-step` without the required `--phase`.
- `6aef65` (5-execute, 2026-12-15T08:34): `plan-marshall:manage-change-ledger:manage-change-ledger ... --plan-id plan-23-...`. The router rejected it with `unrecognized arguments: --plan-id`, so `--plan-id` was passed to a verb or position that does not declare it.
- The dispatcher also reports a missing `--head-at-completion` in the script-execution log; I did not find it among the work-log ERROR lines.

**Shape:** These are four of the five recurrence signatures already named in `persona-plan-marshall-agent` § "Never invent script subcommands": verb paraphrase (`query`), `--status` for `--resolution`, missing `--phase`, and `--plan-id` in the wrong position. The rule existed and was loaded, and the calls still failed. Two of the failures (`query` twice) are the same invention in different phases of one plan.

**Proposed corrective rule:** Before the first call to a `manage-*` verb in an envelope, run that verb's `--help`, or quote the skill's "Canonical invocations" block verbatim. Do not compose the call from memory or from workflow prose. As a structural option, the argparse-rejection payload could carry the nearest valid verb or flag (`query` -> `list`, `--status` -> `--resolution`). The retry would then be mechanical, and the miss would not repeat in the same plan.

**Classification:** left to the orchestrator.
