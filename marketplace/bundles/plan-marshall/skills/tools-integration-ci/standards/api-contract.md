# Tools Integration CI API Contract

Shared TOON output formats and API specifications for all CI operations.

---

## Exit-code convention for every script call

The exit-code contract for every `python3 .plan/execute-script.py` call in this document — of EVERY notation, not only `manage-*` — is stated once in [`tools-script-executor/standards/exit-code-convention.md`](../../tools-script-executor/standards/exit-code-convention.md); it is not restated here.

## Output Format: TOON

All scripts output TOON format for consistency and easy parsing.

**Structure**:
```toon
status: success|incomplete|error
operation: <operation_name>
{operation_specific_fields}

{optional_tables}
```

`incomplete` is emitted only by the paginated read verbs (`org list-repos`, `org search-code`, `repo label list`) when the answer is demonstrably partial; it is never a success with fewer rows. See [`../SKILL.md`](../SKILL.md) § org for its semantics.

---

## Health Operations (ci_health.py)

### detect

Detect CI provider from git remote.

**Command**:
```bash
python3 .plan/execute-script.py plan-marshall:tools-integration-ci:ci_health detect
```

**Success Output**:
```toon
status: success
provider: github|gitlab|unknown
repo_url: https://github.com/org/repo
confidence: high|medium|none
```

**Error Output**:
```toon
status: error
error: Failed to detect provider
context: git remote get-url origin failed
```

---

### verify

Verify CLI tools are installed and authenticated.

**Command**:
```bash
python3 .plan/execute-script.py plan-marshall:tools-integration-ci:ci_health verify [--tool TOOL]
```

**Success Output** (all tools):
```toon
status: success
all_required_available: true

tools[3]{name,installed,authenticated,version}:
git	true	true	2.43.0
gh	true	true	2.45.0
glab	false	false	-
```

**Success Output** (specific tool):
```toon
status: success
tool: gh
installed: true
authenticated: true
version: 2.45.0
```

---

### status

Full health check combining detect and verify.

**Command**:
```bash
python3 .plan/execute-script.py plan-marshall:tools-integration-ci:ci_health status
```

**Success Output**:
```toon
status: success
provider: github
repo_url: https://github.com/org/repo
confidence: high
required_tool: gh
required_tool_ready: true
overall: healthy|degraded|unknown

tools[2]{name,installed,authenticated}:
git	true	true
gh	true	true
```

---

### verify-all

Live verification of CI provider and tools. Returns the current authenticated tools, git presence, provider, and repo URL. Nothing is persisted — tool/auth status is cheap to verify on demand and varies per machine. Provider identity and repo URL are read from `providers[]` in marshal.json.

**Command**:
```bash
python3 .plan/execute-script.py plan-marshall:tools-integration-ci:ci_health verify-all
```

**Success Output**:
```toon
status: success
provider: github
repo_url: https://github.com/org/repo
authenticated_tools[2]:
  - git
  - gh
git_present: true
```

---

## PR Operations (github_ops.py / gitlab_ops.py)

Every PR subcommand returns the standard envelope: success shape (`status: success`, `operation: {op}`, plus the identifiers listed in the "Response fields" column) and error shape (`status: error`, `operation: {op}`, `error: ...`, `context: {cli exit reason}`).

Those four keys describe the error shape of a subcommand that reached the provider and the provider call failed. They are **not** a universal minimum, and the set is **not** closed in either direction — a subcommand may add error-only fields a consumer branching on `status` alone will never see, and a failure raised before the provider call is even attempted may carry a different set entirely. Two shapes are documented in their own named subsections under § "Error Format" below: `pr view` adds `error_cause` on **every** error return, and `plan_not_found` — raised when a body-store verb's `--plan-id` does not resolve, before any provider call — drops `operation` and `context`, carries `message`, `plan_id`, and `plan_dir` in their place, and adds `hint` + `hint_caveat`. Other shapes exist and are not enumerated here. Read the envelope you actually received rather than assuming a fixed field list, and read the relevant subsection before treating a `status: error` from those verbs as self-explanatory.

**Bodies are never passed as arguments.** Every body-bearing verb takes `--plan-id` (plus an optional `--slot`) and reads the body from the scratch file its paired `prepare-body` / `prepare-comment` call allocated. There is no `--body` and no `--body-file` argument on this surface; a plan-less caller passes `--plan-id NO_PLAN`, and one that READS a body also names its own `--slot` on both calls. The shared-store rule behind that requirement is stated once in [`../SKILL.md`](../SKILL.md) § "The `NO_PLAN` sentinel — one plan-less convention for every `--plan-id` verb".

| Subcommand | Required args | Optional flags | Response fields |
|------------|---------------|----------------|-----------------|
| `pr prepare-body` | `--plan-id` | `--for create\|edit`, `--slot` | `path` |
| `pr prepare-comment` | `--plan-id` | `--for reply\|thread-reply`, `--slot` | `path` |
| `pr create` | `--title`, `--plan-id` | `--slot`, `--base` (default: repo default), `--head`, `--draft`, `--label` (repeatable) | `pr_number`, `pr_url` |
| `pr view` | — (uses current branch) | _at most one of_ `--pr-number` _or_ `--head` | **Success**: `pr_number`, `pr_url`, `state`, `title`, `head_branch`, `base_branch`, `is_draft`, `mergeable`, `merge_state`, `review_decision`, `merge_commit_sha`, `body` (emitted last, as a block scalar — see [pr-operations.md](pr-operations.md) § "`body` — the description, whole"). **Error**: `status`, `operation`, `error`, and `error_cause` on every arm; `context` on every arm EXCEPT the pre-provider auth failure, which has no provider output to report — see § "`pr view` and the `error_cause` discriminator" |
| `pr list` | — | `--head {branch}`, `--state open\|closed\|all` (default `open`), `--limit {n}` **(GitHub only, default 100)** | `total`, `state_filter`, `head_filter`, `prs[N]{number,url,title,state,head_branch,base_branch}`, plus `limit` and `truncated` **(GitHub only)** |
| `pr landing-state` **(GitHub only)** | — (uses the routed working tree's checked-out branch) | `--branch {branch}` | `provider`, `branch`, `tip_sha` (`null` when the branch exists nowhere), `pushed`, `pr_count`, `landing_state`, `landing_states` |
| `pr queue-state` **(GitHub only)** | `--pr-number` | — | `pr_number`, `pr_state`, `merge_commit_sha`, `in_queue`, `queue_position`, `queue_entry_state`, `auto_merge_armed`, `merge_group_run{found,run_id,status,conclusion,url}`, `observation` |
| `pr wait-for-queue-settle` **(GitHub only)** | `--pr-number` | `--timeout` (default `DEFAULT_CI_TIMEOUT`), `--interval` (default `DEFAULT_CI_INTERVAL`) | `pr_number`, `timed_out`, `duration_sec`, `polls`, `settle`, `baseline{…}`, `final{…}` — `baseline` and `final` each carry the `pr queue-state` observation fields |
| `pr reply` | `--pr-number`, `--plan-id` | `--slot` | `pr_number` |
| `pr resolve-thread` | `--thread-id` (GitLab also requires `--pr-number`) | — | `thread_id` |
| `pr thread-reply` | `--pr-number`, `--thread-id`, `--plan-id` | `--slot` | `pr_number`, `thread_id` |
| `pr reviews` | `--pr-number` | — | `pr_number`, `review_count`, `reviews[N]{user,state,submitted_at}` |
| `pr comments` | `--pr-number` | `--unresolved-only` | `provider`, `pr_number`, `total`, `unresolved`, `comments[N]{id,author,body,path,line,resolved,created_at}` |
| `pr wait-for-comments` | `--pr-number` | `--timeout` (default 300), `--interval` (default 30) | `pr_number`, `timed_out`, `duration_sec`, `polls`, `baseline_count`, `final_count`, `new_count`, `rate_limited_bots[N]{bot_kind,rate_limit_class,condition,eta,eta_seconds,eta_extracted,written_at,stale,cause,quota_scope,cap,layer,body}`, `movement_matched_bots[N]{bot_kind}`, `detector_answerable`, `unanswerable_reason` |
| `pr update-branch` | _exactly one of_ `--pr-number` _or_ `--head` | — | `pr_number` |

**`pr list` field semantics, and the provider asymmetry.** `total` is the number of rows the listing returned, and it is never read alone: `limit` is the bound it was read at, and `truncated` reports whether the row count REACHED that bound. `truncated: true` means the population could not be enumerated — the listing is a page, and the count is a floor rather than a total — so a consumer deriving a population MUST re-read at a higher `--limit` until `truncated: false` rather than quoting the number it has. Reaching the bound and being exactly that large are indistinguishable from outside, which is why both report `truncated: true`.

`--limit`, `limit` and `truncated` are **GitHub-only**. The flag is registered on the shared `pr list` subparser by the GitHub front-end rather than by `ci_base.build_parser`, so **GitLab argparse-rejects `--limit`** instead of accepting and ignoring it; GitLab's listing stays bounded by `glab`'s own page size and carries no `limit` and no `truncated` field. Treat a GitLab `total` as a page, not a population — the asymmetry is deliberate and is recorded as declared residue rather than silently closed, because an accepted-and-ignored flag would hand GitLab callers a page-bounded count with no evidence beside it.

**`pr landing-state` field semantics.** `landing_state` is exactly one member of `landing_states`, the verb's own declared population (`merged`, `pr_open`, `pushed_no_pr`, `unpushed`) — published on the response so a consumer asserts against the verb's declaration rather than a hand-copied list. The tip is resolved from `refs/heads/{branch}`, then `refs/remotes/origin/{branch}`, then `git ls-remote --heads origin {branch}`; `pr_count` counts the PRs the verdict was drawn from — the PRs whose head IS `tip_sha`, and, when the branch exists in none of those places, the same-repository PRs in the `--head` listing with `tip_sha: null` (a cross-repository PR is skipped there: `--head` matches the head branch NAME alone, so a fork PR can carry it). That is why a stale PR that merged a previous tip on a reused branch name cannot report `merged` while the branch is still resolvable. With no branch left anywhere, nothing unlanded can exist under the name, so the same-repository listing alone decides: a `MERGED` PR reads `merged` (the state a merged change keeps after its refs are cleaned up), an `OPEN` PR beside the missing ref is an inconsistency error — never a verdict — and no MERGED or OPEN PR is an error naming `branch_absent`. `pushed` is `true` / `false` when remote containment was readable and `null` when it was not; a `null` is only ever returned alongside a `merged` / `pr_open` verdict or a branch that exists nowhere, because those rest on the PR listing rather than on git — when the verdict WOULD rest on push evidence that could not be read, the verb returns `status: error` instead. That is the general posture: unreadable evidence produces an error, never a state that could clear the pre-archive gate.

**`pr queue-state` field semantics.** `operation` is `pr_queue_state`. `pr_state` is one of `open` / `merged` / `closed`. `merge_commit_sha` is the landing commit of a merged PR and an explicit `null` otherwise — never an empty string. `in_queue`, `auto_merge_armed` and `merge_group_run.found` are tri-state: `true`, `false`, or the string `indeterminate`. `indeterminate` means the read that would have filled the field failed or could not be completed — for `merge_group_run.found` that includes a run list that filled its read bound without a run for the PR — and it is never reported as `false`. `queue_position` and `queue_entry_state` are `null` unless `in_queue` is `true`; the `merge_group_run` fields `run_id`, `status`, `conclusion` and `url` are `null` unless `found` is `true`. `observation` names each read and what it saw. An `indeterminate` field does not fail the verb: it is returned with `status: success` beside a `pr_state` that was read.

**`pr wait-for-queue-settle` field semantics.** `operation` is `pr_wait_for_queue_settle`. `settle` is exactly one of `merged`, `closed`, `dequeued`, `timeout`. `settle: timeout` holds exactly when `timed_out` is `true`, and that return is `status: success` — the verb has no `status: timeout`. `dequeued` holds only when `final.pr_state` is `open`, `final.in_queue` is `false`, `final.auto_merge_armed` is `false`, and `final.merge_group_run` is `found: true` with `status: completed` and a conclusion other than `success`; an `indeterminate` value on any of those never yields `dequeued`. `baseline` is the observation taken once before polling and `final` the last observation, so a caller diffs the two.

**The `pr_read_failed` error, shared by both verbs.** When the PR itself cannot be read — `pr view` fails, or reports a state outside `open` / `merged` / `closed` — both verbs return:

```toon
status: error
operation: pr_queue_state | pr_wait_for_queue_settle
error: pr_read_failed
pr_number: 123
message: <what the PR read reported>
context: <the provider's detail, or empty>
```

`error` carries the machine-readable code and `message` the human text. On `pr wait-for-queue-settle` a failed BASELINE read returns this without polling; a read that fails during the poll returns it with the `polls` and `duration_sec` reached. It is distinct from an `indeterminate` queue or run read, which is not an error.

### Provider Field Mapping

The PR operations normalize responses from `gh` (JSON) and `glab` (JSON) into the same shape. Mappings:

- **Top-level identifiers**: `pr_number` ← `.number` (GitHub) / `.iid` (GitLab); `pr_url` ← `.url` / `.web_url`; `state` lower-cased ("opened" → "open"); `title`, `head_branch` ← `.headRefName` / `.source_branch`; `base_branch` ← `.baseRefName` / `.target_branch`; `is_draft` ← `.isDraft` / `.draft`; `mergeable` ← `.mergeable` / `.merge_status`; `merge_state` ← `.mergeStateStatus` (GitHub only); `review_decision` ← `.reviewDecision` / `.approved_by` (mapped); `body` ← `.body` / `.description` — the two platforms' different names for the same text, normalised onto one key so the field is present on BOTH providers rather than one.
- **`pr list` CLI differences**: GitHub `gh pr list --head {branch} --state open|closed|all --limit {n} --json number,url,...` — the bound is always passed explicitly, so the listing is never silently capped at `gh`'s own default page size; GitLab `glab mr list --source-branch {branch} --state opened|closed|all --output json`, which passes no page bound and so reports a page-bounded count with no truncation signal.
- **`pr resolve-thread`**: GitHub uses the GraphQL `resolveReviewThread` mutation with a self-contained thread node id (e.g. `PRRT_kwDO...`), so `--pr-number` is ignored; GitLab uses REST `PUT discussions/:id` and requires both `--pr-number` and the discussion id.
- **`pr thread-reply`**: GitHub uses GraphQL `addPullRequestReviewComment` with `inReplyTo` set to the comment node id (the PR node id is fetched internally); GitLab uses REST `POST discussions/:id/notes` and does not require a PR node id.
- **`pr comments` field mapping**: `id` ← `comments.nodes[].id` / `notes[].id`; `author` ← `author.login` / `author.username`; `body` ← `body`; `path` ← `reviewThreads.nodes[].path` / `position.new_path`; `line` ← `reviewThreads.nodes[].line` / `position.new_line`; `resolved` ← `isResolved` / `resolved`.
- **`pr wait-for-comments` field mapping**: the poll counters (`baseline_count` / `final_count` / `new_count`) are provider-agnostic — derived from the `pr comments --unresolved-only` unresolved count. The completion predicate is TWO-ARMED: the count-growth arm above fires for a bot that appends a new comment per review (`participation_requires_update: false`), while a movement arm fires for a bot that re-reviews by EDITING one persistent comment in place (`participation_requires_update: true`), keying on the LATER of that comment's `updated_at` / `created_at` moving strictly past the wait-start. `movement_matched_bots[]` names one `{bot_kind}` record per bot the movement arm matched (empty when none), so a caller can tell WHICH bot's edit ended the wait rather than inferring it — and a `timed_out: false` return with `new_count == 0` is the normal shape for an in-place re-review, not an anomaly. `detector_answerable` / `unanswerable_reason` report whether the await COULD have succeeded at all: `false` means the observable could never move (the bot registry declares no bot kinds, or every registered bot declares an empty `participation_evidence`), which is a structurally different operator signal from a genuine timeout where answerable bots simply stayed silent. The signal is derived from the REGISTRY alone and never from the observed comment set, so a wait that merely starts with no comments on the PR reports `detector_answerable: true`. `rate_limited_bots[]` is additive and bot-agnostic: it carries one `{bot_kind, rate_limit_class, condition, eta, eta_seconds, eta_extracted, written_at, stale, cause, quota_scope, cap, layer, body}` record per REGISTERED reviewer bot whose most recently written comment on the PR is a refusal notice posted in place of a review, and is empty (the default) when no registered bot's most recently written comment is one. The comment most recently written is the one with the latest of `updated_at` and `created_at`, taking the later of the two for each comment: a bot that rewrites an older comment into a refusal leaves its `created_at` unchanged, so a comment is ranked by when its present text was written, not by when it was first posted. A record is not always a rate-limit / service notice: it can be a reply saying nothing new is left to review, and `condition` tells the two apart — `rate_limited` for a limit that was hit, `no_unreviewed_commit` for a bot reporting that every commit on the PR is already reviewed. `condition` is read before every other field, because a `no_unreviewed_commit` record is not a limit and the fields describing one say nothing about it. `eta`, `eta_seconds` and `eta_extracted` state the notice's reset time three ways — as the text the notice stated, as whole seconds, and as the explicit statement of whether one was read at all. `written_at` is the instant the notice was last written, and `stale` says whether the window the notice stated had already elapsed when the notice was read; a stale record is not waited for. `cause` and `cap` are the orthogonal SIZE-vs-QUOTA axis, carried alongside the awaitability axis rather than derived from it — a size refusal and a quota refusal can share one `rate_limit_class`, so the class cannot answer which remedy applies. Both keys are present on EVERY record whatever the cause, so a consumer reads one shape. No bot is named in the detection path — the bot set and each bot's author login are derived from the per-bot registry docs under `automatic-review/standards/{bot_kind}.md`, and the notice itself is recognised by a structural two-part recogniser (a limit-exceeded statement AND a notice shape) paired with that bot's registry `refusal_patterns` — never its `ignore_patterns`, which name routine sections of a successful review.

  The per-field table below scopes to `rate_limited_bots[]` ONLY — it does not describe `movement_matched_bots[]`, whose own single `bot_kind` field names a bot that PARTICIPATED (its comment moved), the opposite of a refusal:

  | `rate_limited_bots[]` field | Meaning |
  |-------|---------|
  | `bot_kind` | Registry key of the refusing bot. |
  | `rate_limit_class` | That bot's registry `rate_limit_class`: `awaitable_window` (a rolling window that reopens on its own — awaiting the reset is productive), `hard_quota` (a budget that does not reopen on a useful timescale — awaiting only burns budget), or `unknown` (no refusal observed for this bot). `unknown` is the FAIL-CLOSED default: a caller MUST NOT await a bot whose refusal shape has never been observed. |
  | `condition` | What the reply reports: `rate_limited` (a limit was hit — the remaining fields say which limit and whether waiting moves it) or `no_unreviewed_commit` (the bot replied that every commit on the PR is already reviewed). Derived from the bot's registry `no_unreviewed_commit_patterns`, a subset overlay on `refusal_patterns`; a refusal matching no declared marker is `rate_limited`, the default. Read it FIRST: a `no_unreviewed_commit` record is not a limit, no window is open, and a caller MUST NOT wait for it whatever `rate_limit_class` says. The same field the `github_re_review` `refusals[]` record carries. |
  | `eta` | The reset time the notice itself stated, extracted via that bot's registry `rate_limit_eta_patterns`, or `""` when the notice stated none. An empty `eta` means *unknown*, never *reopens now*. |
  | `eta_seconds` | That reset time as whole seconds — a stated `38 minutes` is `2280` — or `null` when no reset time could be read. Never `0` for an unread time: zero is a real duration. It is the figure a caller claims the rate window with. |
  | `eta_extracted` | `true` exactly when `eta_seconds` is a number. `false` is the explicit statement that a recognised quota refusal yielded no reset time, so a consumer reads this field rather than inferring it from an empty `eta`. |
  | `written_at` | The instant the notice was last written — the later of the comment's `updated_at` and `created_at` — as a UTC timestamp (`2026-01-01T12:00:00Z`), or `""` when neither could be read. |
  | `stale` | `true` when the window the notice stated had already elapsed when the notice was read: `written_at` plus `eta_seconds` is not later than the time of the read. `false` whenever either figure is missing, so a notice that stated no reset time is never reported stale. A caller MUST NOT wait for a stale record or claim a window on it: there is no open window left. |
  | `cause` | Why the bot declined: `size` (the diff is over a per-PR ceiling — the remedy is a smaller diff, and waiting never helps) or `quota` (a rate/budget limit — the remedy is backoff). Derived from the bot's registry `refusal_size_patterns`, a subset overlay on `refusal_patterns`. This is a SEPARATE axis from `rate_limit_class`, not a restatement of it: one bot can refuse for both causes at one class, so a consumer routing a remedy MUST read `cause`. A refusal matching no declared size marker is `quota`, the default. |
  | `quota_scope` | Which LIMIT a quota refusal names: `account` (a limit counted against the bot's account) or `per_pr` (the default when nothing observed says otherwise). Derived from the bot's registry `refusal_quota_scope_patterns`, a subset overlay on `refusal_patterns`. A third, orthogonal axis: it decides one remedy only — a new PR number resets a per-PR limit and resets nothing on an account-wide one, so an `account` record is escalated to the operator rather than answered by close-and-reopen. The same field the `github_re_review` `refusals[]` record carries. |
  | `cap` | The ceiling the size notice itself stated, extracted via that bot's registry `refusal_size_cap_patterns`, or `""` when it stated none. Read the figure together with `measured_diff_size` where available: the pair is what makes an accepted coverage gap auditable rather than asserted. An empty `cap` means *unknown* and is never defaulted — a figure nobody observed would make the gap look audited when it was not. The two figures are a CORROBORATION, not a ratio: a provider's ceiling may be stated in a different dimension (Sourcery's file count vs a changed-line measure), so read them as an order-of-magnitude comparison at best and never as an equality. |
  | `layer` | The recognition arm that read the notice, from the shared `_github_pr.REFUSAL_LAYERS` vocabulary: `registry_refusal_patterns` (the bot's own declared phrasing matched — reported even when the structural arm also fired) or `structural_fallback` (recognised by notice shape alone). The same field the `github_re_review` `refusals[]` record carries. |
  | `body` | The notice itself, whitespace-collapsed and truncated to one line — the same excerpt the `refusals[]` record carries. Untrusted bot text: a consumer interpolating it into a shell argument owns its quoting. |

  The list is per-bot and class-bearing by design: a single boolean can say neither WHICH bot refused nor whether waiting for it is worth anything, and those answers differ per bot. Detection is best-effort and never alters poll behaviour — a failed post-poll comment fetch leaves the list empty. On GitLab no registered-bot detection runs, so the list is always empty there.

---

## CI Operations (github_ops.py / gitlab_ops.py)

### checks status

Check CI status for a pull request.

**Command**:
```bash
python3 .plan/execute-script.py plan-marshall:tools-integration-ci:ci checks status \
    --pr-number 123
```

**Arguments**:
| Argument | Required | Description |
|----------|----------|-------------|
| `--pr-number` | Yes | PR number |

**Success Output**:
```toon
status: success
operation: ci_status
pr_number: 123
overall_status: pending|success|failure|none
check_count: 3
elapsed_sec: 45

checks[3]{name,status,result,elapsed_sec,url,workflow}:
build	completed	success	120	https://github.com/org/repo/actions/runs/111	CI
test	in_progress	-	45	https://github.com/org/repo/actions/runs/112	CI
lint	completed	failure	30	https://github.com/org/repo/actions/runs/113	Lint
```

**Overall Status Logic**:
- `success`: All checks completed with success
- `failure`: Any check completed with failure
- `pending`: Any check still in progress
- `none`: No checks are configured for the ref at all

Those four values are the CLOSED set — there is no fifth, and `none` is not a synonym for
`success`: a ref nothing tested is a different state from one every check passed, and a
consumer that folds them reports an untested ref as green. The set is not authored here. It
is the returned-literal set of `_derive_overall_status`, which is defined once per provider
(`workflow-integration-github/scripts/_github_checks.py`,
`workflow-integration-gitlab/scripts/gitlab_ops.py`), so the handlers are authoritative and
this list mirrors them. `test/plan-marshall/phase-6-finalize/test_branch_cleanup_merge_queue_routing.py`
derives each handler's literals via `ast` and asserts every documented statement of the set —
this one included — equals them, so a handler change fails the build here rather than
silently invalidating a consumer's branch table. Do not edit this list without changing the
handlers; the guard will reject it.

**Review-bot statuses are reported, not counted.** A registered review bot that publishes a
commit status on the checks surface (CodeRabbit's `CodeRabbit`) is the review gate's concern,
not CI's. A provider that knows the registered review-bot status names sets those rows aside
before it classifies, so `overall_status` is computed over the **CI rows only**, and reports
the set-aside rows in the optional `review_bot_checks[]` field:

```toon
review_bot_checks[1]{name,conclusion,url}:
CodeRabbit	PENDING	https://coderabbit.ai/...
```

| Field | Meaning |
|-------|---------|
| `name` | The status name, a registered bot's `completion_check_name`. |
| `conclusion` | The canonical upper-case conclusion the provider reported, `PENDING` while it has none. |
| `url` | The status link, or `""` when the provider reported none. |

`checks[]` and `check_count` keep listing every row, the review-bot rows included, so nothing
is dropped. On GitHub the field is always present and empty when no registered review-bot
status is on the ref; a provider with no registered review-bot status omits it (GitLab). A
caller that needs to know whether the bot's review finished reads the review gate's
completion signal, never this field.

---

### checks wait

Wait for CI checks to complete.

**Command**:
```bash
timeout 600s python3 .plan/execute-script.py plan-marshall:tools-integration-ci:ci checks wait \
    --pr-number 123 \
    [--timeout 300] \
    [--interval 30]
```

**Arguments**:
| Argument | Required | Description |
|----------|----------|-------------|
| `--pr-number` | Yes | PR number |
| `--timeout` | No | Max wait time in seconds (default: 300) |
| `--interval` | No | Poll interval in seconds (default: 30) |

**Success Output**:
```toon
status: success
operation: ci_wait
pr_number: 123
final_status: success|failure
duration_sec: 95
polls: 4
elapsed_sec: 95

checks[3]{name,status,result,elapsed_sec,url,workflow}:
build	completed	success	120	https://github.com/org/repo/actions/runs/111	CI
test	completed	success	90	https://github.com/org/repo/actions/runs/112	CI
lint	completed	success	30	https://github.com/org/repo/actions/runs/113	Lint
```

**Timeout Output**:
```toon
status: error
operation: ci_wait
error: Timeout waiting for CI
pr_number: 123
duration_sec: 300
last_status: pending

checks[3]{name,status,result,elapsed_sec,url,workflow}:
build	completed	success	120	https://github.com/org/repo/actions/runs/111	CI
test	in_progress	-	300	https://github.com/org/repo/actions/runs/112	CI
lint	completed	success	30	https://github.com/org/repo/actions/runs/113	Lint
```

`final_status` and every wait partition are computed over the **CI rows only**, exactly as
`overall_status` is for `checks status` (see § "checks status" → "Review-bot statuses are
reported, not counted"). A registered review bot's status that is still pending therefore
neither holds the wait open nor produces the timeout envelope, and is reported in the same
optional `review_bot_checks[]` field on both the success and the timeout output.

---

### checks pull-request-runs

Report whether ANY `pull_request`-event workflow run exists for the PR's head branch — the PR-wide
observable behind the `not_triggered` review-participation state. Pure read: it files nothing, waits
for nothing, and mutates nothing.

**Command**:
```bash
python3 .plan/execute-script.py plan-marshall:tools-integration-ci:ci checks pull-request-runs \
    --pr-number 123
```

**Arguments**:
| Argument | Required | Description |
|----------|----------|-------------|
| `--pr-number` | Yes | PR number |

**Provider API shape** — backed by the Actions **runs** collection, not by the checks/statuses surface
the sibling `checks status` / `checks wait` verbs read:

| Aspect | GitHub | GitLab |
|--------|--------|--------|
| PR read | `pr view` (to resolve the head branch) | — |
| Runs read | `gh api --paginate --slurp repos/{owner}/{repo}/actions/runs?branch={head_branch}&per_page=100` | — |
| Predicate | a run whose `event` is `pull_request` exists in the collection | — |
| Availability | supported | **unsupported — explicit refusal** |

`--paginate --slurp` is load-bearing rather than incidental. Without `--slurp`, `gh api --paginate`
emits one JSON document **per page** concatenated into a single stream, which is not valid JSON as a
whole: a parse either raises or — worse — silently decodes only the first document. A PR whose runs
spilled onto page two would then read as zero runs and be misreported as `not_triggered` precisely on
the busy PRs where a review matters most. `--slurp` wraps the pages into one array whose elements each
carry their own `workflow_runs` list, and the handler concatenates them.

**Success Output**:
```toon
status: success
operation: pull_request_runs
provider: github
pr_number: 123
head_branch: feature/example
run_count: 14
pull_request_run_count: 6
has_pull_request_run: true
not_triggered: false
```

| Field | Meaning |
|-------|---------|
| `head_branch` | The PR's head branch, resolved from the PR read; the branch the runs collection is keyed on. |
| `run_count` | Every workflow run recorded for that branch, whatever triggered it. |
| `pull_request_run_count` | The subset whose `event` is `pull_request`. |
| `has_pull_request_run` | The predicate: at least one `pull_request`-event run exists. |
| `not_triggered` | The exact complement of `has_pull_request_run`. Both are carried because callers read the question in both polarities and the participation state's own name is worth stating positively. |

**The predicate is existence only.** No `conclusion` is consulted, so a `pull_request` run that exists
and concluded `skipped` yields `not_triggered: false` — the workflow *was* triggered and declined to do
work, which is a different fact from nothing having run at all. No timestamp is consulted either.
And `mergeable_state` is never read, returned, or branched on: GitHub computes mergeability
asynchronously and reports `UNKNOWN` while it is still computing, so a participation state keyed on it
would depend on *when* the question happened to be asked rather than on what happened.

**Two failure modes fail loud, never into `not_triggered: true`:**

```toon
status: unconfigured
operation: pull_request_runs
provider: github
detail: <gh auth failure reason>
```

An unauthenticated `gh` returns the typed `unconfigured` status — collapsing it into
`not_triggered: true` would report every PR as never having triggered a review. A failed runs fetch
likewise returns the standard error envelope (`operation: pull_request_runs`): "the run list was never
read" and "the run list is empty" are distinct facts, and conflating them would claim the review bots
were never triggered on evidence nobody gathered.

**GitLab returns an explicit refusal**, not silence and not a guessed equivalent:

```toon
status: error
operation: pull_request_runs
error: "unsupported on GitLab: the pull_request-event run observable is GitHub-specific ..."
context: pr_number=123
```

The verb's parser lives in the shared `ci_base.build_parser`, so the token resolves on both providers;
GitLab registers a handler that names the provider-capability gap rather than letting the token surface
as an unrecognised subcommand, which would misattribute the gap as a parser defect. The gap is genuine:
GitLab distinguishes a merge-request pipeline by its `source` (`merge_request_event`) on a different
endpoint, and the detached-vs-branch pipeline distinction does not map one-to-one onto "a
`pull_request`-event run exists". Inferring an equivalent would yield a `not_triggered` verdict from a
signal that does not mean what the caller thinks it means, so `not_triggered` is derivable on GitHub
only until the mapping is deliberately designed.

Both entry points — this abstraction verb and `github_pr pull_request_runs` — call ONE shared handler
(`github_ops.pull_request_runs_result`), so they cannot drift into different answers to the same
question. The consumer-side use is documented in
[`pr-review-operations.md`](pr-review-operations.md) § "The widened participation taxonomy".

---

### checks logs

Read the log of a workflow run / job: the provider's reduced view (the failed steps on GitHub,
the head of the job trace on GitLab), or the whole log regardless of conclusion. Pure read.

**Command**:
```bash
python3 .plan/execute-script.py plan-marshall:tools-integration-ci:ci checks logs \
    --run-id 12345 \
    [--scope failed|full] [--match TEXT] [--job NAME]
```

**Arguments**:
| Argument | Required | Description |
|----------|----------|-------------|
| `--run-id` | Yes | Run id (GitHub) / job id (GitLab) |
| `--scope` | No | `failed` (default) or `full`. A caller that passes no `--scope` gets the provider's reduced view (see **Provider API shape** below). `full` reads the log regardless of the run's conclusion, which is what makes a successful run readable on GitHub |
| `--match` | No | A literal, case-sensitive substring. Only the lines containing it are returned, and their number is reported as `match_count`. The empty string is refused |
| `--job` | No | **GitHub only.** The displayed name of one job of the run (e.g. `review / review` for a job nested in a reusable workflow) |

**Provider API shape**:

| Aspect | GitHub | GitLab |
|--------|--------|--------|
| `--scope failed` | `gh run view {run_id} --log-failed`, then the generic error-context filter | `glab ci trace {run_id}`, truncated to the head window |
| `--scope full` | `gh run view {run_id} --log` — every job of the run; no error-context filter | `glab ci trace {run_id}`, whole and untruncated |
| `--job NAME` | resolved to a job id via `gh run view {run_id} --json jobs`, then `gh run view --job {job_id}` with the scope's log flag | **rejected** — `--run-id` already addresses one job |
| `--match` | applied to the whole fetched log | applied to the whole fetched trace |

GitLab honours both scopes rather than refusing one: `glab ci trace` returns the full trace of
the addressed job regardless of its conclusion.

**Success Output**:
```toon
status: success
operation: ci_logs
run_id: 12345
scope: full
job: review / review
match_count: 1
log_lines: 1
content: [log output, newlines escaped]
```

| Field | Present | Meaning |
|-------|---------|---------|
| `scope` | always | The scope that was read — `failed` or `full`. |
| `job` | only with `--job` | The job name that was selected. |
| `match_count` | only with `--match` | The number of lines of the fetched log containing the literal. Absent when no match was requested — never `0` in that case. |
| `log_lines` | always | The number of lines in `content`. Equals `match_count` when `--match` was given. |
| `total_log_lines` | only when the failed-scope view left lines out | The number of lines in the fetched log. Its presence means `content` is a reduced view: the failure may sit in a part not shown, so read it with `--scope full` or `--match`. |
| `content` | always | The selected lines, joined with escaped newlines. |

**`--match` selects from the whole fetched log.** The scope decides which log is fetched;
`--match` decides which of its lines are returned. The failed scope's own reduction — the
error-context filter on GitHub, the head-window truncation on GitLab — is therefore not applied
when `--match` is given, so `match_count` is a property of the log and never of a heuristic.

**Zero match is a success; a failed fetch is an error.** These are distinct facts and are never
collapsed:

```toon
status: success
operation: ci_logs
run_id: 12345
scope: full
match_count: 0
log_lines: 0
content: ""
```

The log was fetched and holds no line with the literal. Whereas a log that could not be fetched —
a run still in progress, an unknown run id, a provider failure — returns the standard error
envelope carrying the provider CLI's stderr in `context`, and establishes nothing about the log's
content:

```toon
status: error
operation: ci_logs
error: Failed to get logs for run 12345
context: <provider stderr>
```

**`job_not_found`** — `--job` named no job of the run. The envelope lists the names the run does
have, so the selector can be corrected without a second call:

```toon
status: error
operation: ci_logs
error: job_not_found
run_id: 12345
job: review
available_jobs[2]:
- build
- review / review
```

---

## CI Failure Log Download & Filtering

When one or more CI checks complete with `result: failure`, the `checks status` and `checks wait` operations augment each failing entry with the on-disk paths of its downloaded raw log and its filtered error-extraction variant. The raw download and the parse/filter pass are two distinct provider operations; both persist under the plan-scoped artifact tree so retrospectives and triage can read the logs offline.

### Download operation

Downloads the raw failing-job log for a single workflow run, keyed by `run_id`.

| Aspect | GitHub | GitLab |
|--------|--------|--------|
| CLI invocation | `gh run view {run_id} --log-failed` | `glab ci trace {run_id}` |
| Source | Failed-job log lines for the run | Job trace for the run |

The downloaded raw log is written to `{plan-root}/.plan/local/plans/{plan_id}/artifacts/ci-runs/{run_id}/{slug}.log`, where `{slug}` is the failing check's name slugified (lowercased, non-alphanumeric runs collapsed to `-`, e.g. check `verify / verify` → slug `verify-verify`). The absolute path is surfaced as the per-entry `log_file` field, expressed relative to the `.plan` directory — the anchor `manage-ci-artifacts` uses: `local/plans/{plan_id}/artifacts/ci-runs/{run_id}/{slug}.log`.

### Parse/filter operation

Reads the raw `{slug}.log` and produces a filtered error-extraction variant containing only the error-relevant lines plus surrounding context. The output is written beside it as `{slug}.filtered.log` and surfaced as the per-entry `filtered_log_file` field, on the same `.plan`-relative anchor.

The line-selection strategy is governed by the `--error-style` selector:

| `--error-style` | Selection heuristic |
|-----------------|---------------------|
| `maven` | Lines matching Maven failure markers (`[ERROR]`, `BUILD FAILURE`, `Tests run:` with `Failures`/`Errors` > 0, `<<< FAILURE!`, `<<< ERROR!`) plus N context lines. |
| `gradle` | Lines matching Gradle failure markers (`FAILED`, `> Task ... FAILED`, `BUILD FAILED`, `What went wrong:`, stacktrace `Caused by:`) plus N context lines. |
| `npm` | Lines matching npm/node failure markers (`npm ERR!`, `FAIL `, `✕`, `AssertionError`, `Error:`) plus N context lines. |
| `generic` | **Default.** Lines matching the generic heuristic regex `ERROR|FAIL|Exception|Traceback` (case-insensitive) plus N context lines. Used when no style is given or the failing job's build system is unknown. |

`N` is the symmetric before/after context-line count (implementation default applies when unspecified). When the heuristic matches no lines, the filtered file contains the raw log's trailing N lines as a fallback so triage always has content to read.

### Transport shape: per-entry, NOT scalar top-level

`log_file` and `filtered_log_file` are fields of each individual `failing_checks[]` entry — they are **never** scalar top-level keys. A single run can fail multiple checks, each with its own distinctly-slugged raw and filtered file. The failing-checks table is emitted in addition to (not instead of) the existing `checks[]` table; `failing_checks[]` is the subset of `checks[]` whose `result` is `failure`, enriched with the two file paths.

When either path stays empty, the same entry carries `log_unavailable_reason` naming why: `no_plan_id` (no plan directory to persist under), `no_run_id` (the entry names no run), `persist_unavailable` (the persistence layer could not be loaded), `log_fetch_failed` (the download returned nothing), `persist_failed` (the persist call refused), `log_path_missing` (persist succeeded but reported no path for this slug), or `enrich_failed` (the enrichment raised). The reason is present only when a pointer is empty, so an empty `log_file` is never mistaken for a log the triager did not need.

Naming scheme, per failing check, under the run's artifact directory (paths shown relative to `.plan`):

```text
local/plans/{plan_id}/artifacts/ci-runs/{run_id}/{slug}.log           # raw downloaded log         → log_file
local/plans/{plan_id}/artifacts/ci-runs/{run_id}/{slug}.filtered.log  # filtered error extraction  → filtered_log_file
```

The `{run_id}` is the run of the CHECK that failed, not the run-level id of the first check, so two failing runs at one head accumulate under two directories.

### Worked example: `checks status` with two failing checks

```toon
status: success
operation: ci_status
pr_number: 123
overall_status: failure
check_count: 3
elapsed_sec: 210

checks[3]{name,status,result,elapsed_sec,url,workflow}:
build	completed	success	120	https://github.com/org/repo/actions/runs/111	CI
verify / verify	completed	failure	180	https://github.com/org/repo/actions/runs/112	CI
lint	completed	failure	40	https://github.com/org/repo/actions/runs/113	Lint

failing_checks[2]{name,run_id,error_style,log_file,filtered_log_file}:
verify / verify	112	generic	local/plans/my-plan/artifacts/ci-runs/112/verify-verify.log	local/plans/my-plan/artifacts/ci-runs/112/verify-verify.filtered.log
lint	113	generic	local/plans/my-plan/artifacts/ci-runs/113/lint.log	local/plans/my-plan/artifacts/ci-runs/113/lint.filtered.log
```

### Worked example: `checks status` where a log could not be persisted

```toon
failing_checks[1]{name,run_id,error_style,log_file,filtered_log_file,log_unavailable_reason}:
lint	113	generic			log_fetch_failed
```

### Worked example: `checks wait` with two failing checks

```toon
status: success
operation: ci_wait
pr_number: 123
final_status: failure
duration_sec: 210
polls: 7
elapsed_sec: 210

checks[3]{name,status,result,elapsed_sec,url,workflow}:
build	completed	success	120	https://github.com/org/repo/actions/runs/111	CI
verify / verify	completed	failure	180	https://github.com/org/repo/actions/runs/112	CI
lint	completed	failure	40	https://github.com/org/repo/actions/runs/113	Lint

failing_checks[2]{name,run_id,error_style,log_file,filtered_log_file}:
verify / verify	112	generic	local/plans/my-plan/artifacts/ci-runs/112/verify-verify.log	local/plans/my-plan/artifacts/ci-runs/112/verify-verify.filtered.log
lint	113	generic	local/plans/my-plan/artifacts/ci-runs/113/lint.log	local/plans/my-plan/artifacts/ci-runs/113/lint.filtered.log
```

In both examples the two failing checks (`verify / verify` and `lint`) carry distinctly-slugged raw and filtered files under their respective `{run_id}` directories, demonstrating the multi-failure transport: one `failing_checks[]` row per failure, each with its own `log_file` and `filtered_log_file`.

---

## Issue Operations (github_ops.py / gitlab_ops.py)

### issue create

Create an issue. The body is supplied via the prepared-body / slot mechanism:
`issue prepare-body` allocates a script-owned scratch path, the caller writes the
markdown body to it with the native Write tool, then `issue create` consumes the
prepared file. No multi-line markdown crosses the shell boundary.

**Command**:
```bash
python3 .plan/execute-script.py plan-marshall:tools-integration-ci:ci issue prepare-body \
    --plan-id PLAN_ID --slot SLOT
# Write the issue body markdown to the returned path, then:
python3 .plan/execute-script.py plan-marshall:tools-integration-ci:ci issue create \
    --title "Bug: feature X not working" \
    --plan-id PLAN_ID \
    --slot SLOT \
    [--labels "bug,priority:high"]
```

**Arguments**:
| Argument | Required | Description |
|----------|----------|-------------|
| `--title` | Yes | Issue title |
| `--plan-id` | Yes | Plan identifier; binds the prepared-body scratch path. `NO_PLAN` routes a genuinely plan-less caller through the shared plan-less body store |
| `--slot` | No | Prepared-body slot selector (must match the `prepare-body` call) |
| `--labels` | No | Comma-separated labels |

**Success Output**:
```toon
status: success
operation: issue_create
issue_number: 789
issue_url: https://github.com/org/repo/issues/789
```

---

### issue view

View issue details.

**Command**:
```bash
python3 .plan/execute-script.py plan-marshall:tools-integration-ci:ci issue view \
    --issue 123
```

**Arguments**:
| Argument | Required | Description |
|----------|----------|-------------|
| `--issue` | Yes | Issue number or URL |

**Success Output**:
```toon
status: success
operation: issue_view
issue_number: 123
issue_url: https://github.com/org/repo/issues/123
title: Bug in authentication flow
body: |
  ## Steps to reproduce

  When users try to login...

  status: blocked
author: username
state: open
created_at: 2025-01-15T10:30:00Z
updated_at: 2025-01-18T14:20:00Z

labels[2]:
- bug
- priority:high

assignees[1]:
- alice
```

**`body` is a TOON block scalar** (`body: |` with the text indented beneath it), on both providers, exactly as `pr view`'s `body` is — see [pr-operations.md](pr-operations.md) § "`body` — the description, whole, and how it crosses the boundary" for the transport, the verbatim-and-whole guarantee, and the empty-description form, none of which are restated here.

An issue body is untrusted external content, which is what makes the marking load-bearing rather than cosmetic: emitted as a quoted scalar, its second and later lines would land at column zero and parse as **sibling keys**, so the `status: blocked` line in the example above would not merely be lost — it would overwrite the envelope's own `status`. Read the indented block, not the first line, and note that `body` sits **mid-payload** here (`author`, `state`, the timestamps and the `labels[]` / `assignees[]` tables all follow it): those keys resume at column zero, which is precisely where the block ends.

**Field Mapping (GitHub vs GitLab)**:
| Field | GitHub | GitLab |
|-------|--------|--------|
| `issue_number` | `.number` | `.iid` |
| `issue_url` | `.url` | `.web_url` |
| `body` | `.body` | `.description` — normalised onto the one key and block-scalar-marked on both |
| `author` | `.author.login` | `.author.username` |
| `state` | `.state` (lowercase) | `.state` ("opened"→"open") |
| `labels[]` | `.labels[].name` | `.labels[]` (direct strings) |
| `assignees[]` | `.assignees[].login` | `.assignees[].username` |
| `milestone` | `.milestone.title` | `.milestone.title` |

---

### State-Transition Operations (summary)

The following subcommands all return the standard success shape (`status: success`, `operation: {op}`, plus a key identifier such as `pr_number`, `issue_number`, or `run_id`) and the standard error shape (`status: error`, `operation: {op}`, `error: ...`, `context: {underlying-cli-exit-reason}`). They accept only the listed required arguments and the optional flags noted inline.

**Merge-shaped rows are corroborated.** `pr merge`, `pr auto-merge`, `pr safe-merge`, and `pr merge-queue` never derive their success claim (`merged` / `disposition` / `enqueued`) from the CLI exit code — each establishes it from a read of provider state, and each fails closed (for `enqueued`, an unobservable membership is `indeterminate`, never `true`). The normative statement lives once in [`pr-operations.md`](pr-operations.md) § "The corroborate-not-report contract"; the rows below record only the resulting fields.

| Subcommand | Required args | Optional flags | Notes |
|------------|---------------|----------------|-------|
| `pr merge` | _exactly one of_ `--pr-number` _or_ `--head` | `--strategy merge\|squash\|rebase` (default `merge`), `--delete-branch` | Success adds `strategy`, `merged: true`, `merge_corroboration`. Refuses (`status: error`) when the platform requires the queue/train. |
| `pr auto-merge` | _exactly one of_ `--pr-number` _or_ `--head` | `--strategy` | Schedules the merge without waiting; success adds `disposition` (`enabled`\|`enqueued`) and `disposition_detail`, plus `base_branch` on GitHub, plus — on the `enqueued` disposition only, both providers — an advisory `routing_note` (`documented_route`, `expected_branch`, `dispatched_verb`) disclosing that a queued target was reached through this verb rather than through the routing table's `ci pr merge-queue`. There is no `enabled` key: which of the two dispositions the platform performed is not derivable from the exit code, so the verb reports the probed disposition instead. See [`pr-operations.md`](pr-operations.md) § "`routing_note` — present only on `enqueued`". |
| `pr safe-merge` | _exactly one of_ `--pr-number` _or_ `--head` | `--strategy merge\|squash\|rebase` (default `merge`), `--delete-branch`, `--admin-merge-on-stuck-state` (GitHub-only), `--poll-timeout`, `--poll-interval` | Polls readiness then merges. Success adds `strategy`, `merge_path` (`polled_clean`\|`admin_fallback`), `polls`, `duration_sec`, `merged: true`, `merge_corroboration`. Refuses like `pr merge` when the platform requires the queue/train. The `--admin` stuck-state fallback is GitHub-only, gated by `--admin-merge-on-stuck-state` + provably-met ruleset; ignored on GitLab. |
| `pr update-branch` | _exactly one of_ `--pr-number` _or_ `--head` | — | Updates PR branch with base branch (GitHub REST API). |
| `pr close --pr-number N` | `--pr-number` | — | Closes without merging. |
| `pr ready --pr-number N` | `--pr-number` | — | Marks a draft as ready for review. |
| `pr edit --pr-number N` | `--pr-number`, `--plan-id` | `--title`, `--slot` | Edits title and/or body; the body comes from the `pr prepare-body --for edit` scratch file. At least one of `--title` or a prepared body must be supplied. |
| `pr merge-queue` | _exactly one of_ `--pr-number` _or_ `--head` | — | Enqueues into the platform merge queue / merge train. `enqueued` is `true` only when the PR's own queue membership was observed, and otherwise the string `indeterminate` — never `true` on an accepted call alone. The fields are provider-scoped: GitHub adds `base_branch`, `queue_precondition` (its pre-enqueue base-branch probe verdict — the pre-condition, not the membership evidence), `enqueue_observation` (names the post-enqueue `mergeQueue.entries` read — and, when that list does not carry the PR, the PR's own `pullRequest` state read — and what they saw), and — on `indeterminate` only — `enqueue_unobserved_reason` (`membership_read_failed` \| `entries_incomplete` \| `auto_merge_armed_awaiting_checks` \| `pr_not_listed`); `status` stays `success` on `indeterminate` because the enqueue call itself was accepted. GitLab adds `merge_train_car_id` (the created train car, empty when the response carries no id), reports `enqueued: true` on the train endpoint's success, and never returns `indeterminate`. A target with no configured queue/train returns `status: error` on **both** providers rather than enqueuing. `enqueued: true` means the PR is in the queue — it is not a merge. Takes no `--strategy` / `--delete-branch`. |
| `checks rerun --run-id ID` | `--run-id` | — | Re-runs a failed workflow. |
| `checks logs --run-id ID` | `--run-id` | `--scope failed\|full` (default `failed`), `--match TEXT`, `--job NAME` (GitHub-only) | Success adds `scope`, `log_lines` and `content`, plus `job` when `--job` was given and `match_count` when `--match` was given. Full contract: § "`checks logs`". |
| `issue close --issue N` | `--issue` | — | Closes the issue. |

---

## Exit Codes

⛔ **An exit code alone never establishes the outcome of a `ci` call.** `ci_base.output_error`
prints `status: error` and returns `EXIT_SUCCESS` **by design**, and both provider `main()`
functions end `dispatch → print → return 0` without branching on the payload's status. A reader
who maps `0` to success accepts a failed call as a usable value — which is precisely the defect
the canonical convention exists to prevent.

| Code | What it establishes | Output stream | Disposition |
|------|---------------------|---------------|-------------|
| 0 | **Nothing on its own.** The process ran to completion; whether the *operation* succeeded is carried only by the payload's `status`. | stdout | Read `status` FIRST. `status: success` → the value is usable. Any other status, or no parseable status at all → NOT usable; STOP and preserve the stdout error envelope verbatim. |
| non-zero | The process itself failed. | stderr | STOP and return an error TOON carrying stderr verbatim. Includes `argparse_rejection` (exit 2). |

The full disposition, including envelope preservation and the unparseable-stdout sub-path, is
stated once in
[`tools-script-executor/standards/exit-code-convention.md`](../../tools-script-executor/standards/exit-code-convention.md)
and is not restated here.

---

## Error Format

All errors follow the same TOON structure:

```toon
status: error
operation: <operation_name>
error: <error_message>
context: <additional_context>
```

**Common Error Types**:

| Error | Context |
|-------|---------|
| Authentication failed | CLI auth status returned non-zero |
| Tool not installed | which <tool> returned non-zero |
| Network error | Connection timed out |
| Invalid PR number | PR 999 not found |
| Permission denied | No write access to repository |
| `plan_not_found` | The `--plan-id` on a body-store verb does not resolve to an initialized plan. Carries `hint` + `hint_caveat` — see below |

### `pr view` and the `error_cause` discriminator

`pr view` returns ONE error envelope for materially different causes, and its human
`error` message is hard-coded to the no-PR wording (`No PR found for current branch`
/ `No MR found for current branch`) on the provider-call arm. A consumer reading
"not success" as "no PR exists" therefore treats an auth failure or a transient
provider failure as an **absent PR**.

`error_cause` is the machine-readable discriminator that makes the causes
distinguishable. **Every** error return from `pr view` carries it, on **both**
providers:

```toon
status: error
operation: pr_view
error: No PR found for current branch
error_cause: provider_call_failed
context: <provider stderr>
```

| `error_cause` | Meaning | Carries `context`? | Safe to conclude "no PR exists"? |
|---------------|---------|--------------------|----------------------------------|
| `no_pr_found` | The provider POSITIVELY reported that this branch has no PR/MR — matched against `gh` / `glab`'s own "no pull/merge requests found" signature. | Yes — the provider's stderr | **Yes** — this is the one cause that answers the question "no". |
| `auth_failed` | The provider auth check failed before the call was made. | **No — ABSENT** | No |
| `provider_call_failed` | The provider call exited non-zero for a reason that is not a recognised no-PR signature — a network error, a permission error, a rate limit, an empty stderr. | Yes — the provider's stderr | No |
| `malformed_response` | The call succeeded but its output could not be parsed. | Yes — the leading slice of the unparsable stdout | No |

**`error_cause` is on every arm; `context` is not.** `view_pr_data` has three error
returns on each provider, and they do not carry the same fields. The auth arm returns
*before* the provider call is attempted, so there is no provider output to report and it
carries exactly `status`, `operation`, `error`, `error_cause` — no `context`. The other two
arms (non-zero provider call, unparsable output) carry `context` as well. A consumer that
reads `context` unconditionally on a `pr view` error finds nothing on the auth arm, and
prose that names `context` as *the* place the cause lives is wrong there. Read the envelope
you actually received rather than a fixed field list. The auth arm:

```toon
status: error
operation: pr_view
error: <provider auth failure reason>
error_cause: auth_failed
```

The classification **fails closed**: only a positively-matched no-PR signature
resolves to `no_pr_found`; anything unrecognised resolves to
`provider_call_failed`. An unreadable failure must leave the question unanswered
rather than answer it in the direction that acts.

**Reading the field is not optional for a consumer that acts on absence.** Every
cause other than `no_pr_found` — and an **absent** `error_cause`, which is not
evidence of absence either — leaves *does a PR exist?* UNANSWERED, which is not the
same as answered "no". Acting on the unanswered case is precisely how a transient
failure on a branch that already has an open PR opens a **duplicate**; see
[`phase-6-finalize/workflow/create-pr.md`](../../phase-6-finalize/workflow/create-pr.md)
§ "Check if PR already exists" for the consuming branch logic.

The field is **additive**: the `error` message, the `status` value, and every exit
code are unchanged, so no existing consumer's behaviour moves until it opts in by
reading the field. The vocabulary is single-sourced as `ci_base.PR_VIEW_CAUSES`,
and `ci_base.PR_VIEW_CAUSE_SAFE_TO_CREATE` names the one member a caller may act on.

### `plan_not_found` and the sentinel hint

A body-store verb whose `--plan-id` does not resolve returns the `plan_not_found`
envelope. It is the only error on this surface that carries advice, and it carries
the advice in **two** fields that must be read together:

```toon
status: error
error: plan_not_found
message: "plan 'typoed-id' not found: no status.json (expected at ...)"
plan_id: typoed-id
plan_dir: <resolved path>
hint: "Genuinely plan-less callers pass --plan-id NO_PLAN to route through the shared plan-less sentinel."
hint_caveat: "NO_PLAN is correct ONLY for callers that have no plan at all. If this id was meant to name a real plan, correct the id — do NOT substitute the sentinel."
```

The `hint` is correct **only** for a genuinely plan-less caller; `hint_caveat` states
the condition. Acting on the hint without checking the caveat turns every mistyped
plan id into a silent write against the shared sentinel directory, which is why the
two fields ship together and why a consumer must never surface one without the other.

---

## Provider Storage

CI provider identity and repo URL are stored in `marshal.json` under the `providers[]` array (see manage-config data-model). Tool authentication status is not persisted — use `ci_health verify-all` for a live check.
