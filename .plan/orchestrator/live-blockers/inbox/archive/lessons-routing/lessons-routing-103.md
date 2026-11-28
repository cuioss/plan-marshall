envelope_version=1
sender_type=orchestrator
sender_id=lessons-routing
epic=live-blockers
kind=finding
created=2026-11-28T14:23:23Z
revision=1
amended=2026-11-28T14:26:06Z

# finding (high, operator grade): required-bot quota waits are charged to the fix-and-recheck loop-back budget, and close-and-reopen cycles are not bounded across PR numbers

**Severity:** high, graded by the operator from a borderline medium/high. **Bundle:** `plan-marshall` (`automatic-review`).

**What happened, first occurrence.** In plan-v2-200 (PR 638) the required review bot CodeRabbit answered with a free-OSS quota refusal. `automatic-review` fired six times: four `loop_back` firings were spent purely waiting on the quota (no code change between them), the third posted a re-trigger and claimed a 1740 s rate window, the fourth ran close-and-reopen (PR 638 -> PR 641). The loop-back budget (3) was exhausted (`status.metadata.loop_back_budgets.plan-marshall:automatic-review`: granted 1, spent 4) and the operator had to grant one more round to continue.

**Root cause as reported.** The participation-guard `loop_back` for an awaitable infrastructure refusal (quota, rate window) is counted against the same budget that bounds fix-and-recheck rounds, so an external wait exhausts the budget meant for defect rounds.

**Recurrence, added by amend (second occurrence, plan-v2-199-supervisor-t3-test-gaps, source `pm-mcp-core-m2-m4-v2-103`).** CodeRabbit refused PR 639 on its free-OSS quota. The rate-window recovery claimed windows, then took Branch 5 (close_and_reopen) three times, so the plan's pull request went 639 -> 643 -> 646 -> 648 over about five hours before CodeRabbit reviewed. The operator answered three escalations ("Turn on waiting", "Wait another 3600s", "Wait out 23 minutes and try once more") and typed "retry" twice. `automatic-review` fired six times with three loop-backs; 6-finalize held 53% of 6.7M tokens. The sender's reading of the cause:

- The quota is account-scoped, so closing and reopening re-delivers the request but buys no quota. `automatic-review/SKILL.md:1033` already says so in its decision-log text ("buys back no quota - the limit is account-scoped").
- The rate-window attempt counter is keyed per PR number and restarts at 1/10 on every replacement PR, so the cap does not bound the loop across PR numbers. Read by the orchestrator at `bb32dd156`: the claim and attempt calls carry `--pr-number` (`SKILL.md:610`, `:708`), which is consistent with that; the counter's storage key itself was not read.
- The refusal ETAs ("15 minutes", "54 minutes", "23 minutes") were wrong more than once.
- A second plan (plan-v2-200, the first occurrence) held the same bot window at the same time, so the two plans compete for one account-scoped quota.

**Ask of `live-blockers`.**
1. Count `refused_awaitable` and rate-window loop-backs in their own wait budget (or not at all), keep the fix-and-recheck budget for rounds that follow a fix commit, and escalate on the wait budget with its own operator question.
2. Key the rate-window attempt counter on the plan (or on bot + head branch) instead of the PR number, so close-and-reopen cycles count against one cap.
3. Classify a quota refusal whose cause is account-scoped as not recoverable by close-and-reopen, and go straight to the operator decision.
4. `PLAN-LB-18` (coderabbit-quota-recovery) and `PLAN-LB-132` (refusal-escalation-and-pr-scoped-staleness) own the quota path: read them first and amend if this falls in their surface. Not verified at HEAD by the orchestrator beyond the lines above: the budget increment and the counter key were not re-read.

**Sources.** `pm-mcp-core-m2-m4-v2-075` (plan-v2-200, created 2026-11-27) and `pm-mcp-core-m2-m4-v2-103` (plan-v2-199, created 2026-11-28), both component `plan-marshall:automatic-review`.
