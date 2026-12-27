# PR Review Operations

Operations for interacting with pull request reviews: comments, replies, thread resolution, approval state.

---

## Exit-code convention for every script call

The exit-code contract for every `python3 .plan/execute-script.py` call in this document — of EVERY notation, not only `manage-*` — is stated once in [`tools-script-executor/standards/exit-code-convention.md`](../../tools-script-executor/standards/exit-code-convention.md); it is not restated here.

## Workflow: Reply to PR

**Pattern**: Provider-Agnostic Router

Post a comment on a pull request using the three-step path-allocate pattern.
The script owns path allocation — callers never invent scratch paths. Markdown
bodies are written directly by the main context with its native Write tool, and
the `pr reply` subcommand consumes the prepared file. No multi-line markdown
crosses the shell boundary, so the host platform's shell-heading heuristic never
fires.

### Step 1: Allocate Scratch Body Path

```bash
python3 .plan/execute-script.py plan-marshall:tools-integration-ci:ci pr prepare-comment \
    --plan-id {plan_id} --for reply --slot {unique_slot}
```

Read the `path` field from the returned TOON. It is the canonical, script-owned
location for the reply body, bound to this plan and slot. Pick a `--slot` value
that is unique for each concurrent reply so their bodies do not collide.

### Step 2: Write the Reply Body

```text
Write({path from prepare-comment}) with reply body markdown content
```

### Step 3: Post the Reply

```bash
python3 .plan/execute-script.py plan-marshall:tools-integration-ci:ci pr reply \
    --pr-number 123 --plan-id {plan_id} --slot {unique_slot}
```

The subcommand reads the body from the prepared scratch file, posts the
comment, and deletes the scratch on success.

### Step 4: Process Result

```toon
status: success
operation: pr_reply
pr_number: 123
```

---

## Workflow: Resolve Review Thread

**Pattern**: Provider-Agnostic Router

Resolve (mark as resolved) a review thread on a PR.

### Step 1: Resolve and Execute

```bash
python3 .plan/execute-script.py plan-marshall:tools-integration-ci:ci pr resolve-thread \
    --pr-number 123 --thread-id PRRT_abc123
```

### Step 2: Process Result

```toon
status: success
operation: pr_resolve_thread
thread_id: PRRT_abc123
```

---

## Workflow: Reply to Review Thread

**Pattern**: Provider-Agnostic Router

Reply to a specific review thread (inline code comment), not a top-level PR
comment, using the three-step path-allocate pattern. The script owns path
allocation — callers never invent scratch paths. Markdown bodies are written
directly by the main context with its native Write tool, and the `pr
thread-reply` subcommand consumes the prepared file. No multi-line markdown
crosses the shell boundary, so the host platform's shell-heading heuristic never
fires.

### Step 1: Allocate Scratch Body Path

```bash
python3 .plan/execute-script.py plan-marshall:tools-integration-ci:ci pr prepare-comment \
    --plan-id {plan_id} --for thread-reply --slot {unique_slot}
```

Read the `path` field from the returned TOON. It is the canonical, script-owned
location for the thread-reply body, bound to this plan and slot. Pick a
`--slot` value that is unique for each concurrent thread-reply so their bodies
do not collide.

### Step 2: Write the Thread-Reply Body

```text
Write({path from prepare-comment}) with thread-reply body markdown content
```

### Step 3: Post the Thread-Reply

```bash
python3 .plan/execute-script.py plan-marshall:tools-integration-ci:ci pr thread-reply \
    --pr-number 123 --thread-id PRRT_abc123 --plan-id {plan_id} --slot {unique_slot}
```

The subcommand reads the body from the prepared scratch file, posts the
thread-reply, and deletes the scratch on success.

### Step 4: Process Result

```toon
status: success
operation: pr_thread_reply
pr_number: 123
thread_id: PRRT_abc123
```

---

## Workflow: Get PR Reviews

**Pattern**: Provider-Agnostic Router

Get reviews for a pull request.

### Step 1: Resolve and Execute

```bash
python3 .plan/execute-script.py plan-marshall:tools-integration-ci:ci pr reviews \
    --pr-number 123
```

### Step 2: Process Result

```toon
status: success
operation: pr_reviews
pr_number: 123

reviews[2]{user,state,submitted_at}:
alice	APPROVED	2025-01-15T10:30:00Z
bob	CHANGES_REQUESTED	2025-01-15T11:00:00Z
```

---

## Workflow: Get PR Comments

**Pattern**: Provider-Agnostic Router

Get inline review comments on a PR.

### Step 1: Resolve and Execute

```bash
python3 .plan/execute-script.py plan-marshall:tools-integration-ci:ci pr comments \
    --pr-number 123
```

### Step 2: Process Result

```toon
status: success
operation: pr_comments
provider: github
pr_number: 123
total: 3
unresolved: 2

comments[3]{id,thread_id,author,body,path,line,resolved,created_at}:
IC_abc123	PRRT_thread1	alice	Fix this null check	src/Main.java	42	false	2025-01-15T10:30:00Z
IC_abc124	PRRT_thread1	bob	Done	src/Main.java	42	false	2025-01-15T11:00:00Z
IC_abc125	PRRT_thread2	alice	Typo here	README.md	10	true	2025-01-15T09:00:00Z
```

See [api-contract.md](api-contract.md) for provider-specific field mappings.

---

## Workflow: Wait for New Review Comments

See [blocking-wait-pattern.md](blocking-wait-pattern.md) for the general pattern, timeout/interval guidance, and the full wait-for-* subcommand catalog.

**Pattern**: Provider-Agnostic Router (polling, replaces blocking shell sleep)

Block until review activity is observed on the PR or the timeout elapses. On entry it snapshots both the unresolved-comment count and a wait-start timestamp, then polls on the standard CI interval and exits as soon as EITHER arm of a two-armed completion predicate fires: the count grows (for a bot that appends a new comment per review, `participation_requires_update: false`), OR a `participation_requires_update: true` bot's existing comment moves — the LATER of its `updated_at` / `created_at` passing the wait-start — which is how a bot that re-reviews by EDITING one persistent comment in place is detected without any count growth. Used by `workflow-pr-doctor`'s Automated Review Lifecycle (Step 2) in place of a bash `sleep`, which the harness blocks for long leading durations.

### Step 1: Resolve and Execute

```bash
python3 .plan/execute-script.py plan-marshall:tools-integration-ci:ci pr wait-for-comments \
    --pr-number 123 --timeout 180
```

**Bash tool timeout**: `180` — the value this call passes as `--timeout`, sized against the foreground window ([`automatic-review/SKILL.md`](../../automatic-review/SKILL.md) § "Result-bearing wait calls and the Bash timeout" — the one place the margin and the shortening rule are stated); a call the host backgrounds is a contract violation.

| Flag | Required | Default | Description |
|------|----------|---------|-------------|
| `--pr-number` | yes | — | PR number |
| `--timeout` | no | 300 (caller usually passes `review_bot_buffer_seconds`, sourced from the `plan-marshall:automatic-review` step's params in the manifest step-params snapshot) | Max wait time in seconds |
| `--interval` | no | 30 | Poll interval in seconds |

### Step 2: Process Result

```toon
status: success
operation: pr_wait_for_comments
pr_number: 123
timed_out: false
duration_sec: 47
polls: 2
baseline_count: 1
final_count: 2
new_count: 1
detector_answerable: true
unanswerable_reason: ""

rate_limited_bots[2]{bot_kind,rate_limit_class,condition,eta,eta_seconds,eta_extracted,written_at,stale,cause,quota_scope,cap,layer,body}:
coderabbit	awaitable_window	rate_limited	18 minutes	1080	true	2025-01-15T10:30:00Z	false	quota	per_pr		structural_fallback	> [!WARNING] > ## Rate limit exceeded > Please wait 18 minutes before requesting another review.
sourcery	hard_quota	rate_limited		null	false	2025-01-15T10:31:00Z	false	size	per_pr	150000 diff characters	registry_refusal_patterns	Your pull request is larger than the review limit of 150000 diff characters.

movement_matched_bots[0]:
```

`status: success` is returned even when `timed_out: true` — the caller should still proceed to fetch comments (`pr comments --unresolved-only`) and triage whatever did arrive. `status: error` is reserved for fetch/auth failures.

`movement_matched_bots[]`, `detector_answerable`, and `unanswerable_reason` are specified per-field in [api-contract.md](api-contract.md) § "Provider Field Mapping" → `pr wait-for-comments`, which this section does not restate. The one consequence a caller must act on: a `timed_out: false` return carrying `new_count: 0` and a non-empty `movement_matched_bots[]` is the normal shape for an in-place re-review — not an anomaly — so a caller MUST NOT read `new_count == 0` as "no review arrived".

⚠ **`detector_answerable` / `unanswerable_reason` are REPORTED, not yet consumed.** No caller currently branches on `detector_answerable`: the consumer tables in [`automated-review-lifecycle.md`](../../workflow-pr-doctor/standards/automated-review-lifecycle.md) and [`automatic-review/SKILL.md`](../../automatic-review/SKILL.md) route on `timed_out` alone, so an `escalate_ask` re-wait offer can still be presented for a wait that could never have succeeded. Wiring a consumer branch is deliberately outside this contract's scope — the fields exist so the distinction is LEGIBLE in the return and the logs, which is the precondition for acting on it, not the acting itself. A caller that does branch should treat `detector_answerable: false` as "re-waiting cannot help" and skip straight to escalation.

`rate_limited_bots[]` (bot-agnostic, default empty) carries one `{bot_kind, rate_limit_class, condition, eta, eta_seconds, eta_extracted, written_at, stale, cause, quota_scope, cap, layer, body}` record per REGISTERED reviewer bot whose most recently written comment on the PR — by the later of its `updated_at` and `created_at`, so a comment the bot rewrote counts from its rewrite — is a refusal notice posted in place of a review, rather than an actual review. `condition` says which kind of notice it is: `rate_limited` for a rate-limit / service notice, `no_unreviewed_commit` for a reply saying every commit on the PR is already reviewed. `cause` and `cap` are present on every record whatever the cause; an empty `eta` or `cap` cell is the *unknown* reading, never a zero or a default. `eta_seconds` is the stated reset time as whole seconds, `null` when none could be read, and `eta_extracted` says which of the two it is: `false` is the explicit statement that the refusal yielded no reset time. `written_at` is the instant the notice was last written, or empty when it could not be read, and `stale` is `true` when the window the notice stated had already elapsed when the notice was read. `layer` and `body` record which recognition arm read the notice and what the notice said. An empty list means no registered bot's most recently written comment is a refusal notice. It is an additive discriminator — the poll behaviour and every other field are unchanged; a caller that ignores it sees identical semantics. See [api-contract.md](api-contract.md) § "Provider Field Mapping" → `pr wait-for-comments` for the authoritative per-field contract, which this section does not restate.

When the list is non-empty, the just-observed comment growth is a status notice from those bots, not reviewable feedback, so the caller should not triage the notice as a finding. Whether to WAIT for the limit to lift is decided per record, never uniformly, and `condition` is read first: a `no_unreviewed_commit` record is not a limit and is never waited for. The bot has reviewed every commit, no window is open, and its remedy is the bot's escalated command or nothing — see [`automatic-review/SKILL.md`](../../automatic-review/SKILL.md) § "Rate-limit refusal recovery" Branch 6. A record with `stale: true` is not waited for either, because its stated window had already elapsed when it was read: there is no open window left to wait out. For a `rate_limited` record that is not stale, `cause` is read BEFORE `rate_limit_class`: a `size` refusal is over a per-PR diff ceiling, so the same request never succeeds while the diff is this size and waiting is a NON-OPTION whatever the class says — the remedies are splitting the diff, or accepting the gap under a recorded merge authorization. Only when `cause` is `quota` does the class decide: `awaitable_window` reopens on its own so awaiting the reset is productive, `hard_quota` does not reopen on a useful timescale so awaiting only burns budget, and `unknown` is the fail-closed value for a bot whose refusal shape has never been observed and MUST NOT be awaited. The cause outranks the class because a cause is observed per REFUSAL while a class is declared per BOT, and one bot can refuse for both causes at one class. The example rows above are illustrative of the shape — the bot set and every per-bot value are registry data, not literals in this contract.

---

## Workflow: Close and Re-open a PR to Re-deliver a Review Request

**Pattern**: Provider-Agnostic Router (composition — **no new verb**)

Re-DELIVER a review request a bot dropped, by closing the pull request and opening a replacement on
the same head branch. Composed entirely from the `ci pr` verbs above; nothing here is a new CI
capability.

### Precondition — reachable only after the window has elapsed

⛔ **Close-and-reopen buys back NO quota.** A reviewer's rate limit is **ACCOUNT-scoped**, so no
PR-level move touches it: not closing and re-opening, not opening a fresh PR, not a force-push, and
not a new SHA. The one observed successful reopen worked *only* because the bot's window had **already
elapsed** — the reopen re-delivered a request that had been dropped, it did not shorten anything.

This workflow is therefore reachable **only after** the rate window has elapsed, and it is worth
nothing before then. Running it inside an open window spends a recovery attempt to learn what the
window claim already reported, and the re-delivered request is dropped exactly as the first one was.
The caller that enters here is `automatic-review` § "Rate-limit refusal recovery" Branch 5,
which is reachable only from the elapsed-window boundary.

⛔ **A push remains the trigger every reviewer that re-reviews on push honours, so close-and-reopen
never substitutes for a push that would work.** It exists for the reviewer that answers only an
explicit request — one declaring `trigger_semantics: requires_explicit_trigger`, for which no push is
an event at all. Where a push would do, rebase and push instead.

### Step 1: Read the current PR

```bash
python3 .plan/execute-script.py plan-marshall:tools-integration-ci:ci --plan-id {plan_id} pr view \
    --pr-number {pr_number}
```

⚠ `--plan-id` is **router-scoped on this verb** and MUST precede the first verb token: `ci.py`
consumes it before the provider parser is built, so writing it after `pr view` is an
`unrecognized arguments` rejection with exit 2. That rejection also prints a stdout TOON carrying
`error: misplaced_router_flag` and the misplaced names in `flags`. Capture the PR's `title`, `body` and head branch from the return —
the replacement PR carries them forward, so nothing an operator or a reviewer wrote is lost.

`body` is the last field of the return and arrives as a block scalar (`body: |` with the description
indented beneath it). Take the whole indented block, with its two-space indent removed; it is the
description verbatim. ⛔ **Do not regenerate the body from the plan instead.** A regenerated body is
precisely what loses the reviewer and operator edits this step exists to preserve — carry forward what
you read, or the promise above is unfulfilled whatever the replacement PR ends up saying.

### Step 2: Allocate the replacement body path

```bash
python3 .plan/execute-script.py plan-marshall:tools-integration-ci:ci pr prepare-body \
    --plan-id {plan_id} --for create --slot {unique_slot}
```

⚠ `--plan-id` is declared **on this subcommand** and MUST follow the verb — the mirror of Step 1, and
the reason each invocation here spells its own position rather than inheriting one. Read the `path`
field from the returned TOON.

### Step 3: Write the captured body

```text
Write({path from prepare-body}) with the body captured in Step 1
```

The body is written with the native Write tool, so no multi-line markdown crosses the shell boundary.

### Step 4: Close the current PR

```bash
python3 .plan/execute-script.py plan-marshall:tools-integration-ci:ci pr close \
    --pr-number {pr_number}
```

### Step 5: Open the replacement, pinned to the SAME head branch

```bash
python3 .plan/execute-script.py plan-marshall:tools-integration-ci:ci pr create \
    --plan-id {plan_id} --title "{title from Step 1}" --slot {unique_slot} \
    --base {base_branch} --head {head_branch}
```

⛔ **`--head` MUST pin the same head branch the closed PR used.** Omitted, `pr create` defaults to the
cwd HEAD — which is the wrong branch whenever finalize runs from the main checkout against a
worktree-isolated plan branch, and would open the replacement against a branch nobody reviewed. The
commits are unchanged; only the pull request is new.

Read the new `pr_number` from the return.

### Step 6: Re-bind `pr_number`

```bash
python3 .plan/execute-script.py plan-marshall:manage-references:manage-references set \
    --plan-id {plan_id} --field pr_number --value {new_pr_number}
```

⛔ **The sequence is not complete until this write lands.** Every downstream step — the finding
producer, the comment barrier, the merge gate — resolves the PR through `references.json`, so a
re-opened PR whose number was never re-bound leaves the whole pipeline polling a **closed** PR that
can never go green. This is the step that makes the replacement the plan's PR rather than an orphan.

---

## The widened participation taxonomy

Every review operation on this surface feeds ONE downstream classification: the closed
non-participation taxonomy owned by
[`automatic-review/standards/bot-participation-contract.md`](../../automatic-review/standards/bot-participation-contract.md).
That contract declares the member set, its cardinality, the semantics and the severity rules, and none
of it is restated here — a restated roster or count drifts out of step with the contract while still
reading as authoritative. This section records only which observation on this surface feeds which
member (a member fed only by another surface, such as `declined` from the re-review await, is
therefore absent from the table below).

| Member | Fed by |
|--------|--------|
| `participated` / `participated_but_empty` | `github_pr fetch_findings` → `participated_bots[]` (evidence-typed publish shapes) |
| `participated_stale` | `github_pr fetch_findings` → `stale_participation_bots[]` (publish shape matched, `participation_requires_update` currency test failed) |
| `refused_structural` | `github_pr fetch_findings` → `refused_bots[]` with an observed `refused_causes[]` cause of `size` (the diff is over a per-PR ceiling); the cause decides this member whatever the bot's `rate_limit_class` says. Its stated ceiling arrives alongside in `refused_size_caps[]` |
| `refused_awaitable` / `refused_hard` / `refused_unknown` | `github_pr fetch_findings` → `refused_bots[]`, unioned with `pr wait-for-comments` → `rate_limited_bots[]`, for every refusal whose cause is NOT `size`; the split then comes ONE-TO-ONE from each bot's three-valued registry `rate_limit_class` (`awaitable_window` / `hard_quota` / `unknown`) |
| `in_progress` | `github_pr bot_completion` → the non-terminal check state at the poll bound |
| `not_triggered` | `checks pull-request-runs` → `not_triggered` (PR-wide: no `pull_request`-event run exists at all) |
| `absent` | no observation of any kind — the fail-closed fall-through |

Two of those members are **refinements of `absent` whose remedies are its opposite**, which is why a
consumer must not flatten them back together:

- `participated_stale` — the bot DID publish; the review merely predates this HEAD. Remedy:
  **re-trigger** the review, except for a reviewer declaring `review_complete_after_handling`, whose
  review on record completes it: that review is never re-triggered and the classifier reports it
  `participated` / `participated_but_empty` instead.
- `not_triggered` — nothing ran on account of the PR, so no bot was ever asked. Remedy: **trigger** the
  review at all.

`absent`, by contrast, means a reviewer was asked and did not answer — remedy: **escalate** the
non-participation. A consumer that renders those three — `participated_stale`, `not_triggered`, and
`absent` — alike prescribes escalation in two cases where a trigger was the correct and cheaper answer.

**`refused_structural` refines the REFUSAL branch the same way, and for the same reason.** The other
three refusal members describe a limit that moves, so their remedy set is *wait or accept*; a diff-size
ceiling does not move, and its remedy set is *split, or accept the gap under a recorded merge
authorization*. Flattening it into a temporal member does not merely mislabel it — it offers the
operator a wait that is guaranteed not to work.

**Provider coverage is not uniform, and the gap is explicit.** `stale_participation_bots[]` and the
`not_triggered` observable are both GitHub-only today: `checks pull-request-runs` returns a structured
unsupported error on GitLab (see [api-contract.md](api-contract.md#checks-pull-request-runs) for the
refusal and its rationale), and `gitlab_pr fetch_findings` declares neither `--required-bots` nor
`--optional-bots`, so the whole participation-classification arm is a GitHub capability there. On a
GitLab host the taxonomy is therefore reachable only as far as the provider's own reads allow — a
capability gap surfaced at the point of use, never a silently narrower verdict.
