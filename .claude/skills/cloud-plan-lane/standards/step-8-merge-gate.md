## Step 8 — Merge gate

**The merge is gated on conditions 1–4 and 6 below. Condition 5 is a disclosure the run performs
before arming auto-merge — it is not a gate on the merge. Merge only when conditions 1–4 and 6
hold:**

1. **Every required context is present on the exact head SHA and concluded successfully** — not
   merely "all checks green." A repository's check set mixes two kinds of context: those the branch
   **ruleset requires** before a merge, and those that merely report — advisory bots, informational
   statuses, third-party badges. **Required-ness is the ruleset's to define, never this document's**:
   read it from GitHub's own computation over the ruleset (`mergeStateStatus`, below), never from the
   shape of whatever check set came back, and **name no individual check here** — a check named
   ignorable in this contract would be wrong the moment the ruleset changed. **The ruleset-config API
   itself is not reachable on the cloud MCP path** (§ Cloud session affordances), so "read it from the
   ruleset" means read `mergeStateStatus` — never a ruleset-config API call, which returns `403` here.

   Read required-ness from GitHub's own computation over the ruleset — the actual state now, not an
   assumption that time has passed — through whichever surface this run's GitHub access path exposes:

   ```bash
   gh pr checks {N}                              # per-context state on the head
   gh pr view {N} --json mergeStateStatus,mergeable
   ```

   > **On the MCP path this field is `mergeable_state`, not `mergeStateStatus`.** `pull_request_read`
   > with `method: get` returns GitHub's REST payload, whose merge-state field is **`mergeable_state`**
   > with **lowercase** values (`clean` / `unstable` / `blocked`, plus `behind` / `dirty` / `unknown`) —
   > there is no `mergeStateStatus` key and no uppercase form in the response. Read `mergeable_state` and
   > map it case-insensitively onto the states named below (`clean` → clean, `unstable` → `UNSTABLE`,
   > `blocked` → `BLOCKED`); the semantics are identical. The MCP `get` payload also omits the
   > `auto_merge` field, so arm-state cannot be read from it — see "Confirm the merge actually happened".

   `mergeStateStatus` is GitHub applying the ruleset for you: **`BLOCKED`** means a **required**
   context is unsatisfied — failing, pending, **or absent** — so the merge must wait; **`UNSTABLE`**
   means every required context has passed and only **non-required** contexts are still pending or
   failed; **`clean`** means every required context has passed and nothing non-required is pending or
   failing either — the PR is fully mergeable. **`UNSTABLE` and `clean` both report the required
   contexts satisfied**, so both are states in which the PR may be armed; the difference is only
   whether a non-required context is still outstanding. On this merge-queue repository the queue is
   the final enforcer — it admits a PR only when the ruleset's required contexts pass — so arming
   auto-merge (below) defers required-ness to the queue rather than to a greenness check performed
   here.

   - A **required** context that is failing, pending, or **absent from the head** is **not** satisfied:
     this condition is not met. Absence never reads as success — a required context that has not
     reported is treated as unmet, never waved through, because a required context missing from the
     head is exactly the failure mode that nearly cost a merge.
   - A **non-required** context that is pending, failed, or absent **does not block** the merge but
     **is disclosed** to the operator — the same disclose-not-block treatment condition 5 gives a
     review-coverage shortfall. State it in words before arming auto-merge; never hold the merge for it.

   When `mergeStateStatus` is `BLOCKED`, derive **which** context blocks from (required contexts ∩
   non-green contexts) — never from whichever pending status is loudest. A visible, non-required
   pending status (a prominent bot comment, an informational badge) is not the blocker just because it
   is salient; the blocker is the unsatisfied **required** context, which may be quietly `in_progress`
   or absent from the head. A run once disclosed a non-required pending check as "the blocker" while
   the actually-required check was still running — the operator disclosure named the wrong cause.
   Derive the blocker from the intersection, and never promote a non-required pending status to "the
   blocker" in an operator disclosure.

2. **A stale base is re-verified before arming.** When `origin/main` has advanced past the PR's merge
   base, merge it into the branch and re-run § Step 5's gate on the **merged** tree.

   `mergeable_state: clean` reports the absence of a **textual** conflict and says nothing about a
   **semantic** one — a renamed fixture, a moved constant, a widened rule, a guard that names a file
   another slice owns. The PR's own CI cannot see it either: it verifies the base the branch was cut
   from, so a green `verify / conclusion` on the head is a statement about a tree that no longer
   exists. A run that arms on a stale base hands the merge queue a build nobody has run.

   This is systematic for this lane rather than incidental. A cloud session can end at any point, and
   the interval between "PR opened" and "PR armed" is exactly where `main` moves. An observed PR sat
   `clean` with every check green while a sibling slice's rename had already reddened one of its
   guards against merged `main`; the queue would have rejected it, and nothing in conditions 1, 3, 4, 5
   or 6 could have caught it.

   Read the gap from git, never from recollection or from `mergeable_state`:

   ```bash
   git fetch origin main
   git rev-list --count HEAD..origin/main
   ```

   A non-zero count means the base has moved and this condition applies. **Re-run § Step 5's gate on
   the merged tree** — the full one, by the same `*.py` predicate Step 5 uses, so a docs-only advance
   costs nothing.

   **Where the merge is performed decides what the report must say, so choose before you merge —
   the two shapes are not interchangeable:**

   - **On the branch (the default).** `git merge origin/main`, gate, push. The Step 9 report commit
     (condition 4) then lands *on top of* the merge, so pushing the report pushes the merge with it —
     there is no third option where the branch carries the report but not the merge. The PR's own CI
     therefore verifies what actually lands, at the cost of one more CI cycle and a base that may move
     again before it finishes.
   - **On a throwaway branch, leaving the PR head untouched.** Cut one from the PR head, merge
     `origin/main` there, gate there, then return to the PR head and delete it. Use this when the
     merge must stay out of the PR's history. The tested tree is then **not** the PR head, and the
     report says so, naming the merge commit that was tested — otherwise the record claims a
     verification of a tree the PR does not contain.

   The condition is met by having **run** the gate on a merged tree either way. The report records
   which shape was used, the tested merge commit, and the gate's result (§ Report → Build gate).

   ⛔ **Fail closed.** Every command this condition runs is load-bearing, and a failure of any of them
   leaves the check unperformed rather than passed: a failed `git fetch` leaves `origin/main` stale
   and the count meaningless; a conflicting merge leaves no merged tree to gate; a red gate on the
   merged tree is the defect this condition exists to surface. In each case **condition 2 is NOT
   established, auto-merge is NOT armed**, and the report records the command that failed and why. A
   conflicted merge is resolved (or the merge aborted and the conflict reported as a blocker) before
   the condition can be met — never left half-applied in the working tree, which would make every
   later check read against a tree that is neither the PR head nor the merged one.

   ⛔ **Re-running the gate is not optional when the count is non-zero, and "the queue re-verifies" is
   not a substitute.** It does — on `merge_group`, after arming — and by then the branch is locked and
   a rejection costs a bounced PR that nobody is watching, in a lane whose sessions do not survive to
   watch it. The queue is the enforcer of last resort, not the first place a break should surface.

3. **Every PR comment is handled** — fixed or answered on the thread. No open, unaddressed comment.

4. **The report is finalized and pushed** — run Step 9 now and commit its report artifacts (the
   contract-check table and the "what have we learned" section) as the **last pre-merge commit**,
   *before* you arm auto-merge. This ordering is load-bearing, not cosmetic: the report lands *in
   this PR*, and the instant the branch enters the merge queue a protected-branch hook rejects every
   further push to it ("Branches that are queued for merging cannot be updated" — observed). A report
   finalized after arming can never reach this PR, forcing a second follow-up PR just to complete the
   record. So Step 9's report sections are written here; only the post-merge landing confirmation
   (below) happens after.

   **A retry cycle under condition 6 may add commits after this one, and that is fine.** The branch
   locks at *arming*, not at the report commit, so a run waiting on § Step 7's schedule re-commits
   the report — retry log included — each time it wakes. What condition 4 requires is that the report
   is complete and pushed **immediately before arming**, whichever commit that turns out to be.

5. **A review-coverage shortfall is disclosed to the operator.** From the per-reviewer participation
   record (§ Step 7), read the verdict **and the `Class`** of every expected reviewer — the `Class`
   values are defined in § Step 7's *Record per-reviewer participation* subsection and are not
   restated here. The shortfall is computed **against the required set**, not across the whole
   roster: a roster-wide trigger fires on an optional reviewer's absence with exactly the force it
   fires on a required one, so it cannot say whether coverage actually fell short.

   ⛔ **These ratios are computed only over a classification the run could substantiate.** § Step 7
   defines how the classification read fails closed — and a failure that holds the classification
   leaves no sound denominator for the required and optional ratios. Where one fired, this disclosure
   reports **that** read failure and what it held back in place of those two; the roster ratio still
   stands, since its denominator is the registry-derived population and no configuration read feeds
   it. A figure computed over an unsound denominator is the bare-figure defect wearing three names.

   State the coverage as **three named ratios**, never as one bare figure — each ratio naming the
   population it is measured against, so a reader can tell which denominator any number belongs to:

   > **`k of |required_bots|` required reviewers reviewed, `j of |optional_bots|` optional reviewers
   > reviewed, `r of |roster|` overall.**

   A reviewer whose verdict is `reviewed` **or** `reviewed-empty` counts toward these ratios — one that
   ran and found nothing did participate — while staying separately visible in the participation table,
   so the two are never conflated. Disclose whenever `k` falls short of `|required_bots|`, stating the
   reason per reviewer explicitly and in words *before* arming auto-merge, and carrying each reviewer's
   `Reopens?` value (§ Step 7), since that is what tells the operator whether the gap was ever closable.
   An optional-set or roster shortfall is stated alongside it; it is the required-set ratio that says
   whether the coverage the project asked for was obtained. For example: "Review coverage: 1 of 1
   required reviewers reviewed, 0 of 1 optional reviewers reviewed, 1 of 2 overall —
   `coderabbitai` (required) reviewed; `sourcery-ai` (optional) rate-limited on a size ceiling, does
   not reopen." **A run that merges short of its required set must _say_ which ratio it is short on,
   and by how much.**

   **On a `skip-bot-review` PR an empty result is expected from the reviewers the label governs,
   and is not a shortfall for them.** A reviewer with `honors_skip_label: false` was invited, so its
   silence is a real shortfall and gets a real reason (§ Step 7's recovery check, which is owed for
   it). The
   population is still the registry set (§ Step 7) — it is never emptied — and every verdict is
   still read **from the bodies**, never from this contract's prose. Where the bodies are empty and
   the label was in place at PR-open, annotate the `silent` as `(suppressed by label)` and state the
   coverage as the three named ratios above, carrying that annotation, not as a shortfall. Where the label landed *after* the
   PR-open trigger, or was removed mid-cycle, the annotation does not apply and any gap is a real
   shortfall. **Whether the label governs a given reviewer is declared by the registry**, in the same
   docs the run already reads to derive the population: each carries `honors_skip_label`. Read it
   there rather than inferring it from a bot's own config — the registry is authoritative and not
   every reviewer honours the label (one in this repository does not, so annotating its silence as
   `(suppressed by label)` would record something the registry contradicts). Only where a registry doc omits the
   field does the run fall back on that reviewer's own config; and where that too is unreadable,
   default to **not governed** — the reading that discloses a gap rather than explaining it away. What *is* disclosed on
   every labelled PR is the label decision itself, before creation, per § Step 7.

   ⛔ **A CodeRabbit line here reports a state in which condition 6 is *satisfied*** — never a bare
   countdown the run could still act on. Those
   states are the ones condition 6 names, and the disclosure borrows its token for each. **Read
   condition 6 for the list of arms rather than naming or counting them here** — any list given at
   this distance goes stale. Two states are not condition 6's and are disclosed
   in addition — **PR-open review missed** and **post-open reviews suppressed** — each in its own
   words, per § Step 7, alongside whichever arm satisfied the condition. Do not substitute one for
   the other; they name opposite losses.

   What is forbidden is narrower than "a live countdown": it is disclosing a countdown the run could
   still have acted on and did not. A countdown may well still be ticking when the run arms —
   `unobtainable` and `could-not-re-enter` both look like that from outside — and each says *why*
   acting further was impossible. For example: "`coderabbitai` rate-limited on a countdown, three
   attempts made, no review on any recent PR in the repository — the limit is exhausted at the
   account level, not on this PR"; or "`coderabbitai` rate-limited on a countdown, one attempt made;
   no self-wake available in this session, so the budget could not be spent." 

   A `silent` verdict reaches this disclosure only after its recovery check (§ Step 7) — so what is
   disclosed here is a shortfall that survived an attempt to fix it, not merely one that was noticed.

   ⛔ **Disclosing a shortfall and being free to proceed past it are different acts.** The run
   **always** says what coverage it got. Whether it may then proceed depends on which of three rules
   the shortfall falls under:

   - **A clearing rate limit (`Reopens? yes`) is not a shortfall yet.** § Step 7 retries it on a
     jittered schedule; it reaches this disclosure once that budget is spent — or, for a run that
     cannot re-enter to spend it, once that inability is established and named (condition 6).
     Recording it here on first sight discloses a gap the run never tried to close.
   - **CodeRabbit, on a PR carrying no `skip-bot-review` label, is gated by condition 6.** Disclosure
     does not discharge that condition; obtaining the review, or exhausting its budget, does.
   - **Every other shortfall proceeds on disclosure** — a ceiling that cannot reopen, a silence that
     survived its recovery check, any other reviewer's absence. For these the shortfall changes what
     the run **says**, never whether it **merges**.

   **The defect this closes is the _silence_, not the shortfall:** a run that proceeds on partial
   coverage, having satisfied whichever rule above applies, is fine; a run that proceeds *without
   saying so* is the failure. A quota outside our control must not strand a finished landing
   indefinitely, which is why condition 6 is bounded by a budget rather than left open-ended. Once
   the applicable rule is satisfied and the shortfall stated, arm auto-merge — conditions 1–4 and 6
   are the gates on the merge itself.

6. **CodeRabbit has reviewed, or the run has established it cannot — on a PR with no
   `skip-bot-review` label.** A plan and a bundle change are behavioural prose a later run executes with no
   operator (§ Step 7), and CodeRabbit is the reviewer that reads them as such. So on any PR the
   label rule leaves reviewable, **do not arm auto-merge on a first CodeRabbit refusal.**

   Whether a PR carries the label is decided by § Step 7's decision table and nowhere else — read it
   there; this condition states no part of that rule.

   **Seven arms satisfy it, and the run names the one it took.** Three are the ordinary outcomes;
   four are the exits this section goes on to define. The report records the arm by these tokens and
   no others: `obtained`, `budget-spent`, `unobtainable`, `no-reopen`, `recovery-run`,
   `could-not-re-enter`, `skip-bot-review`.

   - **`obtained`** — `get_reviews` carries a `coderabbitai` summary body, or `get_review_comments`
     carries its inline threads, and every finding in them is handled per § Step 7. This is the
     intended outcome.
   - **`budget-spent`** — § Step 7's budget of six attempts is exhausted, counting every attempt the
     run made whatever it returned, and each retry made after its stated window plus jitter. Record
     every attempt with its time and notice, then proceed under condition 5's disclosure.
   - **`unobtainable`** — the run established that no attempt can succeed: auto-review is enabled so the
     trigger comment is inapplicable and no new head is available, or several windows passed with no
     review anywhere in the repository. Record which, and proceed. Waiting out a budget against a
     mechanism that cannot deliver is the non-option this contract exists to eliminate.

   ⛔ **A `Reopens? yes` refusal does NOT satisfy this condition** — it is the state the retry
   schedule exists to work through. ⛔ **Nor does an accepted attempt that produced no review**: read
   § Step 7's incremental-review trap, get a new head SHA, and spend the next attempt on material the
   reviewer has not seen.

   **`no-reopen` — a `Reopens? no` refusal satisfies it immediately**, because waiting cannot change
   a property of this diff. Record it and proceed — retrying a size ceiling is the non-option this
   contract's own epic exists to eliminate.

   **`skip-bot-review` — a labelled PR is out of scope for this condition entirely**: CodeRabbit was
   not invited, so there is nothing to wait for. The arm is still named in the report. § Step 7's
   decision table governs when the label applies; **do not restate the rule here or infer it** —
   read the table.

   **`recovery-run` — a `silent` or `Reopens? unknown` CodeRabbit satisfies it once the § Step 7
   recovery check has been RUN.** Neither posts a countdown, so § Step 7's retry schedule — which waits "the window the
   notice states" — has nothing to key on and does not apply. Run that check **as it is written,
   including its split** — and including its route rule: the check invites a reviewer only by the
   route that reviewer honours, which for CodeRabbit on an auto-review repository is a push and never
   the trigger comment. Where a run concluded `skipped` or failed, where the reviewer posted a bare
   refusal naming no clearing condition, or where the reviewer is a hosted app with no workflow run to
   query at all, the check is discharged by *establishing that*, with nothing posted. Either way the
   condition is satisfied once the check has been run and yielded no review, and the run proceeds
   under condition 5. Do not invent a wait for a clock that was never stated.

   ⛔ **This condition delays; it must never deadlock — and the run that cannot wait is the case to
   get right.** § Step 7's retry schedule needs a timer, and § Cloud session affordances records that
   the self-wake tools may be approval-gated or absent entirely. **A run that cannot re-enter cannot
   spend the budget, and must not treat that as a reason to hold the PR.** So:

   - **A run that can re-enter** (a live session, a working timer, an operator who will resume it)
     spends the budget as written.
   - **A run that cannot re-enter** (`could-not-re-enter`) satisfies this condition with the attempts it was able to make —
     one, if that is all it had — and records **why** the budget was not spent, naming the missing
     affordance. That is a complete outcome, not a partial one: it is the same arm-and-hand-off
     completion § Step 8 already defines for the landing, applied to review coverage.

   Either way the condition is bounded — by the budget, by the recovery attempt, or by the run's
   inability to wait — and never by another team's quota consumption. A finished, green PR is never
   held open indefinitely.

Then merge (the repository uses a merge queue, so enable auto-merge and let the queue land it):

```bash
gh pr merge {N} --squash --auto
```

**Arming auto-merge is a one-way door — the branch locks the instant you arm.** On this merge-queue
repository, the moment the required contexts are green, arming adds the PR to the merge queue and a
protected-branch hook then rejects every further push ("Branches that are queued for merging cannot be
updated"). **Disabling auto-merge does not release the lock, and converting the PR to draft does not
release it** — both were tried on one run, both left the branch queued. Two rules follow:

- **Push everything that must land in this PR _before_ you arm** — the report above all (condition 4).
  After arming, nothing more can reach the PR.
- **Invoking the auto-merge command _is_ arming — there is no dry run.** Do not run it to probe a merge
  flag or "see what happens": against a PR whose required checks are already green, it queues that PR
  for real, and you cannot take it back except by the recovery below.

**If you are already queue-locked with an unpushed commit** — a finished report that will not push —
the only reachable dequeue is to **close the PR**. Close it → push to the now-unqueued branch → reopen
→ mark it ready → re-arm as the gate's final step (above). Closing is the dequeue; disabling
auto-merge and drafting are not. This costs a second CI pass, but it lands the report *in this PR*
rather than stranding it in a follow-up.

**Confirm the merge actually happened.** A merge command reporting success is a claim, not the
outcome — this repository has seen a merge call report success, delete the branch, and not merge:

```bash
gh pr view {N} --json state,mergedAt,mergeCommit
```

Only `state: MERGED` with a real `mergedAt` is a landing.

**On the MCP path, arm-state is not readable and a queued clean PR looks un-armed.** Observed:
`enable_pr_auto_merge` returns a canned "Auto-merge enabled …" with an **empty `method`** field
(identical on repeat calls), the PR's `updated_at` does **not** bump on enqueue, and
`pull_request_read method: get` omits the `auto_merge` field. So after arming a clean, already-green
PR, none of these tells you whether the arm took — and the PR can sit `open`/`clean` for many minutes
while it is in fact queued. Do not read that silence as a failed arm. The two reliable enqueue/landing
signals are a later `state: MERGED` read, or a `405 "Pull Request is in the merge queue"` returned by a
`merge_pull_request` attempt — which is harmless here, because the queue **refuses** the direct merge
rather than performing it, and does not dequeue. Absent either signal, treat the PR as
armed-and-delegated (below), not failed.

**When the session cannot self-confirm the landing, arm-and-hand-off is a completed run — not a partial
one.** Confirming `state: MERGED` assumes the run can wait for the queue to land the PR and re-check. A
cloud session often cannot: the self-wake tools (`send_later`, `subscribe_pr_activity`) may be
approval-gated **or absent entirely**, and Bash cannot poll GitHub (§ Cloud session affordances), so
there is no way to block-until-landed inside the session. When that is the case, the run has finished once it has (a) met
conditions 1–4 and 6, (b) armed auto-merge, and (c) handed the `MERGED` confirmation to the orchestrator's
collect step, which reads it from the PR merge event. Record the outcome as **completed with the
landing delegated** — not `partial`, and not a failure. A run that armed a green PR into the queue and
merely could not self-wake to watch it has done everything the lane asks; reading its own inability to
watch the queue as a failed run is the mistake this paragraph prevents. (A run that *can* self-confirm
still does — this is not licence to assert a merge that was never read back.)

**When there is no self-wake AND a required check is still `in_progress` at the gate, arm anyway — the
merge queue is the enforcer, not this session.** (Condition 6 is unaffected by this carve-out: the
queue enforces the ruleset's checks, not review coverage, so a CodeRabbit review that has been neither
obtained nor budget-exhausted is still outstanding when the required build is merely in progress.) Condition 1's "BLOCKED → wait" assumes the run can
wait for the required check to conclude; a run with no self-wake cannot, and holding the arm until green
would strand a fully-ready PR indefinitely with no one to land it. On this merge-queue repo the queue
admits a PR only when the ruleset's required contexts pass and re-verifies on `merge_group`, so arming
auto-merge while the required build is still running does **not** merge a red PR — it defers the
required-green gate to the queue, exactly as arming does when the PR is already green (§ Cloud session
affordances, "Auto-merge arming"). The one ordering that stays non-negotiable: conditions 2–4 must be
met and the report committed as the last pre-merge commit **before** arming (§ Step 8 condition 4),
because arming locks the branch the instant the checks go green. Record it as arm-and-hand-off, noting
the required check's in-progress state at arm time.

**Manual read-polling is the in-session alternative to arm-and-hand-off while the session stays
active.** "No way to block-until-landed" forbids a *blocking wait* — never `sleep` on GitHub in Bash
(§ Cloud session affordances) — not an on-demand *read*. The GitHub read surface (`pull_request_read`:
check-runs, `mergeStateStatus`, and ALL THREE comment surfaces) is **not** approval-gated even where
`send_later` / `subscribe_pr_activity` are, so a session that is still active — an interactive run with a
reachable operator, or one re-entered by any means — MAY drive the whole review cycle and merge gate by
polling that read surface on each re-entry: read the checks and comments, handle every comment, finalize
the report, arm auto-merge, and (since the same read reports `state: MERGED`) self-confirm the landing
when the queue lands it. Arm-and-hand-off stays the completion for a run that cannot re-enter at all;
this paragraph only records that a still-live session need not hand off blind.

**Record the merge commit outside the in-PR report.** The squash merge SHA does not exist until the
merge completes, so it cannot appear in a report that was committed before the merge (condition 4
above). Read it from the PR merge event (`state,mergedAt,mergeCommit`) and report it to the operator;
the orchestrator collects the landing from the PR itself, not from a SHA embedded in the report body.

**Record nothing outside your own plan directory.** There is no status file, no ledger, no shared
table — the tree itself is the state, and the orchestrator records the landing at collect by reading
your report. Write your status and records to `doc/plans/{epic}/{plan-name}/` and nowhere else under
`doc/plans/`; a **declared-deliverable** edit to a shared lane doc is permitted — that is a
deliverable, not a record (§ Step 9 Bridge row).

**Your report is the channel back.** It must state the PR number and the outcome per deliverable —
including a run that ended **blocked or partial**, and why. (The merge commit is read from the PR
merge event and reported to the operator, not embedded here — see the merge-commit note above.) An
overstated outcome gets collected as done; an understated one gets picked up again.

⚠ **There is no bridge document, and this step does not need one.** The repository carries no
`doc/plans/` tree: a run creates its own plan directory (§ Step 3), and the orchestrator collects the
outcome from the PR and the run report. Report the plan's outcome per § Report and let the orchestrator
record it — **do not** write a status row, a ledger entry, or any file outside this plan's own
directory (§ Step 8, Bridge).
