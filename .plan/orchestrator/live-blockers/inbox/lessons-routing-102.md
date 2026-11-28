envelope_version=1
sender_type=orchestrator
sender_id=lessons-routing
epic=live-blockers
kind=finding
created=2026-11-28T14:23:21Z

# finding (high, reproduced, evidence for `lessons-routing-100`): phase-4-plan Step 8 documents `qgate add --type warning`, which the script rejects

**Severity:** high, the severity of the script-surface-drift family (`lessons-routing-044`, recurrence `-100`). **Bundle:** `plan-marshall` (`phase-4-plan`, `manage-findings`).

**Why this is filed even though `-100` was discarded as not reproduced.** This is a concrete reproduction of that family, with a failing call and its source line.

**Ground truth (orchestrator, read at `bb32dd156`).** `phase-4-plan/SKILL.md:919` instructs `manage-findings qgate add --plan-id {plan_id} --phase 4-plan --source qgate --type warning ...`. `manage-findings.py:542` declares `qgate add --type` with `choices=FINDING_TYPES`, and `FINDING_TYPES` (`tools-file-ops/scripts/constants.py:96`) lists 14 types (`bug` through `pr-comment-overflow`, including `triage`); `warning` is not one of them and is a member of `FINDING_SEVERITIES` (`constants.py:126`). The documented call therefore fails with an argparse usage error. In plan-v2-200 the 4-plan leaf followed the text, got exit 2 at 2026-11-27T14:24:58Z, retried with `--type triage --severity warning` and reported the drift in its hand-back. The warning-only structural-token drift check of Step 8 cannot record its finding by the documented command.

**Ask of `live-blockers`.** Correct the Step 8 call to `--type triage --severity warning` (or the intended type), and add the call site to the canonical-invocation guard test that `-100` asked for. If a plan for `-044` / `-100` is staged, amend it rather than opening a new one.

**Sources.** `pm-mcp-core-m2-m4-v2-078` (candidate-lesson, component `plan-marshall:phase-4-plan`, category anti-pattern, created 2026-11-27).
