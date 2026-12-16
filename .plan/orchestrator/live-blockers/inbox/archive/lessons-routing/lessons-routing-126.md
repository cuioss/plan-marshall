envelope_version=1
sender_type=orchestrator
sender_id=lessons-routing
epic=live-blockers
kind=finding
created=2026-12-16T07:12:23Z

# Post-merge CI wait holds the merge mutex through every check, including a long non-deciding benchmark workflow

Severity: high (operator ruling, borderline medium/high). Bundle: `plan-marshall` (`phase-6-finalize`, `branch-cleanup`).

## What happens

After the merge has landed, `branch-cleanup` runs "Wait for Merge CI" (`ci checks wait --pr-number {pr} --adaptive`). That wait covers every check on the pull request, whether or not it decides anything. The merge mutex is still held while it runs, so a long-running workflow that no merge depends on stalls every other plan's merge for as long as the wait lasts.

## Evidence at HEAD (cfbffc478)

- `marketplace/bundles/plan-marshall/skills/phase-6-finalize/standards/branch-cleanup.md:1961-1976` — "Wait for Merge CI": `checks wait --adaptive`, no filter for required or deciding checks; a post-merge CI failure only logs a WARNING and continues.
- Same file, `:1978` onward, then `switch-and-pull`, then `:2118-2120` "Release the cross-plan merge-lock (both paths)" — the lock is released only AFTER `switch-and-pull`, i.e. after the wait. The `merge_hold_window` default `full_window_release_at_waits` states that the lock is held "through the CI gate, merge, and merge-CI-wait" (front matter, line 44).
- The hold is bounded only by `merge_hold_budget_seconds` (default 3600), so one slow workflow can block other merges for up to 60 minutes.

## Observed (two plans in one consumer epic)

1. TokenSheriff PR #995 (merge `cc2274c9`): merged 13:18:58Z. The wait kept waiting on the JMH benchmark run 49296983215 and was stopped at 13:37Z with the run unfinished and its result unknown. All PR checks had passed. The title token shows the merge lock held 13:18:37Z to 13:37:24Z, about 18 minutes, during which other merges could not proceed.
2. TokenSheriff PR #997 (merge `708cbc74`): the same shape. The post-merge wait timed out with JMH run 49441484000 still running; the run later finished successfully.

## Suggested change

After the merge, wait only for checks that decide something (the required checks), and name the long-running workflows that are not awaited. Release the merge mutex before any post-merge wait. The head-dependent verdicts are already settled once the merge has landed, so the lock has nothing left to protect during that wait.

## Prior grading

The same subject was archived medium as "cost only" in an earlier sweep (TokenSheriff `2026-11-09-16-013`, "the wait warns and continues"). That grading did not name the lock hold; this filing rests on the lock hold, which the earlier one did not consider.

## Not verified

The 18-minute lock duration is the consumer's report (title-token timestamps) and cannot be re-checked from this repository. The branch-cleanup ordering above was read, not run.

## Sources

`client-framework-aspects-075` (plan `pending-authorization-store`, PR cuioss/TokenSheriff#995) and `client-framework-aspects-083` (plan `refresh-disposition-logout-step`, PR cuioss/TokenSheriff#997), both `candidate-lesson` messages from the `client-framework-aspects` epic.
