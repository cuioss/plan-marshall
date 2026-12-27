---
lane:
  class: core
  cost_size: XS
name: default:branch-cleanup
description: Branch cleanup — adapts to PR mode or local-only based on create-pr step presence
order: 70
mutates_source: false
destroys:
  - worktree
advances_main_via_rebase: true
records_facts:
  - action
  - upstream_commit_count
  - merge_mechanism
  - merge_state
  - work_performed
  - cleanup_owed
  - head_binding_waived
  - head_binding_unconsulted
  - head_binding_fallback
  - head_binding_status_read_fault
default_on: true
presets:
  - local
  - standard
  - full
implements: plan-marshall:extension-api/standards/ext-point-finalize-step
configurable:
  - key: pr_merge_strategy
    default: squash
    description: Merge strategy (squash|merge|rebase) used when merging the plan's PR.
  - key: final_merge_without_asking
    default: true
    description: Gate the post-CI auto-merge — false prompts before merging; true merges automatically once CI is green.
  - key: auto_rebase_threshold
    default: no_overlap_only
    description: Gate the pre-rebase auto-proceed decision — no_overlap_only permits auto-rebase only when the rebase would touch a disjoint file set; any overlap defers to the operator.
  - key: merge_queue_wait_budget_seconds
    default: 1800
    description: Bound (in seconds, ~30 min) applied SEPARATELY to each of the two queue waits branch-cleanup performs, so one run can block for up to twice this value. Wait 1 is the FIFO merge-queue admission poll — how long the step waits for its turn at the head of the queue; on exhaustion it falls back to the last-resort AskUserQuestion. Wait 2 is the platform queue-landing wait, reached only when use_merge_queue is true AND the provider offers a landing wait (GitHub) — how long the step re-issues the bounded pr wait-for-queue-settle call for the platform to merge the enqueued PR; on exhaustion it logs a WARNING, releases the merge mutex and returns via Branch F1 with NO AskUserQuestion, leaving the head branch intact and the post-merge cleanup deferred to a later finalize re-entry. On a GitLab merge train the landing wait is skipped and the step stops via Branch F1 with the cleanup deferred.
  - key: merge_hold_window
    default: full_window_release_at_waits
    description: Hold-scope mode for the widened merge mutex. full_window_release_at_waits acquires the lock before the first staleness-creating operation (the pre-merge force-push when use_merge_queue is false; the enqueue when it is true, since that path performs no rebase) and holds it through the CI gate and the merge; a hold ends at the merge, and the mutex is released before the post-merge CI wait, which runs outside it and never re-acquires it. The lock is released + FIFO-re-enqueued at every operator-wait / loop-back boundary before the merge dispatch and re-validated after re-acquire. pre_merge_only is the legacy narrow hold (acquire only at the Pre-Merge Gate).
  - key: merge_hold_budget_seconds
    default: 3600
    description: Bound (in seconds, ~60 min) the maximum wall-clock the widened merge mutex may be held across the staleness window up to the merge; a hold ends at the merge and never spans the post-merge CI wait. When the elapsed-since-acquire exceeds this budget during a legitimate wait before the merge, the orchestrator releases + FIFO-re-enqueues the lock and escalates via AskUserQuestion, so a live-but-slow holder can never monopolize the merge critical section.
  - key: use_merge_queue
    default: false
    description: Opt-in complement that routes the final merge through the platform merge queue (GitHub merge queue / GitLab merge train) instead of the immediate pr safe-merge, so the platform re-tests-and-merges against the latest base and serializes a truly-external commit the session-scoped mutex cannot. Default false because engaging the platform merge queue is a repo-level branch-protection change affecting ALL PR workflows. Setting it true ALSO skips the pre-merge rebase and force-push entirely (§ Rebase Branch onto Base) — the queue rebases and re-tests against the latest base as its own authoritative gate, so performing one here would duplicate it and re-stale every recorded head-dependent verdict. Composes with the widened mutex — the mutex guards the window up to and including the enqueue, the queue serializes the merge itself.
  - key: admin_merge_on_stuck_state
    default: false
    description: Gate the GitHub-only stuck-state `--admin` fallback inside `ci pr safe-merge` — false refuses the admin merge and surfaces the stuck PR to the operator; true permits `gh pr merge --admin` only when the PR stays `mergeable_state: blocked` past the poll timeout AND every active ruleset requirement is provably met. Orthogonal to `final_merge_without_asking` (which gates whether the merge is attempted at all).
  - key: pre_merge_comment_barrier
    default: fail_into_loopback
    description: Gate the fail-closed pre-merge review-completeness barrier that re-fetches bot comments immediately before merge/enqueue and blocks on ANY of three predicates — any pr-comment finding still pending, any REQUIRED bot whose participation against the current HEAD is unproven, or any decided answer filed for another pull request that never reached it (a finding left behind by a close-and-reopen). The second predicate exists because the first cannot see an absence: a bot that never reviewed files no comment and so reads as clean to a pending count. fail_into_loopback (default) loops the plan back into the automatic-review triage pipeline (records the branch-cleanup step loop_back, releases the merge mutex if held, re-enters phase-6-finalize); ask fires an inline AskUserQuestion offering re-triage / merge-anyway-with-recorded-reason / defer. ONE member changes what both arms OFFER — a required bot on refused_structural refused because the diff exceeds a ceiling the reviewer declares, so re-requesting the review cannot clear it and re-triage is never offered as a remedy there. With pending findings zero, fail_into_loopback still records the loop_back (re-entry re-runs the authorization check, which an operator remedy can clear) but logs the structural bots, the cap, the measured diff size and two copy-runnable remedies; ask fires a different prompt offering split the diff / accept the gap under a recorded authorization. Pending findings are disposed of first when both blocks hold. The clean path requires BOTH zero pending findings and participation_complete. ⛔ The THIRD predicate is not a reviewer state and neither loop-back arm can clear it: it is answered by a respond pass scoped to the PR each `foreign_unanswered_finding_rows` entry names, and a row that pass still cannot deliver is released only by a recorded HEAD-bound authorization naming its ids — see [`automatic-review/SKILL.md`](../../automatic-review/SKILL.md) § Branch 5.
---

# Branch Cleanup

Pure executor for the `branch-cleanup` finalize step. Switches back to base branch and cleans up after plan completion. Behavior adapts based on whether `create-pr` is in `manifest.phase_6.steps`.

This step's late pre-merge rebase (`order: 70`, onto the newly-fetched `origin/{base_branch}` tip) advances `main` when it runs and is a non-noop — it is skipped entirely when `use_merge_queue == true` (§ "Rebase Branch onto Base") — so the step is declared `advances_main_via_rebase: true` in its frontmatter. The declaration is a statement of capability, not of certainty: the dispatcher's contract already keys on the step having *actually* advanced `main`, which a skipped or noop rebase did not — the fact that arms the dispatcher's **post-rebase step-doc re-resolution contract** (see `phase-6-finalize/SKILL.md` Step 3): every subsequent step's authoritative doc is re-read from the just-rebased `{worktree_path}` at dispatch time rather than trusting the session-start-loaded copy.

## Exit-code convention for every script call

The exit-code contract for every `python3 .plan/execute-script.py` call in this document — of EVERY notation, not only `manage-*` — is stated once in [`tools-script-executor/standards/exit-code-convention.md`](../../tools-script-executor/standards/exit-code-convention.md); it is not restated here.

A step MAY carry a STRICTER disposition than "STOP and return an error" (the stop § "Mark Step Complete", Branch G records) — the pre-merge barrier's two § "UNKNOWN — …" branches route a failed `fetch_findings` / `ci checks pull-request-runs` / `review_completeness check` into an explicit UNKNOWN verdict that blocks the merge and is never authorizable. That is this convention's "unless a step explicitly states otherwise" at work: a tighter handling of the same non-zero exit, never a licence to swallow it.

This document carries NO step-activation logic. Activation is controlled by the dispatcher in `phase-6-finalize/SKILL.md` Step 3 and is driven solely by presence of `branch-cleanup` in `manifest.phase_6.steps`. When the dispatcher runs this step, the executor runs to completion and records `outcome=done`, unless it loops back or stops — a stop records `outcome=failed` (§ "Mark Step Complete", Branch G). Runtime no-op cases (no PR found, branch already in sync) are recorded with an honest `display_detail` rather than a "skip". The user-prompt branches (interactive `AskUserQuestion` decline paths) remain permitted by `validation.md` and are unchanged.

## Inputs

- Branch name available from references context (`branch` field)
- The manifest's `phase_6.steps` list has been read in SKILL.md Step 2 (used here for Mode Detection only)
- `{worktree_path}` and `{main_checkout}` have been resolved at finalize entry (see SKILL.md Step 0). Consolidated `workflow-integration-git` verbs (`force-push-with-lease`, `switch-and-pull`, `prune-local-and-remote-ref`) resolve the working tree internally via `--plan-id {plan_id}` — no path forwarding required at call sites. All `ci` invocations identify the worktree via either `--plan-id {plan_id}` (preferred — auto-resolves through `manage-status get-worktree-path`; auto-resolution falls back to the main checkout when `use_worktree=false`, so `--plan-id` keeps working post-removal) or `--project-dir {worktree_path}` / `--project-dir {main_checkout}` (escape hatch / explicit override). The two flags are mutually exclusive.

## Constraints

- **Single-branch-only**: Only the plan's own feature branch (`{head_branch}` from references) may be deleted. Never delete any other local branches, regardless of their state or name.
- **No broad cleanup**: Never run operations that may affect refs not owned by the current plan, such as `git -C {main_checkout} branch | grep -v {base_branch} | xargs git branch -d`, `git fetch --prune`, `git remote prune`, or any similar pattern whose ref set is determined by external state rather than this plan. Targeted single-ref deletion of the plan's own remote-tracking ref (`refs/remotes/origin/{head_branch}`) is permitted and is prescribed in the PR-mode local cleanup section below — it deletes exactly the one ref this finalize run made stale by deleting the corresponding remote branch, and is provably scoped to the current plan.
- **No improvisation**: Do not add git cleanup steps beyond what is explicitly documented in the execution sections below.
- **Worktree removal is non-force**: Never pass `--force` to `git worktree remove`. Only clean worktrees may be removed. If the worktree has uncommitted changes, abort cleanup and surface the error — the user may still want to salvage the work.
- **Failure leaves worktree in place**: On any plan abort or failure path, do NOT auto-remove the worktree. Worktree removal happens only during successful branch-cleanup.
- **Confirmation gate is conditional on conflict severity**: The PR-mode `AskUserQuestion` confirmation gate is no longer mandatory on every `state == open` invocation. It is now driven by the **Conflict-Severity Classifier** section below, which dispatches `plan-marshall:workflow-integration-git:git-workflow baseline-reconcile --no-emit` to classify the rebase as `no_overlap`, `overlap_no_content_conflict`, or `overlap_with_content_conflict`. The classifier's safety properties: `baseline-reconcile --no-emit` is idempotent and **non-mutating on every classification** — it anchors its ranges on `merge-base(HEAD, origin/{base_branch})` recomputed per call, detects conflicts with a tree-level `git merge-tree` (no real merge, and the branch ref is never moved on any path — a post-probe assertion inside the script fails loud if HEAD changed), and emits no Q-Gate findings under `--no-emit`. The auto-proceed threshold is tunable via the `auto_rebase_threshold` param of the `default:branch-cleanup` step (read from the plan-local manifest step-params snapshot), declared in this step's `configurable:` frontmatter with default `no_overlap_only` (opt-in `auto_resolvable`; opt-out `never`) and resolved by the `plan-marshall:extension-api:configurable_contract` parser. All other safety properties (`--force-with-lease` only, worktree-first removal, targeted ref prune) remain unchanged on every code path.
- **A conflict verdict reaches the operator before any action it would authorize**: a content-conflict `needs_user` from the classifier becomes an `AskUserQuestion` composed by `plan-marshall:phase-6-finalize:conflict_gate gate`, naming the conflicting files and the base, with `queue_wait: forbidden` — before any rebase, any push, and any merge-queue wait. Any other `needs_user` verdict keeps its own in-workflow exit — an operator question composed from the verdict (queue-specific when a required merge queue is present, otherwise the rebase question) — and then routes by the queue setting (`merge-queue` when a queue is required, `safe-merge` otherwise), never a direct merge beside a required queue. On the safe-merge route the selected option then authorizes its own actions only (`push-authorization`), and the force-push additionally requires pre-push freshness on the rebased head; on the merge-queue route the queue rebases and re-tests, so no local rebase or push runs and the selected option label itself decides whether the run proceeds or stops.

## Worktree Awareness

Both `{worktree_path}` and `{main_checkout}` were resolved at finalize entry (see SKILL.md Step 0) and are available throughout this workflow. If `worktree_path` is absent (`use_worktree == false`), the consolidated verbs invoked below (`force-push-with-lease`, `switch-and-pull`, `prune-local-and-remote-ref`) resolve the correct working tree internally via `--plan-id {plan_id}` — no path substitution is required at the call site.

The cleanup ordering — **move-back first (via `integrate_into_main`), then remove worktree, then delete branch** — is now **script-enforced**, not just wired: `worktree-remove` itself refuses with `error: plan_dir_not_moved_back` until `integrate_into_main` has landed the plan directory back on the main checkout, and the refusal is NOT overridable by `--force` (`--force` keeps its dirty-tree meaning only). On that refusal, surface the error and run the move-back — never force. The guard's verdict is anchored to the **main checkout**, not to the caller: `worktree-remove` probes for the landed plan state through `marketplace_paths.resolve_main_anchored_path` — the single sanctioned main-anchored resolver, and the very call `integrate_into_main` uses to compute the destination it writes, so guard and producer cannot derive different paths — and accepts either the live directory `integrate_into_main` lands or the archived record `manage-status archive` writes. That anchoring is the reason the enforcement is unconditional rather than conditional on where the caller stands — a cwd-relative probe would let a caller standing inside the worktree satisfy the guard with the very plan-state copy the removal is about to destroy. The atomic move-back script `plan-marshall:workflow-integration-git:integrate_into_main` runs in `phase-6-finalize/SKILL.md` Step 0 § move-back, AFTER the PR merge and BEFORE this `branch-cleanup` step: it acquires the merge lock, folds the plan's own global logs into the plan dir, moves the plan directory back from the worktree to main, and releases the lock — all while the worktree is STILL PRESENT. The worktree MUST be retained until that move-back completes, because the plan's authoritative state lives in the worktree until then; removing it first would strand the plan-state copy. `branch-cleanup` therefore removes the worktree only AFTER `integrate_into_main` has returned.

Worktree removal is sequenced before branch deletion here at the call site because the local branch cannot be deleted while it is still checked out in a worktree. Git imposes no working-directory condition of its own on the removal: `git worktree remove` deletes a worktree that is a shell's current working directory, with or without `--force`, leaving that shell standing in a path that no longer exists. The protection against that is ours, not git's — `worktree-remove` refuses with `error: cwd_inside_removal_target` when the process cwd is the removal target or any directory beneath it, the refusal is NOT overridable by `--force`, and the remedy is to change directory out of the worktree and re-run. The consolidated verbs are designed to be invoked after worktree removal (they target the main checkout); the `worktree-remove` verb handles the worktree removal step before these cleanup verbs run. `branch-sync-state` and `prune-local-and-remote-ref` run post-removal against the main checkout: `branch-sync-state` falls back to a main-checkout probe for the `origin/{branch}` and `origin/{base}` containment reads so a removed worktree still returns `remote_absent_landed`/`remote_absent_unverified` with `barrier_action: skip`, and `prune-local-and-remote-ref` tolerates an already-deleted local branch (verified via `show-ref`) and still prunes `refs/remotes/origin/{head_branch}`.

**Executor regeneration is owned by neither `integrate_into_main` nor this step.** `integrate_into_main` performs the plan-dir move-back only and does NOT regenerate the executor. On-main executor regeneration is performed by the project-level `project:finalize-step-sync-plugin-cache` step (order 85) after the cache sync, in both worktree and no-worktree finalize flows, because the executor is per-tree derived state (generated, never file-moved onto main) per ADR-002.

See `workflow-integration-git/standards/worktree-handling.md` for the worktree-specific application of this rule (path convention, never-edit-main-checkout invariant, cleanup ordering rationale).

## Merge-Mutex Hold Window (widened)

The cross-plan merge mutex (`plan-marshall:manage-locks:merge_lock`) is held across the **full staleness-exposure window**, not just the merge call. Under the default `merge_hold_window == full_window_release_at_waits`, PR-mode branch-cleanup **acquires the lock before the first staleness-creating operation** (see § "Acquire the Merge Mutex" below) and holds it through to the merge. **A hold ends at the merge**: the lock is released as soon as the merge has landed, BEFORE the post-merge CI wait (§ "Wait for Merge CI"), so the wait runs outside the hold and a waiting second plan observes the mutex free while it runs. Which operation is the first staleness-creating one depends on `use_merge_queue`, because that knob decides whether a rebase happens at all (§ "Rebase Branch onto Base"): on the default `false` path it is the pre-merge force-push, so the hold spans `rebase → force-push → CI wait → merge`; on the `true` path there is no rebase and no force-push, so the hold spans `CI snapshot → enqueue → queue landing` until the landing is observed merged, or ends at the enqueue when the enqueue is unobserved (invariant 4). The acquire point is the same either way — the section below — and so is everything the four invariants require. This closes the exposure window the previous narrow hold left uncovered: the old flow acquired the lock only at the Pre-Merge Gate, AFTER rebase → force-push → CI wait had already run, so `origin/{base_branch}` could advance under a concurrent plan during the CI wait and the merge would land stale. Both the auto path (`final_merge_without_asking == true`) AND the interactive path acquire the lock — the interactive path previously never locked.

The widened hold obeys four invariants:

1. **Release-and-FIFO-re-enqueue at every operator-wait / loop-back boundary before the merge dispatch.** The lock is held ONLY across non-interactive spans. Before EVERY `AskUserQuestion` that precedes the merge dispatch (the Pre-Rebase Confirmation Gate, the re-review-timeout trigger-A gate, the Pre-Merge Confirmation Gate, the Pre-Merge Review-Completeness Barrier ask gate, and the merge-queue budget-exhaustion escalation), before every loop-back boundary (the loop-back-to-phase-5 disposition AND the Pre-Merge Review-Completeness Barrier's fail-closed loop-backs — both the pending-findings one and the structural-refusal one), and before every **terminating defer** that settles without merging (the barrier's UNKNOWN and pending-findings "Defer merge" branches), the orchestrator releases the lock **if held** and re-enqueues via the FIFO admission queue (preserving FIFO position). On resume it RE-ACQUIRES through the same FIFO poll loop and **re-validates** before merging — re-running `baseline-reconcile`, and re-rebasing when `origin/{base_branch}` advanced during the released window **and this run's `use_merge_queue` is `false`**. On the merge-queue path the re-rebase is the queue's job, exactly as the initial rebase is (§ "Rebase Branch onto Base"), so the re-validation re-runs the classifier and merges without rebasing; the classifier re-run is not optional on either path, because it is what anchors the merge decision to the current base. Releasing before the interactive wait is what prevents a held lock from blocking every other plan while this plan waits on a human. (At the Pre-Rebase Gate the lock is normally not yet held, so the guard issues no release there; it is stated uniformly for robustness.) The **Unobserved enqueue** prompt (§ "Merge routing") follows the enqueue call, so this invariant does not govern it: it releases under invariant 4 and never re-acquires.

2. **Bounded hold with the `merge_hold_budget_seconds` knob.** `{hold_start}` is the acquire instant as an **integer POSIX epoch in seconds**, captured by a single standalone `date +%s` Bash call issued immediately after `acquire` returns `admission: admitted` — never an ISO-8601 string. `acquire` returns no timestamp, so this call is the only source of the value, and `merge_lock budget-reclaim` declares `--hold-start` as an epoch float: an ISO-8601 value is an argparse rejection (exit 2) before the lock is touched. This is the one binding of `{hold_start}`; every other site in this document and in [`branch-cleanup-rereview.md`](branch-cleanup-rereview.md) refers to it rather than defining its own. The orchestrator tracks elapsed-since-acquire as a fresh `date +%s` minus `{hold_start}`. **A hold ends at the merge**: the budget bounds the window up to the merge, and the release at the merge (§ "Wait for Merge CI") ends the hold, so the post-merge CI wait is never part of the bounded hold. When a legitimate wait before the merge would push the held duration past `merge_hold_budget_seconds` (default 3600s), it releases + FIFO-re-enqueues + escalates via `AskUserQuestion` rather than continuing to hold. `{hold_start}` measures THIS plan's own hold and exists only once this plan is admitted, so it is never the value the waiter-side reclaim below passes.

A waiter blocked on ADMISSION past budget attempts the waiter-side reclaim. A blocked waiter has no `{hold_start}` — `acquire` never admitted it — and no `merge_lock` read reports the holder's acquire instant either: the lock file records only the holder's `plan_id`, and neither `check` nor `queue-list` carries an acquire timestamp. The reclaim's `--hold-start` is therefore `{admission_wait_start}`: the waiter's own acquire-wait start as an **integer POSIX epoch in seconds**, captured by a single standalone `date +%s` Bash call issued immediately before the first `acquire` of the FIFO poll loop (§ "FIFO poll/backoff loop" issues it there). This is the one binding of `{admission_wait_start}`. The value fits the verb's arithmetic: `budget-reclaim` measures `now` minus `--hold-start` against `--hold-budget-seconds` and, once due, evicts only a provably `stale` holder while refusing a `fresh` or `unknown` one. A holder that blocked the waiter's first poll acquired no later than `{admission_wait_start}`, so the elapsed the waiter measures never exceeds that holder's real hold and the reclaim is never due early against it; a holder admitted during the wait can read as due sooner, and the staleness gate still refuses it unless it is provably dead. `{budget}` is `merge_hold_budget_seconds`:

```bash
python3 .plan/execute-script.py plan-marshall:manage-locks:merge_lock budget-reclaim \
  --plan-id {plan_id} --hold-start {admission_wait_start} --hold-budget-seconds {budget}
```

On `action: released` (the recorded holder was provably stale and has been evicted and dequeued) re-poll `acquire`. The reclaim consults the main-anchored `holder_staleness` verdict through the observed-file sidecar arbitration, so a live-but-slow holder is never force-released here — the orchestrator-layer budget bounds a live holder by releasing its OWN hold, while the reclaim bounds a dead holder no release can reach.

3. **FIFO fairness preserved** via the existing admission queue (`merge_queue.json`); the serialized-structure-is-front invariant (`merge_lock._fifo_front`) is unchanged, so a release-then-re-enqueue keeps the plan's place in line.

4. **Give up the admission on every abort — release only a lock this run holds.** EVERY error / abort path — rebase conflict, force-push rejected (lease violation), `safe-merge` failure, worktree-remove failure, classifier error — and every skip / defer exit that settles without merging — the budget-exhaustion "Skip merge" (§ "Budget-exhaustion escalation"), the interactive "No, skip merge" (§ "Interactive merge prompt"), and trigger-A's `defer` policy and "Defer merge" selection ([`branch-cleanup-rereview.md`](branch-cleanup-rereview.md)) — gives up this plan's merge admission before returning. The verb depends on what this run holds at that point:

   - **This run holds the lock** (it was admitted and has not released since) → `merge_lock release --plan-id {plan_id}`, which removes the lock and this plan's FIFO entry.
   - **This run does not hold the lock** → `merge_lock dequeue --plan-id {plan_id}` (see `plan-marshall:manage-locks` Canonical invocations → `merge_lock dequeue`), which removes this plan's FIFO entry, never reads, creates or removes `merge.lock`, and returns `action: noop` when no entry is queued. A plan whose admission wait was abandoned is still in the FIFO queue, and the dead-waiter prune keeps such an entry rather than guessing: `queue-list`'s `retention` field names the marker that keeps it (`plan_dir`, `git_marker`, `none`, or `unknown` when the predicate cannot be consulted), so a `git_marker` entry — no plan directory, but git plumbing still under its worktree — is visible as retained while every waiter behind it stays blocked, and it never expires on its own. The exit is the `dequeue` issued here when the plan returns, or the one named in the `not_fifo_front` reply's `queue_front.exit_command` field when an operator reads it from a waiting plan; that reply also names the entry's `liveness` and `retention`, so the waiter is told which entry holds it and why instead of polling to budget. Never `release` on this arm: `release` unlinks `merge.lock` whenever the recorded holder equals `{plan_id}`, so on a path that never acquired it would delete a lock a concurrent finalize session for the same plan holds (the same reason § "FIFO poll/backoff loop" dequeues on an acquire `status: error`).

   Log the cleanup's returned `status` and `action`. A `status: error` from either verb is surfaced beside the path's own outcome, never in place of it and never dropped: it means this plan's FIFO entry may still be queued. The same give-up, with no re-acquire, applies at the two post-enqueue stops — the **Landing-gate failure path** and the **Unobserved enqueue** prompt — because once the merge-queue enqueue call is issued the platform owns the merge.

`merge_hold_budget_seconds` and `merge_hold_window` are declared in this step's `configurable:` frontmatter; their seed-into-`marshal.json` assertion is owned by deliverable 6's `test_config_defaults.py` (single test owner). The narrow legacy hold is still available via `merge_hold_window == pre_merge_only` (acquire only at the Pre-Merge Gate, as the pre-widening flow did).

## Merge-Authorization Roster

Every mechanism by which an operator (or a policy standing in for one) authorizes advancing a tree past a merge gate. This section is the **declared population**: membership lives here and nowhere else, and the derivation guard in `test/plan-marshall/phase-6-finalize/test_merge_authorization_roster.py` parses these rows rather than carrying a hardcoded list, so a mechanism added here is covered automatically.

Each row leads with its backticked `{kind}` token and carries four machine-checkable claims — `head_bound:` (is this authorization bound to a specific tree), `bound_via:` (which mechanism binds it), `authorizes:` (which **gap class** the ruling covers), and `site:` (where that mechanism lives).

- `barrier-ask-override` — head_bound: yes — bound_via: grant — authorizes: review-barrier-gap — site: § Pre-Merge Review-Completeness Barrier, `{barrier_mode} == ask` → "Merge anyway (record reason)". Granted at the live HEAD alongside the existing WARNING decision-log line, and checked by the barrier before any blocked path proceeds. **Two further sites mint this same kind over the same gap class**, both on the structural-refusal path: the barrier's own structural prompt → "Accept the coverage gap (record reason)" (§ "Structural refusal — RE-TRIAGE is not a remedy"), and the finalize dispatcher's `escalate_ask{reason: refusal_structural}` hook → the same option (phase-6-finalize SKILL.md item 7a). ⚠ Named in plain text **deliberately without a link**: this row's `site:` claim is machine-resolved from its FIRST markdown link, so linking a secondary site silently re-points the derivation guard at the wrong document. The roster enumerates authorization **mechanisms**, one row per `{kind}`, not one row per call site — so these are recorded for the reader while the row's `site:` keeps naming the primary one the guard checks.
- `pre-merge-consent` — head_bound: yes — bound_via: grant — authorizes: merge-action — site: § Pre-Merge Confirmation Gate → "Yes, merge" (`{merge_consent} = explicit_yes`). Granted at the live HEAD so a re-rebase between consent and merge — the release-before-wait / re-acquire path — lapses the consent instead of silently carrying it onto a different tree.
- `red-ci-override` — head_bound: yes — bound_via: grant — authorizes: red-ci-gate — site: § "CI gate before the merge", its immediate-merge (`use_merge_queue == false`) authoritative arm → "Merge anyway — override red CI". Granted at the live HEAD before the override proceeds. The merge-queue arm has no such grant and needs none: its snapshot is non-authoritative and never blocks, so there is nothing to override.
- `rereview-timeout-override` — head_bound: yes — bound_via: grant — authorizes: rereview-timeout — site: [`branch-cleanup-rereview.md`](branch-cleanup-rereview.md) § "On re-review timeout (trigger A)" — BOTH the `re_review_on_timeout: proceed` policy branch and the `ask` → "Merge anyway — proceed unreviewed" selection. Granted at the re-resolved `{head_sha}`.
- `automatic-review-force-done` — head_bound: yes — bound_via: head_dependent — authorizes: find-step-completion — site: [`automatic-review/SKILL.md`](../../automatic-review/SKILL.md) § "Force-done with an explicit recorded reason". Bound by that step's own `head_dependent: true` declaration and its persisted `--head-at-completion`, and the barrier re-derives participation from the provider rather than trusting the record — so it needs no grant of its own.
- `final_merge_without_asking` — head_bound: n/a — bound_via: out_of_class — authorizes: merge-action — site: the `default:branch-cleanup` step param. Standing config that authorizes a *policy* rather than a specific tree, so it falls outside the HEAD-bound class and is recorded here rather than granted.

The verb backing every `bound_via: grant` row is `manage-status merge-authorization` — see `manage-status` Canonical invocations → `merge-authorization — grant` / `merge-authorization — check`.

### Gap classes — why HEAD-binding alone is not authorization

**`authorizes:` is what a check site routes on; `head_bound:` only says the ruling has not gone stale.** The two claims answer different questions and BOTH must hold. Every `bound_via: grant` site passes its row's `authorizes:` token as `--gap-class`, every check site passes the token for the gap IT is reporting, and a record is admissible only when the two agree at the current HEAD.

Routing on HEAD-validity alone is a fail-open shape, not a conservative one. Read the rows above in EXECUTION order: `red-ci-override` is granted at the CI gate, `rereview-timeout-override` at the trigger-A timeout, and `pre-merge-consent` at the Pre-Merge Confirmation Gate — all three BEFORE the Pre-Merge Review-Completeness Barrier, and all three at the same HEAD it is about to gate, because nothing rebases in between. `pre-merge-consent` is the sharpest case: on the default interactive path it is granted on every single "Yes, merge", so a barrier that admitted any HEAD-valid record would find one on every ordinary merge and skip its own disposition universally. A routine merge confirmation, given before the operator was ever shown the participation gap, would authorize past it — the same defect the HEAD binding exists to remove, re-entered through the side door.

The `check` verb stays deliberately kind-agnostic for the reason it always did: it returns EVERY record, so `lapsed_kinds` still names every expired sibling and a valid-but-wrong-gap record is reported in `inadmissible_kinds` rather than hidden. Admissibility narrows the ROUTING, never the REPORT.

`--granted-over` and `--gap-class` are complementary, not redundant: `--granted-over` is free prose naming the specific gap instance the operator saw (the pending count, the `unproven_bots` list), for a human re-evaluating the ruling against a later delta; `--gap-class` is the comparable machine token naming WHICH GATE was answered. Prose is not comparable, so routing never reads it.

## Mode Detection

Check whether `create-pr` appears in `manifest.phase_6.steps` (already available from SKILL.md Step 2 manifest read):

- **PR mode** (`create-pr` IS in `manifest.phase_6.steps`): Full PR merge workflow — merge PR, wait for CI, clean up branches.
- **Local-only mode** (`create-pr` is NOT in `manifest.phase_6.steps`): PR creation and merging are handled outside this workflow. Only switch to base branch, pull latest, and remove the local feature branch.

---

## Execution: PR Mode

Applies when `create-pr` is present in `manifest.phase_6.steps`.

### Gather Context

Collect all information needed for the user confirmation dialog.

#### Get PR state

```bash
python3 .plan/execute-script.py plan-marshall:tools-integration-ci:ci --project-dir {worktree_path} pr view
```

Extract: `pr_number`, `pr_url`, `state` (open/merged/closed), `head_branch`, `base_branch`.

If no PR found (status: error) → there is nothing to clean up on the remote side. Record the no-op outcome and return via **Mark Step Complete** with:

```text
--outcome done --display-detail "no PR, nothing to clean up"
```

Log the decision:
```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  decision --plan-id {plan_id} --level INFO --message "(plan-marshall:phase-6-finalize) Branch cleanup: no PR found for current branch, nothing to clean up"
```

#### Check for other open PRs using this branch

```bash
python3 .plan/execute-script.py plan-marshall:tools-integration-ci:ci --project-dir {worktree_path} pr list --head {head_branch} --state open
```

Extract the details of other open PRs (excluding the current PR), and read `total` **together with** `truncated` rather than on its own: on GitHub `total` is a complete count only when `truncated: false`, and a `truncated: true` listing is a page whose `total` is a floor. GitLab reports no `truncated` field and its listing stays page-bounded. See [`tools-integration-ci/standards/pr-operations.md`](../../tools-integration-ci/standards/pr-operations.md) § "`truncated` — a page is not a population".

### Conflict-Severity Classifier

**Only runs when `state == open`** (when `state == merged` no rebase is planned and the classifier is skipped). On that merged path bind `{classification} = unclassified` and `{decision} = needs_user` before the gate call below, so the local-cleanup confirmation is composed rather than refused for an unbound input; the gate then asks its merged-state question and plans local cleanup only.

This section dispatches the existing `baseline-reconcile` probe to classify the upcoming rebase against `origin/{base_branch}` and decide whether the User Confirmation Gate below must fire interactively or may be bypassed.

#### Read the auto-proceed threshold

The `auto_rebase_threshold`, `pr_merge_strategy`, `final_merge_without_asking`, `admin_merge_on_stuck_state`, `use_merge_queue`, `merge_queue_wait_budget_seconds`, `merge_hold_window`, `merge_hold_budget_seconds`, and `pre_merge_comment_barrier` params are all step-owned params of the `default:branch-cleanup` step. **The enumeration above is closed**: it names every `configurable:` key this document consumes, so every later read in this document names a member of THIS list and re-uses THIS `params` object rather than resolving one of its own. A key that is read anywhere below but missing from this enumeration is a defect in this section, not in the reading site. Read them from the plan-local execution-manifest step-params snapshot in a single one-stop call (the same `params` object is reused at the mutex-acquire, merge-strategy, CI-wait-strategy, pre-merge-gate, review-barrier, Merge-routing, queue-landing-gate, and post-merge-cleanup reads below):

```bash
python3 .plan/execute-script.py plan-marshall:manage-execution-manifest:manage-execution-manifest \
  step-params get --plan-id {plan_id} --phase 6-finalize --step-id branch-cleanup
```

Read `auto_rebase_threshold` off the returned `params` object as `{threshold}`. Default: `no_overlap_only`. Accepted values:

- `no_overlap_only` — auto-proceed only when classifier returns `classification: no_overlap`.
- `auto_resolvable` — also auto-proceed when classifier returns `classification: overlap_no_content_conflict` AND `auto_reconcilable: true`.
- `never` — always prompt the user; skip the classifier entirely. This is the legacy opt-out for users who prefer the unconditional gate.

The param's lifecycle: the default is declared in this step's `configurable:` frontmatter (resolved by the `plan-marshall:extension-api:configurable_contract` parser, which the `get_default_config()` finalize-step seed delegates to), is snapshotted into the manifest at compose time, is read at runtime via the manifest `step-params get` call above, and is operator-visible in `.plan/marshal.json` under the `default:branch-cleanup` step's nested param object (seeded by `manage-config init` / `sync-defaults`). This document is the authoritative description of the threshold's effect on the gate, not its storage — the `configurable:` declaration owns the default.

#### Threshold-driven bypass (when `{threshold} == never`)

When `{threshold} == never`, skip the classifier dispatch entirely and force `{decision} = needs_user` with `{classification} = unclassified` (no classification was produced, and the gate is told that rather than given an invented one). Log the bypass:

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  decision --plan-id {plan_id} --level INFO --message "(plan-marshall:phase-6-finalize) Branch cleanup: classifier bypassed (threshold=never), confirmation gate will fire"
```

Then proceed directly to the **User Confirmation Gate**.

#### Dispatch the classifier (when `{threshold}` != `never`)

```bash
python3 .plan/execute-script.py plan-marshall:workflow-integration-git:git-workflow \
  baseline-reconcile --plan-id {plan_id} --no-emit
```

`--no-emit` suppresses Q-Gate finding emission (those are a phase-2-refine concern; branch-cleanup consumes the classification directly).

Parse the TOON return for fields `classification`, `auto_reconcilable`, `conflict_count`, `conflicts[]`, `upstream_commit_count`.

Branch on the returned `status` **before** parsing `classification` — the wrapper prints the payload through a helper that always exits 0, so an "if the script exits non-zero" test never fires and a skipped or errored payload carries no `classification` field to parse:

- **`status: error`** → STOP and return the error TOON to the dispatcher verbatim. Do NOT silently fall back to `needs_user` on classifier failure — a broken probe is a different signal than a real conflict and must surface as an error so the user can repair the environment. Record the stop (§ "Mark Step Complete", Branch G) with this reason, then return the error.
- **`status: skipped`** → force `{decision} = needs_user` with `{classification} = unclassified`, and log the returned `reason`. A skip is the probe declining to classify (no worktree, no remote, a failed fetch, an unresolvable HEAD, or an unresolvable merge base), which is not evidence that the rebase is safe — and it is not a classification, so the gate is told so explicitly rather than given an invented one.
- **`status: success`** → proceed to parse `classification`.
- **`status: success`** → proceed to parse `classification`.

#### Compute the gate decision

Apply the following rules in order; the first match wins:

- `classification == no_overlap` → `{decision} = auto_proceed` (regardless of threshold, except `never` which already short-circuited above).
- `classification == overlap_no_content_conflict` AND `auto_reconcilable == true` AND `{threshold} == auto_resolvable` → `{decision} = auto_proceed`.
- `classification == overlap_no_content_conflict` AND `{threshold} == no_overlap_only` → `{decision} = needs_user` (the threshold opts out even for an auto-reconcilable overlap — `auto_reconcilable` is a non-mutating capability signal, so an `overlap_no_content_conflict` always reports `auto_reconcilable == true`; the probe never performs the reconcile itself, that is `worktree-rebase-to`'s job).
- `classification == overlap_with_content_conflict` → `{decision} = needs_user` (genuine conflict requiring human resolution).

`{classification}` is therefore always one of the classifier's three verdicts **or** the literal `unclassified`, which the two bypass paths above set: `{threshold} == never` (the classifier is skipped) and `status: skipped` (the classifier declined). Those paths must still ask the operator, and the gate accepts `unclassified` as the honest answer rather than requiring a classification nobody produced.

#### Compose the gate question (the gate script owns the prompt)

The classifier verdict is read **before** any question is composed: `needs_user` is not a detail of the prompt, it is the reason the prompt exists. Hand the verdict to `plan-marshall:phase-6-finalize:conflict_gate gate`, which composes the question from it and returns the plan that question describes:

```bash
python3 .plan/execute-script.py plan-marshall:phase-6-finalize:conflict_gate gate \
  --plan-id {plan_id} --classification {classification} --decision {decision} \
  --conflicts "{conflicts}" --base {base_branch} --threshold {threshold} \
  --use-merge-queue {use_merge_queue} --state {state} \
  [--head-branch {head_branch}] [--pr-url {pr_url}]
```

Pass the read value as `true` or `false`; when the step-params read failed, pass `unreadable` — the gate coerces any token outside the declared boolean pair to the unreadable setting, which fails closed to the stop route and never to a direct merge.

Branch on the returned `merge_route` first, then on `question_required`:

- **`merge_route: stop`** (`state == open`): the gate returned a terminal stop with `merge_stop_reason` instead of a question. A stop fires only for a content conflict beside a required merge queue, or for an unreadable `use_merge_queue` (fail-closed), and never for another `needs_user`. Do NOT render an `AskUserQuestion` and do NOT authorize any action: take the stop outcome stated in § "Rebase Branch onto Base", which records the stop (§ "Mark Step Complete", Branch G).
- **`merge_route` not `stop` AND `question_required == false`** (`{decision} == auto_proceed`): no prompt fires. Carry the returned `plan_actions` and `queue_wait: permitted` forward to the sections below.
- **`merge_route` not `stop` AND `question_required == true`** (`{decision} == needs_user`, or `state == merged`): fire the `AskUserQuestion` rendering the returned `prompt_header`, `prompt_question`, `prompt_description` and `options[]`. ⛔ **Render them verbatim — never compose a prompt of your own and never reword an option.** The option labels ARE the authorization vocabulary (§ "Rebase Branch onto Base" → the authorization gate), so a reworded label authorizes nothing and the push is refused. A non-content `needs_user` beside a required merge queue takes this arm: it asks its own question and carries `merge_route: merge-queue`, never a direct merge; with no required queue its `merge_route` stays `safe-merge`.

Three facts the return fixes, each closing an observed untruth:

- **The question NAMES the conflict** — the conflicting files and the base. On `classification == overlap_with_content_conflict` with no `--conflicts` the verb refuses (`error: conflict_files_required`), because a prompt that cannot state the conflict is the prompt this gate exists to replace.
- **`queue_wait: forbidden` on the content-conflict path.** On that path no merge-queue wait may follow the question — not as an offered option, not as the action the description names, and not as a wait after the answer. "Wait for the queue" is exactly what the operator was told to do while a PR that could not enter that queue was hand-rebased anyway. Every other `needs_user` verdict carries `queue_wait: permitted` and its route by the queue setting, so a required queue is waited on through the queue route, never bypassed by a direct merge.
- **The options name the actions they authorize** (`options[].authorizes`). Only the selected option's actions may be performed.

When the gate itself refuses, STOP and surface the refusal to the dispatcher — never fall back to a hand-written prompt, and never to the auto-proceed route. Record the stop (§ "Mark Step Complete", Branch G) with this reason, then return the error.

#### Log the classifier decision

Emit both a `[STATUS]` work-log entry (for grep-ability during a run) and a `decision` log entry (so the retrospective phase can audit the call):

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  work --plan-id {plan_id} --level INFO --message "[STATUS] (plan-marshall:phase-6-finalize) Branch cleanup: classifier={classification}, auto_reconcilable={auto_reconcilable}, threshold={threshold}, decision={decision}, conflict_count={conflict_count}"
```

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  decision --plan-id {plan_id} --level INFO --message "(plan-marshall:phase-6-finalize) Branch cleanup classifier: classification={classification}, auto_reconcilable={auto_reconcilable}, threshold={threshold}, decision={decision}, upstream_commits={upstream_commit_count}"
```

**On the two bypass paths those metric fields are `n/a`, never interpolated.** `{threshold} == never` and `status: skipped` produce no classifier metrics at all, so the two log lines above emit `classification=unclassified`, `auto_reconcilable=n/a`, `conflict_count=n/a` and `upstream_commits=n/a`. A line that interpolated a field the run never measured would read as a measurement — the same false-signal class this section exists to remove.

### Pre-Rebase Confirmation Gate

The pre-rebase gate decides whether the upcoming pre-merge preparation fires silently or prompts the operator for confirmation. What that preparation IS depends on `use_merge_queue` (§ "Rebase Branch onto Base"): `worktree-rebase-to → force-push-with-lease → ci checks wait` on the default `false` path, and a `ci checks status` snapshot alone on the `true` path, which performs neither rebase nor force-push. The gate is driven by the `auto_rebase_threshold` knob (read above in the **Conflict-Severity Classifier** section) and the classifier's `{decision}`; it is retained on both paths because the classifier's upstream-overlap reading informs the merge decision either way.

The merge step itself is governed by a separate gate (see **Pre-Merge Confirmation Gate** below) routed by the orthogonal `final_merge_without_asking` knob. The two gates are independent: a permissive `auto_rebase_threshold` does NOT imply a permissive merge gate, and vice versa.

The gate is **mandatory when `{decision} == needs_user`** (genuine conflict, classifier-bypassed threshold, or `state == merged` re-entry path where there is no rebase to perform but the operator is asked to confirm local cleanup) and **bypassed when `{decision} == auto_proceed`** (clean or auto-resolvable rebase under a permissive threshold).

#### Auto-proceed path (`{decision} == auto_proceed`)

When the classifier returned `{decision} == auto_proceed`, skip the `AskUserQuestion` block entirely and log the bypass:

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  decision --plan-id {plan_id} --level INFO --message "(plan-marshall:phase-6-finalize) Branch cleanup: pre-rebase auto-proceed (classification={classification}), pre-rebase confirmation gate bypassed"
```

Then proceed directly to **Safety Check: Other Open PRs**.

#### Interactive path (`{decision} == needs_user` OR `state == merged`)

The prompt IS the `gate` verb's return, rendered verbatim (§ "Compose the gate question" just above): its `prompt_header`, `prompt_question` and `prompt_description` name the PR, the branch/base pair and — on a content conflict — every conflicting file, and its `options[]` are the operator's choices, each already carrying the actions it authorizes. Nothing is composed here by hand.

Two things this path does NOT do, because both were observed on a real run:

- **It never describes preparation the run will not perform.** A prompt may not state that nothing will happen while an unresolved content conflict is in fact hand-rebased and force-pushed later; the gate's `prompt_description` states the conflict instead.
- **It never offers, or takes, a merge-queue wait on the content-conflict path** (`queue_wait: forbidden` there). Waiting for a queue is not an action the operator can choose for a content conflict; a non-content `needs_user` keeps its own route (`merge-queue` when a queue is required, `safe-merge` otherwise), never a direct merge beside a required queue.

**Authorization binds each action — on the route that performs it.** On the `safe-merge` route the selected option is checked against the action BEFORE the action runs — `push-authorization --action rebase` before the rebase and `--action force-push` before the push (§ "Rebase Branch onto Base"). An answer that authorizes neither (the "Stop" option) ends the run here: log it, release the merge admission per § "Merge-Mutex Hold Window" invariant 4, record the decline (§ "Mark Step Complete", Branch C), and return. On the `merge-queue` route no local rebase or force-push runs, so no local-action `push-authorization` check is issued there: the selected option label itself decides whether the run continues to the queue route or ends here, and the queue enqueue's own `push-authorization --action merge-queue` check (§ "Merge routing") requires the affirmative "Proceed through the required merge queue" selection before enqueueing; "Stop — do not enqueue the pull request" ends the run here. A refusal from that check on the safe-merge route is a STOP (§ "Mark Step Complete", Branch G), never a reason to proceed on a separate consent given at the question.

**A content conflict changes the routing, and ONLY the routing.** On the conflict path the selected option is checked per action (§ "Rebase Branch onto Base"): an answer that names neither action ends the run as a decline (§ "Mark Step Complete", Branch C), because nothing may be rebased or pushed on it. On the merged-cleanup path there is no remote action to authorize at all, so the branch taken is the selected LABEL itself — "Yes, clean up the local branch" runs the local cleanup, "No, skip" ends the run — never the emptiness of an `authorizes` list. The non-content merge-queue question is likewise label-decided, because its "Proceed through the required merge queue" option authorizes no local push. A refusal from the per-action check is a STOP (§ "Mark Step Complete", Branch G), never a reason to proceed on a separate consent given at the question.

**If the operator declines** — "Stop — leave the branch and PR as they stand" or "Resolve the conflicts myself, then re-run finalize" on the conflict path, "Stop — do not enqueue the pull request" on the non-content merge-queue path, "No, skip" on the merged-cleanup path:
```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  decision --plan-id {plan_id} --level INFO --message "(plan-marshall:phase-6-finalize) Branch cleanup skipped: user declined at pre-rebase gate"
```
→ Done, return. Record the decline (§ "Mark Step Complete", Branch C). Nothing is rebased, pushed, queued or merged; the branch, the pull request and the checkout stay as they are, and finalize can be re-run later.

### Safety Check: Other Open PRs

This check gates a destructive remote-branch deletion, so it **fails closed**. Two separate observations abort it, and only one observation lets cleanup proceed: a listing that enumerated the whole population and found no other open PR. An unenumerable population takes the **same** abort path as a positive count — never the proceed path.

**Trigger 1 — other open PRs were found** using this branch as head:

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  work --plan-id {plan_id} --level WARNING --message "[WARNING] (plan-marshall:phase-6-finalize) Branch cleanup aborted: {count} other open PR(s) use branch {head_branch}"
```

**Trigger 2 — the population was not enumerated.** On GitHub a `truncated: true` listing is a page cut off at `--limit`, so its `total` is a floor and a zero count proves nothing about the branch's dependants. Re-read at a higher `--limit` first; abort when it still comes back truncated — the abort stated below, which records the stop (§ "Mark Step Complete", Branch G):

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  work --plan-id {plan_id} --level WARNING --message "[WARNING] (plan-marshall:phase-6-finalize) Branch cleanup aborted: open-PR listing for branch {head_branch} is truncated at limit {limit}, so the population was not enumerated"
```

This trigger is GitHub-only, because the field it reads is. GitLab reports no `truncated` field at all — do not look for one there; on that provider the check rests on Trigger 1 alone.

→ Abort cleanup on **either** trigger. On Trigger 1 the user was already informed about those PRs in the confirmation dialog but confirmed anyway — however, deleting a branch with dependent PRs is too destructive. Log the trigger. Record the stop (§ "Mark Step Complete", Branch G) with this reason, then return the error.

### Read PR Merge Strategy

Read `pr_merge_strategy` off the `default:branch-cleanup` step's param object — the same `params` object resolved by the one-stop `step-params get` call in the **Conflict-Severity Classifier** section above (re-issue the call if the value was not retained):

```bash
python3 .plan/execute-script.py plan-marshall:manage-execution-manifest:manage-execution-manifest \
  step-params get --plan-id {plan_id} --phase 6-finalize --step-id branch-cleanup
```

Extract `pr_merge_strategy` from the returned `params` object as `{pr_merge_strategy}` (default: `squash`). Valid values: `squash`, `merge`, `rebase`.

### Acquire the Merge Mutex (before the first staleness-creating operation)

**Only if `state == open` AND `merge_hold_window == full_window_release_at_waits`** (the default). Read `merge_hold_window`, `merge_hold_budget_seconds`, and `merge_queue_wait_budget_seconds` off the same one-stop `step-params get` `params` object resolved in the **Conflict-Severity Classifier** section above. When `merge_hold_window == pre_merge_only`, SKIP this section — the lock is acquired later, at the Pre-Merge Gate, exactly as the legacy narrow flow did.

This is the widened-hold acquire point: it takes the cross-plan merge mutex before the first staleness-creating operation, so the lock spans the entire remaining window through the merge. On the default `use_merge_queue == false` path that first operation is the rebase force-push and the window is `force-push → CI wait → merge`, ending at the merge; on the `use_merge_queue == true` path no rebase or force-push happens (§ "Rebase Branch onto Base") and the window is `CI snapshot → enqueue → queue landing` until the landing is observed merged, or ends at the enqueue when the enqueue is unobserved (§ "Merge-Mutex Hold Window" invariant 4). The post-merge CI wait runs after the release and is never inside the hold. The acquire is unconditional across both — the enqueue is itself a merge action, and a plan that enqueued while another held the mutex would land against a base the mutex exists to pin. It runs on BOTH the auto (`final_merge_without_asking == true`) and interactive paths — the interactive path previously never locked. The Pre-Rebase Confirmation Gate has already resolved above (an operator wait that completed while NO lock was held), so acquiring here does not hold the lock across a human prompt.

Acquire via the FIFO admission queue exactly as documented in **Budget-exhaustion escalation** below — the same bounded admission wait, bounded by `merge_queue_wait_budget_seconds`. The wait runs inside the script: each call repeats whole non-waiting admission attempts for up to `{per_call}` seconds, where `{per_call}` is the remaining `{wait_budget}` capped at the verb's 480-second per-call bound:

```bash
python3 .plan/execute-script.py plan-marshall:manage-locks:merge_lock acquire \
  --plan-id {plan_id} --wait-seconds {per_call}
```

Follow the **FIFO poll/backoff loop** and **Budget-exhaustion escalation** procedure (see the Pre-Merge Gate section below for the canonical admission-loop body — re-issue `acquire --wait-seconds {per_call}` while it returns `admission: blocked` within budget, evaluate the `admission` discriminator after each call, fall back to the last-resort `AskUserQuestion` on budget exhaustion, and on an acquire `status: error` run the dequeue-only `merge_lock dequeue` cleanup — never `release`, which would delete a lock a same-plan session created after the refused attempt — before stopping). On `admission: admitted`, **bind `{hold_start}` immediately with a single standalone `date +%s` Bash call** — its integer POSIX-epoch-seconds output is the value (§ "Merge-Mutex Hold Window" invariant 2 owns this binding) — so the `merge_hold_budget_seconds` bound (see § "Merge-Mutex Hold Window") can be tracked across the held window, then continue to **Rebase Branch onto Base** below. The lock is now held; every operator-wait path and every abort path from here on obeys the release invariants in § "Merge-Mutex Hold Window".

### Rebase Branch onto Base

**Only if `state == open`**: Rebase the feature branch onto the latest base branch before merging so the merge lands as a linear-history append. The rebase serves exactly two purposes — the merged history is linear, and CI runs against the exact commits that will land on the base branch.

**Whether it is performed is routed by `use_merge_queue`** — read `use_merge_queue` off the same one-stop `step-params get` `params` object resolved in the **Conflict-Severity Classifier** section above (default: `false`), beside the conflict gate's `queue_wait` verdict. The routing exists because both purposes above are already discharged by the merge queue when one is in use — the same reason the CI-gate section below downgrades the pre-merge CI wait to a non-authoritative snapshot on that path. Doing the work twice is not free: a rebase that actually replays rewrites every SHA on the branch, which re-stales every head-dependent verdict recorded during this finalize in one stroke (see [`verdict-currency.md`](verdict-currency.md) § "Ruling — the pre-merge rebase is conditional on the merge queue" for the ruling and its evidence).

**Observability (mandatory)** — immediately after the predicate above is evaluated and BEFORE the branch it selects is entered, emit one decision-log line naming the bound value, its provenance, and the branch about to run. Every branch emits it, from this one call site, so which route a run took is reconstructible from the log rather than inferred from the absence of a rebase:

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  decision --plan-id {plan_id} --level INFO --message "(plan-marshall:phase-6-finalize) Branch cleanup pre-merge rebase routing: use_merge_queue={use_merge_queue} (provenance: default:branch-cleanup step-params object, Conflict-Severity Classifier one-stop read) — running {rebase SKIPPED, the merge queue rebases and re-tests as the authoritative gate | worktree-rebase-to + force-push-with-lease, authoritative | stop: {queue_wait=forbidden conflicts with the required merge queue | use_merge_queue is unreadable — fails closed, never a direct merge}}"
```

- **`queue_wait: forbidden` beside a required merge queue (a content-conflict `needs_user` with `use_merge_queue == true`), or an unreadable `use_merge_queue`** — STOP before any rebase or force-push. The content-conflict verdict forbids a merge-queue wait while the required queue forbids a direct `safe-merge` (queue_wait=forbidden conflicts with the required merge queue); the routing selects no `--route`, releases the merge admission (§ "Merge-Mutex Hold Window" invariant 4), and logs the stop reason named in § "Merge routing (`use_merge_queue`)". Record the stop (§ "Mark Step Complete", Branch G) with this reason, then return the error. An unreadable queue setting fails closed to the same stop and never routes a direct merge. A non-content `needs_user` beside a required queue is NOT this stop: it carries `queue_wait: permitted` and routes to `merge-queue` after its operator question, never to a direct merge.

- **`use_merge_queue == true`** (and `queue_wait` not forbidden) — SKIP the rebase and the force-push-with-lease below, and proceed directly to the CI gate. The queue rebases-and-re-tests the branch against the latest base as its own authoritative gate and refuses a still-red result, so a rebase here duplicates it while re-staling every recorded head-dependent verdict.

- **`use_merge_queue == false`** (default) — the rebase is **unconditional**: it runs every time the PR is still open, regardless of whether the branch was already up to date. The immediate `pr safe-merge` path below has no queue re-test, so this rebase plus the authoritative CI wait after it ARE what make the merged history linear and verified; nothing else discharges those purposes on this path. This also covers a `queue_wait: forbidden` verdict (a content conflict) on a base that does not require the queue: the immediate-merge preparation and merge route are unchanged. Proceed with the dispatch below.

Note that "unconditional" governs whether the verb is *called*, not whether history *moves*: `worktree-rebase-to` returns `action: noop` with HEAD unchanged when the branch already contained the base, so a call on an already-current branch re-stales nothing.

**On the `needs_user` route the rebase additionally needs the operator's authorization, checked here.** Before dispatching it, ask the gate for the action the run is about to take:

```bash
python3 .plan/execute-script.py plan-marshall:phase-6-finalize:conflict_gate push-authorization \
  --plan-id {plan_id} --answer "{the option label the operator selected}" --action rebase
```

`authorized: true` is the only admission; a refusal is a STOP (release the merge admission per § "Merge-Mutex Hold Window" invariant 4) — it is never a licence to rebase "just locally". Record the stop (§ "Mark Step Complete", Branch G) with this reason, then return the error. On the `auto_proceed` route no question fired, so the route itself is the authorization and this check is not issued: that is the only sense in which the rebase is unconditional.

Dispatch the rebase via the structured `worktree-rebase-to` verb so the result is consumed as a TOON payload (rather than ad-hoc shell parsing):

```bash
python3 .plan/execute-script.py plan-marshall:workflow-integration-git:git-workflow \
  worktree-rebase-to --plan-id {plan_id} --base {base_branch}
```

Parse the returned TOON and branch on `status`:

- `status: success` (including `action: noop` when the branch was already at the base, or `action: rebased` when the rebase produced a new history) → capture the payload's `upstream_commit_count` as **`{rebase_upstream_commit_count}`** — a distinct name from the `{upstream_commit_count}` the later classifier re-run binds, so the two cannot be confused at the fact sites that consume them (see § "Mark Step Complete" Branch A) — then continue to force-push-with-lease below.

  The payload also carries `executor_drift` / `executor_regenerated` / `executor_detail`: `worktree-rebase-to` refreshes the worktree's per-tree executor when the rebase changed the bundle script set. The refresh is non-fatal by contract, so an `executor_regenerated: false` alongside a non-empty `executor_detail` is a reported degradation, not a cleanup failure — log it and proceed. The full contract is [`../../workflow-integration-git/standards/worktree-handling.md`](../../workflow-integration-git/standards/worktree-handling.md) § "Post-Rebase Executor Refresh".
- `status: conflict` → ABORT cleanup with a fatal error (a stop: § "Mark Step Complete", Branch G). The rebase is left in progress with conflict markers so the user can inspect or abort manually. The classifier's merge-tree probe is best-effort — overlapping renames and a few other rare cases produce a clean probe but a real-rebase conflict. Log the returned `conflicts[]` file list and the conflict state:

  ```bash
  python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
    work --plan-id {plan_id} --level ERROR --message "[ERROR] (plan-marshall:phase-6-finalize) Branch cleanup: worktree-rebase-to onto {base_branch} produced conflicts in {conflicts} — resolve manually in the worktree (rebase is left in progress) and re-run finalize"
  ```

  Do NOT proceed with force-push, merge, or any cleanup. The conflicted rebase state is intentionally preserved so the user can resolve conflicts in the worktree and run `git rebase --continue` or `git rebase --abort` as appropriate. **Release-on-abort**: before returning, give up the merge admission per § "Merge-Mutex Hold Window" invariant 4 — `merge_lock release --plan-id {plan_id}` when the widened hold was acquired, and `merge_lock dequeue --plan-id {plan_id}` otherwise, never `release`. Record the stop (§ "Mark Step Complete", Branch G) with this reason, then return the error.

- `status: error` → ABORT cleanup with a fatal error (a stop: § "Mark Step Complete", Branch G) using the returned `error` and `message` fields:

  ```bash
  python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
    work --plan-id {plan_id} --level ERROR --message "[ERROR] (plan-marshall:phase-6-finalize) Branch cleanup: worktree-rebase-to failed - {error}: {message}"
  ```

  Do NOT proceed with force-push or merge. **Release-on-abort**: give up the merge admission before returning — release when this run holds the lock, `merge_lock dequeue` otherwise (§ "Merge-Mutex Hold Window" invariant 4). Record the stop (§ "Mark Step Complete", Branch G) with this reason, then return the error.

On a successful rebase, two gates run on the REBASED head before anything is pushed.

**Gate 1 — the operator's authorization, checked per action.** The rebase and the force-push are performed only when they are what the operator selected. Check the selection against each action, immediately before that action:

```bash
python3 .plan/execute-script.py plan-marshall:phase-6-finalize:conflict_gate push-authorization \
  --plan-id {plan_id} --answer "{the option label the operator selected}" --action force-push
```

`status: success, authorized: true` is the only admission. `error: push_not_authorized` names what the answer DID authorize (`option_authorizes[]`) or, for an answer that resolves to no gate option, the labels that would authorize this action (`authorizing_options[]`); `unknown_action` / `invalid_answer` are invocation refusals. ⛔ **A refusal is a STOP: do not rebase, do not push, and do not treat a consent given at the gate question as covering this action.** A free-text answer ("ok", "yes", "go ahead") resolves to no option and therefore authorizes nothing — matching is against the gate's own option labels, so a paraphrase is refused rather than read generously. Release the merge admission per § "Merge-Mutex Hold Window" invariant 4. Record the stop (§ "Mark Step Complete", Branch G) with this reason, then return the error. On the auto-proceed path no question fired, so the auto-proceed route itself is the authorization and this check is not issued.

**Gate 2 — pre-push freshness on the rebased head.** The rebase moved HEAD, so the `default:pre-push-quality-gate` stamp taken before the rebase covers a tree that no longer exists:

```bash
python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks pre-commit-verify-freshness \
  --plan-id {plan_id}
```

Only `status: fresh` and `status: exempt` admit the push. `stale` / `undecidable` STOP it with the returned `reason` surfaced: re-run the project's pre-push quality gate against the rebased head and re-check, rather than pushing a tree no successful build has observed. Give up the merge admission per § "Merge-Mutex Hold Window" invariant 4. Record the stop (§ "Mark Step Complete", Branch G) with this reason, then return the error. The push-refusal gate at the verb boundary is the backstop beside this one (see `workflow-integration-git` § "Push refusal"); this check is the call-site guard that runs before it.

With both gates passed, push the rewritten history with a lease guard via the `force-push-with-lease` verb (see `workflow-integration-git` Canonical invocations → `force-push-with-lease`):

```bash
python3 .plan/execute-script.py plan-marshall:workflow-integration-git:git-workflow \
  force-push-with-lease --plan-id {plan_id}
```

Parse the TOON output. On `status: rejected` (lease violation — remote moved since last fetch), ABORT cleanup and surface the error. On `status: error`, ABORT cleanup and return the error TOON verbatim to the dispatcher. On `status: success`, continue to the CI wait below. **Release-on-abort**: on either the `rejected` or `error` branch, give up the merge admission before returning — release when this run holds the lock, `merge_lock dequeue` otherwise (§ "Merge-Mutex Hold Window" invariant 4) — a lease violation means `origin/{base_branch}` moved, so holding the lock further would only block the plan that legitimately advanced it. Record the stop (§ "Mark Step Complete", Branch G) with this reason, then return the error.

**`head_not_validated_by_gate` is its own disposition, and it is not a generic abort.** The rebase rewrote HEAD, so the HEAD this force-push would ship is by construction not the one the pre-push quality gate stamped; the verb refuses rather than ship it. The refusal travels as `error_type: head_not_validated_by_gate` on THIS verb (the `push` and `commit --push` verbs report the same code under `error`) — match whichever key the verb you called emits. The remedy is a plan re-entry, never a retry of the push: record the `branch-cleanup` step as a loop-back to `6-finalize` with `--display-detail "rebase produced an ungated head: {recorded_head} -> {head}"`, release or dequeue the merge admission exactly as the abort branch above does, and return control to the dispatcher. The re-entry re-fires `pre-push-quality-gate` against the rebased tree (its `head_at_completion` re-entry row is what re-arms it), and the next pass force-pushes a HEAD the gate has actually seen.

#### CI gate before the merge

Reached from both routes above — after the force-push on the `use_merge_queue == false` path, and directly from the routing decision on the `true` path, which performed neither rebase nor force-push. Gate on CI before proceeding to merge. **How much CI wall-clock this gate spends is governed by `use_merge_queue`** — read `use_merge_queue` off the same one-stop `step-params get` `params` object resolved in the **Conflict-Severity Classifier** section above (default: `false`). When the merge queue is enabled, the platform rebases the branch and re-tests it against the latest base as its OWN authoritative CI gate (see § "Merge routing"), so a full-green pre-merge wait here is redundant with it — the pre-review full-green `ci-verify` wait is folded into the merge queue's authoritative CI.

**Observability (mandatory)** — immediately after the predicate above is evaluated and BEFORE the CI-gate branch it selects is entered, emit one decision-log line naming the bound value, its provenance, and the branch about to run. Which strategy a run took is otherwise unreconstructible from the log, because both branches call into `ci checks` and only the flags differ:

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  decision --plan-id {plan_id} --level INFO --message "(plan-marshall:phase-6-finalize) Branch cleanup CI-wait strategy: use_merge_queue={use_merge_queue} (provenance: default:branch-cleanup step-params object, Conflict-Severity Classifier one-stop read) — running {ci checks status snapshot, non-blocking | ci checks wait --adaptive, authoritative}"
```

- **`use_merge_queue == true`** — the merge queue's re-test is the authoritative CI. Do NOT block for full-green CI here; run only a cheap **not-obviously-red** snapshot so a branch that is ALREADY clearly failing is surfaced before it is enqueued, then proceed to the enqueue where the queue's authoritative CI runs:

  ```bash
  python3 .plan/execute-script.py plan-marshall:tools-integration-ci:ci --project-dir {worktree_path} checks status \
      --pr-number {pr_number}
  ```

  **Positive shape requirement.** This snapshot is usable when and only when the return carries `status: success` **and** an `overall_status` drawn from the handler's vocabulary — `pending` / `success` / `failure` / `none`. Every other shape STOPS this step with an error TOON (§ "Mark Step Complete", Branch G) — under one of two dispositions, because the two malformed shapes have different predicates:

  - **Non-`success` `status`** (including the exit-0 `status: error` return, which carries no `overall_status` at all): the § "Exit-code convention for every script call" middle clause governs, and the error TOON carries that return's stdout error envelope as emitted — every diagnostic field it holds, not a fixed subset.
  - **`status: success` with an `overall_status` that is absent or outside the vocabulary**: the middle clause does NOT reach this shape — its predicate is a `status` other than `success`, which this return does not satisfy. This step synthesizes its own shape error instead (`error: malformed_ci_snapshot`), naming the offending `overall_status` value or its absence.

  Do NOT fall through a missing `overall_status` into the enqueue: "no `overall_status`" is an unread gate, not a not-obviously-red one. On either shape, give up the merge admission per § "Merge-Mutex Hold Window" invariant 4. Record the stop (§ "Mark Step Complete", Branch G) with this reason, then return the error.

  **Provenance of that vocabulary — mirrored, and parity-guarded rather than trusted.** The four values are not authored here. They are the closed return set of `_derive_overall_status` — which is **not a single definition**: it is defined once per provider (today in `workflow-integration-github/scripts/_github_checks.py` and `workflow-integration-gitlab/scripts/gitlab_ops.py`), so the four values mirror a definition that itself has no cross-provider parity guard of its own. A hand-copied population standing in for an authoritative definition goes stale silently in both directions at once — a handler that gains a value makes this gate reject a valid snapshot, and one that loses a value makes it admit an unsupported one — and this gate exists precisely to STOP (§ "Mark Step Complete", Branch G) on a shape it cannot vouch for, so a stale list here is a false verdict either way. The list is therefore covered by a derivation guard: `test/plan-marshall/phase-6-finalize/test_branch_cleanup_merge_queue_routing.py` parses the values out of the sentence above, discovers every `_derive_overall_status` definition by scanning the bundle tree (so a provider added later joins the check on arrival rather than drifting outside a hand-written pair), derives each one's returned-literal set from its executable code via `ast` rather than from its prose, and asserts every derived set equals the documented one — so a handler change fails the build here instead of silently invalidating this gate, and a provider drifting away from its sibling fails too. Do NOT edit the list above without changing the handlers; the guard will reject it.

  Parse `overall_status` from the returned TOON. `pending`, `success`, and `none` all proceed straight to the merge routing without waiting — the queue re-tests regardless. A `failure` snapshot (CI has already gone clearly red on the current HEAD, which on this path is the un-rebased branch tip) logs the warning below but still proceeds; the merge queue will re-test and refuse a still-red HEAD, so this gate never hard-blocks — it only surfaces the early signal cheaply. This is the fold: the redundant full-green pre-merge CI wait is removed under the merge-queue path, leaving only this single non-blocking snapshot.

- **`use_merge_queue == false`** (default) — the immediate `pr safe-merge` path below has NO queue re-test, so the pre-merge CI wait remains the authoritative gate. Pass `--adaptive` so this wait seeds its ceiling from — and records its observed duration back into — the persisted `ci:wait` budget (the same #849 ratchet `ci_complete_precondition` drives), instead of the fixed `DEFAULT_CI_TIMEOUT`:

  ```bash
  python3 .plan/execute-script.py plan-marshall:tools-integration-ci:ci --project-dir {worktree_path} checks wait \
      --pr-number {pr_number} --adaptive
  ```

**Bash tool timeout**: pass the seam-resolved host cap (`harness bash-timeout-ceiling` — 600s on the Claude target) as the outer Bash timeout; `--adaptive` seeds the inner `ci:wait` budget (which may run longer than the Bash cap) from the persisted budget so the wait converges on observed CI durations rather than the fixed baseline.

The disposition of a red gate depends on WHICH path produced it — the two paths are NOT symmetric, because only the merge-queue path has an authoritative re-test behind it:

- **Merge-queue path (`use_merge_queue == true`)** — a `failure` snapshot is NON-authoritative: the merge queue rebases the branch onto the latest base and re-tests THAT, refusing a still-red result, so this cheap snapshot never hard-blocks. Log a warning and proceed to the enqueue:

  ```bash
  python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
    work --plan-id {plan_id} --level WARNING --message "[WARNING] (plan-marshall:phase-6-finalize) Branch cleanup: CI red snapshot on the current HEAD (merge-queue path, no local rebase) — enqueuing anyway; the merge queue rebases, re-tests and refuses a still-red HEAD"
  ```

- **Immediate-merge path (`use_merge_queue == false`, default)** — the `pr safe-merge` below has NO queue re-test, so this `checks wait --adaptive` IS the authoritative CI gate. A failing (or `timed_out`) wait means a KNOWN-RED PR, and warn-and-proceed here would merge it whenever branch protection does not itself enforce the check. Do NOT proceed. Parse the wait's terminal status (`final_status`) from the returned TOON; when it is not green, **ABORT or ESCALATE** — never warn-and-continue, and an abort on either arm records the stop (§ "Mark Step Complete", Branch G):

  - **Abort (default, fail-loud)**: give up the merge admission — release when this run holds the lock, `merge_lock dequeue` otherwise (§ "Merge-Mutex Hold Window" invariant 4 — the plan no longer intends to merge), decision-log the abort naming the red checks, and do NOT call `pr safe-merge`. Record the stop (§ "Mark Step Complete", Branch G) with this reason, then return the error. Re-entering finalize after CI goes green is the recovery path.

    ```bash
    python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
      decision --plan-id {plan_id} --level ERROR --message "(plan-marshall:phase-6-finalize) Branch cleanup: CI RED on the authoritative immediate-merge gate (use_merge_queue=false, no queue re-test) — aborting merge for known-red PR #{pr_number}; re-enter finalize after CI is green"
    ```

  - **Escalate (operator override)**: when an operator gate is warranted, fire an inline `AskUserQuestion` mirroring the trigger-A timeout gate — default **"Abort merge"**, with an explicit **"Merge anyway — override red CI"** option that decision-logs the override at WARNING before proceeding. Silent warn-and-proceed is NOT one of the options. A selected "Abort merge" is the **Abort** arm above, release and record included: it records the stop (§ "Mark Step Complete", Branch G). The override option's description carries `{merge_consequence}`, rendered exactly as at every other pre-enqueue merge option (§ "Every pre-enqueue merge question says whether a second one follows").

    On the **"Merge anyway — override red CI"** selection, bind the override to the tree it was granted against. Resolve the live HEAD:

    ```bash
    git -C {worktree_path} rev-parse HEAD
    ```

    Record the output as `{sha}`, then grant (see `manage-status` Canonical invocations → `merge-authorization — grant`):

    ```bash
    python3 .plan/execute-script.py plan-marshall:manage-status:manage-status merge-authorization grant \
      --plan-id {plan_id} --kind red-ci-override --head {sha} --gap-class red-ci-gate \
      --granted-over "red CI on the authoritative immediate-merge gate: {red_checks}" --reason "{reason}"
    ```

    The grant is in addition to the WARNING decision-log line, never in place of it. `--gap-class red-ci-gate` is this row's `authorizes:` claim: the ruling covers a red CI gate and nothing else, so it can never be read as authorization at the later review barrier, which reports a different gap.

Log the pre-merge preparation, naming what actually ran so a skipped rebase is not reported as a performed one:
```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  work --plan-id {plan_id} --level INFO --message "[STATUS] (plan-marshall:phase-6-finalize) Branch cleanup: {rebased onto origin/{base_branch}, force-pushed with lease (if action == rebased) | already current with origin/{base_branch}, force-pushed with lease (if action == noop) | pre-merge rebase skipped (if use_merge_queue == true)}, CI gated"
```

### Re-review the rebased HEAD (trigger A)

**Only if `state == open` AND HEAD actually advanced above** — that is, the rebase ran AND returned `action: rebased`. When it did, the rebase/force-push advanced HEAD past the `reviewed_commit_sha` of the staged `pr-comment` findings, so branch-cleanup's own rebase commit is unreviewed and this section closes that gap.

When HEAD did NOT advance — the rebase was skipped on the merge-queue path, or it ran and returned `action: noop` — there is no unreviewed commit: the staged findings' `reviewed_commit_sha` still names the live HEAD, so a re-review would re-request a bot review of the exact tree already reviewed. **Skip this section entirely** and continue to the **Pre-Merge Confirmation Gate**. This narrows *when* the re-review fires and never *what it checks*: the gate's own precondition is an advanced HEAD, and an unadvanced HEAD does not satisfy it. Resolve the discriminator from the rebase step's returned `action` (which reports `pre_sha` and `post_sha` as its evidence), and when that return is unavailable or ambiguous, **fail toward re-reviewing** — an unnecessary re-review costs a bot's rate window, a skipped necessary one merges unreviewed code.

When the section DOES run, it re-requests a fresh bot review for the new HEAD (gated by the `re_review_on_branch_cleanup` knob, default `true`, owned by the `plan-marshall:automatic-review` step) and, on a re-review await timeout, resolves the unreviewed-HEAD decision via the `re_review_on_timeout` knob (default `ask`, an inline operator gate). The full walkthrough — bot_kind resolution, the `github_re_review re-review` invocation, the matched/timed_out branches, and the three timeout dispositions (proceed / defer / ask) — lives in the same-directory sub-standard [`branch-cleanup-rereview.md`](branch-cleanup-rereview.md). Load and execute it here **on that same advanced-HEAD condition** — the entry condition is stated once, in this section, and the sub-standard inherits it rather than re-deriving one — then continue to the **Pre-Merge Confirmation Gate**. This gate is an operator-wait boundary, so it obeys the § "Merge-Mutex Hold Window" release-before-wait / re-acquire-and-re-validate invariants.

### Pre-Merge Confirmation Gate

**Only if `state == open`** (when `state == merged` there is nothing to merge — skip this entire section and proceed to **Wait for Merge CI**, which itself is a no-op on the `state == merged` path).

The pre-merge gate fires after the CI-gate section above concluded — an authoritative green `ci checks wait` on the default `use_merge_queue == false` path, or the non-authoritative snapshot on the `true` path — and BEFORE the `pr merge --delete-branch` call below. It is suppressed only when `final_merge_without_asking == true`. The gate is orthogonal to the pre-rebase gate above — the operator may have auto-proceeded through the pre-merge preparation but still be asked to confirm the irreversible merge step.

#### Read the auto-merge gate

Read `final_merge_without_asking` off the `default:branch-cleanup` step's param object — the same `params` object resolved by the one-stop `step-params get` call in the **Conflict-Severity Classifier** section above (re-issue the call if the value was not retained):

```bash
python3 .plan/execute-script.py plan-marshall:manage-execution-manifest:manage-execution-manifest \
  step-params get --plan-id {plan_id} --phase 6-finalize --step-id branch-cleanup
```

Extract `final_merge_without_asking` from the returned `params` object as `{final_merge_without_asking}` (default: `true`). Valid values: `true`, `false`. The default is `true` — unattended auto-merge once CI is green, serialized across plans via the cross-plan merge-lock so concurrent plans can never race on the merge-to-main critical section. `false` is the opt-in to being prompted before the irreversible merge to `main`. The read mechanism is a plain boolean — no tri-state, no back-compat normalization.

**Why the default is `true`** — this is an operator decision, not an inherited default. It consolidates the shipping-side gate into the same autonomy posture as the forward-transition gates, leaving `plan_without_asking` as the single deliberate human checkpoint in the plan lifecycle.

#### Every pre-enqueue merge question says whether a second one follows

`final_merge_without_asking` decides whether ANY question follows a pre-enqueue merge option, so a question that offers such an option must say which it is. Otherwise an operator choosing "Merge anyway (record reason)" at the review barrier on the `true` path is not told that their answer merges the PR on the spot, and the same words mean the opposite on the `false` path.

The sentence is **generated, never authored per call site**: render `{merge_consequence}` from

```bash
python3 .plan/execute-script.py plan-marshall:phase-6-finalize:pre_merge_gate consequence-text \
  --final-merge-without-asking {final_merge_without_asking}
```

and interpolate the returned `text` into the option's description. The verb answers from the knob's value alone — `true` renders that no second question follows, `false` that a confirmation follows — so a site cannot pair the two values' wording, and there is no site at which the sentence is written out by hand. It deliberately claims only what the knob decides: whether ANOTHER question comes, never that the merge happens the instant the option is chosen, because other gates (the review barrier above all) may still act on the tree. Four sites render a pre-enqueue merge option and each carries the placeholder: the review barrier's "Merge anyway (record reason)", the structural refusal's "Accept the coverage gap (record reason)", "Merge anyway — override red CI" (§ "CI gate before the merge"), and [`branch-cleanup-rereview.md`](branch-cleanup-rereview.md)'s "Merge anyway — proceed unreviewed". This gate's own "Yes, merge" is the second question on the `false` path and exists only there, so it needs no consequence sentence.

**Two safety mechanisms still bind on the now-default auto path**, and neither depends on the human consent point the default removes:

- `pre_merge_comment_barrier` (`fail_into_loopback`) still fires. The auto bypass sets `{merge_consent} = explicit_yes`, which is exactly the barrier's entry condition (§ "Pre-Merge Review Barrier") — so an unproven or refusing required reviewer still blocks the merge and loops back.
- The cross-plan merge mutex is still acquired. The widened hold runs on both paths (§ "Merge-Mutex Hold Window"), so the merge-to-main critical section stays serialized whether or not the operator was asked.

#### Re-run the classifier against the current head

The pre-rebase classifier observation can be stale by the time the CI gate concludes (other commits may have landed on `origin/{base_branch}` meanwhile). Re-dispatch the classifier so the gate is anchored to the branch's *current* head SHA — the re-run is required on both `use_merge_queue` paths, because what goes stale is the observation of `origin/{base_branch}`, not the rebase:

```bash
python3 .plan/execute-script.py plan-marshall:workflow-integration-git:git-workflow \
  baseline-reconcile --plan-id {plan_id} --no-emit
```

Parse the TOON return for refreshed `classification`, `auto_reconcilable`, `conflict_count`, `upstream_commit_count` values. These values are surfaced to the operator in the prompt below so the merge decision is anchored to current reality, not to the pre-rebase snapshot. Under `merge_hold_window == full_window_release_at_waits` this re-run classifier IS the mandatory post-hold re-validation before the merge (§ "Merge-Mutex Hold Window" invariant 1).

Branch on the returned `status` **before** parsing `classification` — the wrapper prints the payload through a helper that always exits 0, so an "if the script exits non-zero" test never fires and a skipped or errored payload carries no `classification` field to parse:

- **`status: error`** → STOP and return the error TOON to the dispatcher verbatim. Do NOT silently fall back to `needs_user` on classifier failure — a broken probe is a different signal than a real conflict. Record the stop (§ "Mark Step Complete", Branch G) with this reason, then return the error.
- **`status: skipped`** → force `{decision} = needs_user` and log the returned `reason`; a skip is the probe declining to classify, not a clean re-validation.
- **`status: success`** → proceed to parse `classification`.

**Release-on-abort**: on either non-success branch, give up the merge admission before returning — release when this run holds the lock, `merge_lock dequeue` otherwise (§ "Merge-Mutex Hold Window" invariant 4).

#### Auto-merge bypass (`final_merge_without_asking == true`)

When `{final_merge_without_asking} == true`, skip the `AskUserQuestion` block entirely and log the bypass:

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  decision --plan-id {plan_id} --level INFO --message "(plan-marshall:phase-6-finalize) Branch cleanup: pre-merge auto-proceed (final_merge_without_asking=true), pre-merge confirmation gate bypassed"
```

##### Acquire / confirm the cross-plan merge-lock (canonical FIFO procedure)

The merge is ALWAYS lock-coordinated: because the merge-to-main critical section serializes through the unified merge-lock, concurrent plans can never race on it. This section is the **canonical FIFO acquire procedure** referenced both by the early § "Acquire the Merge Mutex" (widened hold) and by the legacy `pre_merge_only` path.

**Under `merge_hold_window == full_window_release_at_waits`** (default): the lock was ALREADY acquired before the first staleness-creating operation (§ "Acquire the Merge Mutex") and — unless a subsequent operator-wait released it — is still held here. In that case do NOT re-run the poll loop; the freshly-re-run classifier above IS the required re-validation, so proceed directly to **Merge PR (if not yet merged)**. Only when a prior operator-wait boundary released the lock (trigger-A timeout, or the interactive Pre-Merge prompt) do you re-enter the poll loop below to RE-ACQUIRE, then re-validate before merging.

**Under `merge_hold_window == pre_merge_only`** (legacy narrow hold): the lock was NOT acquired earlier — acquire it here now via the poll loop below. BEFORE the merge, this plan takes its turn at the head of the FIFO merge queue. `acquire` FIFO-enqueues `--plan-id` into `merge-queue.json` (idempotently, preserving FIFO position on re-poll), admits ONLY the FIFO-front plan, and returns an `admission` discriminator. With `--wait-seconds {per_call}` one call repeats whole non-waiting admission attempts inside the script, pacing between them and holding no guard while it waits, until it is admitted or the per-call bound lapses (see `plan-marshall:manage-locks` Canonical invocations → `merge_lock acquire`). The consumer's only job is to re-issue that call — one Bash command per call, never a Bash `for`/`while`/`until` loop and never a separate pause between calls.

###### Read the wait budget

Read `merge_queue_wait_budget_seconds` off the `default:branch-cleanup` step's param object — the same `params` object resolved by the one-stop `step-params get` call in the **Conflict-Severity Classifier** section above (re-issue the call if the value was not retained):

```bash
python3 .plan/execute-script.py plan-marshall:manage-execution-manifest:manage-execution-manifest \
  step-params get --plan-id {plan_id} --phase 6-finalize --step-id branch-cleanup
```

Extract `merge_queue_wait_budget_seconds` from the returned `params` object as `{wait_budget}` (default: `1800`, ~30 minutes). This caps the wall-clock time the FIFO poll loop waits for admission before falling back to the last-resort `AskUserQuestion`.

###### FIFO poll/backoff loop

Start the `{wait_budget}` clock: `{waited}` — the seconds of admission wait spent so far — starts at `0`. On entry from an unheld state, and before the first `acquire`, also bind `{admission_wait_start}` with a single standalone `date +%s` Bash call; a **Wait and retry** re-entry resets only the `{wait_budget}` clock and keeps `{admission_wait_start}`, because the admission wait it measures has not ended (§ "Merge-Mutex Hold Window" invariant 2 owns this binding and the waiter-side `budget-reclaim` that consumes it). Then re-issue `merge_lock acquire --wait-seconds {per_call}` until the plan is admitted at the FIFO front or the `{wait_budget}` is exhausted. `{per_call}` is the remaining budget (`{wait_budget}` minus `{waited}`) capped at the verb's 480-second per-call bound. Each call is a SINGLE Bash command — there is NO `for`/`while`/`until` shell loop and no pause between calls: the waiting happens inside the call, which repeats whole non-waiting admission attempts and returns as soon as the plan is admitted or its per-call bound lapses:

```bash
python3 .plan/execute-script.py plan-marshall:manage-locks:merge_lock acquire \
  --plan-id {plan_id} --wait-seconds {per_call}
```

**Bash tool timeout**: pass the seam-resolved host cap (`harness bash-timeout-ceiling` — 600s on the Claude target) as the outer Bash timeout. The verb clamps `--wait-seconds` to 480 seconds, so a call always returns inside that cap. After each call, add the returned `waited_seconds` to `{waited}`.

Parse the TOON output and branch on the `admission` discriminator:

- **`status: success`, `admission: admitted`** (`action: acquired`, or `action: already_held` on a reentrant self-holder re-acquire) → this plan is the FIFO front and holds the `O_EXCL` lock (created via `O_EXCL`, or a dead holder's lock reclaimed with `reclaimed: true`). Exit the poll loop and proceed to **Merge PR (if not yet merged)** below.
- **`status: blocked`, `admission: blocked`** (with `timed_out: true` — the call's own bound lapsed) → this plan is not yet the FIFO front, or is the front but a FOREIGN live holder still holds the lock. The script returns `blocked_reason`, `blocking_plan_id` and `waiting_count` (NOT a hard error); on `blocked_reason: not_fifo_front` it also returns `queue_front` — the entry in front, with its `plan_id`, `liveness`, `retention` and the `exit_command` that withdraws it — so a waiter held behind an entry that cannot leave on its own is told so rather than polling to budget. Check the elapsed time, in this order:
  - **Elapsed since `{admission_wait_start}` ≥ `merge_hold_budget_seconds`** → run the waiter-side `budget-reclaim` (§ "Merge-Mutex Hold Window" invariant 2); on `action: released` re-issue `acquire`, otherwise fall through to the `{wait_budget}` checks below.
  - **`{waited}` < `{wait_budget}`** → re-issue the single `merge_lock acquire --plan-id {plan_id} --wait-seconds {per_call}` Bash call above with the recomputed `{per_call}`. The FIFO position is preserved across calls, so re-issuing never loses the plan's place in line.
  - **`{waited}` ≥ `{wait_budget}`** → the budget is exhausted; the loop ends and the last-resort `AskUserQuestion` escalation below fires.
- **`status: error`** (a resolution failure or a queue read-modify-write that raised, distinct from `admission: blocked`) → dequeue, then STOP (§ "Mark Step Complete", Branch G). A preceding `acquire` of this loop — or a preceding attempt inside the same `--wait-seconds` call — may already have FIFO-enqueued the plan, and an error is no proof that it did not, so stopping without a dequeue leaves an abandoned entry queued ahead of every plan behind it. Issue the dequeue-only verb (see `plan-marshall:manage-locks` Canonical invocations → `merge_lock dequeue`) — it removes this plan's FIFO entry, never reads, creates or removes `merge.lock`, and is a no-op (`action: noop`) for a plan with no entry:

  ```bash
  python3 .plan/execute-script.py plan-marshall:manage-locks:merge_lock dequeue \
    --plan-id {plan_id}
  ```

  Do NOT use `merge_lock release` here. An acquire that errored took no lock, and `release` unlinks `merge.lock` whenever the recorded holder equals `{plan_id}`: a concurrent finalize session for the SAME plan shares the one FIFO entry, and if it was admitted after this refused attempt, a `release` deletes its live lock mid-merge and breaks the `k=1` merge mutex. `dequeue` leaves that lock to its holder.

  Then STOP and surface the acquire's stderr verbatim per the **Exit-code convention** at the top of this document, whatever the dequeue returned — a failed dequeue is reported alongside the acquire error, never in place of it. Do NOT route a hard error to the escalation prompt — a broken lock primitive is a different signal than queue contention. Record the stop (§ "Mark Step Complete", Branch G) with this reason, then return the error.

Optionally log each `admission: blocked` call for grep-ability during a run:

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  work --plan-id {plan_id} --level INFO --message "[STATUS] (plan-marshall:phase-6-finalize) Branch cleanup: merge-queue admission blocked behind {front_plan} ({blocked_reason}, waiting_count={waiting_count}) after {waited}s of {wait_budget}s, re-issuing acquire within budget"
```

###### Budget-exhaustion escalation (last resort)

Only when the FIFO poll loop exhausts `{wait_budget}` without admission does the escalation fire. Read the final `admission: blocked` poll's `blocked_reason` first, because the cause decides which field names the entry ahead: on `lock_held_by_live_holder` and `stale_holder_live_worktree` that plan IS the lock holder, so bind `{front_plan}` to `blocking_plan_id` and omit the retention line — there is no queue entry ahead; on `not_fifo_front` bind `{front_plan}` to the `queue_front.plan_id` the reply carries and include the retention line, because `blocking_plan_id` is the LOCK holder there and is routinely `null` — what holds this plan is its queue position, not a holder. A `retention` of `git_marker` means the entry ahead has no plan directory but git plumbing still under its worktree, so it will not leave on its own however long this plan waits; name the `exit_command` (`merge_lock dequeue --plan-id {front_plan}`) as the operator's own option for a holder that is provably gone. This is a disclosure, never an automatic reclaim: § "Merge-Mutex Hold Window" invariant 4 and the mid-recovery protection are unchanged.

```yaml
AskUserQuestion:
  questions:
    - question: "Only one plan may merge at a time, and another plan ({front_plan}) has been holding this one up for {wait_budget} seconds without finishing. Nothing has gone wrong — it is simply taking longer than the wait allows. Keep waiting, or leave this merge for later?"
      header: "Merge queue"
      description: |
        **Blocking plan**: {front_plan}
        **This plan**: {plan_id}
        **Waited so far**: {wait_budget}s

        Merges are taken strictly in the order plans joined the queue, and a
        holder keeps the lock until it is done. This plan has not been overtaken
        and it has not failed — it is simply waiting on one that is slow.
      options:
        - label: "Wait and retry (recommended)"
          description: "Keeps this plan's place in line and waits another {wait_budget} seconds; usually the plan ahead finishes and this one merges next"
        - label: "Skip merge"
          description: "Stops here without merging. Your branch and pull request are untouched, but this plan gives up its place in line — re-running finalize later joins the back of whatever queue exists then"
      multiSelect: false
```

On `blocked_reason: not_fifo_front`, add one line to that description — the only cause whose reply carries a queue entry ahead — naming the retention and the exit, with all four values the field can hold:

```text
**Retention of the entry ahead**: {queue_front.retention} — `plan_dir`, `git_marker`, `none` when the entry is due to be pruned, or `unknown` when the predicate could not be consulted; `git_marker` means it will not leave on its own, and `{queue_front.exit_command}` withdraws it
```

On **Wait and retry**, reset `{waited}` to `0` and re-enter the **FIFO poll/backoff loop** above (a fresh `{wait_budget}` window; the plan kept its FIFO position throughout).

On **Skip merge**, the plan leaves the admission loop without the lock while its FIFO entry is still queued. This holds on every entry that reaches this escalation: the early-hold acquire in § "Acquire the Merge Mutex", the `pre_merge_only` acquire at the Pre-Merge Gate, and every re-acquire after a release-before-wait (the interactive "Yes, merge", the barrier's "Merge anyway" and structural "Accept the coverage gap" resumes, and the trigger-A resumes in [`branch-cleanup-rereview.md`](branch-cleanup-rereview.md)). The option promises that this plan gives up its place in line, so withdraw the entry with the dequeue-only verb before anything else — never `release`, because this plan was never admitted (§ "Merge-Mutex Hold Window" invariant 4):

```bash
python3 .plan/execute-script.py plan-marshall:manage-locks:merge_lock dequeue \
  --plan-id {plan_id}
```

Log the returned `status` and `action` (`dequeued`, or `noop` when no entry was queued). On `status: error`, log it at ERROR naming that this plan's FIFO entry may still be queued, and report it beside the skip outcome rather than dropping it; the skip itself still proceeds:

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  work --plan-id {plan_id} --level ERROR --message "[ERROR] (plan-marshall:phase-6-finalize) Branch cleanup: merge_lock dequeue failed after Skip merge - {error}; this plan's merge-queue entry may still be queued ahead of other plans"
```

Then set `{merge_consent} = deferred` and follow the same skip path as the interactive "No, skip merge" branch. That branch's own admission cleanup runs too and resolves to the same dequeue, which returns `action: noop` once the entry is gone.

Once `admission: admitted` is reached, proceed directly to **Merge PR (if not yet merged)** below. The `{merge_consent} = explicit_yes` flag is set so the merge action routed by `use_merge_queue` (see the authoritative **Merge routing (`use_merge_queue`)** section under **Merge PR**) is authorized: the `pr safe-merge` poll-then-merge path (including its GitHub-only stuck-state admin fallback when `admin_merge_on_stuck_state` is enabled) when `use_merge_queue == false`, or the `ci pr merge-queue` enqueue (no `--delete-branch`, no direct-merge/admin fallback) when `use_merge_queue == true`.

> **Sync note**: the merge-lock is the unified `plan-marshall:manage-locks:merge_lock` primitive (the file-based `O_EXCL` mutex). After this plan merges, the `finalize-step-sync-plugin-cache` step syncs the plugin cache and regenerates the executor against main (after the cache sync), so the notation resolves.

#### Interactive merge prompt (`final_merge_without_asking == false`)

**Release-before-wait / re-acquire-after (widened hold)**: this Pre-Merge Gate is an operator-wait boundary. Under `merge_hold_window == full_window_release_at_waits`, BEFORE presenting the `AskUserQuestion` below, release the merge mutex if held and FIFO-re-enqueue (`merge_lock release --plan-id {plan_id}`), so the plan does not hold the lock across the human confirmation (§ "Merge-Mutex Hold Window" invariant 1). On "Yes, merge", RE-ACQUIRE via the canonical FIFO poll loop above and **re-validate** — re-dispatch `baseline-reconcile` and re-rebase when `origin/{base_branch}` advanced during the released window — before issuing the merge (mirroring the trigger-A re-review-timeout section's wording). Do NOT reuse the pre-wait classifier run from § "Re-run the classifier against the current head": that run was anchored to HEAD BEFORE the human confirmation, and because the confirmation can take an arbitrary amount of time `origin/{base_branch}` may have advanced further during the wait — invariant 1 requires re-running `baseline-reconcile` on resume-after-release, not reusing a stale pre-wait result. Check the `merge_hold_budget_seconds` bound against elapsed-since-`{hold_start}` and escalate if exceeded.

Read `use_merge_queue` off the same one-stop `step-params get` `params` object resolved in the **Conflict-Severity Classifier** section above (default: `false`). It selects which action the "Yes, merge" option authorizes below, so the operator-facing description matches the routed action performed by the authoritative **Merge routing (`use_merge_queue`)** section under **Merge PR** — this gate only describes the action; it does not itself route.

**Observability (mandatory)** — immediately after the predicate above is evaluated and BEFORE the prompt whose wording it selects is presented, emit one decision-log line naming the bound value, its provenance, and the action the consent is about to be sought for. The operator's recorded consent is only interpretable against the action they were actually shown:

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  decision --plan-id {plan_id} --level INFO --message "(plan-marshall:phase-6-finalize) Branch cleanup pre-merge consent wording: use_merge_queue={use_merge_queue} (provenance: default:branch-cleanup step-params object, Conflict-Severity Classifier one-stop read) — seeking consent for {ci pr safe-merge --delete-branch | ci pr merge-queue enqueue}"
```

Present the merge context and ask the operator to confirm. The prompt is anchored to the current head SHA via the freshly-re-run classifier above. **Its wording is routed by the same `use_merge_queue` value read above**, because consent given against a described action is only meaningful if the description is true: on the default `false` path a rebase ran and an authoritative `ci checks wait` gated it, while on the `true` path neither happened — the rebase was skipped (§ "Rebase Branch onto Base") and CI was only snapshotted non-authoritatively. A prompt asserting "CI passed on the rebased branch" on the queue path would seek consent for two facts the run does not have, which is the same defect the `[STATUS]` line above was written to avoid:

```text
AskUserQuestion:
  questions:
    - question: "{CI passed on the rebased branch. | CI snapshot taken; the merge queue re-tests against the latest base.} Merge PR #{pr_number} now?"
      header: "Branch Cleanup — Pre-merge"
      description: |
        **PR**: {pr_url} (state: open)
        **Branch**: {head_branch} → {base_branch}
        **Merge strategy**: {pr_merge_strategy}
        **Current classifier**: classification={classification}, auto_reconcilable={auto_reconcilable}, upstream_commits={upstream_commit_count}
        **Pre-merge rebase**: {performed (action={action}) | skipped — the merge queue rebases and re-tests}

        **Actions on "Yes, merge"**:
        {- `pr safe-merge --pr-number {pr_number} --strategy {pr_merge_strategy} --delete-branch` (polls readiness, then merges and deletes the remote branch; GitHub-only `--admin` stuck-state fallback when `admin_merge_on_stuck_state` is enabled) (if use_merge_queue == false)}
        {- ENQUEUE via `ci pr merge-queue --pr-number {pr_number}` — NO `--delete-branch` and NO direct-merge/admin fallback; the platform re-tests-and-merges against the latest base and deletes the head branch itself after the queue merge (repo `delete_branch_on_merge` / queue auto-delete) (if use_merge_queue == true)}
        - Switch to {base_branch}, pull latest, delete local branch {head_branch}

        **Actions on "No, skip merge"**:
        - Workflow exits cleanly; the branch is left in place as it stands
        - Re-enter finalize later to merge (state == merged short-circuits this prompt if you merged manually)
      options:
        - label: "Yes, merge (recommended)"
          description: "{The checks above have already passed. The change lands on {base_branch} now and the branch is deleted; this is the point of no easy return | The change joins the merge queue. The queue re-tests it against the latest {base_branch} and, if that passes, merges it and deletes the branch itself — so it lands shortly rather than now, and a red re-test stops it} (routed by use_merge_queue, as the description block above is)"
        - label: "No, skip merge"
          description: "Nothing is merged and nothing is deleted. Your pull request stays open exactly as it is, and re-running finalize picks up from here"
      multiSelect: false
```

**If user selects "No, skip merge"**:

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  decision --plan-id {plan_id} --level INFO --message "(plan-marshall:phase-6-finalize) Branch cleanup: pre-merge deferred at user request — re-enter finalize later to merge"
```

Give up the merge admission before settling (§ "Merge-Mutex Hold Window" invariant 4). This branch is the shared skip path: the budget-exhaustion "Skip merge" and trigger-A's `defer` policy and "Defer merge" selection all route here, and not every entry arrives in the same state. Under `full_window_release_at_waits` the interactive prompt above released the lock before it was shown, but trigger-A's `defer` policy fires no prompt and so arrives still holding the widened hold. Choose the verb by what this run holds at this point:

- **This run holds the lock** → release it, which also removes this plan's FIFO entry:

  ```bash
  python3 .plan/execute-script.py plan-marshall:manage-locks:merge_lock release \
    --plan-id {plan_id}
  ```

- **This run does not hold the lock** → withdraw its FIFO entry with the dequeue-only verb, never `release` (`action: noop` when no entry is queued):

  ```bash
  python3 .plan/execute-script.py plan-marshall:manage-locks:merge_lock dequeue \
    --plan-id {plan_id}
  ```

Log the returned `status` and `action`. A `status: error` from either verb is logged at ERROR and reported beside the skip outcome, never dropped: it means this plan's FIFO entry may still be queued ahead of every plan behind it. The skip still proceeds.

Set `{merge_consent} = deferred`. Skip the **Merge PR**, **Wait for Merge CI**, **Remove Worktree**, and **Switch to Base Branch** sections entirely; the branch is left in place with no further mutation. Emit the `mark-step-done` payload below using **Branch C — declined by user** (deferral is the same shape from the workflow's point of view: cleanup was not completed this run, re-entry is expected) and return.

**If user selects "Yes, merge"**: Set `{merge_consent} = explicit_yes`, then bind the consent to the tree it was given over — the release-before-wait / re-acquire path may re-rebase between this consent and the merge, and an unbound consent would silently carry onto the different tree that produces. Resolve the live HEAD:

```bash
git -C {worktree_path} rev-parse HEAD
```

Record the output as `{sha}`, then grant (see `manage-status` Canonical invocations → `merge-authorization — grant`):

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status merge-authorization grant \
  --plan-id {plan_id} --kind pre-merge-consent --head {sha} --gap-class merge-action \
  --granted-over "operator confirmed merge of PR #{pr_number} at this HEAD" --reason "operator selected 'Yes, merge' at the Pre-Merge Confirmation Gate"
```

⚠ **`--gap-class merge-action` is what keeps this consent from authorizing past the barrier below.** The operator has confirmed the MERGE ACTION; they have not been shown a review-completeness gap, because the barrier has not run yet. This grant lands at the very HEAD the barrier is about to gate with no rebase in between, so without the class it would satisfy a HEAD-only check on every interactive merge and the barrier's disposition would never fire — see § "Gap classes — why HEAD-binding alone is not authorization".

Then proceed to **Merge PR (if not yet merged)** below, where the **Merge routing (`use_merge_queue`)** section performs the routed action. The authorization is symmetric with that routing:

- On `use_merge_queue == false` (default): the `pr safe-merge` poll-then-merge path — including its GitHub-only stuck-state admin fallback when `admin_merge_on_stuck_state` is enabled — is authorized (explicit consent was given for the merge action; the stuck-state fallback is part of the same merge intent).
- On `use_merge_queue == true`: the ENQUEUE via `ci pr merge-queue` is authorized instead — with NO `--delete-branch` and NO direct-merge/admin fallback; the platform re-tests-and-merges against the latest base and performs the head-branch deletion itself after the queue merge.

### Pre-Merge Review-Completeness Barrier

**Only if `state == open` AND `{merge_consent} == explicit_yes`** (the `final_merge_without_asking == true` bypass and the interactive "Yes, merge" both set `{merge_consent} = explicit_yes`). This fail-closed barrier fires AFTER the pre-merge gate authorized the merge and BEFORE the **Merge PR (if not yet merged)** routing below, so it gates BOTH the `use_merge_queue == false` safe-merge path and the `use_merge_queue == true` merge-queue path (both live inside **Merge PR**). It re-fetches bot comments from the provider against the current HEAD and refuses to merge while any `pr-comment` finding is still unhandled — closing the window where a comment that lands after `automatic-review` (order 30) marked done is never re-fetched by the time `branch-cleanup` (order 70) merges. The store-side gate (`pre_merge_gate merge`, which runs the `findings-check` verdict at the merge dispatch) only re-reads the findings *store*; this barrier re-reads the *provider*, so a comment that was never fetched is visible to it.

**The barrier has TWO predicates, and the second exists because the first cannot see an absence.** Unhandled-comment completeness asks whether every comment that EXISTS has been handled; a required bot that never reviewed at all publishes nothing, contributes zero pending findings, and therefore reads as *clean* to that predicate alone. Silence and satisfaction are indistinguishable to a comment count. The participation predicate below closes that by asking the complementary question — did every REQUIRED bot actually publish a review artifact against this HEAD — and both must pass before the merge proceeds.

⚠ **This barrier, not the `automatic-review` force-done escape hatch, is what authorizes a merge.** That escape hatch (SKILL.md § "Force-done with an explicit recorded reason") lets the FIND step mark itself `done` with a required bot unproven, and the resulting record is byte-identical to one earned by a genuine pass — so nothing downstream could previously distinguish *reviewed* from *forced*. Re-deriving participation HERE rather than trusting the step record means a force-done no longer buys a merge: it defers the question to a barrier that asks it again, under an operator-configured `{barrier_mode}` rather than a leaf's own judgement.

Every mechanism that can authorize advancing a tree past a merge gate is enumerated in § "Merge-Authorization Roster" above, and this barrier is the single site at which they are checked. The `automatic-review` force-done hatch is recorded there as ALREADY HEAD-bound — via that step's own `head_dependent: true` declaration — which is why it needs no grant of its own here.

#### Pre-merge step-sequence gate

The merge dispatch also proves that the finalize **step sequence below it is complete** — mechanically, by `pre_merge_gate merge`, with no separate call for the step body to issue or to parse. `branch-cleanup` (order 70) is the merge gate, and until this gate existed nothing asked whether the steps the manifest orders BELOW it ever ran: the post-dispatch completion guard watches only the steps this session dispatched, and the end-of-phase `phase_steps_complete` handshake fires at the phase transition — after the merge and the worktree removal. A step skipped late, for example `adr-propose` (order 62) after a hand-driven final round, therefore surfaced only at the tail, when the manifest still listed it with no record and the branch was already merged.

The gate enumerates `phase_6.steps` once, takes the entries ordered before the `branch-cleanup` entry, and asks each one the dispatcher's own assertion — `manage-status assert-step-recorded --require-terminal`, the read-only verb the post-dispatch guard uses — so the gate and the dispatcher cannot disagree about what a terminal record is. `phase_6.steps` IS the runtime order (the composer sorts it by each step doc's `order:` frontmatter and the dispatcher iterates it as written), so "ordered before `branch-cleanup`" is a prefix of that array rather than a second ordering rule here.

A step without a terminal record refuses the merge with `merge_earlier_step_unrecorded` — `dispatched: false`, `steps[]` naming each offending step and why, and a `remedy` discriminator the disposition branches on: `dispatcher` when at least one row names a STEP GAP a finalize re-entry can run, `stop` when no row does (the sequence could not be enumerated, or every row is a read fault) because no re-entry can clear a read. **`stop` is not purely row-derived**: the sweep also answers `stop` — whatever its rows say — when its 180 s budget is spent before every preceding step has been read, because a walk that could not finish is not a gap a re-entry can name, and the disposition must read the `remedy` field rather than re-derive it from `steps[]`. **The `reason` vocabulary, stated once here**: a `steps[]` row carries `step_record_missing` (the assertion found no terminal record), `step_record_mismatched_key` (a terminal record exists under a bare/typographic near-miss key the canonical seam could not reconcile), `step_record_failed` (the step ran and recorded `failed`), `step_record_unconfirmed` (the assertion answered neither a terminal outcome nor a named refusal), or `step_record_unreadable` (the step state itself could not be read — an executor that produced no output, an unparseable payload, a verb that timed out, a step the sweep's 180 s budget was spent before reaching, or an unresolvable plan). The vocabulary is CLOSED: every other error the assertion returns is folded into `step_record_unreadable` rather than forwarded, so a read fault can never wear a step-gap row. The first four are step gaps; the last is a read fault. Four states carry an EMPTY `steps[]` and a top-level `reason`, because no sequence could be enumerated at all: `manifest_unreadable` (the manifest verb did not answer), `manifest_steps_unreadable` (`phase_6.steps` is not a list of non-blank string step ids), `step_identity_unreadable` (the step-key canonicalizer that decides which entry IS `branch-cleanup` could not be imported — identity has ONE owner, so an unreadable one is a fault rather than a restated set of spellings), and `branch_cleanup_absent_from_manifest` (a readable array that carries no `branch-cleanup` entry). All four are read faults, and each takes the `stop` disposition. Three shapes do NOT block:

- **a step the manifest never selected** — `adr-propose` is `default_on: false`, and lane resolution drops others; an excluded step is absent from `phase_6.steps`, so there is no record to demand. Applicability is the manifest's own answer, never a second rule in the gate.
- **`done` / `skipped` / `loop_back`** — the spec's non-blocking set. This is a decision, not a claim that all three are settled: the dispatcher RE-FIRES a `loop_back` (it is the one outcome that explicitly means "unfinished"), so a plan may still merge while a step ordered below `branch-cleanup` awaits its re-fire. Refusing every `loop_back` instead would deadlock a plan whose step handed control back and was then superseded, so the admission is the deliberate trade and the residual is documented rather than hidden. "With a reason" needs no separate read: `mark-step-done` refuses a `6-finalize` record without a `display_detail`, and a `loop_back` without a `loop_back_target`, so a record that exists at all carries its reason.
- **every later step** — the sweep stops at the `branch-cleanup` entry. `post_run_review` steps (`order > 70`) legitimately have not run yet at the merge.

`failed` is terminal and deliberately does NOT admit: a red gate is not a completion. An unreadable sequence is never read as an empty one.

This gate adds **no lock path**: it acquires nothing and releases nothing. It runs at the merge dispatch, inside the hold window the step already owns — a window this gate itself bounds, so the roster length can no longer lengthen it: the whole sweep spends at most `_STEP_SEQUENCE_TOTAL_BUDGET_SECONDS` (**180 s**) reading, and each verb it runs receives the lesser of its 60 s per-verb bound and the budget still remaining. When that budget is spent the sweep stops reading and refuses `merge_earlier_step_unrecorded` with `remedy: stop`, listing the steps it did not reach as `step_record_unreadable` rows; a wedged executor therefore cannot pin the cross-plan merge mutex for 60 s times the step count. Beyond that budget the existing release-on-refusal disposition below is the whole of its mutex interaction.

#### Pre-merge blocking-findings store gate

The finding **store** gate is enforced **mechanically, at the merge dispatch itself**, by `pre_merge_gate merge` (`plan-marshall:phase-6-finalize:pre_merge_gate`) — there is no separate check call in this barrier for the step body to issue or to parse. The entry point evaluates the blocking-findings invariant for the finalize phase over every actionable finding type (the hardcoded `_ACTIONABLE_FINDING_TYPES` set in `_invariants.py` — see [`../../plan-marshall/references/phase-handshake.md`](../../plan-marshall/references/phase-handshake.md) § `pending_findings_blocking_count` resolution; not restated here so the doc cannot drift from the authoritative set) by calling the `phase_handshake findings-check` handler in-process, so its verdict vocabulary is that verb's own; and it issues the routed merge verb ONLY when that evaluation proved the store clean.

**The same entry point also proves this plan holds the cross-plan merge mutex.** The store, the head and the roster say nothing about whether the caller owns the serializer, and a merge may only be issued by the plan holding `merge_lock`. `pre_merge_gate merge` reads the holder through that module's own read-only holder query (`manage-locks/SKILL.md` → `merge_lock — check`) and refuses with `merge_lock_not_held` — `dispatched: false`, carrying the `holder` it read (`{plan_id}`, `none`, or `unreadable`), the `plan_id` it asked about, and the remedy — unless the recorded holder is the plan asking to merge. A lock held by another plan, an absent lock and an unreadable lock file are three distinct refusals, and the last two fail closed. The check runs after the invocation refusal and before any other read, so § "Acquire the Merge Mutex" and § "FIFO poll/backoff loop" above stay the way to WAIT for the mutex — it is no longer the only net. Under `merge_hold_window == pre_merge_only` the acquire still happens at the Pre-Merge Gate, which precedes this dispatch, so the proof is satisfied on that window too.

**The same entry point also binds the merge to the HEAD the gates saw.** A clean store says nothing about WHICH tree was validated, and the head-dependent finalize gates each stamp `head_at_completion`. `pre_merge_gate merge` compares the local merge candidate's HEAD with every stamped head in the `6-finalize` step records and refuses with `merge_candidate_not_gated` — `dispatched: false`, `steps[]` naming each mismatched step and both SHAs — when any of them differs. Membership is the DECLARED fact, the same one the dispatcher's re-entry table reads: a step is head-dependent when its own authoritative doc declares `head_dependent: true`, read through the very discovery path `mark-step-done` uses, so no list of step ids lives here or in the script. A step that declares none but carries a SHA is never refused — the dispatcher never re-fires it, so a "re-run those steps" remedy could never clear it — and its stamp is listed in `unconsulted_stamps[]` instead. Where the declaration cannot be derived — the step is absent from the discovered population, its own document cannot be read, or the discovery itself failed — the gate falls back to field presence (fail-closed) and names the derivation fault in `head_dependence_fallback[]`; an underivable declaration never widens what is admitted, and "absent from the discovered population" is never reported as "declares no head-dependence". A stale declared record is admitted on exactly the dispatcher's two SKIP paths: a `refire_waiver` whose `head` equals the candidate (full-SHA equality, honoured only at the waiver's own head), or, with no waiver for this head, a `verdict_currency classify` answer of `preserved`. Every other stale declared record refuses, so the offending set is the steps the dispatcher would re-fire LESS the two it re-fires on a different condition: a declared record with `outcome == done` and no `head_at_completion` (the dispatcher re-fires it, the gate has no SHA to compare), and a declared `failed` or `loop_back` record whose head equals the candidate (the dispatcher retries those regardless of HEAD, the gate admits it). A plan whose records carry no head, an unreadable status and an unreadable local HEAD all pass rather than refuse: each is an unknown, never a proven mismatch.

**The same entry point also proves REQUIRED-BOT PARTICIPATION.** A clean findings store is blind to an ABSENCE: a required reviewer that never reviewed files no comment, so no pending count can see it. The barrier below asks the `review_completeness` predicate that question, but a barrier is a step body a run can skip. `pre_merge_gate merge` therefore asks it too — it reads the configured roster from the `plan-marshall:automatic-review` step params, re-runs the provider producer against the current head, and feeds the result to `review_completeness check`, so the dispatch runs the barrier's own predicate over the barrier's own roster. A gap is refused with `merge_participation_unproven`, carrying `unproven_bots[]`, each bot's classified state, and an `authorizable` discriminator:

- **`authorizable: true`** — a KNOWN gap with named bots. A HEAD-bound authorization over `review-barrier-gap` is admissible at the merge candidate, and when one is the merge proceeds with `participation_gate: authorized`, naming the kind as `merge_authorization_kind`, which is what makes Branch E of Mark Step Complete render `merged under {kind}, gap recorded` rather than a clean-merge wording. This refusal also carries `override_options[]`, the exact labels `merge-authorization grant` accepts — the barrier prompt is built from that field rather than from prose (see the ask arm below). When the label source cannot be imported, the same refusal carries `override_options_unavailable` naming that fault instead, so a degraded prompt is never mistaken for a gap that needs no ask.
- **`authorizable: false`** — the participation state could not be READ: an unreadable roster, an empty roster, an unresolved provider, a producer that did not answer or that could not resolve the merge candidate, or a predicate that did not answer. **No grant covers this**, on the same rule § "UNKNOWN disposition — blocked, and never authorizable" states for the store gate: a ruling covers a gap somebody can name, never a state nobody could read. Reading the two alike would let a single earlier grant admit a merge with zero participation proof.

**An EMPTY roster is not a pass.** The refusal payload states `roster_read` separately from any bot list, so "the roster could not be read", "the roster was read and requires nobody", and "these bots did not review" are three distinguishable outcomes. A plan whose manifest carries no `plan-marshall:automatic-review` step params answers `roster_unreadable` (`step-params get` finds no such step), and one whose step params carry an empty `required_bots` answers `roster_empty`; both are `authorizable: false`, so neither is reachable by a ruling — the remedy is to make the roster readable, not to merge past it.

**Provider coverage is not uniform.** The producer notation is resolved from `marshal.json`'s `providers[]`, so a project on any configured provider reaches its own producer. The classification flags are still sent unconditionally, so a provider whose producer declares neither `--required-bots` nor `--optional-bots` — the asymmetry § "Re-read bot comments against the current HEAD" records for `gitlab_pr fetch_findings` — REJECTS the call at argparse, and the dispatch answers `reason: participation_unreadable` (the producer answered nothing). A producer that instead answers successfully and carries no participation arm at all answers `reason: participation_arm_unavailable`. Both are `authorizable: false`: on such a provider no required bot can be PROVEN a participant, so the merge is blocked until the provider's participation arm exists. That is the fail-closed reading rather than a silent pass.

**The dispatch and the barrier run one predicate, not one identical command.** Both feed `review_completeness check` the producer's sets under the configured roster, so they cannot disagree about what participation MEANS. Two overlays differ deliberately: the dispatch passes `--triage-ran` (it runs after triage, so a still-pending required finding is a real incompleteness), and it supplies no `not_triggered` / `declined` overlay, because those are read from verbs the merge dispatch does not call. A reviewer in one of those two states is therefore REFUSED (both are unproven members) and reported as `absent`; the refusal names the bot, and the operator's remedy is the same recorded ruling.

The operator's standing ruling needs no grant and is admitted by the predicate itself — a quota-limited required bot whose qualifying review of this head is on record resolves `participated`, because the predicate ranks current-head participation above an observed refusal.

Because the participation chain calls the provider producer, and that producer FILES findings for comments it has not seen before, the dispatch re-reads the findings store after it: a comment that landed between the first store read and that fetch is in the store by then, and the second read is what keeps this dispatch the latest point a pending finding can still stop the merge.

The gate cannot be skipped, because the merge is only reachable through it: § "Merge routing (`use_merge_queue`)" below dispatches `pre_merge_gate merge` and never a bare `ci pr safe-merge` / `ci pr merge-queue`. Like `findings-check`, the entry point writes NO handshake row (see [`../../plan-marshall/references/phase-handshake.md`](../../plan-marshall/references/phase-handshake.md) § `findings-check`).

It re-reads the store; the provider re-fetch below re-reads the provider for comments never fetched. The two are complementary and both run before the merge — the provider re-fetch here, and the store gate at the dispatch, which re-reads the store AGAIN after its own participation chain has run the provider producer, so it remains the latest point a pending finding can still stop the merge. The gate's refusals (`blocking_findings_present`, `query_failed`, `merge_lock_not_held`, `merge_candidate_not_gated`, `merge_pr_head_mismatch`, `merge_earlier_step_unrecorded`, `merge_participation_unproven`) and the disposition each one takes are stated where the gate fires, in § "Merge routing (`use_merge_queue`)" → "Gate result — branch on `dispatched` first".

This gate is the fail-closed pre-merge complement to the lifecycle completion boundary's `assert_finalize_findings_clean` state assertion (`manage-status transition --completed 6-finalize` / `archive`): the completion boundary catches a plan that reached completion with an actionable finding still pending, and this gate catches the pending findings BEFORE the merge rather than after.

#### Read the barrier knob and the bot participation lists

Read `pre_merge_comment_barrier` off the `default:branch-cleanup` step's param object — the same one-stop `step-params get` `params` object resolved in the **Conflict-Severity Classifier** section above (re-issue the call if the value was not retained):

```bash
python3 .plan/execute-script.py plan-marshall:manage-execution-manifest:manage-execution-manifest \
  step-params get --plan-id {plan_id} --phase 6-finalize --step-id branch-cleanup
```

Extract `pre_merge_comment_barrier` from the returned `params` object as `{barrier_mode}` (default: `fail_into_loopback`). Valid values: `fail_into_loopback`, `ask`.

Read `required_bots` and `optional_bots` through the fail-closed roster verb (the same read `automatic-review` uses, so the two sites agree on whether the roster was read at all):

```bash
python3 .plan/execute-script.py plan-marshall:automatic-review:review_completeness roster --plan-id {plan_id}
```

⛔ **An unreadable roster is a barrier ERROR, never an empty roster.** A `status: error` / `error: roster_unreadable` return means the step-params read failed; do NOT carry `{required_bots}` / `{optional_bots}` forward as empty strings and do NOT run the predicates below on them, because an empty roster makes the participation quorum vacuously satisfied and the barrier would pass a plan whose reviewers nobody could observe. Route it to § "UNKNOWN — the re-fetch itself failed" as another unreadable participation input — participation neither proven nor disproven, and never authorizable. Only a `roster_read: true` return is used, and it is used even when both lists are empty: the empty list IS the answer for a READ roster, and `roster_read` is what keeps it distinguishable from an unreadable one. That is a statement about the READ, not about the merge — the dispatch-side participation gate above still refuses `roster_empty` on its own, so an empty configured roster is not a pass. The two lists classify rather than admit — see [`../../automatic-review/standards/bot-participation-contract.md`](../../automatic-review/standards/bot-participation-contract.md).

Record `{trigger_state}` = `none attempted` here, before either predicate's disposition can reach an operator prompt. § "Before the barrier asks" replaces it with the outcome when it triggers a stale reviewer, and the pending-findings prompt renders the same placeholder.

#### Re-fetch bot comments against the current HEAD

Re-run the `github_pr fetch_findings` producer. It dedups against the already-stored findings via `_existing_pr_comment_keys`, so this files ONLY genuinely-new comments as pending `pr-comment` findings — a re-fetch of an already-handled comment adds nothing:

```bash
python3 .plan/execute-script.py plan-marshall:workflow-integration-github:github_pr \
  fetch_findings --pr-number {pr_number} --plan-id {plan_id} \
  --required-bots "{required_bots}" --optional-bots "{optional_bots}"
```

Both flags read an absent value as the empty list — a transport detail, distinct from the roster read above: an empty VALUE is safe to forward only after `roster_read: true`, and a failed read routes to the UNKNOWN disposition before this call. **The load-bearing defence is the parser, not the quoting.** Through the
generated executor a quoted empty placeholder arrives as an empty value: `--required-bots ""` reaches
the parser as `--required-bots ''`, because the executor keeps an empty string that is the value of
the option before it. An UNQUOTED empty placeholder is removed by the shell before the executor runs,
which leaves a bare `--required-bots`. What makes both forms safe is that each flag declares
`nargs='?'` with `const=''` (see
[`../../workflow-integration-github/SKILL.md`](../../workflow-integration-github/SKILL.md) § Canonical
invocations → `github_pr fetch_findings`), so the empty value and the bare flag both read as the empty
list, and a bare flag does not consume the next token as its own.

The placeholders are still double-quoted above, and should stay quoted — quoting is what keeps a
*non-empty* value with spaces as one argument, and it is the correct habit for any direct
(non-executor) invocation. Just do not read it as the empty-value defence: **never rely on quoting
alone to make an empty list safe.**

⚠ **This producer call takes NO participation-state flag beyond the two classification lists above.**
`fetch_findings` is the PRODUCER of `stale_participation_bots[]` — it declares neither
`--stale-participation-bots` nor `--not-triggered`, both of which live only on the
`review_completeness check` parser. Adding either here would document an argparse rejection (exit 2),
not a richer call. The two flags belong at § "Predicate 2" below, which is the CONSUMER.

> **GitLab provider asymmetry**: the GitLab producer `gitlab_pr fetch_findings` has NEITHER a `--required-bots` nor an `--optional-bots` flag (the same asymmetry the FIND stage already documents). On GitLab, invoke it without them; every comment is considered and none is classified.

##### UNKNOWN — the re-fetch itself failed

**The rule is a POSITIVE validation of the required shape, not an enumeration of known-bad shapes.**
The barrier proceeds to Predicate 2 when, and only when, this `fetch_findings` call exited **zero** AND
its return carries **EVERY** participation input it enumerates — `participated_bots`,
`stale_participation_bots`, `refused_bots`, `refused_causes`, `unrecognised_refusal`,
`fetch_complete`, and `merge_candidate_sha_resolved` — AND `fetch_complete` is `true`. **Every other
shape is an
UNKNOWN**, including a zero exit whose return omits any one of them, and including a capped or partial
response whose `fetch_complete` is not `true`. `refused_causes` is required on the same ground
`unrecognised_refusal` is: it is the CAUSE overlay the predicate reads to resolve a `size` refusal to
`refused_structural`, so a truncated return that keeps `refused_bots` but drops its causes would let a
structural refusal fall back to `rate_limit_class` and offer the operator a wait — the exact remedy
miscount the cause axis exists to prevent. The enumeration is the
requirement; it deliberately states no cardinal, because a restated count is a second place the set
size lives and the one that goes stale silently when the set is widened. Keying the trigger on a single
sentinel field would not do: a
truncated or malformed return that keeps `participated_bots` while dropping `refused_bots` satisfies a
single-field test and proceeds, yet it leaves exactly the same absent input as a crash.

`unrecognised_refusal` is a required input rather than an empty-defaulting overlay because the producer
emits it **unconditionally** — a run with no unreadable notice reports an empty list, so the field is
present on every well-formed return and its ABSENCE is evidence of truncation rather than of a clean
run. The distinction is load-bearing here: silently defaulting an absent `unrecognised_refusal` to the
empty list would restore the very resolution this override exists to displace, sending a refusal no arm
could read back to the bot's declared `rate_limit_class` at the one site that renders an operator
prompt. An overlay whose absence is indistinguishable from its empty value may default; this one may
not. Stating the requirement positively is
what makes the trigger cover the shapes nobody enumerated. The barrier **MUST NOT proceed to
Predicate 2** with any participation input absent: feeding an empty `--participated-bots` to a
predicate that fails closed would render every required bot `absent`, and feeding nothing at all would
make the verdict a fiction either way. An absent input is an UNKNOWN verdict, never a `false` the
operator can act on and never a `true`.

`merge_candidate_sha_resolved` is required present on exactly that ground. The producer emits it
**unconditionally** — the flag is a key of the result mapping every successful `fetch_findings` return
carries, so a run whose head read succeeded reports `true` and a run whose read failed reports `false`,
and its ABSENCE is evidence of truncation rather than of a resolved head. **Absent is not false**:
neither default is available to a reader, because defaulting an absent flag to `true` would credit a
head nobody read, while defaulting it to `false` would route a clean run to UNKNOWN. Requiring the
field is therefore what stops a truncated return that drops it from satisfying the enumeration and
proceeding to Predicate 2 on a currency test that never ran — the identical failure this section
records for `unrecognised_refusal` one paragraph above.

**A well-formed return can still be an UNKNOWN, and `merge_candidate_sha_resolved: false` is that
shape.** The producer emits the flag to report whether the merge-candidate SHA could be READ at all;
`fetch_pr_head_sha` returns the empty string on every failure path, so a `false` says the head is
unresolvable and says nothing whatever about any bot. The affected bots arrive in their own disjoint
`undecidable_participation_bots[]` set — credited by neither `participated_bots` nor
`stale_participation_bots`, because a re-review trigger cannot fix a failed read. The barrier therefore
routes a return carrying `merge_candidate_sha_resolved: false` here, to UNKNOWN, on the same rule the
rest of this section states: the participation question was not answered, so no verdict may be derived
from it. This is the positive-validation rule applied to a field whose value — not whose absence —
reports the unanswered read, and it is consistent with *"an absent input is an UNKNOWN verdict, never a
`false` the operator can act on"*: a currency test that could not run is exactly such an absent input,
however complete the envelope carrying it looks.

**A second call fails separately.** The PR-wide `not_triggered` read (`ci checks pull-request-runs`,
§ "Predicate 2") is a separate call with its own positive shape requirement — `status: success` AND a
**boolean** `has_pull_request_run` — and every other shape routes here. When the observable was never
read, neither polarity may be assumed: omitting the flag would silently assert *"a run exists"*, and
passing it would silently assert *"none does"*. Both are fictions. The **one** case that is NOT an
UNKNOWN is GitLab's structured unsupported refusal: that is a KNOWN provider-capability gap rather than
a failed read, so the barrier omits the flag, records the gap, and proceeds — `not_triggered` is simply
unavailable on that provider and `absent` remains the correct classification there.

Log at ERROR naming which call failed, its exit code, and its stderr verbatim, under the configured
`{barrier_mode}`:

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  work --plan-id {plan_id} --level ERROR \
  --message "[ERROR] (plan-marshall:phase-6-finalize) Pre-merge review barrier UNKNOWN: {failed_call} exited non-zero or returned no participation field (exit_code={exit_code}, stderr={stderr}) — participation inputs absent, NOT evaluating Predicate 2; pre_merge_comment_barrier={barrier_mode} (merge blocked)"
```

Then take the dedicated § "UNKNOWN disposition — blocked, and never authorizable" below. That
disposition is **NOT** the participation-incomplete branch's: it mints no authorization record and
offers no merge option under any `{barrier_mode}`. The merge NEVER proceeds on an UNKNOWN verdict.

#### Query for unhandled comments

```bash
python3 .plan/execute-script.py plan-marshall:manage-findings:manage-findings list \
  --plan-id {plan_id} --type pr-comment --resolution pending
```

Parse the returned `findings` list; let `{count}` be its length.

#### Predicate 2 — required-bot participation against this HEAD

Retain `participated_bots`, `stale_participation_bots`, `finished_review_bots`, and `refused_bots` from the `fetch_findings` return above — that call observed every bot comment on the PR at the current HEAD, so its participation sets are the freshest evidence available and no second provider round-trip is needed. `stale_participation_bots[]` is the set whose comment was already admissible evidence — a declared publish shape carrying that shape's declared content marker where one is declared — but failed the `participation_requires_update` currency test; feeding it forward is what makes the barrier distinguish a review that merely predates this HEAD from a reviewer that never engaged. `finished_review_bots[]` is the producer's statement that a review actually FINISHED for that bot; the predicate needs both, because a marker-bearing comment that is not a finished review belongs in the stale set but must never satisfy the quorum. A bot declaring `review_complete_after_handling` that appears in BOTH sets is DONE: the predicate reports it `participated`, so the barrier needs no authorization for it and it owes no later head.

Also retain `{declined_bots}` — the bots the trigger-A re-review found had **declined** to review this HEAD (`head_sha_verified: false`, see § "Re-review the rebased HEAD (trigger A)" / [`branch-cleanup-rereview.md`](branch-cleanup-rereview.md)). What that verdict rests on is stated once, in [`automatic-review/standards/bot-participation-contract.md`](../../automatic-review/standards/bot-participation-contract.md) § "Detecting a decline" — read it there rather than from a restatement here. A decline is not observable from the comment re-fetch — only the re-review round-trip that *asked* the bot can tell a decline from a review that predates this HEAD — so this set is carried from trigger A rather than derived here. It is empty when no re-review ran (no rebase this finalize entry) or when every re-reviewed bot produced a SHA-verified review.

Also retain `{refused_causes}` — the size/quota CAUSE overlay from the same `fetch_findings` return (`refused_causes[]`), rendered as comma-separated `{bot_kind}:{cause}` pairs (`cause` in `size` / `quota`) — the companion `{refusal_size_caps}` (`refused_size_caps[]` rendered as `{bot_kind}:{cap}` pairs), and the scalar `{measured_diff_size}` (the `measured_diff_size` field, how big the refused diff actually was). The two lists default to the empty list and the scalar to the empty string when the producer emitted none, or the field was absent or malformed — the empty fallback, never a hard failure. Retaining them is what lets the barrier below NAME a blocked reviewer's remedy when it renders a refusal, and QUANTIFY the gap it is asking the operator to accept: a cap without the size that hit it is a claim the operator must take on trust. The two figures carry different units by design, so they are an order-of-magnitude comparison rather than an equality check.

Also retain `{unrecognised_refusal_bots}` — the `bot_kind` values from the same `fetch_findings` return's `unrecognised_refusal[]` records, rendered as a comma-separated list. Supply the bot kinds only: the `layer` and `excerpt` those records carry are the operator's remedy, not an input to the member. This is the SECOND state-determining override of the class mapping, and it is retained here for the same reason the first one is — the barrier re-derives participation rather than trusting the FIND step's record, so an override wired only at the FIND site does not reach this call.

⚠ **An unrecognised refusal is state-determining, not advisory — and it is the override this call site most needs.** A bot whose refusal no recognition arm could read resolves to `refused_unknown` REGARDLESS of its declared `rate_limit_class`: an unparsed notice supports no claim about its own awaitability. Without it, a bot declaring `awaitable_window` renders `refused_awaitable` here and the `ask`-mode prompt below offers the operator a wait on a window nobody observed — the exact remedy-misnaming the prompt's own construction (see § "Predicate 2 fails — the ask" below) exists to prevent. See [`../../automatic-review/standards/bot-participation-contract.md`](../../automatic-review/standards/bot-participation-contract.md) § "Refusal recognition is ENUMERATIVE", which requires both recognition sites to report the same state for one refusal.

⚠ **A `size` cause is state-determining, not advisory — this is a behaviour change at this call site.** It resolves the refusing bot to `refused_structural` rather than to an awaitability member, because `rate_limit_class` is declared per BOT while a cause is observed per REFUSAL and one bot can refuse for both causes at one class. Every other cause remains advisory and changes no verdict. The distinction matters here precisely because this is the site that renders an operator prompt: a structural refusal's remedies are split the diff / accept the gap under a recorded merge authorization, and **never** wait. See [`../../automatic-review/standards/bot-participation-contract.md`](../../automatic-review/standards/bot-participation-contract.md) § "A refusal resolves by `rate_limit_class` BY DEFAULT, displaced by two overrides".

One input is NOT available from the re-fetch, because no earlier call observes it — the PR-wide question of whether any `pull_request`-event workflow run exists for this PR at all. Read it here:

```bash
python3 .plan/execute-script.py plan-marshall:tools-integration-ci:ci --project-dir {worktree_path} checks pull-request-runs \
    --pr-number {pr_number}
```

**Validate the returned shape positively before deciding the flag.** The read is usable when, and only when, the return carries `status: success` AND a `has_pull_request_run` field whose value is a **boolean**. Only on that shape does the flag decision happen at all: pass the bare `--not-triggered` flag on the predicate call below when `has_pull_request_run` is `false`, and omit it when it is `true` — omit it for a `pull_request` run that concluded `skipped` too, since a skipped run was still triggered. **Every other shape is an UNKNOWN input**, NOT a licence to assume either polarity — a non-zero exit, a `status: unconfigured` or `status: error` return, a `status: success` return that omits `has_pull_request_run`, and a `has_pull_request_run` carrying a non-boolean all route to § "UNKNOWN — the re-fetch itself failed" above, which names this read among the calls that route there. Enumerating only `unconfigured` and `error` would let a `status: success` return that never carried the field fall through to "omit the flag otherwise", silently asserting *"a run exists"*; the positive form closes that. On GitLab the verb returns a structured unsupported error, so the `not_triggered` refinement is unavailable there and the barrier omits the flag — that structured refusal is the one documented non-UNKNOWN carve-out, a KNOWN provider-capability gap rather than a failed read, and a bot that published nothing resolves to `absent` as before.

Feed the retained sets to the same predicate the FIND step uses:

```bash
python3 .plan/execute-script.py plan-marshall:automatic-review:review_completeness \
  check --plan-id {plan_id} --pr-number {pr_number} \
  --required-bots "{required_bots}" --optional-bots "{optional_bots}" \
  --participated-bots "{participated_bots}" --refused-bots "{refused_bots}" \
  --stale-participation-bots "{stale_participation_bots}" --declined-bots "{declined_bots}" \
  --finished-review-bots "{finished_review_bots}" \
  --refused-causes "{refused_causes}" --refusal-size-caps "{refusal_size_caps}" \
  --unrecognised-refusal-bots "{unrecognised_refusal_bots}" \
  --measured-diff-size "{measured_diff_size}"
```

`--pr-number` scopes the findings read to this pull request. The plan's findings store is
plan-scoped, so without it a DIFFERENT PR's stored review joins this PR's verdict — and this is the
call that decides a merge. A PENDING row the predicate could not place at any one PR (a pre-stamp
row on a store that spans more than one) travels in `unscoped_stored_findings`; the
`pre_merge_gate merge` dispatch refuses such a verdict with `participation_scope_ambiguous` rather
than reading it as clean. A legacy row already resolved or rejected is excluded too but is NOT
reported: it cannot hide a pending finding, so it decides nothing.

Append the bare `--not-triggered` flag to that call when and only when the read above reported `has_pull_request_run: false`. It is a `store_true` bool carrying no value of its own, so it is never interpolated and never quoted — the quoting discipline below governs the list flags only.

**The list flags divide by FORM, and the two forms are not interchangeable.** Four take comma-separated `{bot_kind}:{value}` PAIRS — `--participated-bots` and `--stale-participation-bots` (`{bot_kind}:{evidence_kind}`), `--refused-causes` (`{bot_kind}:{cause}`) and `--refusal-size-caps` (`{bot_kind}:{cap}`) — and a bare `{bot_kind}` on any of them is rejected as a malformed caller error, never silently dropped. The rest take BARE `{bot_kind}` tokens: `--required-bots`, `--optional-bots`, `--refused-bots`, `--declined-bots`, `--in-progress-bots`, `--finished-review-bots` and `--unrecognised-refusal-bots`. That enumeration is the PARSER's bare-form set, not the subset this site happens to interpolate — `--in-progress-bots` belongs to it even though the barrier never passes it (see the next paragraph), and omitting it here would make a parser-level claim that the parser falsifies. Each retained set above is already rendered in its flag's form by the producer, so it forwards verbatim; the forms here state what the parser actually routes — `parse_participation` and `parse_stale_participation` for the two evidence-typed pair flags, `parse_causes` for the two overlay pair flags, and `_split_bots` for the rest — which is the authority when a producer's field name suggests otherwise. The two evidence-typed flags share a SHAPE but not a parse: `parse_stale_participation` enforces the pair shape without re-applying the participation admissibility filter, because re-applying it downgraded a stale-participation observation into an unexplained absence and so prescribed escalation where a re-review trigger was the remedy. **The single source for this partition is `review_completeness.py`'s module docstring**, which states it against the routing in `_parse_bot_observations`; the copy here is held to it by a parity assertion rather than by hand.

This site never passes `--in-progress-bots` — the barrier has no completion-poll observation of its
own. It **does** pass `--refused-causes`, `--refusal-size-caps`, and `--unrecognised-refusal-bots` (the
CAUSE and CAP overlays from the retained `refused_causes[]` / `refused_size_caps[]`, plus the
unreadable-notice observation from `unrecognised_refusal[]`), which together are the surface where
naming a refusal's remedy — split for a structural ceiling, backoff for a quota, and no wait at all for
a notice nobody could read — and quantifying the gap most help the operator deciding whether to
override a merge blocked by refusing required bots. So the list flags interpolated above are the set
here — enumerated rather than counted, so widening the set does not leave a stale number behind. Each
is legitimately empty in normal operation (no optional bots, no refusals, no stale publishes, no
declines, no causes, no stated caps, no unreadable notices). **The load-bearing defence is the parser, not the quoting.** Through the
generated executor a quoted empty placeholder arrives as an empty value: `--refused-bots ""` reaches
the parser as `--refused-bots ''`, because the executor keeps an empty string that is the value of the
option before it. An unquoted empty placeholder is removed by the shell before the executor runs, which
leaves a bare `--refused-bots`. What makes both forms safe is that each flag declares `nargs='?'` with
`const=''` (see [`../../automatic-review/SKILL.md`](../../automatic-review/SKILL.md) § Canonical
invocations → `review_completeness — check`), so the empty value and the bare flag both read as the
empty list, and a bare flag neither swallows the next token nor trips an argparse rejection at end of
line.

⛔ **The scalar `--measured-diff-size` is covered by that same defence, and for it the empty case is
the COMMON one.** The producer measures the diff **only** when a size refusal was actually seen, while
the call above interpolates the flag unconditionally — so on every run where no reviewer refused on
size, the call carries `--measured-diff-size ''`, or a bare `--measured-diff-size` where the
placeholder was left unquoted. It declares `nargs='?'` with `const=''` for exactly that reason, and
both forms read as unmeasured. Were it a value-required flag, the bare form would be an argparse
rejection, which § "UNKNOWN — the predicate itself failed" below names UNKNOWN — and an UNKNOWN verdict
is never authorizable, so that form would block the merge with no way out.

The placeholders are still double-quoted above, and should stay quoted — quoting is what keeps a
*non-empty* value with spaces as one argument, and it is the correct habit for any direct
(non-executor) invocation. Just do not read it as the empty-value defence: **never rely on quoting
alone to make an empty list safe.**

Read `participation_complete`, `unproven_bots`, `bot_states`, `refusal_causes`, and the foreign fields `foreign_unanswered_finding_ids` / `foreign_unanswered_finding_rows` (plus the `foreign_stored_findings` / `foreign_stored_finding_ids` disclosure) from the returned TOON.
 ⛔ **`refusal_causes` is the CHECK return's spelling, and it is not the producer's.** `github_pr fetch_findings` emits the same information as two separate fields, `refused_causes[]` and `refused_size_caps[]`, which this step forwards INTO the call as `--refused-causes` / `--refusal-size-caps`; `review_completeness check` returns them merged as one `refusal_causes[]` table of `{bot_kind, cause, cap}` rows. Reading the producer's spelling off the consumer's return finds nothing, and an absent field renders as an empty cap — a quantified gap silently becoming an unquantified one. The `{cap}` derivation below reads this field, not the producer's. The predicate is fail-closed over the REQUIRED set: a required bot that published nothing yields `participation_complete: false`. Which member it resolves to depends on the `--not-triggered` input read above — `not_triggered` when no `pull_request`-event run exists for the PR at all, `absent` otherwise — and the two carry opposite remedies, so read `bot_states` rather than assuming `absent`. An unproven OPTIONAL bot never blocks — a bot on a hard quota that will not clear inside this plan's lifetime belongs in `optional_bots`, which is the configured way to accept its silence, rather than in a force-done that accepts every bot's silence at once.

**Read `bot_states` before disposing of a block, because several of the blocking members name a different remedy than the others.** A required bot on `participated_stale` DID publish — its review merely predates this HEAD — so the productive action is a re-review trigger; a bot declaring `review_complete_after_handling` never lands on that member for that reason — its review on record completes it — so it is absent from `bot_states` as a block entirely; a PR-wide `not_triggered` means no reviewer was ever asked, so the productive action is to generate the trigger event at all; a required bot on `declined` answered the re-review without reviewing this HEAD, so re-triggering it produces another decline — the productive action is to record a HEAD-bound operator merge authorization over the decline, never a demotion (a required bot is mandatory: see [`../../automatic-review/standards/coderabbit.md`](../../automatic-review/standards/coderabbit.md) § "Operator review policy") and never another trigger; a required bot on `refused_hard` is out of a budget this plan cannot restore, so the productive action is that same recorded authorization rather than a wait for a window that does not reopen on a useful timescale; a required bot on `refused_structural` refused because the DIFF is over its declared ceiling, so neither a re-trigger nor a wait can change its answer — the productive actions are to split the diff, or to accept the coverage gap under a recorded merge authorization; and a required bot on `unregistered_kind` is not a reviewer that stayed silent at all but a configured NAME no registered reviewer answers to, so there is nobody for a trigger to reach and nothing for a wait to arrive from — the productive action is to correct the token in `required_bots` / `optional_bots` against the live kind set the predicate reports, or to record a merge-authorization for the gap. Every one of them is still a block and none shortens the barrier, but a `{barrier_mode} == ask` prompt that renders them as *"the bot did not review"* asks the operator to accept the wrong gap. See [`../../automatic-review/standards/bot-participation-contract.md`](../../automatic-review/standards/bot-participation-contract.md) § "Some members are refinements, not siblings — and their remedies are opposite" and § "Detecting a decline".

⛔ **`refused_structural` is the member on which naming the wrong remedy is worst, because the wrong remedy is not merely unhelpful but unavailable.** Waiting is an action the operator can take that is guaranteed not to work, and a prompt that offers it has spent their attention on a non-option while leaving the real remedies unnamed. When rendering this member, name BOTH figures alongside it — the **cap** from `refusal_causes[]` (the ceiling the bot's own notice stated) and `{measured_diff_size}` (how big the refused diff actually was), each `unknown` when unavailable — so an operator choosing to accept the gap accepts a quantified one. Neither figure alone is enough: a cap without a measurement is a claim taken on trust, and a measurement without a cap has nothing to be measured against.

> **`participation_complete: true` proves PARTICIPATION, never review QUALITY.** It means each required bot published an artifact against this diff — not that the diff was reviewed well. Do not render a satisfied quorum as a reviewed diff in any log line, `display_detail`, or PR-body claim. See [`../../automatic-review/standards/bot-participation-contract.md`](../../automatic-review/standards/bot-participation-contract.md) § "Participation is not review quality".

##### UNKNOWN — the predicate itself failed

When the `review_completeness check` call above exits **non-zero**, or its return carries **no
`participation_complete` field at all**, the verdict is UNKNOWN — explicitly **NOT `false`** and
emphatically not `true`. The predicate never ran to a verdict, so participation is neither proven nor
disproven, and a barrier that reads a crashed gate as a pass is exactly the defect this branch exists
to make structurally impossible. An argparse rejection (exit 2), an unhandled exception, or a
truncated return are all UNKNOWN.

Log at ERROR naming which call failed, its exit code, and its stderr verbatim, under the configured
`{barrier_mode}`:

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  work --plan-id {plan_id} --level ERROR \
  --message "[ERROR] (plan-marshall:phase-6-finalize) Pre-merge review barrier UNKNOWN: review_completeness check exited non-zero or returned no participation_complete (exit_code={exit_code}, stderr={stderr}) — participation neither proven nor disproven; pre_merge_comment_barrier={barrier_mode} (merge blocked)"
```

Then take the dedicated § "UNKNOWN disposition — blocked, and never authorizable" below. That
disposition is **NOT** the participation-incomplete branch's: it mints no authorization record and
offers no merge option under any `{barrier_mode}`. The merge NEVER proceeds on an UNKNOWN verdict, and
an UNKNOWN verdict is NEVER folded into the clean path below on a zero comment count.

#### UNKNOWN disposition — blocked, and never authorizable

Both UNKNOWN branches above — § "UNKNOWN — the re-fetch itself failed" and § "UNKNOWN — the predicate
itself failed" — route HERE, and nowhere else. This disposition is deliberately **not** the
participation-incomplete branch's: that branch is an *authorizable* blocked path, and its
`{barrier_mode} == ask` variant offers "Merge anyway (record reason)" and persists a
`barrier-ask-override` ruling over `review-barrier-gap`. Routing an UNKNOWN verdict into it would put a
merge option and a durable grant on a path that must have neither. Two independent reasons, both
load-bearing:

1. **Nothing can describe the gap.** `{count}` and `{unproven_bots}` are structurally unbound on an
   UNKNOWN path — the re-fetch or the predicate never produced them — so a prompt body or a
   `--granted-over` string built from them would report a fiction rather than the gap the operator is
   being asked to accept.
2. **A grant is durable, and outlives this pass.** A persisted `review-barrier-gap` record makes a
   LATER barrier pass at the same HEAD return `any_admissible: true` and skip its disposition
   entirely. A bypass minted here would therefore authorize past a gap nobody ever identified.

Therefore, on an UNKNOWN verdict: **no `merge-authorization grant` is issued, under any
`{barrier_mode}`, and no prompt raised here carries a merge option.** This is what makes the claim in
§ "Authorization check — the only admissible evidence on a blocked path" structurally true rather than
merely asserted — there is no reachable grant site on an UNKNOWN path, so there is nothing for a later
check to honour.

Release the merge mutex if held (`merge_lock release --plan-id {plan_id}`; idempotent + foreign-safe)
per § "Merge-Mutex Hold Window" invariant 4 — a loop-back and an operator prompt are both wait
boundaries:

```bash
python3 .plan/execute-script.py plan-marshall:manage-locks:merge_lock release \
  --plan-id {plan_id}
```

Then branch on `{barrier_mode}`:

##### `{barrier_mode} == fail_into_loopback` (default)

Record `branch-cleanup` as a loop-back to `6-finalize` so the finalize pipeline re-fires and the
failed call gets a second observation, then return control to the finalize dispatcher. The
`display_detail` names the verdict as unavailable — never as a count, which does not exist here:

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status mark-step-done \
  --plan-id {plan_id} --phase 6-finalize --step branch-cleanup --outcome loop_back \
  --loop-back-target 6-finalize --display-detail "pre-merge barrier UNKNOWN: verdict unavailable, looping back"
```

Do NOT proceed to **Merge PR**.

##### `{barrier_mode} == ask`

Fire an inline `AskUserQuestion` (branch-cleanup runs inline in the orchestrator). The mutex was
already released above. **The option set carries no merge option** — that is the whole point of this
branch existing separately from the participation-incomplete `ask` variant, which does carry one:

```text
AskUserQuestion:
  questions:
    - question: "The pre-merge review barrier could not reach a verdict. How should branch cleanup proceed?"
      header: "Branch Cleanup — Barrier verdict UNKNOWN"
      description: |
        **PR**: #{pr_number}
        **Failed call**: {failed_call} (exit_code={exit_code})

        The barrier's participation inputs were never produced, so it is
        neither proven nor disproven that this diff was reviewed. The gap
        cannot be described, so it cannot be authorized past — merging is
        not on offer here.
      options:
        - label: "Retry the barrier now (recommended)"
          description: "Runs the check again straight away; a call that failed once usually succeeds on a second attempt and the merge then proceeds normally"
        - label: "Defer merge"
          description: "Stops here without merging and without retrying. Your pull request is left open and untouched; re-run finalize when you want another attempt"
      multiSelect: false
```

Branch on the operator's selection:

- **"Retry the barrier now"** → take the SAME loop-back path as `fail_into_loopback` above (record
  `branch-cleanup` as `loop_back` to `6-finalize`, log, return). The mutex was already released.
- **"Defer merge"** → set `{merge_consent} = deferred`, skip the **Merge PR**, **Wait for Merge CI**,
  **Remove Worktree**, and **Switch to Base Branch** sections, emit the `mark-step-done` payload using
  **Branch C — declined by user**, and return. Log the decision:

  ```bash
  python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
    decision --plan-id {plan_id} --level INFO --message "(plan-marshall:phase-6-finalize) Pre-merge review barrier UNKNOWN: operator deferred merge — verdict unavailable, no authorization sought or recorded"
  ```

#### Clean path — zero pending findings AND participation complete

The barrier is satisfied only when **both** predicates pass: `{count} == 0` (every comment against the current HEAD is handled) **and** `participation_complete: true` (every required bot published against it, and no decided answer filed for another pull request is still undelivered). Log and proceed directly to **Merge PR (if not yet merged)** below — the barrier added exactly one `fetch_findings` call, one predicate evaluation, and zero dispatches:

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  work --plan-id {plan_id} --level INFO --message "[STATUS] (plan-marshall:phase-6-finalize) Pre-merge review barrier: clean — zero pending pr-comment findings, required-bot participation complete, proceeding to merge"
```

#### Authorization check — the only admissible evidence on a blocked path

**UNKNOWN is never authorizable — read this before the check below.** This check applies to exactly TWO blocked paths: **participation-incomplete** and **pending-findings**. It does NOT apply to either UNKNOWN branch (§ "UNKNOWN — the re-fetch itself failed" and § "UNKNOWN — the predicate itself failed"). Those two branches route into § "UNKNOWN disposition — blocked, and never authorizable", which is what makes them untouched by the authorization mechanism in BOTH directions: no check is run there, **no grant can be minted there** (that disposition reaches no grant site and offers no merge option under either `{barrier_mode}`), no grant is honoured there, and no bypass exists there. The minting half is the load-bearing one — a grant persisted on an UNKNOWN path would be durable, so a LATER pass at the same HEAD would read `any_admissible: true` and skip its disposition. Their absolute refusal — **the merge NEVER proceeds on an UNKNOWN verdict** — stands verbatim, mirroring `automatic-review`'s rule that the force-done hatch is UNAVAILABLE for an UNKNOWN verdict. Wiring a bypass into an UNKNOWN branch would reintroduce exactly the fail-open shape this check exists to remove: an absent verdict is not a gap an operator can knowingly authorize past, because nobody knows what the gap is.

On the two authorizable blocked paths, this check is a **bypass of the `{barrier_mode}` disposition**, so it is evaluated BEFORE that branching, not after it. Resolve the live HEAD:

```bash
git -C {worktree_path} rev-parse HEAD
```

Record the output as `{sha}`, then run the check (see `manage-status` Canonical invocations → `merge-authorization — check`). `--gap-class review-barrier-gap` names the gap THIS barrier reports — it is what makes the reply's admissibility verdict answer this barrier's question rather than some earlier gate's. When the reported gap carries a foreign-unanswered set, pass it as `--require-covered-finding-ids` so a grant that does not name those ids cannot answer this check:

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status merge-authorization check \
  --plan-id {plan_id} --head {sha} --gap-class review-barrier-gap \
  [--require-covered-finding-ids {foreign_unanswered_finding_ids}]
```

⚠ **Route on `any_admissible`, NEVER on `any_authorized`.** The two are different facts and the difference is load-bearing. `any_authorized` says only that SOME ruling is still bound to this tree; `any_admissible` says a ruling was granted over THIS barrier's gap and is still bound to this tree. Three of the roster's four `bound_via: grant` kinds — `pre-merge-consent`, `red-ci-override`, `rereview-timeout-override` — are granted at sites that run BEFORE this barrier, at the SAME HEAD, over a DIFFERENT gap. `pre-merge-consent` in particular is granted on every interactive "Yes, merge" immediately above, with no rebase in between, so `any_authorized` is `true` on essentially every ordinary merge. Routing on it would skip this disposition universally and let a routine merge confirmation — given before the operator was ever shown the participation gap — authorize past it. See § "Gap classes — why HEAD-binding alone is not authorization".

Read `any_admissible`, `admissible_kinds`, `inadmissible_kinds`, and `lapsed_kinds` from the returned TOON, then route:

- **`any_admissible: true`** → an operator authorization granted over THIS barrier's gap, against THIS HEAD, exists. Proceed directly to **Merge PR (if not yet merged)**, skipping the `{barrier_mode}` disposition. The mandatory decision-log line names the gap AND the authorization it is proceeding under — never a phrase that reads like a passed gate:

  ```bash
  python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
    decision --plan-id {plan_id} --level WARNING --message "(plan-marshall:phase-6-finalize) Pre-merge review barrier: proceeding despite {gap} under authorization {admissible_kinds} granted over review-barrier-gap at {sha}"
  ```

  `{gap}` expands to the full reported gap (the pending count plus the entire `unproven_bots` list), so it is unbounded. The step's operator-facing `display_detail` is length-bounded (≤80 chars, ASCII, no trailing period) and MUST be checked against that placeholder's **worst-case expansion**, not its literal form — so the bounded string carries the fixed-width form `merged under {kind}, gap recorded` and the full expansion lives only in the unbounded `decision`-log line above. That bounded form is emitted by **Branch E — merged under an authorization** in § "Mark Step Complete", NOT by Branch A: this path merged past a reported gap, so the step output must say so rather than render as an ordinary clean merge.

- **`any_admissible: false`** → the merge is REFUSED and the configured `{barrier_mode}` disposition below runs. **This includes the case where `any_authorized` is `true`** — a valid ruling exists but covers a different gap, or a ruling over this gap does not cover every id in the reported foreign-unanswered set (`uncovered_finding_ids[]` names the ids it leaves out), which is a refusal, not a pass. Name BOTH lists when non-empty: `lapsed_kinds` shows WHICH ruling expired, and `inadmissible_kinds` shows which ruling is live but does not cover this gap, so the operator reads the prompt as an explained re-ask rather than a fresh, unexplained block — and is never left thinking their just-given consent was ignored:

  ```bash
  python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
    decision --plan-id {plan_id} --level WARNING --message "(plan-marshall:phase-6-finalize) Pre-merge review barrier: no authorization admissible for review-barrier-gap at {sha} — lapsed_kinds={lapsed_kinds}, valid-but-other-gap={inadmissible_kinds}; re-seek under pre_merge_comment_barrier={barrier_mode}"
  ```

**The D4 admissible-evidence rule.** The ONLY admissible evidence that an operator authorized proceeding past a reported gap is a `merge-authorization check` verdict reporting that record `admissible` at the CURRENT HEAD for the CURRENT gap class. Two independent conditions, both required: the ruling must still be bound to the tree in hand, and it must have been granted over the gap being reported. A `decision`-log entry is **NEVER admissible** authorization evidence — including one this barrier itself wrote on a preceding pass at a different HEAD. A log entry records that a ruling was made; it does not record which tree the ruling covered, so recalling one at a later HEAD is precisely the defect this check exists to remove. Do not read, quote, or reason from `decision.log` when deciding whether to proceed past a gap.

**Check-then-act constraint.** This check and the merge dispatch form a check-then-act pair. The check MUST be the LAST gate before the **Merge PR** routing, with no operator-wait, no merge-mutex release-and-re-acquire, and no re-rebase between it and the merge. When any of those intervenes, the check MUST be re-run against the freshly-resolved HEAD before merging — the same rule the Pre-Merge Confirmation Gate applies when it forbids reusing a pre-wait classifier run. The mitigation menu for this hazard class is owned by [`ref-code-quality/standards/code-organization.md`](../../ref-code-quality/standards/code-organization.md) § TOCTOU / check-then-act hazards.

#### Blocked path — participation incomplete

When `participation_complete: false`, the merge is blocked even if `{count} == 0`. **Zero pending comments is exactly what an unreviewed diff looks like**, so this branch must never be collapsed into the clean path on a comment count alone.

This is an **authorizable** blocked path: § "Authorization check — the only admissible evidence on a blocked path" above has already run, and this disposition fires only when it returned `any_admissible: false` for `review-barrier-gap` — including when `any_authorized` was `true` under a ruling granted over some other gap.

##### Before the barrier asks — refresh a stale reviewer, then wait out a quota

The operator is asked only after the remedies that need no decision have been spent. These run BEFORE any `{barrier_mode} == ask` prompt, and only on the ask path: under `fail_into_loopback` the re-fired `automatic-review` re-enters trigger B, which already triggers a stale required bot on loop-back whatever `re_review_on_loopback` says, so triggering here as well would ask the same bot twice for one head.

`{trigger_state}` was initialised to `none attempted` with the roster read above; step 1 replaces it when it runs.

**1. A stale required reviewer gets its ordinary trigger.** Derive `{stale_bots}` = every bot in `{unproven_bots}` ∩ required whose `bot_states` entry is `participated_stale`. For each bot in turn, post its registry `trigger_comment` through the D2 re-review registry, resolving `{head_sha}` and `{push_time}` exactly as the FIND step's trigger B resolves them:

```bash
python3 .plan/execute-script.py plan-marshall:workflow-integration-github:github_re_review re-review \
  --pr-number {pr_number} --bot-kind {bot_kind} --head-sha {head_sha} --push-time {push_time} \
  --timeout {re_review_await_timeout_seconds} --plan-id {plan_id}
```

**Bash tool timeout**: `{re_review_await_timeout_seconds}` — the value this call passes as `--timeout`, sized against the foreground window ([`automatic-review/SKILL.md`](../../automatic-review/SKILL.md) § "Result-bearing wait calls and the Bash timeout" — the one place the margin and the shortening rule are stated); a call the host backgrounds is a contract violation.

After each return, map the RAW envelope to a status before recording `{trigger_state}`: `status: refused` → `refused`; `status: success` with `matched: true` and `head_sha_verified: true` → `reviewed`; `status: success` with `matched: true` and `head_sha_verified: false` → `declined`; `timed_out: true` or `matched: false` → `silent`. A `status: error` is surfaced as an error and never rendered as a review status. Record the mapped results as a comma-separated `{bot_kind}: {status}` list, or the literal `none attempted` when `{stale_bots}` is empty. ⛔ **The scope is `participated_stale` ONLY.** A bot in any other blocking member gets no extra trigger here: a `declined` bot answers another trigger with another decline, a `refused_awaitable` one is handled by step 2 below, a `refused_hard` / `refused_structural` one cannot answer at all, and an `absent` one is already being asked by the re-fired pipeline. Triggering any of them spends quota to learn what the state already says.

⛔ **A fresh review is NEW EVIDENCE — re-read it before disposing of anything.** `github_re_review re-review` awaits the bot's answer but does not ingest it, and the count and the participation verdict above were computed BEFORE the trigger. So after the triggers return, re-run § "Re-fetch bot comments against the current HEAD" and § "Predicate 2 — required-bot participation against this HEAD" — the same reads and the same UNKNOWN handling — and dispose on the REFRESHED results: a review that landed with actionable feedback is a non-zero pending count and goes to § "Blocked path — one or more pending findings", a bot the fresh review proves a participant is no longer a gap, and only when the refreshed verdict still blocks does the step below run. Asking about the old gap, or letting "Merge anyway" cover a review nobody read, is the failure this re-read exists to prevent.

**2. An awaitable quota refusal is waited out, never asked about.** First read `review_rate_window_await` off the `plan-marshall:automatic-review` step's param object with the same one-stop read the review step itself uses — the roster verb above returns only the bot lists, not the knobs:

```bash
python3 .plan/execute-script.py plan-marshall:manage-execution-manifest:manage-execution-manifest \
  step-params get --plan-id {plan_id} --phase 6-finalize --step-id plan-marshall:automatic-review
```

When it is `false` — the documented way a project turns the loop off — the re-fired `automatic-review` step settles the refusal instead of claiming a window, so finishing the wait here would re-enter with the same verdict until the iteration ceiling: treat the refusal as an ordinary settle and fall through to the `{barrier_mode}` branch below. When it is `true`, derive `{awaitable_bots}` = every bot in `{unproven_bots}` ∩ required whose `bot_states` entry is `refused_awaitable`. When that set is non-empty the barrier **must not ask**: release the merge mutex (§ "Merge-Mutex Hold Window" invariant 4 — this is a wait boundary) and record `branch-cleanup` as a `loop_back` to `6-finalize`. The re-fired `automatic-review` step detects the refusal, claims the window through `merge_lock rate-window claim`, and returns `escalate_ask{reason: rate_window_await}`; **item 7a** holds the wait through `merge_lock rate-window wait` — never a raw `sleep` — and re-dispatches the step, which re-triggers the bot once its window has passed. The loop is bounded by `review_rate_window_timeout_seconds` and the claim's attempt cap (`merge_lock --attempt-cap`); when the cap is spent the recovery escalates with `rate_window_exhausted`, and only THEN does this barrier's `ask` branch fire. ⛔ The merge mutex is released for the whole loop, so no merge lock is held across the wait.

A refusal from a bot outside `required_bots` never arms either step: an optional bot's silence is not a failure, so waiting on its window burns budget to ask a question the operator does not need in front of them.

⛔ **A verdict whose ONLY cause is `foreign_unanswered` carves out both steps and both `{barrier_mode}` branches.** When the predicate answers `participation_complete: false` with `foreign_unanswered_finding_ids` non-empty, no REQUIRED bot in `{unproven_bots}` (intersect it with `required_bots` — an optional stale bot is not this cause), and `pending_bots[]` naming no required finding, no trigger, wait or re-fire can help: the missing answer belongs to another pull request, and no bot can deliver it. Run the respond pass scoped to the PR each `foreign_unanswered_finding_rows` entry names — [`../../automatic-review/SKILL.md`](../../automatic-review/SKILL.md) § "Branch 5 — CLOSE and RE-OPEN the PR (re-deliver a request the bot dropped)" — then re-read the predicate. A row that pass still cannot deliver is what a recorded `review-barrier-gap` authorization covers, and the grant MUST carry every such id in `--covered-finding-ids`; the barrier checks the reported set with `--require-covered-finding-ids`, so a grant naming fewer ids is inadmissible and the refusal names the ids it leaves out.

Branch on `{barrier_mode}` using the SAME two branches as the unhandled-comment block below — **unless a required bot resolved `refused_structural`, which carves out both branches; read § "Structural refusal — RE-TRIAGE is not a remedy" below FIRST** — `fail_into_loopback` (default) loops back into `6-finalize` so `automatic-review` re-fires and re-awaits the unproven bot, and `ask` prompts the operator. Both branches carry the same merge-mutex release obligations documented there; only the recorded message differs:

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  decision --plan-id {plan_id} --level WARNING --message "(plan-marshall:phase-6-finalize) Pre-merge review barrier: required-bot participation incomplete — unproven_bots={unproven_bots}, pending pr-comment findings={count} — pre_merge_comment_barrier={barrier_mode} (merge blocked)"
```

⚠ **A loop-back here is only productive if the unproven bot can still produce evidence.** Whether it can is a per-bot, per-repository property: a bot with no auto-review-on-push trigger in this repository's caller workflow will never re-review a loop-back fix commit on its own, and `re_review_on_loopback` (default `false`) governs whether an explicit trigger comment is posted for it. If neither holds, the loop-back re-enters this barrier with the same verdict. Fix the trigger, or record a merge authorization covering the gap — a required bot is never demoted to `optional_bots`, and repeated loop-backs are not the answer either. See [`../../automatic-review/SKILL.md`](../../automatic-review/SKILL.md) § "Re-review after a loop-back fix commit" for how a repository's caller decides whether a re-review can be obtained.

##### ⛔ Structural refusal — RE-TRIAGE is not a remedy, under BOTH barrier modes

The warning above was advisory because *"can this bot still produce evidence?"* was not machine-decidable. For one member it now is. Derive the set from the `bot_states` already read:

```text
{structural_bots} = every bot in {unproven_bots} ∩ required whose bot_states entry is refused_structural
{cap}             = the cap column of the refusal_causes[] rows whose bot_kind is in
                    {structural_bots}, rendered as comma-separated {bot_kind}:{cap} pairs
```

<!-- The word "pairs" above is deliberately lower-case. TWO guards locate the
     flag-form paragraph in this document by the same case-sensitive upper-case
     pair-form marker, and they bind at DIFFERENT strengths:
     test_review_merge_invocation_contract.py (_form_paragraph) asserts that exactly
     one PARAGRAPH of this document carries the marker, while
     test_structural_refusal.py (_pair_form_claim) asserts that it occurs exactly
     ONCE in the WHOLE DOCUMENT — and applies that same once-only rule to the
     claim's end marker. The whole-document count is the binding constraint: a
     second upper-case spelling breaks the build even when it lands inside the
     paragraph that already carries the marker. So never write the marker in upper
     case anywhere else in this file — including in a comment such as this one —
     and refer to it descriptively, as this comment does. -->


**`{cap}` is a PAIR LIST, not a scalar — decided here rather than left to the renderer.** The value
is per-bot: two reviewers can refuse one PR under different ceilings, and a bare figure cannot say
whose it is. A scalar rendering forces a choice between showing one bot's cap as though it governed
all of them and showing a joined figure attributable to nobody — and this value is interpolated into
a `--granted-over` string that becomes a durable authorization record, so an unattributable figure
there is a permanently unauditable one. Render `{bot_kind}:{cap}` pairs even when `{structural_bots}`
holds exactly one bot, so the shape does not change with the population size.

The field it reads is **`refusal_causes[]` on the `review_completeness check` return** — the merged
`{bot_kind, cause, cap}` table — and NOT the producer's `refused_size_caps[]`. The two spellings
carry the same information at different seams (see the read instruction above); reading the
producer's name off the consumer's return finds nothing and renders every cap as absent.

A bot whose notice stated no ceiling contributes `{bot_kind}:unknown` — never a blank and never a
default, because the whole point of naming the cap is that the operator accepting the gap can
reconcile it against `{measured_diff_size}`. When `{structural_bots}` is empty this derivation is
not reached at all: every site that interpolates `{cap}` sits inside a branch already gated on
`{structural_bots}` being non-empty.

⚠ **Precedence: pending findings are disposed of FIRST — this sub-branch applies only when `{count} == 0`.** The two blocked paths can hold at once (a structural refusal AND an unhandled comment), and they mandate opposite actions, so the order is stated rather than left to whichever section a reader reaches. Pending findings win because triage is **actionable and makes progress**: the loop-back genuinely clears them, and the next pass re-enters with `{count} == 0` where this sub-branch then fires. The structural gap is disposed of LAST precisely because no automatic action clears it — disposing of it first would ask the operator to accept a gap while a remedy for the *other* half of the block was still available and untaken.

So when `{count} > 0`, take § "Blocked path — one or more pending findings" below, even with a structural bot present. Its loop-back is not futile here: it clears the findings half. **That section carries the structural-aware obligations inline** (see its ⚠ "This path RUNS FIRST when a structural refusal is also present" note) — do not improvise them here.

**When `{structural_bots}` is non-empty AND `{count} == 0`, RE-RUNNING THE REVIEW cannot clear the block, so it MUST NOT be offered as a remedy.** The bot refused because the diff exceeds a ceiling it declares; asking it again against a diff of the same size gets the same refusal. An operator handed *"re-triage"* here is handed an action guaranteed not to work.

⚠ **Two different things share the word "loop-back", and this section separates them.** The **re-triage remedy** — an operator option that re-requests the review — is what is unavailable. The **`loop_back` control-flow record** — how a blocked barrier hands control back to the finalize dispatcher — is still exactly what this branch emits, because re-entry re-runs § "Authorization check" *before* this disposition, and every remedy for this member is an operator action that check can then honour. ⛔ Keep the two senses apart when editing this section: a rule written against "the loop-back" without saying which one reads as forbidding the record this branch is required to emit.

Neither barrier mode offers the re-triage remedy:

- **`{barrier_mode} == ask`** → fire the **structural** prompt below instead of the unhandled-comment prompt. ⛔ Its option set does NOT contain "Re-triage now": that option asks the reviewer again, which is the one thing that cannot work here.
- **`{barrier_mode} == fail_into_loopback` (the default, and the headless path)** → take the SAME `loop_back` disposition the sibling blocked paths use, with a structurally-labelled record. Use the existing semantic verbatim; do not invent a new one.

  ⚠ **Why a loop-back here is bounded and clearable rather than futile.** A loop-back re-runs the review — which for this member IS futile, the diff being unchanged — but it also re-runs § "Authorization check", which is NOT. Every remedy for this member is an operator action (`merge-authorization grant` or a split), and the authorization re-check is what lets the next pass see one and proceed. The defect this branch closes was never the loop-back itself: it was a loop-back that rendered **`"{count} bot comment(s) are still unhandled"` with `{count}` = 0**, offering re-triage, naming no cap, no measured size, and no remedy — a loop nothing could clear because nothing told the operator what to do. Labelling the record and the message structurally is what turns it from futile into actionable.

  ⛔ **Do NOT settle this with a terminal `done` record (Branch C).** Branch C is correct where an OPERATOR declined the merge — the UNKNOWN and pending-findings "Defer merge" arms — because a decision was made and the plan has stopped asking. Here nobody decided anything: the run is blocked awaiting a remedy, so settling would record a decision that was never taken. It also lets the FOR loop continue through to `archive-plan` — archiving the plan with the PR unmerged, the worktree unremoved, and the branch undeleted. Worse, an already-`done` `branch-cleanup` is SKIPPED by the resumable re-entry check, so the very remedies the message names ("grant at the HEAD the next pass will see", "reclassify then re-enter") would point at a pass that never runs.

  **Release-on-loopback**: release the merge mutex if held per § "Merge-Mutex Hold Window" invariant 4 — a loop-back is a wait boundary:

  ```bash
  python3 .plan/execute-script.py plan-marshall:manage-locks:merge_lock release \
    --plan-id {plan_id}
  ```

  Record the loop-back with a display detail that names the member rather than a comment count:

  ```bash
  python3 .plan/execute-script.py plan-marshall:manage-status:manage-status mark-step-done \
    --plan-id {plan_id} --phase 6-finalize --step branch-cleanup --outcome loop_back \
    --loop-back-target 6-finalize --display-detail "pre-merge barrier: structural refusal over cap, awaiting operator remedy"
  ```

  ⛔ **The message below is the ONLY operator-facing surface on the default configuration**, so each remedy is a COMPLETE, copy-runnable invocation — every required argument present, executor prefix included. A remedy an operator cannot execute from the text is no remedy:

  ```bash
  python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
    decision --plan-id {plan_id} --level WARNING --message "(plan-marshall:phase-6-finalize) Pre-merge review barrier: structural refusal — structural_bots={structural_bots} refused over cap={cap} against measured_diff_size={measured_diff_size}; unproven_bots={unproven_bots}. A re-review cannot change this (the diff is the same size), so the loop-back exists to re-check AUTHORIZATION, not to re-request the review. Remedies, each complete as written: (1) split the PR under the cap and re-run; (2) 'python3 .plan/execute-script.py plan-marshall:manage-status:manage-status merge-authorization grant --plan-id {plan_id} --kind barrier-ask-override --head {sha} --gap-class review-barrier-gap --granted-over \"structural refusal: {structural_bots} over cap {cap}, measured {measured_diff_size}; unproven_bots={unproven_bots}\" --reason \"<why this gap is acceptable>\" --operator-answer \"Accept the coverage gap (record reason)\" --override-label \"Accept the coverage gap (record reason)\"' — HEAD-BOUND, and this barrier re-resolves HEAD on the next pass — after a rebase on the `use_merge_queue == false` path, and after no rebase at all on the `true` path, where the queue owns the rebase (§ 'Rebase Branch onto Base'). Either way, grant against the HEAD the next pass resolves, not against the one you are reading now. A REQUIRED bot is never demoted to `optional_bots` and never dropped from the roster as a remedy — the operator's standing rule for a required reviewer (see `automatic-review/standards/coderabbit.md` § 'Operator review policy'); the only ruling that covers its silence is a recorded merge authorization. pre_merge_comment_barrier={barrier_mode} (merge blocked, looping back for operator remedy)"
  ```

  Do NOT proceed to **Merge PR**, and **return control to the finalize dispatcher** — exactly as the pending-findings and UNKNOWN loop-backs do. ⛔ **"Do not merge" is not sufficient on its own**: the sections after **Merge PR** are not merge-gated. § "Remove Worktree (if any)" fires on `{worktree_path}` alone and § "Switch to Base Branch, Pull, and Delete Local Branch" is uniform across `open` and `merged`, so falling through would remove the worktree and delete the branch of an **unmerged** PR — and the loop-back just recorded would then re-enter with no worktree to work in.

  ⚠ Unlike the pending-findings loop-back, the re-fired pipeline cannot clear this on its own — it clears only if an operator applied a remedy in between. Two costs to know about the unattended retry: this step's own round budget is what terminates the run — the `max_iterations` ceiling is spent per requesting source, so the rounds counted here are `branch-cleanup`'s and no other step's (on the default `loop_back_without_asking: true` it re-enters up to that ceiling rather than halting after one pass), and **each pass re-runs trigger A, plus whatever the `use_merge_queue` path prescribes: on `false`, the rebase and the authoritative CI wait; on `true`, no rebase and only a non-authoritative CI snapshot, because the queue re-tests** — so a re-review trigger comment is spent per pass on either path, even though the refusing bot's answer cannot change.

**The `{barrier_mode} == ask` structural prompt.** This is an operator-wait boundary, so under `merge_hold_window == full_window_release_at_waits` release the merge mutex if held and FIFO-re-enqueue BEFORE the prompt (§ "Merge-Mutex Hold Window" invariant 1) — carried inline here rather than by reference, as every sibling `ask` branch does:

```bash
python3 .plan/execute-script.py plan-marshall:manage-locks:merge_lock release \
  --plan-id {plan_id}
```

On the "Accept the coverage gap" resume, RE-ACQUIRE via the canonical FIFO poll loop and re-validate (`baseline-reconcile`) before merging. Then fire the prompt:

⛔ **The override option's label is one the grant accepts — take it VERBATIM, never paraphrase it.** `merge-authorization grant` validates a `barrier-ask-override` against one constant (`BARRIER_OVERRIDE_LABELS` in `manage-status`), and `pre_merge_gate merge` publishes those labels as `override_options[]` on its `merge_participation_unproven` refusal. Read the label from that field when the gate reported the gap; never reword the one below. A paraphrased label authorizes nothing — the grant is refused with `operator_answer_not_the_override_option`.

```text
AskUserQuestion:
  questions:
    - question: "{structural_bots} will not review this PR: the diff exceeds a size ceiling the reviewer declares. How should branch cleanup proceed?"
      header: "Branch Cleanup — Structural review refusal"
      description: |
        **PR**: #{pr_number}
        **Reviewer(s) refusing on size**: {structural_bots}
        **Declared cap**: {cap}
        **Measured diff size**: {measured_diff_size}
        **ALL unproven required bots**: {unproven_bots}

        This ceiling does not reopen — the same PR is over it an hour
        from now. Re-running the review cannot change the answer, so
        re-triage is not offered. The two figures use different units;
        read them as an order-of-magnitude comparison.

        ⛔ Accepting the gap authorizes past EVERY bot in
        "ALL unproven required bots", not only the size-capped one.
        When that list is wider than the refusing set, a bot that was
        merely never heard from is being accepted too — and that one
        might still have answered on a later pass.
      options:
        - label: "Split the PR into diffs under the cap"
          description: "Nothing merges now. You break the change into smaller pull requests, each under the ceiling, which the reviewer will then read"
        - label: "Accept the coverage gap (record reason)"
          description: "The change lands unreviewed by EVERY reviewer listed above, not just the size-capped one. Your reason is written down against this exact version. {merge_consequence}"
      multiSelect: false
```

⛔ **No option demotes a required reviewer.** Moving a bot from `required_bots` to `optional_bots` is never offered here: the operator's standing rule for a required reviewer is that it is mandatory and never demoted (`automatic-review/standards/coderabbit.md` § 'Operator review policy'). The option set above is therefore a hand-written list of the two remedies that can actually close this gap — split, or record a ruling over the gap — and a caller that adds a demotion option has introduced an option the policy forbids.

Branch on the operator's selection:

- **"Split the PR into diffs under the cap"** → take the `fail_into_loopback` disposition above **exactly as written there** (release the mutex, record `loop_back` to `6-finalize`, log, return). The split is a plan-shape change the operator performs outside this run; the loop-back is what lets the smaller PR be re-evaluated when they have.
- **"Accept the coverage gap (record reason)"** → identical in mechanics to the unhandled-comment block's "Merge anyway (record reason)" below — re-acquire the mutex, re-validate, decision-log at WARNING naming the bot, the cap, and the measured size, then persist the `barrier-ask-override` grant over `review-barrier-gap` at the freshly-resolved HEAD, then continue to **Merge PR**. The `--granted-over` string MUST carry both figures **and the full `{unproven_bots}` set**, matching the sibling "Merge anyway" grant: the ruling covers the whole `review-barrier-gap`, so a record naming only the refusing bot understates what was authorized — and the mixed case, where a merely-`absent` bot rides along with the structural one, is exactly where that understatement misleads a later auditor.
- **No demotion arm exists.** The former "Disable this reviewer for this PR" option — moving a REQUIRED bot from `required_bots` to `optional_bots` — is withdrawn: a required reviewer is mandatory and is never demoted, on this plan or any other (`automatic-review/standards/coderabbit.md` § 'Operator review policy'). The only dispositions on this path are to split the PR, or to accept the gap under a recorded `barrier-ask-override` grant.

#### Blocked path — one or more pending findings

When the pending list is non-empty, the merge is blocked. This is the second **authorizable** blocked path: § "Authorization check — the only admissible evidence on a blocked path" above has already run, and the branches below fire only when it returned `any_admissible: false` for `review-barrier-gap` — including when `any_authorized` was `true` under a ruling granted over some other gap. Branch on `{barrier_mode}` (these are the branches the participation-incomplete block above also uses).

⚠ **This path RUNS FIRST when a structural refusal is also present** — see § "Structural refusal — RE-TRIAGE is not a remedy" above for why (triage is actionable; the structural gap is disposed of last). Two obligations follow, carried here so the precedence rule has a landing site rather than requiring an improvised message change at the other section's instruction:

- **Append the structural context to this path's decision-log message** where it fires: `— also blocked by structural_bots={structural_bots} over cap={cap}, which this loop-back will NOT clear`. Without it the record says a loop-back was taken to clear the block, when it clears only half of it.
- **When `{barrier_mode} == ask`, name the structural gap in the prompt body too.** The prompt below renders `{count}` alone, so an operator choosing "Merge anyway (record reason)" would merge past a size-capped reviewer they were never shown. Add to its `description`: `**Also unreviewed**: {structural_bots} refused over cap {cap} (measured {measured_diff_size}) — merging accepts that gap as well.` The `--granted-over` string already carries `{unproven_bots}`, so the RECORD is honest either way; this makes the PROMPT honest.

##### `{barrier_mode} == fail_into_loopback` (default)

Loop the plan back into the `automatic-review` triage pipeline so the unhandled comments are triaged before any further merge attempt. **Release-on-loopback**: release the merge mutex if held (`merge_lock release --plan-id {plan_id}`; idempotent + foreign-safe) per § "Merge-Mutex Hold Window" invariant 4 — a loop-back to triage is a wait boundary, so the lock must not be held across it:

```bash
python3 .plan/execute-script.py plan-marshall:manage-locks:merge_lock release \
  --plan-id {plan_id}
```

Record the `branch-cleanup` step as a loop-back to `6-finalize` so the phase-6-finalize loop-back continuation hook re-fires the finalize pipeline (re-running `automatic-review`'s FIND → TRIAGE → RESPOND over the newly-filed pending findings, then re-entering this barrier):

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status mark-step-done \
  --plan-id {plan_id} --phase 6-finalize --step branch-cleanup --outcome loop_back \
  --loop-back-target 6-finalize --display-detail "pre-merge comment barrier: {count} unhandled comment(s), looping back to triage"
```

Log the decision and return control to the finalize dispatcher:

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  decision --plan-id {plan_id} --level WARNING --message "(plan-marshall:phase-6-finalize) Pre-merge comment barrier: {count} unhandled pr-comment finding(s) — pre_merge_comment_barrier=fail_into_loopback, looping back to automatic-review triage (merge blocked)"
```

Do NOT proceed to **Merge PR**. The re-fired finalize pipeline re-runs the triage and re-enters this barrier; a subsequent clean barrier proceeds to merge.

##### `{barrier_mode} == ask`

Fire an inline `AskUserQuestion` (branch-cleanup runs inline in the orchestrator). **Release-before-wait / re-acquire-after (widened hold)**: this ask is an operator-wait boundary — under `merge_hold_window == full_window_release_at_waits`, release the merge mutex if held (`merge_lock release --plan-id {plan_id}`; idempotent + foreign-safe) and FIFO-re-enqueue BEFORE the prompt (§ "Merge-Mutex Hold Window" invariant 1), mirroring the `fail_into_loopback` branch's explicit release step:

```bash
python3 .plan/execute-script.py plan-marshall:manage-locks:merge_lock release \
  --plan-id {plan_id}
```

On the "Merge anyway" resume, RE-ACQUIRE via the canonical FIFO poll loop (§ "Acquire / confirm the cross-plan merge-lock") and re-validate (`baseline-reconcile`) before merging.

Then fire the prompt:

⛔ **Build this prompt's override option from the gate's own `override_options[]` field, VERBATIM — never paraphrase it.** When the refusal being disposed of is `merge_participation_unproven`, `pre_merge_gate merge` publishes the labels `merge-authorization grant` accepts; that field is the source, and the label below is the same member. A reworded label authorizes nothing — the grant is refused with `operator_answer_not_the_override_option`.

```text
AskUserQuestion:
  questions:
    - question: "{count} bot comment(s) are still unhandled at merge time. How should branch cleanup proceed?"
      header: "Branch Cleanup — Pre-merge comment barrier"
      description: |
        **PR**: #{pr_number}
        **Unhandled pr-comment findings**: {count}
        **Stale re-review**: {trigger_state}

        A re-fetch against the current HEAD surfaced comment(s) that
        were never handled. Merging now would land the PR with open
        bot feedback.

        {trigger_state expands to one `{bot_kind}: {status}` entry per required
        bot the barrier triggered before asking — `reviewed`, `refused`,
        `declined` or `silent` — or to the literal "none attempted" when no
        required bot was stale. It is ALWAYS rendered, so the operator can see
        whether a stale reviewer was asked again, and with what result, before
        being asked about the gap.}

        {When a structural refusal is also present, APPEND: “Also
        unreviewed: {structural_bots} refused over cap {cap} (measured
        {measured_diff_size}) — merging accepts that gap as well. ALL
        unproven required bots: {unproven_bots}.” The option below
        authorizes past every bot on that list, not only the refusing
        one.}
      options:
        - label: "Re-triage now (recommended)"
          description: "Works through the outstanding comments first — fixing, dismissing or accepting each — and then comes back here to merge"
        - label: "Merge anyway (record reason)"
          description: "{The change lands on {base_branch} with those comments still unanswered | The change joins the merge queue with those comments still unanswered, and the queue merges it into {base_branch} once its own re-test passes} (routed by use_merge_queue, the same value that routes the pre-merge prompt). Your reason is written down against this exact version, so a later reader can see what was accepted and why. {merge_consequence}"
        - label: "Defer merge"
          description: "Stops here without merging and without triaging. The comments stay outstanding and your pull request stays open; re-run finalize when you are ready"
      multiSelect: false
```

Branch on the operator's selection:

- **"Re-triage now"** → take the SAME loop-back path as `fail_into_loopback` above (release the mutex per invariant 4, record `branch-cleanup` as `loop_back` to `6-finalize`, log, return).
- **"Merge anyway (record reason)"** → RE-ACQUIRE the merge mutex and re-validate (per the release-before-wait note above), decision-log at WARNING naming the unhandled count and the operator's reason, **then persist the ruling as a HEAD-bound authorization**, then continue to **Merge PR (if not yet merged)** below:

  ```bash
  python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
    decision --plan-id {plan_id} --level WARNING --message "(plan-marshall:phase-6-finalize) Pre-merge comment barrier: operator chose merge-anyway with {count} unhandled comment(s) — reason: {reason}"
  ```

  The log line above is the honest record of what the operator decided and is kept verbatim — recording was never the defect. What it cannot do is *authorize*: it names no tree, so a later barrier pass at a different HEAD could recall it and merge a tree the operator never saw (the unbound-consent shape). Bind the ruling to the tree it was granted over. Because the re-acquire and re-validation above may have re-rebased, resolve the live HEAD **after** them:

  ```bash
  git -C {worktree_path} rev-parse HEAD
  ```

  Record the output as `{sha}`, then grant (see `manage-status` Canonical invocations → `merge-authorization — grant`):

  ```bash
  python3 .plan/execute-script.py plan-marshall:manage-status:manage-status merge-authorization grant \
    --plan-id {plan_id} --kind barrier-ask-override --head {sha} --gap-class review-barrier-gap \
    --granted-over "{count} unhandled, unproven_bots={unproven_bots}" --reason "{reason}" \
    [--covered-finding-ids {foreign_unanswered_finding_ids}] \
    --operator-answer "Merge anyway (record reason)" \
    --override-label "Merge anyway (record reason)"
  ```

  `--covered-finding-ids` is REQUIRED when the reported gap includes a foreign-unanswered set: a grant that does not name every one of those ids leaves the barrier's `--require-covered-finding-ids` check inadmissible, and `uncovered_finding_ids[]` names what it left out. The covered ids are recorded on the grant and disclosed on the merge record as `merge_authorization_covered_finding_ids`.

  The last two flags are what make this a grant rather than a record: the verb refuses a
  `barrier-ask-override` whose caller-supplied values are missing, empty, or unequal after
  whitespace and case normalization. ⚠ That check does NOT verify which option the operator
  selected — it compares two caller-supplied values — so the caller must pass the label the
  prompt rendered for the selected option, verbatim. Passing the same free text as both values
  satisfies the equality and is a caller error the verb cannot detect.

  `--granted-over` carries the gap AS THE BARRIER REPORTED IT, so a later reader can re-evaluate the ruling against a later delta rather than re-deriving what the operator was shown. `--gap-class review-barrier-gap` is the machine token for the same fact — this row's `authorizes:` claim, and the ONE class the check above admits, which is why this is the only ruling that can bypass this barrier's disposition. A re-grant at a new HEAD overwrites this record — that overwrite IS the sanctioned re-seek.

  This path merged past a reported gap, so it emits **Branch E — merged under an authorization** in § "Mark Step Complete" (with `{kind}` = `barrier-ask-override`), NOT Branch A.

- **"Defer merge"** → set `{merge_consent} = deferred`, skip the **Merge PR**, **Wait for Merge CI**, **Remove Worktree**, and **Switch to Base Branch** sections, emit the `mark-step-done` payload using **Branch C — declined by user**, and return (the mutex was already released before the prompt). Log the decision:

  ```bash
  python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
    decision --plan-id {plan_id} --level INFO --message "(plan-marshall:phase-6-finalize) Pre-merge comment barrier: operator deferred merge with {count} unhandled comment(s) — re-enter finalize later"
  ```

### Merge PR (if not yet merged)

**Only if `state == open` AND the pre-merge gate above resolved to `{merge_consent} == explicit_yes`** (the `final_merge_without_asking == true` bypass also sets `{merge_consent} = explicit_yes`):

#### ADR duplicate-number gate

The enforcement site for [`adr-integration.md`](adr-integration.md) § "Landing fails closed on duplicate ADR numbers": before EITHER merge dispatch below (`pr safe-merge` on the immediate path, the `pr merge-queue` enqueue on the queue path), run the ADR corpus scan and refuse to land on a non-clean verdict. `next-number` allocates from the local checkout only, so two branches on the same stale view collide invisibly at create time — this gate is where the collision surfaces, at landing, and nothing merges past it.

Run from the worktree — `manage-adr` resolves `doc/adr` cwd-relatively and takes no `--plan-id`, so the pinned worktree cwd (ADR-002) is what binds it; never run it from the main checkout:

```bash
python3 .plan/execute-script.py plan-marshall:manage-adr:manage-adr scan
```

Branch on the returned TOON **before** reading `duplicate_count` — a non-`success` payload carries no verdict to count:

- **`status: success` AND `duplicate_count == 0`** → clean. Log and proceed to **Merge routing** below:

  ```bash
  python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
    work --plan-id {plan_id} --level INFO --message "[STATUS] (plan-marshall:phase-6-finalize) Pre-merge ADR gate: clean — duplicate_count=0, proceeding to merge routing"
  ```

  When `malformed_count > 0`, the corpus holds filenames with no numeric prefix. Those are reported advisory-only — they never took part in number allocation, so they never block a landing:

  ```bash
  python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
    work --plan-id {plan_id} --level WARNING --message "[WARNING] (plan-marshall:phase-6-finalize) Pre-merge ADR gate: {malformed_count} malformed filename(s) outside duplicate grouping: {malformed_paths} — advisory only, proceeding"
  ```

- **`status: error` with `error: duplicate_numbers`** → the corpus carries a concrete collision (`duplicate_numbers`, `duplicate_paths`, `duplicate_count`). **BLOCK**: log, release the merge mutex if held (§ "Merge-Mutex Hold Window" invariant 4), record the stop (§ "Mark Step Complete", Branch G), and return WITHOUT merging and WITHOUT the post-merge tail (no **Merge routing** dispatch, no wait-for-merge-CI, no worktree removal, no switch-to-base):

  ```bash
  python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
    work --plan-id {plan_id} --level ERROR --message "[ERROR] (plan-marshall:phase-6-finalize) Pre-merge ADR gate: duplicate ADR number(s) {duplicate_numbers}: {duplicate_paths} — merge blocked, resolve by hand (renumber, consolidate, or drop; never auto-renumber) and re-run scan until duplicate_count=0"
  ```

- **Any other `status: error` (unresolvable — the corpus could not be read) or a non-zero exit / absent payload (unknown — no verdict was rendered)** → the gate established nothing, so it authorizes nothing. Take the SAME block path as the duplicate verdict above. An unread gate is not a clean gate, and no `merge-authorization` grant covers this gap — there is no grant site and no bypass, mirroring the UNKNOWN disposition's absolute refusal.

On every blocked branch: Record the stop (§ "Mark Step Complete", Branch G) with this reason, then return the error. Recovery is to resolve by hand and re-run finalize; the gate re-fires on re-entry.

#### Merge routing (`use_merge_queue`)

The routing uses `use_merge_queue` (read from the same one-stop `step-params get` `params` object resolved in the **Conflict-Severity Classifier** section above, default `false`) beside the conflict gate's `merge_route`. This routing branch is documented BEFORE the merge dispatch it selects (bypass-before-dispatch ordering).

##### The dispatch set is CLOSED

This step body issues exactly ONE merge-shaped dispatch: `pre_merge_gate merge` (`plan-marshall:phase-6-finalize:pre_merge_gate`). It is the pre-merge findings gate and it owns the merge dispatch — it evaluates the blocking-findings store, proves this plan holds the cross-plan merge mutex, and, only then, issues the verb its `--route` names. Its routed set is closed: `--route` accepts exactly `safe-merge` and `merge-queue`, so `ci pr safe-merge` and `ci pr merge-queue` are the **only** merge verbs this step can reach, on any code path, under any parameter combination, and both are reached only through the entry point. The set has exactly two members and admits no third:

| Verb | Reachable from this step | Selected by |
|------|--------------------------|-------------|
| `ci pr safe-merge` | yes | `pre_merge_gate merge --route safe-merge`, when `use_merge_queue == false` |
| `ci pr merge-queue` | yes | `pre_merge_gate merge --route merge-queue`, when `use_merge_queue == true` |
| `ci pr merge` | **never** | — not reachable under any condition |
| `ci pr auto-merge` | **never** | — not reachable under any condition |

`ci pr merge` and `ci pr auto-merge` are **not reachable from this step under any condition** — the entry point's `--route` admits neither. Neither is a fallback for the other's failure, neither is a degraded mode for a stuck PR, and neither is reachable when the enqueue fails — the enqueue's error path aborts (see the no-fallback contract below), it does not re-route. A branch-protection fallback sequence at this layer is unnecessary in the first place: `pr safe-merge` carries the poll-then-merge path and the stuck-state admin fallback internally. Do not reintroduce either verb here as a recovery path, and do not issue `ci pr safe-merge` / `ci pr merge-queue` directly — a bare merge verb bypasses the findings gate. The two forbidden verbs remain part of the `ci pr` surface for other callers — the closure is over THIS step's dispatch set, not over the provider API.

##### Gate result — branch on `dispatched` first

Both routes below return the entry point's TOON, and it exits 0 on every outcome — so **branch on the payload, never on the exit code**, and read `dispatched` BEFORE anything the routed verb may have said:

- **`dispatched: false` AND `error: blocking_findings_present`** (carrying `blocking_count`, `blocking_types`, `per_type`) → an actionable finding is still `pending`, so the gate issued no merge verb. The merge is BLOCKED. Release the merge mutex if held (§ "Merge-Mutex Hold Window" invariant 4), then route the pending finding(s) through the same `verification-feedback` triage / loop-back the wait-region findings use: record `branch-cleanup` as a loop-back to `6-finalize` so the finalize pipeline re-fires, triages the findings, and re-enters this gate. Do NOT merge, and do NOT run any section after **Merge PR** — none of them is merge-gated.

  ```bash
  python3 .plan/execute-script.py plan-marshall:manage-locks:merge_lock release \
    --plan-id {plan_id}
  ```

  ```bash
  python3 .plan/execute-script.py plan-marshall:manage-status:manage-status mark-step-done \
    --plan-id {plan_id} --phase 6-finalize --step branch-cleanup --outcome loop_back \
    --loop-back-target 6-finalize --display-detail "pre-merge findings gate: {blocking_count} pending, looping back to triage"
  ```

  ```bash
  python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
    decision --plan-id {plan_id} --level WARNING --message "(plan-marshall:phase-6-finalize) Pre-merge findings gate: {blocking_count} actionable finding(s) pending (per_type={per_type}) — pre_merge_gate merge dispatched nothing; looping back to triage (merge blocked)"
  ```

  Then return control to the finalize dispatcher.
- **`dispatched: false` WITH `refusal_category: invocation`, any error** → the gate refused the call's construction before it read the findings store, so no store verdict exists to act on. Branch on the category field, never on the `error` code: every invocation refusal `pre_merge_gate` emits carries it, whatever its code, so any refusal code the gate gains lands here without this step having to name it. This is a caller-construction error in this step body, not a store state: release the merge mutex if held (§ "Merge-Mutex Hold Window" invariant 4), then STOP and surface the payload verbatim per the **Exit-code convention** at the top of this document. Record the stop (§ "Mark Step Complete", Branch G) with this reason, then return the error. Do NOT record a loop-back — re-triaging findings cannot repair a malformed call, so a loop-back would re-enter the same refusal — and do NOT take the UNKNOWN disposition, which describes a store that could not be evaluated rather than a call that was never valid. The same STOP applies when the call is rejected by argparse (exit code 2 with usage text on stderr and no TOON payload): no gate ran, so there is no `dispatched` to branch on.
- **`dispatched: false` with `error: merge_earlier_step_unrecorded`** → the mutex was proven, and the finalize manifest orders a step BELOW `branch-cleanup` that did not complete. Branch on the payload's own **`remedy`** field, never on `steps[]` emptiness: the field is the gate's classification of the two halves, and the two have DIFFERENT dispositions.

  **Both halves release the mutex if held** (§ "Merge-Mutex Hold Window" invariant 4):

  ```bash
  python3 .plan/execute-script.py plan-marshall:manage-locks:merge_lock release \
    --plan-id {plan_id}
  ```

  - **`remedy: dispatcher`** — at least one `steps[]` row names a STEP GAP (`step_record_missing`, `step_record_mismatched_key`, `step_record_failed`, `step_record_unconfirmed`; § "Pre-merge step-sequence gate" owns the vocabulary). The steps are still in the manifest, so returning control lets the resumable re-entry check run exactly those, in the declared order. Record `branch-cleanup` as a loop-back to `6-finalize`, emit the WARNING decision line naming the steps, and return control to the finalize dispatcher. Rows in the same payload carrying `step_record_unreadable` are named in the log but are not this branch's remedy — the re-entry re-asks and their own fault surfaces then.

    ```bash
    python3 .plan/execute-script.py plan-marshall:manage-status:manage-status mark-step-done \
      --plan-id {plan_id} --phase 6-finalize --step branch-cleanup --outcome loop_back \
      --loop-back-target 6-finalize --display-detail "pre-merge step sequence: {N} did not complete, re-entering finalize"
    ```

    ```bash
    python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
      decision --plan-id {plan_id} --level WARNING --message "(plan-marshall:phase-6-finalize) Pre-merge step sequence: merge_earlier_step_unrecorded — steps {steps} (reasons in the payload); no dispatch, looping back so the dispatcher can run them in order"
    ```
  - **`remedy: stop`** — the payload's own `remedy` field says no re-entry can clear this, so read that field rather than re-deriving it from `steps[]`. It covers an EMPTY `steps[]` with `reason: manifest_unreadable` / `manifest_steps_unreadable` / `step_identity_unreadable` / `branch_cleanup_absent_from_manifest`; a populated `steps[]` whose every row is a READ fault (`step_record_unreadable` — a silent executor, an unparseable payload, a timeout, an unresolvable plan); and the sweep's budget refusal, where the 180 s read budget was spent before every preceding step was read, so `steps[]` may mix gap rows with `step_record_unreadable` rows and the message names the steps it never reached. This is the UNKNOWN class, not a step gap. Emit the WARNING decision line naming `reason` and `detail`, then STOP and surface the payload verbatim per the **Exit-code convention**. Record the stop (§ "Mark Step Complete", Branch G) with this reason, then return the error. Do NOT record a loop-back: re-entering reproduces the identical refusal. The remedy is outside this step — make the plan's `execution.toon` readable, re-compose it so `branch-cleanup` is in `phase_6.steps` again, or, for the budget refusal, make the read fit the 180 s sweep budget. Do NOT merge, and do NOT grant past it: a merge authorization covers a review or CI gap somebody can name, never a step nobody ran and never a state nobody could read.

    ```bash
    python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
      decision --plan-id {plan_id} --level WARNING --message "(plan-marshall:phase-6-finalize) Pre-merge step sequence: merge_earlier_step_unrecorded — remedy=stop, reason={reason}, detail={detail}; the sequence could not be verified, merge blocked, no dispatch, no loop-back"
    ```

- **`dispatched: false` with `error: merge_candidate_not_gated`** → the store was clean but the merge candidate is not the HEAD the head-dependent gates validated (`steps[]` names each mismatched step with `recorded_head` and `head`). The gate honours an operator's `refire_waiver` only at the waiver's own head: a step whose `refire_waiver.head` equals the candidate is not counted, and at any other head the waiver is void and the step is judged as if it had none. `unconsulted_stamps[]` lists undeclared records that were never consulted (never a refusal), and `head_dependence_fallback[]` names any declaration the gate could not derive. Release the merge mutex if held (§ "Merge-Mutex Hold Window" invariant 4), emit the WARNING decision line naming the steps and both SHAs, then STOP and surface the payload verbatim per the **Exit-code convention**. Record the stop (§ "Mark Step Complete", Branch G) with this reason, then return the error — unless the waiver route below is taken, whose `halt record` is that route's own record. Do NOT merge, do NOT grant past it, and do NOT re-run the gate from here: the remedy is to re-run the named steps on the current tree, then re-enter the barrier. The one alternative is the operator's, and the gate offers it only when it lets the merge through: the payload's `message` prints three waiver calls in order ONLY when every refused step can be waived — each is a completed `done` step. When at least one refused step can only be re-run, the gate names no waiver call, its `message` lists the steps that need a run, and the payload carries them as `steps_needing_run` (a list of step ids). Where the calls are named, run `halt record`, which records the question with its one option, and ask the operator with that option. Only when the operator selects it, run `halt answer`, then `loop-back waive-refire` with the operator's reason as its `--rationale`, and re-enter the barrier. The waiver verb refuses without that recorded answer, and the waiver holds at the candidate head alone. [`manage-status` § "loop-back waive-refire"](../../manage-status/SKILL.md#loop-back-waive-refire) states the sequence, its refusals, how a declined question is closed and what to do when `halt record` answers `escalation_open`. A merge authorization does NOT cover this gap: it authorizes a review or CI gap, never a tree the gates never examined.

  ```bash
  python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
    decision --plan-id {plan_id} --level WARNING --message "(plan-marshall:phase-6-finalize) Pre-merge HEAD binding: merge_candidate_not_gated — candidate {head}, ungated steps {steps} (recorded heads named in the payload); merge blocked, no dispatch"
  ```
- **`dispatched: false` with `error: merge_pr_head_mismatch`** → the pull request does not carry the commit the gates judged. The gate compares the head commit of the pull request, which the provider read returns as `merge_candidate_sha`, with the local head all its other checks use, and refuses on both routes (merge queue and direct) when the two differ or when either cannot be read. `reason` is one of `local_commit_not_pushed` (way on: push, wait for the checks, call the merge again), `pr_head_not_local` (way on: pull the branch, run the finalize steps again, call the merge again), `pr_head_unreadable`, `local_head_unreadable`; the `message` names both commits. Release the merge mutex if held (§ "Merge-Mutex Hold Window" invariant 4) and emit a WARNING decision line naming `reason` and both commits. Record the stop (§ "Mark Step Complete", Branch G) with this reason, then return the error. Do NOT merge: no merge authorization covers this refusal.
- **`dispatched: false` with `error: merge_lock_not_held`** → every other gate may be clean, and the merge is still refused because this plan does not provably hold the cross-plan merge mutex. The payload names what it read in `holder` — the holding plan id, `none` when no lock file exists, or `unreadable` when the lock file exists but could not be read as a holder — beside the `plan_id` it asked about and the `remedy`. All three take the same disposition: emit the WARNING decision line, then WAIT for the mutex through the canonical § "FIFO poll/backoff loop" (or, under `merge_hold_window == pre_merge_only`, acquire it at the Pre-Merge Gate), and re-enter this dispatch only on `admission: admitted`. An `unreadable` holder is a STOP — release the merge mutex if held (§ "Merge-Mutex Hold Window" invariant 4), surface the payload verbatim per the **Exit-code convention**, and let the operator make the lock file readable; no retry can clear it. Record the stop (§ "Mark Step Complete", Branch G) with this reason, then return the error. ⛔ Do NOT merge, and do NOT treat the merged-in-prose acquire as optional: this refusal is the mechanical proof that the prose loop was actually followed.

  ```bash
  python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
    decision --plan-id {plan_id} --level WARNING --message "(plan-marshall:phase-6-finalize) Pre-merge mutex proof: merge_lock_not_held — holder={holder} for plan {plan_id}; no dispatch, re-acquiring through the FIFO loop (admission: admitted required)"
  ```
- **`dispatched: false` with `error: merge_participation_unproven`** → the store was clean and the candidate was gated, but a REQUIRED reviewer's participation is not proven against it (`unproven_bots[]` + each bot's `bot_states` entry), or a decided answer filed for another pull request never reached it (`foreign_unanswered_finding_ids[]` + `foreign_unanswered_finding_rows[]`). Branch on the payload's own `authorizable` field, because the two halves have DIFFERENT remedies:
  - **`authorizable: true`** — the predicate REPORTED a gap, so an operator ruling can cover it. ⛔ **Separate the causes by the FIELDS, never by one field's emptiness.** When `foreign_unanswered_finding_ids[]` is non-empty that cause is answered only by the respond pass scoped to the PR each `foreign_unanswered_finding_rows` entry names — no trigger, wait or re-fire delivers it — so run that pass, re-read the predicate, and offer "Merge anyway (record reason)" only for a row it still cannot deliver. When a REQUIRED bot is in `unproven_bots[]` (intersect it with `required_bots` — the list also carries optional bots), that is the reviewer route: `{barrier_mode} == fail_into_loopback` → release the mutex, record `branch-cleanup` as `loop_back` to `6-finalize` so the review pipeline re-fires; `{barrier_mode} == ask` → offer the prompt's "Merge anyway (record reason)", and on that selection grant `barrier-ask-override` over `review-barrier-gap` at the freshly-resolved HEAD, re-acquire, and re-enter this gate. No REQUIRED bot in `unproven_bots[]` does NOT mean no other cause is present: a still-pending required finding produces this refusal with every bot proofed, and its remedy is triage — `pending_bots[]` names it and `message` states it (the payload's `reason` is the machine code, not the explanation). A payload carrying several causes gets every remedy. A required reviewer is never demoted to `optional_bots` and never dropped from the roster as a remedy.
  - **`authorizable: false`** — the participation state could not be READ (unreadable roster, empty roster, unresolved provider, a producer that did not answer or could not resolve the candidate, a predicate that did not answer); `reason` names which. This is § "UNKNOWN disposition — blocked, and never authorizable" applied to participation: release the merge mutex if held, emit the WARNING decision line naming `reason`, and STOP. Record the stop (§ "Mark Step Complete", Branch G) with this reason, then return the error. **No `merge-authorization` grant covers it** — a ruling covers a gap somebody can name, never a state nobody could read — so the remedy is to make the gate readable (roster step params, provider configuration, producer, predicate), then re-enter.

  ```bash
  python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
    decision --plan-id {plan_id} --level WARNING --message "(plan-marshall:phase-6-finalize) Pre-merge participation gate: merge_participation_unproven — reason={reason}, authorizable={authorizable}, unproven_bots={unproven_bots} (states in the payload); merge blocked, no dispatch"
  ```
- **`dispatched: false` WITHOUT `refusal_category: invocation`, any other error** — `error: query_failed` (the pending count could not be evaluated: executor unreachable / partial query failure), `error: findings_verdict_unrecognised` (the verdict source answered `status: success` without a measured `blocking_count: 0`), or any other store-verdict refusal the gate passes through → the store gate **fails closed**: take § "UNKNOWN disposition — blocked, and never authorizable" above, exactly as written there. A merge NEVER proceeds on an unevaluable store gate, and no `merge-authorization` grant covers this gap.
- **`dispatched: true`** → every gate was proven (`findings_gate: clean`, plus `participation_gate: complete` or `participation_gate: authorized` with `merge_authorization_kind` and `merge_authorization_gap` when a ruling was relied on) and the gate issued the routed verb. The verb's OWN payload fields are that verb's verbatim — the gate ADDS the findings/participation fields above and never rewrites one — so the existing route-specific branches below apply to it unchanged. An admitted HEAD binding also names what it did **not** validate, and the step record must keep that visible: `waived_steps[]` (`{step, waiver_head, basis}` — a step admitted on the operator's re-fire waiver, never one the gate validated), `unconsulted_stamps[]` (`{step, recorded_head}` — an undeclared step that carried a stamp but was never judged, so it is not a validation either), and `head_dependence_fallback[]` (`{step, reason}` — a declaration the gate could not derive, judged by field presence). When `waived_steps[]` is present, add `--fact head_binding_waived={comma-separated step names read from waived_steps[]}` to the `record-merge` call (the key is in this step's `records_facts` set) and a WARNING decision-log line naming each waiver's head and basis, so a merge that passed on waivers is distinguishable at the record site from one every gate validated. Record the other two the same way: `--fact head_binding_unconsulted={comma-separated step names read from unconsulted_stamps[]}` when that list is present, and `--fact head_binding_fallback={comma-separated step names read from head_dependence_fallback[]}` when that one is — a merge that passed with an unconsulted stamp or a fallback leaves the same trace in the step record. A payload carrying `status_read_fault` is recorded as `--fact head_binding_status_read_fault={the fault text}`: the gate admitted the merge without comparing any stamped head, and that is the difference between a consulted binding and an unread one.

The routing itself:

- **A content-conflict `queue_wait: forbidden` verdict beside a required merge queue stops the run; it never falls back to `safe-merge`.** The pre-rebase conflict gate's return is carried forward (`queue_wait`). When `queue_wait` is `forbidden` (a content conflict) and `use_merge_queue == true`, the verdict forbids a merge-queue wait while the required queue forbids the direct merge; the run selects no `--route`, stops with the reason naming that conflict, releases the merge admission (§ "Merge-Mutex Hold Window" invariant 4), and does not call `pre_merge_gate merge`. Record the stop (§ "Mark Step Complete", Branch G) with this reason, then return the error. An unreadable `use_merge_queue` fails closed to the same stop, never a direct merge. With `queue_wait` `forbidden` and `use_merge_queue == false` the immediate `safe-merge` route is unchanged; with `queue_wait` `permitted` the route is `safe-merge` when `use_merge_queue == false` and `merge-queue` when `use_merge_queue == true` (unchanged) — that is the route a non-content `needs_user` carries beside a required queue, after its own operator question, never a direct merge.

  Read `use_merge_queue` off the same one-stop `step-params get` `params` object resolved in the **Conflict-Severity Classifier** section above, beside the `queue_wait` verdict the gate returned, and emit the routing line before the dispatch below (or the stop line when the outcome is the stop).

  **Observability (mandatory)** — immediately after the routing outcome is evaluated and BEFORE the dispatch it selects, emit one decision-log line naming the bound `use_merge_queue` value, its provenance, the conflict gate's `queue_wait`/`merge_route`, the entry point, and the verb it routes to (or the stop reason). This line is what makes "which verb did this run actually merge with?" answerable from the log alone, rather than inferred from downstream side effects:

  ```bash
  python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
    decision --plan-id {plan_id} --level INFO --message "(plan-marshall:phase-6-finalize) Branch cleanup merge routing: use_merge_queue={use_merge_queue} (provenance: default:branch-cleanup step-params object) and the conflict gate answered queue_wait={queue_wait} (provenance: conflict_gate gate return, Conflict-Severity Classifier read) — {dispatching pre_merge_gate merge --route {safe-merge | merge-queue} (routed verb {ci pr safe-merge | ci pr merge-queue}) | stopping: {queue_wait=forbidden conflicts with the required merge queue | use_merge_queue is unreadable — fails closed, never a direct merge}; no --route is selected (neither safe-merge nor merge-queue)} for PR #{pr_number}"
  ```

  The conflict gate's returned `merge_route` is `stop` with `merge_stop_reason` on the stop branch, and the run stops with that reason rather than dispatching (§ "Mark Step Complete", Branch G); on the other branches that returned `merge_route` is the `--route` selected below and is passed as `--conflict-merge-route` so the gate refuses a contradicting dispatch.
- **`use_merge_queue == false`** (default) → issue the `pre_merge_gate merge --route safe-merge` call below. The plan merges the PR itself under the widened mutex.
- **`use_merge_queue == true`** → route the merge through the platform merge queue via the `pr merge-queue` verb INSTEAD of `pr safe-merge`, so the platform rebases, re-tests and merges against the latest base and serializes a truly-external commit the session-scoped mutex cannot. The widened D4 mutex still guards the window up to and including the enqueue; the two mechanisms compose. It is NOT guarding a rebase or force-push on this path — § "Rebase Branch onto Base" routes both away precisely because the queue performs them. The enqueue takes no `--strategy` or `--delete-branch` flag — unchanged: the platform merges queued PRs with the method configured on the queue itself, GitHub rejects `--delete-branch` when a merge queue is enabled, and the platform auto-deletes the head branch after the queue merge. The queue's configured method is no longer an independent knob, though — `repo merge-queue enable` provisions and reconciles it from `pr_merge_strategy`, and the mismatch warn below catches residual drift. All engagement is routed through the `ci` abstraction — NEVER a direct `gh`/`glab` call.

  **On the `needs_user` route the queue enqueue additionally needs the operator's authorization, checked here.** Before enqueueing, ask the gate for the action the run is about to take:

  ```bash
  python3 .plan/execute-script.py plan-marshall:phase-6-finalize:conflict_gate push-authorization \
    --plan-id {plan_id} --answer "{the option label the operator selected}" --action merge-queue
  ```

  `authorized: true` is the only admission; a refusal is a STOP — log the refusal, release the merge admission per § "Merge-Mutex Hold Window" invariant 4, and do not enqueue. Record the stop (§ "Mark Step Complete", Branch G) with this reason, then return the error. It is never a licence to enqueue on a separate consent given at the question. On the `auto_proceed` route no question fired, so the route itself is the authorization and this check is not issued.

  **Merge-method mismatch warn (best-effort, advisory)** — BEFORE the enqueue, probe the queue's configured merge method and warn when it disagrees with the configured `pr_merge_strategy`:

  ```bash
  python3 .plan/execute-script.py plan-marshall:tools-integration-ci:ci --project-dir {worktree_path} repo merge-queue probe
  ```

  Parse the returned TOON. When it carries a `merge_method` field whose value differs from the mapped `pr_merge_strategy` (`squash` → `SQUASH`, `merge` → `MERGE`, `rebase` → `REBASE`), log a WARNING decision naming BOTH conflicting values and BOTH remedies, then proceed with the enqueue — the mismatch is warn-only and never blocks the merge:

  ```bash
  python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
    decision --plan-id {plan_id} --level WARNING --message "(plan-marshall:phase-6-finalize) Merge-queue merge-method mismatch: queue is configured {merge_method} but pr_merge_strategy maps to {mapped_strategy}. The platform will merge with {merge_method}. Remedies: re-run /marshall-steward → Configuration → Merge Queue to reconcile the queue, or change the pr_merge_strategy step param (default:branch-cleanup)."
  ```

  When the probe fails, returns `status: error`, or returns no `merge_method` field (GitLab, an unconfigured queue, an auth-scope failure), skip the comparison silently and proceed — the probe is advisory here, never a gate.

  Then enqueue through the entry point — `--route merge-queue` makes it issue `ci pr merge-queue --pr-number {pr_number}` against `--project-dir {worktree_path}`, and only on a clean store:

  ```bash
  python3 .plan/execute-script.py plan-marshall:phase-6-finalize:pre_merge_gate merge \
      --plan-id {plan_id} --pr-number {pr_number} --route merge-queue \
      --conflict-merge-route {merge_route} --project-dir {worktree_path}
  ```

  Branch on `dispatched` first (§ "Gate result — branch on `dispatched` first" above). The branches below read the enqueue payload the gate returned with `dispatched: true`.

  Because the platform auto-deletes the remote head branch after the queue merge, no `--delete-branch` follow-up is needed; the later `prune-local-and-remote-ref` tail accounts for the local-branch prune either way — it deletes the local feature branch and, via its internal `show-ref` guard, produces a `status: partial` no-op when the remote-tracking ref is already gone (the platform already deleted the remote branch) or deletes the stale ref when it is still present.

  Parse the returned TOON. Both providers probe eligibility **before** the enqueue call as a **pre-condition** and refuse without issuing it, so a repo with no configured queue returns `status: error` with no side effect; on GitHub the pre-enqueue verdict is returned as `queue_precondition`, which says the queue exists, not that this PR is in it. Past the pre-condition, `enqueued` carries one of two values, and only one of them is a queued PR. The provider-shaped detail of the pre-condition and of the membership read behind `enqueued` is owned by [`../../tools-integration-ci/standards/pr-operations.md`](../../tools-integration-ci/standards/pr-operations.md) § "Merge-Queue PR" and is deliberately not restated here — a second copy of a per-provider mechanism drifts the moment one provider's mechanism changes. Branch on `status` first, then on `enqueued`:

  - **`status: success` AND `enqueued: true`** → the PR's own membership in the queue was observed (`enqueue_observation` names the read on GitHub; GitLab reports the created merge-train car). Membership in the queue is **not a merge**. Set `{merge_mechanism} = merge_queue` AND `{merge_landed} = false` — the landing gate below is the only site on this path that may raise `{merge_landed}` to `true`. Then proceed to § "Wait for the Queue Merge to Land (bounded)" below, which is the gate that decides whether the post-merge tail may run at all.
  - **`status: success` AND `enqueued: indeterminate`** (GitHub only) → the platform accepted the enqueue call, but the PR's membership in the queue was **not observed**; `enqueue_unobserved_reason` names why (`membership_read_failed`, `entries_incomplete`, `auto_merge_armed_awaiting_checks`, or `pr_not_listed`) and `enqueue_observation` records what the read saw. This is NOT a queued PR, and this step does not proceed as though it were: log the reason, then have the operator confirm the PR's queue membership (or that it already landed) before any queue wait begins — see **Unobserved enqueue** below.
  - **`status: error`** (e.g. a GitLab merge-train-ineligible project, a pre-condition refusal, or a queue-engagement / auth-scope failure) → log the **actionable** error and abort (a stop: § "Mark Step Complete", Branch G) — do NOT silently fall back to an immediate merge, since the operator opted into queue serialization for a reason. The abort message MUST name BOTH remedies so the operator is never left with a bare error: (a) **disable `use_merge_queue`** (set it back to `false` via `manage-config … step set --step-id default:branch-cleanup --param use_merge_queue --value false`) to merge immediately via `pr safe-merge`, or (b) **run the marshall-steward merge-queue provisioning step** (Configuration → Merge Queue) to configure the platform merge queue so the enqueue succeeds:

    ```bash
    python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
      work --plan-id {plan_id} --level ERROR --message "[ERROR] (plan-marshall:phase-6-finalize) Branch cleanup: pr merge-queue enqueue failed - {error}. Remedies: (a) disable use_merge_queue to merge immediately via pr safe-merge, or (b) run /marshall-steward → Configuration → Merge Queue to provision the platform merge queue, then re-run finalize."
    ```

    **Release-on-abort**: release the merge mutex if held before returning (§ "Merge-Mutex Hold Window" invariant 4). Record the stop (§ "Mark Step Complete", Branch G) with this reason, then return the error.

  **Unobserved enqueue** (`enqueued: indeterminate`). Log the reason at WARNING, naming what the membership read saw:

  ```bash
  python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
    work --plan-id {plan_id} --level WARNING --message "[WARNING] (plan-marshall:phase-6-finalize) Branch cleanup: pr merge-queue accepted PR #{pr_number} but its queue membership was not observed (enqueue_unobserved_reason={enqueue_unobserved_reason}; {enqueue_observation}) — not treating the PR as queued until the operator confirms"
  ```

  Release the merge mutex if held before the prompt, per § "Merge-Mutex Hold Window" invariant 4, and do not re-acquire it on either answer: the enqueue call has already been issued, so the platform owns the merge from here, exactly as on the **Landing-gate failure path** below.

  ```bash
  python3 .plan/execute-script.py plan-marshall:manage-locks:merge_lock release \
    --plan-id {plan_id}
  ```

  Then ask the operator to confirm:

  ```text
  AskUserQuestion:
    questions:
      - question: "PR #{pr_number} was sent to the merge queue, but this run could not see it in the queue. Please check the pull request: is it in the merge queue, or has it already merged?"
        header: "Branch Cleanup — Merge queue"
        description: |
          **PR**: #{pr_number}
          **Why it was not seen**: {plain_reason}

          The platform accepted the request, but reading the queue did not
          show this pull request in it. It may already have merged, it may
          have been removed from the queue, it may still be waiting for its
          required checks before it joins, or the queue could not be read.
        options:
          - label: "It is queued or merged — wait for it"
            description: "Waits, within the usual time limit, for the pull request to merge into {base_branch}, then tidies up the branch and its working copy once the merge is seen"
          - label: "Stop here"
            description: "Stops without waiting and without tidying up. The branch and its working copy stay as they are, and the cleanup is recorded as still owed"
        multiSelect: false
  ```

  Render `{plain_reason}` from `enqueue_unobserved_reason`: `membership_read_failed` → "the queue could not be read"; `entries_incomplete` → "the queue could only be read in part"; `auto_merge_armed_awaiting_checks` → "auto-merge is switched on and the pull request joins the queue once its required checks pass"; `pr_not_listed` → "the queue was read in full and this pull request was not in it"; any other value → "the queue read did not show it (reason: {enqueue_unobserved_reason})". The four named keys are exactly the `ENQUEUE_UNOBSERVED_*` values declared in `workflow-integration-github/scripts/_github_pr.py`, held equal by a parity test; the fallback keeps any value this rendering does not name from rendering an empty or invented `{plain_reason}`.

  - **"It is queued or merged — wait for it"** → set `{merge_mechanism} = merge_queue` AND `{merge_landed} = false`, log the operator's confirmation as a decision, and proceed to § "Wait for the Queue Merge to Land (bounded)". The landing gate keys on observed PR state, so the confirmation authorizes the wait only — never the post-merge tail, which still requires the gate to observe `settle: merged`.

    ```bash
    python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
      decision --plan-id {plan_id} --level INFO --message "(plan-marshall:phase-6-finalize) Branch cleanup: operator confirmed PR #{pr_number} is queued or merged after an unobserved enqueue ({enqueue_unobserved_reason}) — entering the queue-landing gate"
    ```

  - **"Stop here"** → skip the queue-landing gate and the whole post-merge tail — no CI wait, no worktree removal, no `switch-and-pull`, no `prune-local-and-remote-ref` — emit the `mark-step-done` payload using **F3** of **Branch F** in § "Mark Step Complete" (the PR's queue state was not observed, so `merge_state=unknown`), and return.

The remainder of this section (the immediate `pr safe-merge` path) applies only when `use_merge_queue == false`.

Issue a single `pre_merge_gate merge --route safe-merge` call; on a clean store it issues `ci pr safe-merge` with the PR number, strategy and flags below, unchanged. The routed verb polls the PR's mergeability until ready, then merges (and deletes the remote branch via `--delete-branch`); on GitHub it additionally falls back to an `--admin` merge when the PR stays stuck `mergeable_state: blocked` past the poll timeout AND every active ruleset requirement is provably met. This single verb replaces the former `pr merge` → `pr auto-merge` branch-protection fallback sequence: the poll-then-merge path and the stuck-state admin fallback are both internal to `pr safe-merge`.

The GitHub-only `--admin` fallback is gated by the `{admin_merge_on_stuck_state}` param read from the one-stop `step-params get` call in the **Conflict-Severity Classifier** section above (default: `false`). Resolve `{admin_flag}` from that param: when `{admin_merge_on_stuck_state} == true`, `{admin_flag}` is the literal `--admin-merge-on-stuck-state`; when it is `false` (the default), `{admin_flag}` is the empty string and the flag is omitted entirely (it is `store_true`). On GitLab the flag is accepted but has no effect — there is no admin-merge equivalent, so a stuck MR surfaces as an error rather than force-merging.

```bash
python3 .plan/execute-script.py plan-marshall:phase-6-finalize:pre_merge_gate merge \
    --plan-id {plan_id} --pr-number {pr_number} --route safe-merge \
    --conflict-merge-route {merge_route} --project-dir {worktree_path} \
    --strategy {pr_merge_strategy} --delete-branch {admin_flag}
```

### Squash-message composition (explicit message, never the page body)

The merge commit message is composed explicitly — never the PR page body. The
page body carries review-bot summaries (e.g. a "Summary by CodeRabbit" section
the bot appends after creation) and trailers beyond the project's own, so
reusing it as the squash message would land bot prose and a second trailer on
the base branch. The message is exactly three parts:

1. The PR title line (`{pr_title}` as resolved in `create-pr` Step 3.5).
2. The `## Summary` section body from the created PR body (the plan's own
   summary, not any bot summary).
3. Exactly the project trailer (`Co-Authored-By: plan-marshall <noreply@cuioss.de>`,
   resolved through `manage-run-config commit-trailer get` — one trailer, never two).

**Merge-queue path.** The platform merge queue may offer no per-enqueue message
override. When the provider cannot set the merge-queue message, do NOT silently
fall back to the page body: record the limitation in the PR (a comment naming
that the queue message could not be set) and set the repository's
merge-commit-message default through the CI abstraction (`ci repo` surface)
instead, so the landed commit still carries the title-plus-Summary-plus-trailer
shape.

**Bash tool timeout**: pass the seam-resolved host cap (`harness bash-timeout-ceiling` — 600s on the Claude target); the routed `pr safe-merge` bounds its own readiness poll.

Branch on `dispatched` first (§ "Gate result — branch on `dispatched` first" above). With `dispatched: true`, the payload is the `pr safe-merge` result, read as below.

If `safe-merge` fails (poll timeout with the admin fallback disabled or unmet, a GitLab stuck state, or any merge error) → log the error and stop (§ "Mark Step Complete", Branch G):
```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  work --plan-id {plan_id} --level ERROR --message "[ERROR] (plan-marshall:phase-6-finalize) Branch cleanup: PR safe-merge failed - {error}"
```

**Release-on-abort**: before returning, release the merge mutex if held (`merge_lock release --plan-id {plan_id}`; idempotent + foreign-safe) per § "Merge-Mutex Hold Window" invariant 4 — a failed merge must never leave the critical section locked against every other plan. Record the stop (§ "Mark Step Complete", Branch G) with this reason, then return the error.

On success, `pr safe-merge` returns a corroborated `merged: true` — the verb re-reads PR state after the merge and asserts the state the chosen strategy actually produces, rather than deriving the claim from the CLI exit code (see [`../../tools-integration-ci/standards/pr-operations.md`](../../tools-integration-ci/standards/pr-operations.md) § "Safe-Merge PR"). Set `{merge_mechanism} = pr_safe_merge` and `{merge_landed} = true`, then continue to **Wait for the Queue Merge to Land (bounded)** below, which short-circuits on this path because the merge has already landed.

### Wait for the Queue Merge to Land (bounded)

This gate is documented BEFORE the post-merge tail it bypasses (bypass-before-dispatch ordering). It governs **every** section that follows: **Wait for Merge CI**, **Remove Worktree**, **Switch to Base Branch, Pull, and Delete Local Branch**, the merge-lock release (which fires before the post-merge CI wait), and `prune-local-and-remote-ref`. Each of those is a *post-merge* action — they assume the PR has landed on the base branch. On the `use_merge_queue == true` path that assumption is false at the moment the enqueue returns: `enqueued: true` says the PR's membership in the queue was observed, not that the queue merged it — and an operator-confirmed `enqueued: indeterminate` (§ "Merge routing" → **Unobserved enqueue**) says less still. Running the tail on a still-queued PR prunes the head branch (and the remote-tracking ref) out from under a merge the platform has not performed yet, and pulls a base branch that does not contain the commit.

**Short-circuit — `{merge_mechanism} == pr_safe_merge`**: the merge landed synchronously and was corroborated by the verb. `{merge_landed}` is already `true`. Skip this entire section and proceed to **Wait for Merge CI**.

**Short-circuit — GitLab merge train (the enqueue payload carries `provider: gitlab`)**: decided from the `pr merge-queue` payload that `pre_merge_gate merge` returned with `dispatched: true`, **before any wait verb is issued**. The GitLab payload carries `provider: gitlab` beside its `merge_train_car_id`; the GitHub payload carries no `provider` key at all, so the key's presence is the discriminator. On `provider: gitlab` this step issues **NO `pr wait-for-queue-settle`** — the verb is GitHub-only, and the GitLab surface argparse-rejects it — **NO `pr view` poll**, and no timed pause between calls, and it adds **no GitLab wait of any kind**. `{merge_landed}` stays `false`, `{elapsed}` is `0`, and the step takes the **Landing-gate failure path** below at once with the terminal observation `gitlab merge train: no landing wait`, which ends in Branch F1.

This is an honest stop, not an error. The train car the enqueue created is a positive observation that the MR is queued; the provider offers no bounded verb to observe the landing; so the run records *queued, not yet landed* and leaves the post-merge tail — worktree removal, `switch-and-pull`, `prune-local-and-remote-ref` — to a later finalize run. That run's entry PR-state read (`ci pr view`, provider-generic — § "Get PR state") takes the existing already-merged (`state == merged`) path once the train has landed the MR. GitLab never returns `enqueued: indeterminate`, so this branch is reached only from `enqueued: true`.

**Applies only when `{merge_mechanism} == merge_queue` on GitHub** — the enqueue payload carries no `provider` key.

#### Read the landing budget

Reuse `merge_queue_wait_budget_seconds` — the SAME knob that bounds the FIFO admission poll — off the one-stop `step-params get` `params` object resolved in the **Conflict-Severity Classifier** section above. It is reused deliberately rather than given a sibling knob: both bounds answer "how long may this step block on a queue it does not control", and one operator-facing number is the honest surface for that. Record it as `{wait_budget}` (default: `1800`, ~30 minutes).

The budget is applied **separately** to each of the two waits, so a run that spends the full admission budget and then the full landing budget blocks for up to `2 × {wait_budget}`. The two exhaustion outcomes also differ, and the knob's `configurable:` description names both: admission exhaustion escalates via the last-resort `AskUserQuestion`, whereas landing exhaustion takes the **Landing-gate failure path** below — WARNING, mutex release, Branch F1, no prompt.

#### Landing poll loop

The GitHub path only — the GitLab merge-train short-circuit above has already left this section. Record the wall-clock start `{landing_start}` with a single standalone `date +%s` Bash call; `{elapsed}` is always a fresh `date +%s` minus `{landing_start}`. Then re-issue the bounded settle verb until it reports a terminal settle value or the budget is spent. Each call is a SINGLE Bash command — there is NO `for`/`while`/`until` shell loop and no pause between calls: the waiting happens inside the call, which reads the PR's queue state itself and returns as soon as the PR leaves the queue or its own `--timeout` lapses. `{per_call}` is the remaining budget (`{wait_budget}` minus `{elapsed}`) capped at 540 seconds, below the per-call ceiling, so the verb's own deadline clears the outer Bash bound with room to return its verdict; `{interval}` (e.g. `30`) spaces the verb's own internal reads:

```bash
python3 .plan/execute-script.py plan-marshall:tools-integration-ci:ci --project-dir {worktree_path} pr wait-for-queue-settle \
    --pr-number {pr_number} --timeout {per_call} --interval {interval}
```

**Bash tool timeout**: pass the seam-resolved host cap (`harness bash-timeout-ceiling` — 600s on the Claude target) as the outer Bash timeout; it matches the 540-second per-call cap above with margin to spare.

The call keys on `--pr-number`, **never** on `--head`, and that is load-bearing rather than stylistic: the platform auto-deletes the head branch as the queue merges (which is why the enqueue above needs no `--delete-branch`). A `--head`-keyed read would therefore stop resolving at exactly the moment the merge became observable — the gate could only ever time out or read an error, never see the landing it exists to confirm. The PR number survives the branch deletion. See [`../../tools-integration-ci/standards/pr-operations.md`](../../tools-integration-ci/standards/pr-operations.md) § "`--head` is not a landing-poll selector".

Parse `status` first, then `settle`, from the returned TOON — the settle values are defined in [`../../tools-integration-ci/standards/pr-operations.md`](../../tools-integration-ci/standards/pr-operations.md) § "Workflow: Merge-Queue State and Settle Wait". Exactly one branch per settle value — `merged` continues to the post-merge tail, and every other value names the Branch F sub-path it ends in:

- **`settle: merged`** → the platform merged the queued PR. Set `{merge_landed} = true`, exit the loop, and proceed to **Wait for Merge CI**. Bind `{merge_commit_sha}` from the payload's `final.merge_commit_sha`: the merge commit this plan records is read from the pull request, never from the head of the base branch, which may already have advanced past it by the time this run reads it. Log the landing:

  ```bash
  python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
    decision --plan-id {plan_id} --level INFO --message "(plan-marshall:phase-6-finalize) Branch cleanup queue-landing gate: PR #{pr_number} merged by the platform merge queue as {merge_commit_sha} after {elapsed}s (budget {wait_budget}s) — post-merge tail authorized"
  ```

- **`settle: closed`** (the PR was closed without merging) → take the **Landing-gate failure path** below, ending in **F2** with `{f2_state}` = `closed`. This is NOT a merge and must never be read as one.
- **`settle: dequeued`** (a failed merge-group run ejected the PR from the queue; the PR is still open, and `final.merge_group_run` names the run) → take the **Landing-gate failure path** below, ending in **F2** with `{f2_state}` = `open`.
- **`settle: timeout` with budget left** (`{elapsed}` < `{wait_budget}`) → the PR is still queued; re-issue the single `pr wait-for-queue-settle` call above with the recomputed `{per_call}`.
- **`settle: timeout` with the budget spent** (`{elapsed}` >= `{wait_budget}`) → take the **Landing-gate failure path** below, ending in **F1**.
- **`status: error`** (e.g. `error: pr_read_failed`) → take the **Landing-gate failure path** below, ending in **F3**. An unobservable state is not a landed merge; the gate fails closed, exactly as the pre-merge review barrier does on an UNKNOWN verdict.

While the mutex is still held — it is not after the **Unobserved enqueue** prompt — also honour the `merge_hold_budget_seconds` bound from § "Merge-Mutex Hold Window" invariant 2 against elapsed-since-`{hold_start}`: when the landing wait would push the held duration past that budget, take the **Landing-gate failure path** below, ending in **F1**, rather than continuing to hold the mutex.

#### Landing-gate failure path

`{merge_landed}` stays `false`. The PR is enqueued but not merged, so **none of the post-merge tail may run**: no CI wait, no worktree removal, no `switch-and-pull`, and — most importantly — **no `prune-local-and-remote-ref`**, because deleting the head branch or its remote-tracking ref while the platform still has the PR queued destroys the very ref the queue merge needs.

1. Log the outcome at WARNING, naming the terminal observation and the time actually waited — `{elapsed}` of the `{wait_budget}` budget, which is `0` on the GitLab merge-train branch — never a claim that the full budget elapsed. `{state_or_error}` is the terminal observation: `settle: timeout`, `settle: closed`, `settle: dequeued` (with the `final.merge_group_run` id), the `error` token of a `status: error` return, or `gitlab merge train: no landing wait`:

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
     work --plan-id {plan_id} --level WARNING --message "[WARNING] (plan-marshall:phase-6-finalize) Branch cleanup queue-landing gate: PR #{pr_number} enqueued but not merged after {elapsed}s of the {wait_budget}s budget (terminal observation: {state_or_error}) — skipping the post-merge tail; the head branch and its remote-tracking ref are left intact for the queue. Recovery depends on the terminal observation — see the F1/F2/F3 split under Mark Step Complete."
   ```

2. **Release the merge mutex** if held (`merge_lock release --plan-id {plan_id}`; idempotent + foreign-safe) per § "Merge-Mutex Hold Window" invariant 4 — on the GitLab merge-train branch exactly as on the GitHub one. The plan is no longer inside the merge-to-main critical section — the platform owns the merge from here — so holding the lock would block every other plan for a wait this plan cannot shorten:

   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-locks:merge_lock release \
     --plan-id {plan_id}
   ```

3. Emit the `mark-step-done` payload using the sub-path of **Branch F — enqueued, merge not yet landed** in § "Mark Step Complete" that the terminal observation names — F1 for `settle: timeout` with the budget spent and for the GitLab merge-train branch, F2 for `settle: closed` and `settle: dequeued`, F3 for `status: error` — and **return** without pruning. Do NOT fall through to **Wait for Merge CI**; this obligation binds the GitLab merge-train branch too.

This failure path is a bounded, honest stop — not an error. The enqueue succeeded and the platform will merge on its own schedule; what this run cannot do is claim the merge landed or clean up as though it had.

### Wait for Merge CI

**Release the merge mutex first — only if this run holds it.** The merge has landed, so the merge-to-main critical section is complete and the hold ends at the merge. If this run holds the lock — acquired early via § "Acquire the Merge Mutex" under `full_window_release_at_waits`, or at the Pre-Merge Gate under the legacy `pre_merge_only` hold, on the `state == open` path — release the cross-plan merge mutex BEFORE the post-merge CI wait, so this plan's wait never blocks another plan's merge. A path that never acquired the lock — the `state == merged` re-entry path, which skips the acquire section — must NOT call `merge_lock release`: `release` unlinks the lock whenever its recorded holder equals `{plan_id}`, including a lock a concurrent same-plan session holds, so a non-holder path gives up any admission with `merge_lock dequeue` when it returns and issues no release here. The release is idempotent and foreign-safe; its outcome is read from the TOON `status`:

```bash
python3 .plan/execute-script.py plan-marshall:manage-locks:merge_lock release \
  --plan-id {plan_id}
```

A waiting second plan observes the mutex free once this release succeeds (`merge_lock check` reports no holder, and the next plan's `acquire` is admitted); a release that fails leaves it held, and the failure is reported without stopping the wait:

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  work --plan-id {plan_id} --level WARNING --message "[WARNING] (plan-marshall:phase-6-finalize) Branch cleanup: merge_lock release failed - {error} — the post-merge CI wait still runs and the mutex is not re-acquired"
```

The post-merge CI wait STILL runs when the release fails, and the release failure is reported (never swallowed). Neither a wait that passes, a wait that fails, nor a wait that times out re-acquires the mutex silently: the mutex stays released, and a CI failure or timeout follows the existing post-merge warning path below without touching the lock.

**Only if PR was just merged** (state was open). Pass `--adaptive` so this post-merge wait also seeds from — and records into — the persisted `ci:wait` budget (the same #849 ratchet), rather than the fixed `DEFAULT_CI_TIMEOUT`:

```bash
python3 .plan/execute-script.py plan-marshall:tools-integration-ci:ci --project-dir {worktree_path} checks wait \
    --pr-number {pr_number} --adaptive
```

**Bash tool timeout**: pass the seam-resolved host cap (`harness bash-timeout-ceiling` — 600s on the Claude target) as the outer Bash timeout; `--adaptive` seeds the inner `ci:wait` budget (which may run longer than the Bash cap) from the persisted budget so the wait converges on observed CI durations rather than the fixed baseline.

If CI fails or the wait times out → log warning but continue (PR is already merged); the mutex is never re-acquired:
```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  work --plan-id {plan_id} --level WARNING --message "[WARNING] (plan-marshall:phase-6-finalize) Branch cleanup: post-merge CI failed — continuing with branch cleanup"
```

### Remove Worktree (if any)

**Only if `{worktree_path}` is set** (from the Worktree Awareness section).

#### Capture the realized footprint (before removing the worktree)

This is the last moment the plan's realized changes exist on disk as a worktree diff.
Persist the realized footprint into `references.json` so a post-merge retrospective or
audit — which runs after this worktree is gone — resolves the exact set the plan
touched from a **recorded** fact, instead of re-deriving it from a substrate that has
since changed (the R3 defect). The write is deterministic and idempotent, and it is the
PRIMARY footprint-recovery mechanism (the merge-commit tier below is only a fallback):

```bash
python3 .plan/execute-script.py plan-marshall:manage-references:manage-references \
  capture-footprint --plan-id {plan_id} --worktree-path {worktree_path}
```

On `status: success` the `realized_footprint` key now records the captured set. A
`status: error` (worktree/git failure) exits 0 and is **non-fatal here** — log it and
proceed to the worktree removal; the resolver falls through to its lower tiers rather
than reading a fabricated empty set. This is the one call in this document whose
`status: error` is not a STOP (no Branch G record of § "Mark Step Complete"): an unusable capture must never block cleanup, exactly as
the post-run source guard never blocks. Take it only on the merged path — a Branch F
enqueue that has not landed re-enters finalize, and this capture runs on that re-entry.

The worktree must be removed BEFORE executing any post-removal git operations, because the local branch cannot be deleted while it is still checked out in a worktree. The caller must also be standing outside the worktree when it does so — not because git refuses that case (it does not, see § "Worktree Awareness"), but because `worktree-remove` does, with `error: cwd_inside_removal_target`.

The `worktree-remove` verb resolves **main-anchored**, so neither the tree it acts on nor the guard it applies is decided by where the caller happens to stand. It derives the move-back probe from `marketplace_paths.resolve_main_anchored_path` — the same resolver `integrate_into_main` writes its destination through, and the one that honours `PLAN_BASE_DIR` / `set_base_dir()` — and the `git -C` target from `marketplace_paths.main_checkout_root()` (git's common dir), which names the main checkout from any linked worktree. The one thing it reads from the caller is `Path.cwd()`, and only in order to refuse, via the containment check described above.

Invoke it as follows (see `workflow-integration-git` Canonical invocations → `worktree-remove`):

```bash
python3 .plan/execute-script.py plan-marshall:workflow-integration-git:git-workflow worktree-remove \
  --plan-id {plan_id}
```

Parse the TOON output:

- `status: success, action: removed` → continue. From this point forward, the consolidated verbs (`switch-and-pull`, `prune-local-and-remote-ref`) and every `ci` invocation MUST use `--project-dir {main_checkout}`, because `{worktree_path}` no longer exists on disk.
- `status: success, action: noop` → worktree already gone (possibly manual cleanup), continue with the same `{main_checkout}` rule for `ci` invocations.
- `status: error, error: plan_resolution_failed` → ABORT cleanup (a stop: § "Mark Step Complete", Branch G). The verb could not resolve a worktree for this plan at all, so it removed nothing and the plan state is untouched. Two conditions reach this return: the `manage-status get-worktree-path` channel refused AND the structural `get_worktree_root() / {plan_id}` probe found no `.git`-carrying directory at the canonical slot (the channel's own diagnosis is propagated verbatim in `message`), or `main_checkout_root()` could not resolve the main checkout for the `git -C` target. The structural-probe fallback makes this rarer than it once was — it is what reaches an archived plan's worktree after the metadata channel stops resolving — but it does not make it impossible: **both** resolution paths must miss, or the main checkout must itself be unresolvable. Do NOT retry with `--force`; nothing was refused, so there is nothing to force. Investigate whether the worktree still exists at `.plan/local/worktrees/{plan_id}` (`git worktree list`) and whether the command is running inside the repository at all. Log the error:

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  work --plan-id {plan_id} --level ERROR --message "[ERROR] (plan-marshall:phase-6-finalize) Branch cleanup: worktree-remove could not resolve a worktree for this plan - {message}. Nothing was removed. Check 'git worktree list' and that the command runs inside the repository. Do not force."
```

- `status: error, error: plan_dir_not_moved_back` → ABORT cleanup (a stop: § "Mark Step Complete", Branch G). The script-enforced move-back precondition fired: the plan directory has not been moved back to the main checkout, so removing the worktree would destroy the sole authoritative plan-state copy. Surface the error and run `integrate_into_main` first — NEVER retry with `--force` (the refusal is deliberately not overridable; `--force` keeps its dirty-tree meaning only):

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  work --plan-id {plan_id} --level ERROR --message "[ERROR] (plan-marshall:phase-6-finalize) Branch cleanup: worktree-remove refused (plan_dir_not_moved_back) — run integrate_into_main to land the plan dir on main, then re-run cleanup. Do not force."
```

- `status: error, error: cwd_inside_removal_target` → ABORT cleanup (a stop: § "Mark Step Complete", Branch G). The calling process is standing in the worktree it asked to remove (the payload's `cwd` field names where). This is the second script-enforced precondition, independent of the first — it is a containment test between two resolved absolute paths, so it holds whatever the move-back probe concluded. Like `plan_dir_not_moved_back` it is deliberately NOT overridable by `--force`; the remedy is to change the working directory to `{main_checkout}` and re-run `worktree-remove`. Reaching this disposition during finalize means the return-to-main step (`phase-6-finalize/SKILL.md` § "Return-to-main ordering", step 2) did not happen — that return is unenforced, and this refusal is what catches its absence.

- `status: error, error: worktree_remove_failed` → ABORT cleanup (a stop: § "Mark Step Complete", Branch G). **This code is the catch-all, not an established dirtiness verdict** — it is selected by `git worktree remove`'s exit code alone for any non-timeout failure, so a locked worktree or a filesystem error reaches it exactly as a dirty one does. Git's own stderr is forwarded verbatim in `message`, and that is where the real cause is read; the `error` code names only which branch was taken. A dirty worktree is the common case and the ONLY one `--force` addresses: on that cause, salvage any uncommitted work first and then remove with `--force` deliberately — never `--force` as the salvage. On any other cause reaching this code, forcing is not the remedy; read `message` and act on what git actually reported. Log the error:

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  work --plan-id {plan_id} --level ERROR --message "[ERROR] (plan-marshall:phase-6-finalize) Branch cleanup: worktree remove failed at {worktree_path} - {message}. Read that message for the cause. Force only if it reports uncommitted changes, and salvage that work before forcing."
```

- `status: error, error: worktree_remove_timed_out` → ABORT cleanup (a stop: § "Mark Step Complete", Branch G). The removal is **slow, not refused**: the derived budget expired, so git rendered no verdict at all and the worktree is still on disk. The payload carries the budget and the evidence behind it — `timeout_seconds`, `measured_entries`, `budget_basis`, `scratch_cleared`, `scratch_entries_removed` — so the choice a run made is readable after the fact. ⛔ Do NOT apply the `worktree_remove_failed` remedy here: `--force` addresses a dirty worktree, which is a different failure, and adds nothing to a command that never finished. Re-run `worktree-remove` (the regenerable pytest scratch has already been cleared, so the retry walks a smaller tree), or delete the directory out-of-band and run `git worktree prune`. Log the error:

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  work --plan-id {plan_id} --level ERROR --message "[ERROR] (plan-marshall:phase-6-finalize) Branch cleanup: worktree remove timed out at {worktree_path} after {timeout_seconds}s ({measured_entries} entries, basis {budget_basis}) - git reported no verdict and the worktree is still on disk. Re-run worktree-remove or remove the directory out-of-band and run 'git worktree prune'. Do not force."
```

Do NOT proceed with branch deletion while the worktree still exists. **Release-on-abort**: the PR was already merged by this point, so the mutex was released at § "Wait for Merge CI" before the post-merge CI wait; if this run still holds it (for example the release there reported an error), release it here before returning (`merge_lock release --plan-id {plan_id}`; idempotent + foreign-safe) per § "Merge-Mutex Hold Window" invariant 4. Record the stop (§ "Mark Step Complete", Branch G) with this reason, then return the error.

### Switch to Base Branch, Pull, and Delete Local Branch

All git operations in this section target the main checkout because the worktree has been removed above.

**Uniform local cleanup (both `state == open` and `state == merged`)**:

The `--delete-branch` flag on `pr safe-merge` deletes ONLY the remote branch (via the provider REST API). It does NOT touch the local clone — local branch deletion and base-branch checkout are always the workflow's responsibility and must run here regardless of the prior merge path. After worktree removal, the main checkout may still be on the feature branch and the local feature branch still exists.

Switch to the base branch and pull the merge commit via `switch-and-pull` (see `workflow-integration-git` Canonical invocations → `switch-and-pull`):

```bash
python3 .plan/execute-script.py plan-marshall:workflow-integration-git:git-workflow \
  switch-and-pull --plan-id {plan_id} --base {base_branch}
```

Parse the TOON output:

- `status: success` → continue to local branch deletion below.
- `status: error, error_type: branch_not_found` → base branch not found on remote; stop (§ "Mark Step Complete", Branch G).
- `status: error, error_type: merge_conflict` → checkout failed due to uncommitted changes on the main checkout; stop (§ "Mark Step Complete", Branch G).
- Any other `status: error` → stop (§ "Mark Step Complete", Branch G).

**Error handling** (checkout or pull failures) — log the error:

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  work --plan-id {plan_id} --level ERROR --message "[ERROR] (plan-marshall:phase-6-finalize) Branch cleanup: switch-and-pull failed - {error_type}: {message}"
```

Record the stop (§ "Mark Step Complete", Branch G) with this reason, then return the error.

#### Record the landing commit SHA (the footprint resolver's fallback seam)

On the `switch-and-pull` success path, record the landing commit's SHA into
`references.json` so the footprint resolver's merge-commit fallback tier
(`git diff {sha}^1 {sha}`) can recover the realized path set for an archived plan whose
`realized_footprint` capture is absent — an older plan, or a capture that failed. The
`{sha}^1` first-parent range is exact for both a squash landing (its single parent is
the base) and a queue merge commit (its first parent is the base branch), and carries no
sibling contamination — it is **not** a `base..HEAD` range.

The SHA is read from the **pull request**, never from the head of the base branch: the
pull just brought `{main_checkout}` to the tip of `{base_branch}`, and that tip may
already have advanced past the landing commit by the time this run reads it. On the
merge-queue path `{merge_commit_sha}` is already bound from the settle verb's
`final.merge_commit_sha` (§ "Landing poll loop"). On the `pr safe-merge` path, read it
from the merged PR — by number, since the head branch is gone:

```bash
python3 .plan/execute-script.py plan-marshall:tools-integration-ci:ci --project-dir {main_checkout} pr view \
    --pr-number {pr_number}
```

Bind `{merge_commit_sha}` from the returned `merge_commit_sha`. When that read returns
`status: error` or `merge_commit_sha: null`, record nothing — the `realized_footprint`
capture is the primary resolution, and a SHA taken from the base branch's head instead
would be a guess. Otherwise record it:

```bash
python3 .plan/execute-script.py plan-marshall:manage-references:manage-references \
  set --plan-id {plan_id} --field merge_commit_sha --value {merge_commit_sha}
```

This seam is available only on the synchronous landing path — both `pr safe-merge` and
a queue merge this run observed and pulled. On the enqueued-not-yet-landed path (Branch
F) no pull happens and the SHA is not recorded; the `realized_footprint` capture taken
before the worktree was removed is the resolution there, and the merge-commit tier is
the fallback for the older/failed-capture case only.

#### Release the cross-plan merge-lock (both paths)

The merge-to-main critical section ends at the merge: the lock was released as soon as the merge landed, BEFORE the post-merge CI wait (§ "Wait for Merge CI"), so the post-merge wait outside the hold never blocks another plan. This section is the terminal idempotent re-assertion for a path that still holds the lock — the legacy `pre_merge_only` hold, or a release that earlier reported an error. **If the merge-lock is held**, release it here with the same idempotent, foreign-safe verb (`action: noop` when the lock is already free or held by another plan — it never removes a foreign holder's lock):

```bash
python3 .plan/execute-script.py plan-marshall:manage-locks:merge_lock release \
  --plan-id {plan_id}
```

A release that fails here is reported as a WARNING naming the error and never re-acquires the lock. It is never the cleanup for a path that does not hold the lock: such a path gives up its admission with `merge_lock dequeue` (§ "Merge-Mutex Hold Window" invariant 4), because `release` would delete a lock a concurrent session for the same plan holds. The per-operator-wait releases (§ "Merge-Mutex Hold Window" invariant 1), the release-on-abort and post-enqueue releases (invariant 4), and the release at § "Wait for Merge CI" are the other release sites, all pointing at the same idempotent verb.

**Reached only when `{merge_landed} == true`** — § "Wait for the Queue Merge to Land (bounded)" returns without pruning on its failure path, so a still-queued PR never reaches this dispatch.

Read `use_merge_queue` off the same one-stop `step-params get` `params` object resolved in the **Conflict-Severity Classifier** section above (default: `false`). It determines who deleted the remote head branch, and therefore which `prune-local-and-remote-ref` outcome is the expected one rather than a symptom.

**Observability (mandatory)** — immediately after the predicate above is evaluated and BEFORE the prune dispatch it characterizes, emit one decision-log line naming the bound value, its provenance, and the expected remote-side state. Without it a `status: partial` prune is indistinguishable from a cleanup gap:

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  decision --plan-id {plan_id} --level INFO --message "(plan-marshall:phase-6-finalize) Branch cleanup post-merge cleanup: use_merge_queue={use_merge_queue} (provenance: default:branch-cleanup step-params object, Conflict-Severity Classifier one-stop read) — remote head branch deleted by {ci pr safe-merge --delete-branch | the platform merge queue}, dispatching prune-local-and-remote-ref for {head_branch}"
```

Delete the local feature branch and prune the now-stale remote-tracking ref via `prune-local-and-remote-ref` (see `workflow-integration-git` Canonical invocations → `prune-local-and-remote-ref`). The verb encapsulates the `show-ref` guard and `update-ref -d` so the remote-tracking ref is only deleted when it exists:

```bash
python3 .plan/execute-script.py plan-marshall:workflow-integration-git:git-workflow \
  prune-local-and-remote-ref --plan-id {plan_id}
```

Parse the TOON output:

- `status: success` → local branch is absent and remote-tracking ref was deleted. A `local_delete_warning` present means the local branch was already absent and the verb continued to the remote-tracking ref prune.
- `status: partial` → local branch deleted; remote-tracking ref was already absent (graceful no-op — expected on `state == merged` re-entry or external prune).
- `status: error, error_type: branch_delete_failed` → log warning and continue (genuine delete failure with the local branch still present, e.g. checked-out-branch guard; an already-deleted local no longer reaches this error — it returns `success`/`partial` with `local_delete_warning`).
- `status: error, error_type: unexpected_ref_error` → log warning and continue (ref-db lock contention; cleanup gap is detection-friendly, not a hard blocker).

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  work --plan-id {plan_id} --level WARNING --message "[WARNING] (plan-marshall:phase-6-finalize) Branch cleanup: prune-local-and-remote-ref - {error_type}: {message}"
```

Notes on the two entry paths:

- **`state == open`, `use_merge_queue == false`** (we just merged this run via `pr safe-merge --delete-branch`): the remote branch is already gone. `prune-local-and-remote-ref` deletes the local branch AND prunes the now-stale remote-tracking ref.
- **`state == open`, `use_merge_queue == true`** (the platform merged the queued PR, corroborated by the landing gate above): the remote branch was deleted by the platform, not by this step. The observable result is the same as the row above — `prune-local-and-remote-ref` deletes the local branch and prunes the stale tracking ref — but a `status: partial` here is the *expected* shape when the local clone had already dropped the tracking ref, not evidence that the merge did not happen.
- **`state == merged`** (PR was already merged on a prior run, possibly without `--delete-branch`): the remote branch may still exist. `prune-local-and-remote-ref` deletes the local branch; the remote-tracking ref may or may not be present — the internal `show-ref` guard produces a `status: partial` no-op when the tracking ref is already absent on this re-entry path.

### Log Completion (PR Mode)

The completion line MUST render the merge clause from `{merge_mechanism}` rather than asserting a bare `merged PR #{pr_number}`. An unconditional claim is false on two of the three paths: on the merge-queue path this step never merged anything (the platform did, and this step only corroborated it), and on the `state == merged` re-entry path this run merged nothing at all. Pick exactly one clause:

| `{merge_mechanism}` | Merge clause |
|---------------------|--------------|
| `pr_safe_merge` | `merged PR #{pr_number} directly via pr safe-merge` |
| `merge_queue` | `PR #{pr_number} enqueued via pr merge-queue and corroborated merged by the platform queue` |
| *(unrecorded — `state == merged` on entry)* | `PR #{pr_number} was already merged before this run` |

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  work --plan-id {plan_id} --level INFO --message "[STATUS] (plan-marshall:phase-6-finalize) Branch cleanup complete: {merge_clause}, pulled latest on {base_branch}"
```

This line is a work-log message and carries no length bound; the bounded rendering of the same distinction is **Branch A** in § "Mark Step Complete".

---

## Execution: Local-Only Mode

Applies when `create-pr` is NOT in `manifest.phase_6.steps`. PR creation and merging are handled outside this workflow.

### Gather Context

Get branch information from references context (already available from Step 2 config read):
- `head_branch`: current feature branch (from `branch` field in references)
- `base_branch`: target branch (consumer-configured via `project.default_base_branch`; per-plan override via `references.base_branch`)

### User Confirmation Gate

**MANDATORY**: Present context and ask user before any action.

```text
AskUserQuestion:
  questions:
    - question: "The work is finished and committed on {head_branch}. This project opens and merges its own pull requests, so nothing here will do that — all that is left is tidying up your local checkout. Tidying deletes the local copy of {head_branch}: that is safe once the branch is pushed, and loses the work if it is not. Is {head_branch} pushed?"
      header: "Tidy up"
      description: |
        **Branch**: {head_branch} → {base_branch}

        **What happens if you tidy up**:
        - Your checkout moves back to {base_branch}
        - {base_branch} is brought up to date from the remote
        - The local copy of {head_branch} is deleted

        Nothing is pushed either way, and no branch on the remote is created,
        changed, or deleted.
      options:
        - label: "Yes, it is pushed"
          description: "Moves you back to {base_branch}, brings it up to date, and deletes the local copy of {head_branch}; the pushed branch keeps the work"
        - label: "No, skip"
          description: "Leaves you on {head_branch} with everything as it stands and deletes nothing. Choose this if the branch is not pushed yet, or if you still have work to do on it"
      multiSelect: false
```

**If user selects "No, skip"**:
```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  decision --plan-id {plan_id} --level INFO --message "(plan-marshall:phase-6-finalize) Branch cleanup skipped: user declined (local-only mode)"
```
→ Done, return. Record the decline (§ "Mark Step Complete", Branch C), with `merge_state=n/a` in place of that
branch's `open`: local-only mode has no pull request, so there is none to leave open.

### Remove Worktree (if any)

**Only if `{worktree_path}` is set** (from the Worktree Awareness section).

```bash
python3 .plan/execute-script.py plan-marshall:workflow-integration-git:git-workflow worktree-remove \
  --plan-id {plan_id}
```

On `status: error`, log and abort as in PR mode — including the script-enforced `error: plan_dir_not_moved_back` refusal (run `integrate_into_main` first; never retry with `--force`). Do not proceed with branch deletion while the worktree remains. Record the stop (§ "Mark Step Complete", Branch G) with this reason, then return the error. On success, the consolidated verbs (`switch-and-pull`, `prune-local-and-remote-ref`) and any `ci` invocations MUST use `--project-dir {main_checkout}`.

### Switch to Base Branch, Pull, and Clean Up

Switch to the base branch and pull via `switch-and-pull` (see `workflow-integration-git` Canonical invocations → `switch-and-pull`):

```bash
python3 .plan/execute-script.py plan-marshall:workflow-integration-git:git-workflow \
  switch-and-pull --plan-id {plan_id} --base {base_branch}
```

Parse the TOON output:

- `status: success` → continue to local branch deletion below.
- Any `status: error` → stop (§ "Mark Step Complete", Branch G).

**Error handling** (checkout or pull failures) — log the error:

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  work --plan-id {plan_id} --level ERROR --message "[ERROR] (plan-marshall:phase-6-finalize) Branch cleanup: switch-and-pull failed - {error_type}: {message}"
```

Record the stop (§ "Mark Step Complete", Branch G) with this reason, then return the error.

Delete the local feature branch only (no remote-tracking ref deletion in local-only mode — the remote branch lifecycle is managed outside this workflow) via `prune-local-and-remote-ref` with `--mode local_only` (see `workflow-integration-git` Canonical invocations → `prune-local-and-remote-ref`):

```bash
python3 .plan/execute-script.py plan-marshall:workflow-integration-git:git-workflow \
  prune-local-and-remote-ref --plan-id {plan_id} --mode local_only
```

If `status: error` → log warning and continue (branch may not exist locally or has unmerged changes):

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  work --plan-id {plan_id} --level WARNING --message "[WARNING] (plan-marshall:phase-6-finalize) Branch cleanup: local branch delete failed - {error_type}: {message} (may not exist or has unmerged changes)"
```

### Log Completion (Local-Only Mode)

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  work --plan-id {plan_id} --level INFO --message "[STATUS] (plan-marshall:phase-6-finalize) Branch cleanup complete (local-only): switched to {base_branch}, pulled latest"
```

---

## Mark Step Complete

Before returning control to the finalize pipeline, record that this step ran on the live plan so the `phase_steps_complete` handshake invariant is satisfied at phase transition time. This MUST run while `status.json` is still under `.plan/local/plans/{plan_id}/` — if `default:archive-plan` appears earlier in the pipeline, ensure `mark-step-done` for `branch-cleanup` is emitted before that archive call rather than here. In the canonical order (`default:archive-plan` is last), this call runs here on the still-live plan.

Pass a `--display-detail` value alongside `--outcome done` so the output-template renderer can surface the cleanup outcome. The payload differs by branch and must match the branch actually executed above.

### Branch G — the step stopped

A stop is every path above that ends this step with an error and without one of the records below — each site names this branch. Give up the merge admission first, exactly as the stopping site and § "Merge-Mutex Hold Window" invariant 4 prescribe; this branch adds no mutex rule of its own. Then record the step as failed:

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status mark-step-done \
  --plan-id {plan_id} --phase 6-finalize --step branch-cleanup --outcome failed \
  --display-detail "{reason}"
```

`{reason}` is the one-line reason of the stop — the refusal code or error the site surfaced, with what it names. It follows the **Length discipline** stated below, cut to fit where a payload value would exceed the bound, and it is never a bare control token such as `failed`. A stop determined no branch state, so the record carries no fact.

A `failed` record is retried on the next phase entry, and the rerun may record any outcome over it: `manage-status` admits `failed` to any outcome, and `done` to `failed`, without `--force`. The record also writes the step's halt.

After the record the step returns its error and the finalize loop ends: no later step of the manifest is dispatched — in particular none that archives the plan, because the plan is not merged or its post-merge cleanup did not finish.

### Structured facts recorded here

This step declares the `records_facts` union `action`, `upstream_commit_count`, `merge_mechanism`, `merge_state`, `work_performed`, `cleanup_owed`, `head_binding_waived`, `head_binding_unconsulted`, `head_binding_fallback`, `head_binding_status_read_fault`. The union is a step-level declaration, NOT a per-branch mandate — each of the eight terminal call sites below (**Branches A through E**, plus **F1/F2/F3**; seven record `--outcome done` and F1 records `--outcome loop_back`, which is terminal for this dispatch and so carries the same fact obligation) records only the **honest subset** its own path produced, per [ext-point-finalize-step.md](../../extension-api/standards/ext-point-finalize-step.md) § "Structured step facts". The path conditions:

| Fact | Recorded iff |
|------|--------------|
| `action` | The executing path reached **Rebase Branch onto Base** and parsed its `worktree-rebase-to` TOON. The value is that TOON's `action` — `noop` when the rebase replayed nothing, `rebased` when it moved HEAD. A path that never rebased records NO `action`; its absence is the honest signal, not a gap to fill. |
| `upstream_commit_count` | Same condition as `action` — it is read from the same rebase-path payload. |
| `merge_mechanism` | The merge actually **landed** and was corroborated (`{merge_landed} == true`). Value is `pr_safe_merge` when `ci pr safe-merge` returned a corroborated `merged: true`, or `merge_queue` when § "Wait for the Queue Merge to Land (bounded)" observed the platform queue merge the enqueued PR. A path that enqueued but whose merge never landed (**Branch F**) records NO `merge_mechanism` — dispatching a merge-shaped verb is not the same fact as a merge, and that branch reports the enqueue in its `display_detail` instead. A path that never merged at all likewise records none. |
| `merge_state` | **Every** terminal call site below, `done` and Branch F's `loop_back` alike. Unlike `merge_mechanism` — which records HOW a merge landed and is therefore absent wherever none did — `merge_state` records WHAT STATE the PR is in, and every branch determines that: `merged` on the two branches that landed a merge (A, E); `open` where a live PR is left unmerged (C declined, F1 still queued or on a GitLab merge train, F2 on `settle: dequeued` — ejected from the queue but still open); `closed` where the PR was closed without merging (F2 on `settle: closed`); `unknown` where the PR state was not observed (F3); and `n/a` where no PR exists (B local-only, D no-PR-found). The five values are distinct claims and are not interchangeable — `closed` is not `open`, and `unknown` asserts only that nothing was observed. Recording it everywhere is the honest subset, not an exception: no branch lacks the value. Its consumer is the terminal `default:emit-landing` step, whose `landing-facts` block carries a required `merge_state` key. ⚠ `unknown` is a COULD-NOT-READ marker, and the drain's completeness check treats that class as a gap at every key with no carve-out: a landing carrying `merge_state=unknown` is reported INCOMPLETE at that key. That is the intended honest outcome, not a defect to avoid — never substitute an observed-looking value for a state the run could not read, because a fabricated merge state is worse than a recorded gap. |
| `work_performed` | **Every** terminal call site below, `true` or `false`, never omitted — the one declared exception to the honest-subset rule. |
| `cleanup_owed` | **Every** terminal call site below, `done` and Branch F1's `loop_back` alike, for the same reason `merge_state` is: every branch determines whether this run still owes branch cleanup, so no branch lacks the value. `false` where the cleanup was completed or there was nothing to clean up — A and E (merged and cleaned up), B (local-only cleanup performed), D (no PR, nothing to clean up); `true` where cleanup is left owed — C (declined: the live PR and branch are left standing), F1 (deferred until the queue merge lands), F2 (dequeued or closed without merging), F3. It is the structured carrier of owed cleanup: F2's `merge_state` (`closed` or `open`) is a fully-readable value, so without this fact an F2 landing reads complete and clean and its owed-ness survives only in a `display_detail` string no consumer routes on. Its consumer is the terminal `default:emit-landing` step, whose `landing-facts` block carries a required `cleanup_owed` key. |
| `head_binding_waived` | **Branches A and E only**, and only when the dispatched merge payload carried `waived_steps[]`: the value is the comma-separated step names read from it. A step admitted on the operator's re-fire waiver was NOT validated at this head, so without the fact a waived merge is indistinguishable at the record site from one every gate validated. Absent when no waiver was honoured (the ordinary path) and on every branch that never dispatched a merge. |
| `head_binding_unconsulted` | **Branches A and E only**, and only when the dispatched merge payload carried `unconsulted_stamps[]`: the value is the comma-separated step names read from it. Those steps declared no head-dependence, so the gate never judged their stamps — the merge did not validate them either, and without the fact an unconsulted stamp leaves no trace in the step record. Absent when the payload carried none and on every branch that never dispatched a merge. |
| `head_binding_fallback` | **Branches A and E only**, and only when the dispatched merge payload carried `head_dependence_fallback[]`: the value is the comma-separated step names read from it. Their declaration could not be derived (the step was not found in the discovered population, or its own document could not be read), so the gate judged them by field presence — a weaker judgement than a declared step gets, and one the record must be able to show. Absent when no fallback was taken and on every branch that never dispatched a merge. |
| `head_binding_status_read_fault` | **Branches A and E only**, and only when the dispatched merge payload carried `status_read_fault`: the value is that fault text. The gate admits on an unreadable plan status, which means it never compared a single stamped head; without the fact that admission is indistinguishable at the record site from a head binding that ran and found nothing stale. Absent when the status read succeeded and on every branch that never dispatched a merge. |

`--display-detail` on every branch is a **rendering of the facts that branch recorded**. In particular it MUST NOT assert a rebase or a merge the recorded facts do not support — a fixed literal claiming a rebase unconditionally is exactly what the per-branch facts exist to prevent. It MUST equally not render an *enqueue* as a merge, nor a queue merge as a merge this step performed: `merge_mechanism == merge_queue` records that the PLATFORM merged the PR and this step corroborated the landing, so its rendering says so rather than reusing the direct-merge phrasing.

**Length discipline.** Every `--display-detail` below is bounded (≤80 chars, ASCII, no trailing period) and MUST be checked against its placeholders' **worst-case expansion**, never its literal form. **This rule binds the figures published here too** — every count below is re-derived by measuring the expanded string, never transcribed. The two placeholder-bearing branches:

- **Branch A** — worst case `rebase deferred to queue, queue-merged, corroborated, cleanup complete`, **70 chars**. The two axes are **coupled by the ROUTE**, so the longest rebase clause and the longest merge clause cannot co-occur: a rebase clause other than `rebase deferred to queue` requires the run to have rebased, and the only rebasing route ends in a DIRECT merge — the `use_merge_queue == false` path — so its merge clause is necessarily `merged directly` (15). Conversely `queue-merged, corroborated` (26) requires `merge_mechanism == merge_queue`, which no rebasing route can produce, so its rebase clause is `rebase deferred to queue` (24). Measuring the free cross-product would report an unreachable 71.
- **Branch E** — worst case `merged under barrier-ask-override, gap recorded`, **47 chars**. `{kind}` does NOT range over the whole `bound_via: grant` set: this site checks with `--gap-class review-barrier-gap`, and `barrier-ask-override` is the only § "Merge-Authorization Roster" row whose `authorizes:` is `review-barrier-gap`, so it is the only value `admissible_kinds` can yield here — and it is also the literal the `ask` path substitutes. The longest grant kind overall is `rereview-timeout-override` (25 chars, which would expand to 52), but it authorizes `rereview-timeout` and can never be admissible at this site.

Branch B carries one placeholder (`{base_branch}`) and is checked the same way. Branches C, D, and F carry none in their display details, so each is its own worst case — C 16, D 26, and F's longest sub-path F2 44 chars, measured — and the longest of those three is Branch F at **44 chars**.

The three `loop_back` call sites in the pre-merge comment barrier are deliberately untouched. The reason is that each hands control back with the cleanup **not attempted** — no branch state was determined, so there is no honest subset to record. It is NOT that `loop_back` exempts a site from the fact obligation: Branch F is a `loop_back` and does carry facts, because it determined the PR's state before deferring.

**Branch A — PR mode (landed merge + cleanup)** (the merge **landed** and was corroborated, base branch pulled, feature branch deleted locally and on remote, worktree removed — preceded by a rebase on the `use_merge_queue == false` path; on the plain `true` path, where the queue owns the rebase, none ran). Branch A is the CLEAN payload: use it when the dispatched merge reported no `merge_authorization_kind` (§ "Which branch applies" below). When the dispatched payload DID report one, emit **Branch E** instead. When the PR was enqueued but the queue merge never landed, emit **Branch F** instead — Branch A requires `{merge_landed} == true`. It is the only clean-path branch that reaches a landed merge, so it carries `merge_mechanism` and `work_performed` **always**, plus the two rebase facts **on the path that rebased**:

```bash
python3 .plan/execute-script.py plan-marshall:phase-6-finalize:pre_merge_gate record-merge \
  --plan-id {plan_id} \
  {--fact action={action} (if this run reached Rebase Branch onto Base)} \
  {--fact upstream_commit_count={rebase_upstream_commit_count} (if this run reached Rebase Branch onto Base)} \
  --fact merge_mechanism={merge_mechanism} \
  --fact merge_state=merged \
  --fact cleanup_owed=false \
  --fact work_performed=true \
  {--fact head_binding_waived={waived_steps} (if the dispatched payload carries waived_steps[])} \
  {--fact head_binding_unconsulted={unconsulted_steps} (if the dispatched payload carries unconsulted_stamps[])} \
  {--fact head_binding_fallback={fallback_steps} (if the dispatched payload carries head_dependence_fallback[])} \
  {--fact head_binding_status_read_fault={status_read_fault} (if the dispatched payload carries status_read_fault)}
```

The two rebase facts carry the same `{… (if …)}` conditional form the rest of this document uses for a per-path payload, because they are **conditional, not optional-by-taste**: they are recorded iff this run reached the rebase, which is the `use_merge_queue == false` path. The condition is therefore "did this run rebase", never the knob. The verb enforces the consequence — a `pr_safe_merge` record with no `action` is refused, because a direct merge always reached the rebase and would otherwise render "rebase deferred to queue" on a path that never enqueued.

**`record-merge` writes the record AND the rendering.** The verb forwards these facts to `manage-status mark-step-done` and composes `--display-detail` from them — the two rebase clauses below from the `action` fact and the merge clause from `merge_mechanism`. The detail is therefore a FUNCTION of the recorded facts, which is what makes the rule at the top of this section (a rendering must never assert a rebase or a merge the recorded facts do not support) a property of the mechanism rather than a matter of care. It refuses a fact key this step's `records_facts` does not declare (`facts_malformed`), a fact declaration it could not read at all (`facts_declaration_unreadable` — fail closed, since an uncheckable key is a typo nobody would see), a record missing any of the four mandatory facts, one whose `merge_state` is not `merged`, one whose action contradicts its route (`pr_safe_merge` without the two rebase facts this run observed, or a `merge_queue` record carrying them — enforced for Branch E's rendering too, not only for this one), and one whose rendering would breach the bound.

**Which branch applies is decided by the merge RESULT**, and that rule is stated once, here: `pre_merge_gate merge` reports `merge_authorization_kind` on the dispatched payload exactly when it relied on a ruling, with `participation_gate: authorized` beside it. That field selects Branch E; its absence selects Branch A. A merge whose dispatch proved participation did not proceed past a participation gap — even if the barrier reported one earlier, because a review that landed in between genuinely closed it — so it renders the clean form, and rendering it as authorized would claim a gap the merge did not rely on.

**`upstream_commit_count` has two distinct bindings, so the fact site uses a DISTINCT placeholder.** The pre-merge gate's mandatory classifier re-run (§ "Re-run the classifier against the current head") also parses a field of that name and interpolates it into the operator prompt, on BOTH paths — and it runs LATER, so `{upstream_commit_count}` is bound to the classifier's value by the time an executor reaches this block. The two are not interchangeable: the fact recorded here is the count the `worktree-rebase-to` payload reported for the replay this step performed, so it exists only where that replay did, while a classifier-sourced count is an observation of `origin/{base_branch}` rather than a record of work this step did. Capturing the rebase payload's value as `{rebase_upstream_commit_count}` when § "Rebase Branch onto Base" parses its return is what keeps the two apart structurally; a prose prohibition alone would leave the executor interpolating the wrong binding by name. The recorded FACT key stays `upstream_commit_count` — only the template variable differs.

`record-merge` renders the detail as `"{rebase_clause}, {merge_clause}, cleanup complete"`, composing the two clauses independently: the rebase clause comes from `action` (or from its absence) and the merge clause from `merge_mechanism`. Both axes must be rendered as clauses rather than interpolated raw — a single-axis form such as `merged via {merge_mechanism}` reads as "this step merged it via the queue" and so claims for the queue path a merge this step never performed. The tables below are the SPECIFICATION of that rendering, and `record_merge` is what applies them:

| `action` | Rebase clause |
|----------|---------------|
| `rebased` | `rebased onto base` |
| `noop` | `already current with base` |
| _absent_ (rebase skipped — `use_merge_queue == true`) | `rebase deferred to queue` |

| `merge_mechanism` | Merge clause |
|-------------------|--------------|
| `pr_safe_merge` | `merged directly` |
| `merge_queue` | `queue-merged, corroborated` |

The `merge_queue` clause is deliberately not the word "merged" alone: the platform performed the merge and this step observed it land, which is a different fact from this step having merged the PR itself. Worst-case expansion is the 70-char string checked in § "Length discipline" above.

**Branch B — local-only mode** (no PR was created; only the local switch-to-base-branch was performed). This path never reaches the rebase and never merges, so it records neither `action`, nor `upstream_commit_count`, nor `merge_mechanism` — but it DID perform its characteristic local cleanup, so `work_performed=true` and `cleanup_owed=false`:

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status mark-step-done \
  --plan-id {plan_id} --phase 6-finalize --step branch-cleanup --outcome done \
  --fact merge_state=n/a \
  --fact cleanup_owed=false \
  --fact work_performed=true \
  --display-detail "local-only: switched to {base_branch}"
```

**Branch C — declined by user** (interactive prompt was rejected; cleanup was not performed). Nothing was rebased, merged, or cleaned up, so `work_performed=false`. The PR is left live and unmerged, so `merge_state=open`, and the live PR and branch left standing are cleanup this run still owes, so `cleanup_owed=true`; no `action` or `merge_mechanism` is recorded, because no path produced one:

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status mark-step-done \
  --plan-id {plan_id} --phase 6-finalize --step branch-cleanup --outcome done \
  --fact merge_state=open \
  --fact cleanup_owed=true \
  --fact work_performed=false \
  --display-detail "declined by user"
```

**Branch D — no PR found** (PR mode, `pr view` returned `status: error` — there is no PR for the current branch, so there is nothing to clean up on the remote side). The path exits before the rebase and before any merge, so it records `work_performed=false`, `cleanup_owed=false` (nothing exists to clean up) and, since no PR exists to be in any state, `merge_state=n/a`; no `action` or `merge_mechanism` is recorded:

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status mark-step-done \
  --plan-id {plan_id} --phase 6-finalize --step branch-cleanup --outcome done \
  --fact merge_state=n/a \
  --fact cleanup_owed=false \
  --fact work_performed=false \
  --display-detail "no PR, nothing to clean up"
```

**Branch E — merged under an authorization** (PR mode, and the DISPATCHED merge payload carried a `merge_authorization_kind` — see § "Which branch applies" under Branch A for the rule). This branch REPLACES Branch A on those paths: Branch A's rendered detail describes an ordinary rebase-and-merge and so reads exactly like a passed gate, which is the phrasing the barrier's decision-log rule forbids, and an authorized bypass that renders as a clean merge is invisible to the operator reading the step output.

`{kind}` is the authorization kind actually relied on (the single value of `admissible_kinds` on the check path, or `barrier-ask-override` on the ask path). `pre_merge_gate merge` reports that kind as `merge_authorization_kind` on the dispatched payload, so it is read from the merge result rather than re-derived here. The form is fixed-width by construction — the unbounded gap expansion belongs to the `decision`-log line only, never here.

This branch reaches the same rebase-or-skip routing and the same merge Branch A does, so it records the same facts under the same conditions — the two rebase facts conditional on the SAME predicate ("did this run reach Rebase Branch onto Base"), and sourced from the rebase payload rather than from the classifier re-run. Only the rendered detail differs, and it differs precisely because the gap must stay visible. `record-merge` renders it: `--grant-kind` makes the wording `merged under {kind}, gap recorded`, and omitting that flag is what renders Branch A's clean form instead. The route/action coherence rules apply here too, so an authorized record cannot assert a rebase its route could not have performed.

```bash
python3 .plan/execute-script.py plan-marshall:phase-6-finalize:pre_merge_gate record-merge \
  --plan-id {plan_id} \
  --grant-kind {kind} \
  {--fact action={action} (if this run reached Rebase Branch onto Base)} \
  {--fact upstream_commit_count={rebase_upstream_commit_count} (if this run reached Rebase Branch onto Base)} \
  --fact merge_mechanism={merge_mechanism} \
  --fact merge_state=merged \
  --fact cleanup_owed=false \
  --fact work_performed=true \
  {--fact head_binding_waived={waived_steps} (if the dispatched payload carries waived_steps[])} \
  {--fact head_binding_unconsulted={unconsulted_steps} (if the dispatched payload carries unconsulted_stamps[])} \
  {--fact head_binding_fallback={fallback_steps} (if the dispatched payload carries head_dependence_fallback[])} \
  {--fact head_binding_status_read_fault={status_read_fault} (if the dispatched payload carries status_read_fault)}
```

**Branch F — enqueued, merge not yet landed** (PR mode, `use_merge_queue == true`: the `ci pr merge-queue` enqueue succeeded, but § "Wait for the Queue Merge to Land (bounded)" did not observe the queue merge the PR within `merge_queue_wait_budget_seconds` — or observed it closed or dequeued, or could not observe its state at all, or, on a GitLab merge train, had no landing wait to run). The post-merge tail was skipped and the merge mutex released; the head branch and its remote-tracking ref are intact.

This branch is reached only on `use_merge_queue == true`, and that is exactly the path § "Rebase Branch onto Base" routes AWAY from the rebase. It therefore **never reaches the rebase** and records neither `action` nor `upstream_commit_count` — their absence is the honest signal the fact table above names, and interpolating either placeholder here would fabricate a rebase that structurally cannot have happened on this branch. It performed real work — the enqueue — so `work_performed=true`. It records **no `merge_mechanism`**, because no merge landed: recording `merge_queue` here would assert exactly the fact this branch exists to deny, and would make Branch F indistinguishable from Branch A to any consumer reading the facts rather than the detail string:

⚠ **Three different observations reach this branch, and they do NOT share an outcome.** § "Wait for the Queue Merge to Land (bounded)" routes the landing-gate failure path here from `settle: timeout` with the budget spent, from `settle: closed` or `settle: dequeued`, and from `status: error` (unobservable); the GitLab merge-train short-circuit enters F1 too, because a train car is an observed queued state, and an unobserved enqueue the operator declined to wait on reaches the third sub-path. Collapsing them is a defect: a PR that left the queue unmerged is not one still queued, an unreadable state is neither, and only ONE of the three can be improved by re-running.

**F1 — still queued, not yet landed** (`settle: timeout` with the budget spent, or the GitLab merge-train short-circuit). F1 is reached two ways: on GitHub the settle verb reported the PR still in the queue when `{wait_budget}` ran out, and on GitLab the enqueue created a train car and no landing wait exists to observe the train merge it. Either way the merge is pending, not refused: the queue or train may land it at any time, so a later run CAN reach the `state == merged` path and perform the deferred cleanup. This is the only genuinely deferred sub-path, and the only one that loops back. Its single block and its fixed display literal are true on both entries — queued, merge not landed, cleanup deferred:

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status mark-step-done \
  --plan-id {plan_id} --phase 6-finalize --step branch-cleanup --outcome loop_back \
  --loop-back-target 6-finalize \
  --fact merge_state=open \
  --fact cleanup_owed=true \
  --fact work_performed=true \
  --display-detail "queued, merge not landed, cleanup deferred"
```

**F2 — dequeued or closed without merging** (`settle: closed`, or `settle: dequeued`). The PR left the queue unmerged: on `settle: dequeued` a failed merge-group run ejected it — its re-test went red against the latest base — and the PR is still open; on `settle: closed` the PR itself was closed. **Re-running cannot change this**: identical input yields the identical answer, so a `loop_back` here would spin to `max_iterations` against a state only an operator can clear. It terminates, reporting the state actually observed — `{f2_state}` is `closed` on `settle: closed` and `open` on `settle: dequeued` — and records `cleanup_owed=true`. That fact, not the state, is what carries the owed cleanup into the landing: either `merge_state` value is fully readable, so on its own it leaves a landing that reads complete and clean:

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status mark-step-done \
  --plan-id {plan_id} --phase 6-finalize --step branch-cleanup --outcome done \
  --fact merge_state={f2_state} \
  --fact cleanup_owed=true \
  --fact work_performed=true \
  --display-detail "closed or dequeued, not merged, cleanup owed"
```

**F3 — state unobservable** (`status: error` on `pr wait-for-queue-settle`, or an `enqueued: indeterminate` enqueue on which the operator chose "Stop here" at § "Merge routing" → **Unobserved enqueue**). The run could not observe where the PR stands — the gate could not read the PR at all, or the queue read never showed the PR in the queue. It fails CLOSED: it must not claim `open`, which would assert a state nobody observed, and must not loop.

⚠ `unknown` is a COULD-NOT-READ marker, and the drain's completeness check treats that class as a gap at every key with no carve-out: a landing carrying `merge_state=unknown` is reported INCOMPLETE at that key. That is the intended honest outcome, not a defect to avoid — never substitute an observed-looking value for a state the run could not read, because a fabricated merge state is worse than a recorded gap. Concretely: this branch must NOT record `open` or `n/a` to keep the landing complete. The incompleteness is the signal that this run could not settle the merge state, and the epic drains it as an open gap rather than reconciling against a state nobody read.

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status mark-step-done \
  --plan-id {plan_id} --phase 6-finalize --step branch-cleanup --outcome done \
  --fact merge_state=unknown \
  --fact cleanup_owed=true \
  --fact work_performed=true \
  --display-detail "merge state unobserved, cleanup owed"
```

Every detail above is a fixed literal (F1 42, F2 44, F3 36 chars, measured not transcribed; no placeholders), so each worst case is its literal form. F2's literal names both of its entries — `settle: closed` and `settle: dequeued` — so it is true on either.

**Why F1 loops back and F2/F3 do not.** F1 ends with work still owed AND a path to discharging it: the queue has the PR, the merge has not landed, and the local branch and worktree still exist. A
`done` record would suppress the very re-entry that deferral depends on — `default:branch-cleanup`
declares no `head_dependent` fact, so [`../SKILL.md`](../SKILL.md) § Resumability applies its
**general** table verbatim, and `done` there means *"Skip dispatch entirely … do not re-execute."* The
step has no `push`-style override (parity-driven re-entry plus explicit dispatcher re-invocation) to
rescue it, so the deferred cleanup would simply never happen.

`loop_back` is the outcome whose documented semantics are exactly F1's need — *"re-fire (treat
as no record — dispatch as fresh run)"* — so re-entry once the queue merge lands takes the
`state == merged` path and performs the deferred cleanup, which is what this branch always claimed and
now actually does. F2 and F3 also leave cleanup owed, but **re-running cannot discharge it**: a
dequeued PR stays dequeued and an unreadable provider stays unreadable until something outside this
run changes, so looping there would convert a diagnosable stop into `max_iterations` of identical
retries. They terminate with an honest `merge_state` and record `cleanup_owed=true`, which is what
carries the owed cleanup into the landing; F3's `merge_state=unknown` additionally makes the landing
INCOMPLETE at that key. The `max_iterations` ceiling bounds F1's retries, and the merge mutex was already
released above, so the loop-back holds no lock. `emit-landing`'s failed-write branch takes the same
remedy for the same reason.

⚠ F1's `loop_back` is the one in this document that is **not** a blocked-barrier disposition:
the barrier loop-backs above hand control back because something must be triaged, whereas F1
hands it back because an external event (the queue merge) has not happened yet. Both re-fire; only the
barrier ones carry a finding.
