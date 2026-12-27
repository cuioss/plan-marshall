---
lane:
  class: core
  cost_size: M
name: default:create-pr
description: Create pull request
order: 20
mutates_source: false
records_facts:
  - pr_number
default_on: true
presets:
  - standard
  - full
implements:
  - plan-marshall:extension-api/standards/ext-point-execution-context-workflow
  - plan-marshall:extension-api/standards/ext-point-finalize-step
---

# Create PR

Pure executor for the `create-pr` finalize step. Creates a pull request for the feature branch.

## Exit-code convention for every script call

The exit-code contract for every `python3 .plan/execute-script.py` call in this document — of EVERY notation, not only `manage-*` — is stated once in [`tools-script-executor/standards/exit-code-convention.md`](../../tools-script-executor/standards/exit-code-convention.md); it is not restated here.

## Free text in command arguments

The command templates below that pass on free text — the PR title, a renderer's reason, a PR URL — quote it the way [§ "Shell-safe free text in command templates"](functional-review.md#shell-safe-free-text-in-command-templates) of `functional-review.md` states. The rule is stated there and not repeated here.

## Activation

This document carries NO step-activation logic. Activation is controlled by the dispatcher in `phase-6-finalize/SKILL.md` Step 3 and is driven solely by presence of `create-pr` in `manifest.phase_6.steps`. When the dispatcher runs this step, the document executes top to bottom — there is no skip-conditional branching at this layer.

## Inputs

- Branch has been pushed (handled by `push` earlier in the manifest list)
- `{worktree_path}` has been resolved at finalize entry (see SKILL.md Step 0). All `ci` script invocations below MUST identify the worktree via either `--plan-id {plan_id}` (preferred — auto-resolves through `manage-status get-worktree-path`) or `--project-dir {worktree_path}` (escape hatch / explicit override). The two flags are mutually exclusive. Examples below use the literal `--project-dir {worktree_path}` form; substitute `--plan-id {plan_id}` to use auto-resolution.

## Execution

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  work --plan-id {plan_id} --level INFO --message "[SKILL] (plan-marshall:phase-6-finalize) Loading plan-marshall:tools-integration-ci"
```

```text
Skill: plan-marshall:tools-integration-ci
```

### Resolve branch context

Read the plan's branch and base-branch from `references.json`. This step grounds the `{base_branch}` placeholder used in every subsequent git diff and `ci pr create` call — do NOT improvise a branch-context read from any other source.

```bash
python3 .plan/execute-script.py plan-marshall:manage-references:manage-references get-context \
  --plan-id {plan_id}
```

Parse the returned TOON and bind:

- `{branch}` ← `branch` field (the feature branch, e.g. `feature/{plan_id}`)
- `{base_branch}` ← `base_branch` field (e.g. `main`)

Both fields are required. If `status: error` is returned, STOP and return an error TOON — the plan has no references context and the PR cannot be created.

### Check if PR already exists

```bash
python3 .plan/execute-script.py plan-marshall:tools-integration-ci:ci --project-dir {worktree_path} pr view
```

Inspect the returned TOON — branch on BOTH `status` AND `state` (an open PR is reusable; a merged/closed one is not):

- `status: success` AND `state == open` AND `pr_number` non-empty → an open PR already exists for this branch. Skip creation; reuse the returned `pr_number` for the automated review step. **Still run § "Persist the PR number" with the reused `pr_number` before Mark Step Complete → Branch B** — skipping creation does not skip the persist. The PR-landing footprint tier keys on `references.pr_number`, so a reused-PR run that never writes it leaves that tier with nothing to resolve and the plan's post-merge footprint reports unmeasurable. A `status: success` return whose `pr_number` is absent or empty satisfies no branch here: STOP with an error TOON rather than reusing an unnamed PR.
- `status: success` AND `state ∈ {merged, closed}` → the returned PR is a **stale association**, not a reusable PR. This happens when the branch name is reused across runs (a deterministic `feature/{plan_id}` whose prior run already merged): `gh pr view <branch>` returns the most-recent PR for the branch name regardless of state when no open PR exists, so a merged/closed PR resolves here. The current branch's new commits need their own PR — do NOT reuse it. Proceed to create a fresh PR (Mark Step Complete → Branch A). Recipe plan_ids carry a `{yyyy-mm-dd-hh}` suffix (see `phase-1-init/SKILL.md` Step 2 "From recipe") precisely to avoid this branch-name reuse, but this state guard is the structural backstop if a collision ever occurs by another path.
- `status: error` → the read did **not** establish that no PR exists. Branch on `error_cause`, the machine-readable discriminator the `pr view` error envelope carries; a bare `status: error` is NOT a no-PR signal, because that one envelope collapses three materially different causes and its human `error` message is hard-coded to the no-PR wording on the provider-call arm:
  - **`error_cause: no_pr_found`** → the provider positively reported that this branch has no PR. Proceed to create one (Branch A). This is the **documented step-level exception** to the § "Exit-code convention for every script call" middle clause: this ONE cause is `pr view`'s genuine "no PR found" signal, so it is read rather than escalated. The exception is scoped to this cause on this call and to nothing else in this document.
  - **`error_cause: auth_failed` / `provider_call_failed` / `malformed_response`** → the question *does a PR exist?* is **UNANSWERED**, which is not the same as answered "no". STOP and return an error TOON per the middle clause, preserving the stdout error envelope as emitted — **every field it carries**, copied whole rather than against a fixed field list. Where the cause is stated differs per arm, which is why the envelope is copied whole rather than mined for one field: on `provider_call_failed` and `malformed_response` the `error` field is the hard-coded no-PR wording and the actual failure is stated in `context` (the provider's stderr, and the unparsable stdout slice, respectively), while on the pre-provider `auth_failed` arm `error` carries the **provider-specific** auth failure reason and `context` is **ABSENT** — that arm returns before the provider call, so it has no provider output to report. Copying the envelope whole is what makes the instruction true on all three arms; enumerating fields would name a `context` the auth arm does not carry and would report the auth arm's real cause as the no-PR wording. See [`tools-integration-ci/standards/api-contract.md`](../../tools-integration-ci/standards/api-contract.md) § "`pr view` and the `error_cause` discriminator" for the per-arm field sets. Do NOT create: a transient failure on a branch that already has an open PR is exactly how this step opens a **duplicate** PR, and that failure and a genuine absence previously shared one envelope.
  - **`error_cause` absent** → treat as UNANSWERED and STOP, exactly as above. A missing discriminator is not evidence of absence, so it must never fall through to creation.

### Generate PR body

Read the clarified request to ground the body description (the `clarified_request` section falls back to `original_input` automatically when no clarification round ran):

```bash
python3 .plan/execute-script.py plan-marshall:manage-plan-documents:manage-plan-documents request read \
  --plan-id {plan_id} --section clarified_request
```

Use the path-allocate pattern: the script allocates the scratch path, the main
context writes the body with the Write tool, and `pr create` consumes the file.
No multi-line markdown crosses the shell boundary.

#### Step 1: Resolve the changed-file set

Before drafting any body content, ground the body against the actual diff so
file references cannot be fabricated. The diff is a local operation and is
resolved with `git` directly (the `tools-integration-ci` abstraction covers
provider-side operations such as PR creation, reviews, and threads — local
working-tree diffs are out of its scope):

```bash
git -C {worktree_path} fetch origin {base_branch}
```

```bash
git -C {worktree_path} diff --name-only origin/{base_branch}...HEAD
```

Read the returned file list as `{changed_files}`. This is the authoritative
diff scope for the body. Use `origin/{base_branch}...HEAD` (three dots) so
the comparison runs against the merge base — the same file set GitHub /
GitLab will show on the PR — rather than including unrelated changes that
have landed on `{base_branch}` since the feature branch diverged.

#### Step 2: Allocate the scratch body path

```bash
python3 .plan/execute-script.py plan-marshall:tools-integration-ci:ci --project-dir {worktree_path} pr prepare-body \
  --plan-id {plan_id}
```

Read the `path` field from the returned TOON — it is the canonical scratch
location bound to this plan. Do not invent a path of your own.

#### Step 3: Write the PR body

```text
Write({path from prepare-body}) with PR body markdown content
```

Use `templates/pr-template.md` as the format. Include issue link from references
(`Closes #{issue}` if `issue_url` was set).

**Full-body contract — no footer, single Intent, no comment.** The rendered
body carries exactly the template's sections and nothing else:

- **No footer.** No `Generated by` trailer, no attribution line after the last
  section. The template carries none and none is appended.
- **Single Intent, at the template position.** The template carries exactly
  one `## Intent` heading at its position. Step 3.4's renderer fills that
  slot in place and never appends a second section; when it omits the
  section it strips the heading so no empty heading remains.
- **No instruction comment.** No `<!-- -->` authoring note survives into the
  body. The template carries none; do not hand-write one.

**File-reference constraint**: Every file path mentioned in the PR body MUST
belong to `{changed_files}` from Step 1. Fabricating file references that are
not in the resolved diff scope is a workflow violation — it undermines the
reviewer trust model that the rest of the finalize pipeline is built on. If a
template section calls for a file that is not in `{changed_files}`, omit the
section rather than invent a reference.

#### Step 3.4: Compose the Intent section

Automated reviewers judge the diff on generic correctness plus this repo's `CLAUDE.md` rules. None of
them knows **what the change was supposed to do** — and implementation-vs-intent divergence
(doc-contract drift, vacuous guards, a predicate that does not do what the outline specified) is this
project's most recurring defect archetype. The PR description is the only channel that reaches every
reviewer, so the plan's intent goes there.

**Distil, do not paste.** Write a short statement covering exactly three things:

1. **The problem** — what was wrong, in the reviewer's terms.
2. **The chosen approach** — the shape of the fix and why that shape.
3. **Explicit non-goals** — what this change deliberately does NOT do, so a reviewer does not report
   a scoped-out concern as a gap.

**OMIT the deliverable list and the task breakdown.** Both are already visible in the diff and the
commit series; restating them spends the budget on what the reviewer can already see, at the cost of
the intent they cannot.

Write the distillation to a scratch draft path with the `Write` tool, then invoke the renderer:

```bash
python3 .plan/execute-script.py plan-marshall:phase-6-finalize:pr_intent_section render \
  --plan-id {plan_id} --draft-path {draft_path} --body-path {path from prepare-body}
```

**You MUST NOT count characters, measure the draft against a budget, or truncate the draft
yourself.** The character budget and its truncation are owned by the script, deterministically —
that is what makes the outcome reproducible and keeps a clip from happening silently. Write the
distillation at its natural length and let the renderer decide.

Branch on `status` first. On `status: success`, read `omitted`, `truncated`, `chars_written` and
`budget`; a rendered section (`omitted: false`) additionally carries `overflow` (the draft did not
fit the budget), `draft_chars` (the draft's length) and `chars_not_shown` (how many of the draft's
characters the rendered section omits). Then branch:

- **`omitted: true`** — the plan has no outline intent (no `solution_outline.md`, or its `summary`
  and `overview` sections are both absent or empty). The renderer strips the
  template-position `## Intent` heading so the body carries **no heading and
  no placeholder** — an empty `## Intent` would imply the intent was considered and found
  vacuous. This is a normal outcome for outline-less plans, not a failure. Record it:

  ```bash
  python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
    decision --plan-id {plan_id} --level INFO \
    --message '(plan-marshall:phase-6-finalize:create-pr) Intent section omitted — {reason}'
  ```

- **`truncated: true`** (`overflow: true`) — the draft exceeded the budget. It was cut at a sentence
  or paragraph boundary: only the sentences (or whole paragraphs) that fit are rendered — none at all when even the first does not fit — and the truncation marker is
  rendered INSIDE the budget so the loss is visible to the reviewer. The section is filled in place at
  its template position, so this return is the only place the caller learns how much of the draft a
  reviewer will not see. Record it so a recurring truncation is visible as a signal that the
  distillations are running long:

  ```bash
  python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
    decision --plan-id {plan_id} --level INFO \
    --message '(plan-marshall:phase-6-finalize:create-pr) Intent section truncated to {chars_written} of {budget} chars — {chars_not_shown} of {draft_chars} draft chars not shown; distillation ran long'
  ```

- **`truncated: false`, `omitted: false`** — the section was rendered whole (`chars_not_shown: 0`).
  No decision entry needed.

On `status: error` the renderer exits 1 and leaves the body file untouched; do not proceed with a
body carrying a hollow section. The remedy depends on the `error` value, and `detail` names the
cause:

- **`outline_unreadable`** — the outline read itself failed (the `manage-solution-outline` reader
  could not be run, exited non-zero, printed an envelope that does not parse, or printed one that is
  neither `status: success` nor `status: error` with one of its two absence codes,
  `document_not_found` / `section_not_found`), so nothing is known about the plan's intent. This is NOT an omission and NOT a draft defect: rewriting the draft cannot
  clear it. Fix the outline or its reader per `detail`, then re-invoke.
- **`draft_unreadable`** / **`empty_draft`** — the outline states an intent but the draft could not be
  read or is empty. Fix the draft and re-invoke.
- **`body_unreadable`** — the PR body file at `--body-path` could not be read. Re-run `prepare-body`
  and re-invoke with the path it returns.

> **What this section is NOT.** A stated intent makes a fluent, agreeable, diff-blind review *cheaper*
> to reach — a reviewer can now echo the intent back without reading the diff. That is why the
> participation predicate treats an intent-echoing review as `participated_but_empty` rather than a
> discharged review obligation, and why its verdict must be identical-or-stricter on an
> Intent-bearing PR.
>
> `participated_but_empty` is one member of a **closed ten-member** non-participation taxonomy —
> `absent`, `not_triggered`, `in_progress`, `refused_awaitable`, `refused_hard`, `refused_unknown`,
> `refused_structural`, `participated_but_empty`, `participated_stale`, `declined` — whose complement
> is `participated`. It is the ONLY member that is accounted-for rather than blocking, which is
> exactly why an intent-echo lands there rather than on a blocking member: the bot did run and did
> say something. The enumeration is recorded here so the parity requirement above reads against the
> real member set rather than an implied smaller one. See
> [`../../automatic-review/standards/bot-participation-contract.md`](../../automatic-review/standards/bot-participation-contract.md)
> § "Participation is not review quality" for the parity obligation and § "Failure taxonomy" for the
> members themselves.

> ⭐ **Advance disclosure — WHICH reviewers carry a size ceiling is knowable HERE, not at the merge
> gate.** One member of that taxonomy, `refused_structural`, rests on a property the reviewer
> DECLARES rather than on an outcome of the run, so *that a reviewer carries a ceiling at all* is
> answerable before any review is requested. The exclusion also recurs **by size rather than by
> chance** — the ceiling is fixed, so a reviewer carrying one refuses over-size PRs predictably and
> forever. A run whose footprint is large MAY consult the disclosure surface here and note in the PR
> body which reviewers carry a ceiling, rather than meeting an unexplained non-participation at the
> pre-merge barrier, where the remaining options (split the PR, accept a coverage gap, disable the
> reviewer) are all far more expensive:
>
> ```bash
> python3 .plan/execute-script.py plan-marshall:automatic-review:review_completeness size-caps
> ```
>
> ⚠ **This is a DISCLOSURE, never a gate.** It takes no plan and reads no PR — the answer is registry
> data — so it neither blocks PR creation nor predicts a refusal for this particular diff; it reports
> only which reviewers carry a ceiling at all, and whether that ceiling's value is recoverable. It
> emits no figure this diff could be compared against, so the note the body carries names reviewers,
> never a verdict about this diff. See
> [`../../automatic-review/standards/bot-participation-contract.md`](../../automatic-review/standards/bot-participation-contract.md)
> § "Advance disclosure — a size ceiling is knowable before the review is requested".

#### Step 3.5: Resolve the PR title from the persisted status field

Ground the PR title against the deterministic source authored at phase-2-refine Step 13 and persisted to `status.metadata.pr_title` — mirroring the `{base_branch}` grounding bind above. Do NOT improvise a title from `request.md` or the commit log:

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status metadata \
  --plan-id {plan_id} --get --field pr_title
```

Bind `{pr_title}` ← the returned `value`. An empty or missing `pr_title` here is an error — the `pr_title_present` phase-handshake invariant should already have blocked the `2-refine`+ boundary, so reaching this step with no title means the invariant was bypassed. STOP and return an error TOON rather than improvising a title.

**Staleness check — the title was authored before execute ran.** `pr_title` is written once, at phase-2-refine, against the scope the plan intended. A deliverable dropped, narrowed, or re-scoped during execute changes what actually ships, and nothing else re-reads the title against that outcome — so without this check the PR ships under a title describing work it no longer contains. Read the executed deliverable set:

```bash
python3 .plan/execute-script.py plan-marshall:manage-solution-outline:manage-solution-outline list-deliverables \
  --plan-id {plan_id}
```

Split every claim `{pr_title}` makes by kind, and check each kind against the evidence that can actually support it:

- **Behaviour claims** — what the change *does* (a fix, a new capability, a guard, a removed behaviour) — are supported ONLY by the returned executed deliverable titles. `{changed_files}` can NEVER vouch for a behaviour claim: a changed file proves the file was touched, not that every behaviour tied to it shipped — a deliverable dropped during execute can leave its file changed by unrelated work.
- **File, component, or area claims** — *where* the change lands (a named file, skill, bundle, or subsystem) — are supported by EITHER an executed deliverable title OR the Step 1 `{changed_files}`.

The title is **stale** when any behaviour claim has no executed deliverable backing it, or any file/component/area claim appears in neither source. A title that is terser or more general than the deliverable list is NOT stale; the check asks whether the title claims something that did not ship, not whether it enumerates everything that did.

- **Still describes the shipped scope** → log nothing, keep `{pr_title}` as bound, and proceed to Step 3.6.
- **Stale** → re-derive the title under the phase-2-refine title-authoring rules — see [`phase-2-refine/standards/refine-workflow-detail.md` § "Author and persist the PR title"](../../phase-2-refine/standards/refine-workflow-detail.md#author-and-persist-the-pr-title) for the rules; they are not restated here — grounding its behaviour claims in the executed deliverables alone and its file/component/area claims in the executed deliverables or `{changed_files}`, rather than in the clarified request. Persist the re-derived value so every later reader sees the title the PR actually carries:

  ```bash
  python3 .plan/execute-script.py plan-marshall:manage-status:manage-status metadata \
    --plan-id {plan_id} --set --field pr_title --value '{new_title}'
  ```

  Record the rewrite, naming both titles, so the change is auditable rather than silent:

  ```bash
  python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
    decision --plan-id {plan_id} --level INFO \
    --message '(plan-marshall:phase-6-finalize:create-pr) Stale pr_title re-derived against executed scope — old: {pr_title} — new: {new_title}'
  ```

  Rebind `{pr_title}` ← `{new_title}`; Step 4 passes the re-derived value.

Persisting a rewritten title does not register as phase-handshake drift: the `pr_title_present` invariant fingerprints only the PRESENCE of a non-empty title, never its content, so a content edit leaves the captured value unchanged.

#### Step 3.6: Resolve the bot-participation skip-label

Read the `required_bots` / `optional_bots` participation lists — the config that governs which reviewer bots are expected on this plan's PR. Both are `configurable:` params owned by the `plan-marshall:automatic-review` finalize step (their single source-of-truth seeds live in that skill's frontmatter, both `default: ""`), read here from the plan-local execution-manifest step-params snapshot:

```bash
python3 .plan/execute-script.py plan-marshall:manage-execution-manifest:manage-execution-manifest \
  step-params get --plan-id {plan_id} --phase 6-finalize --step-id plan-marshall:automatic-review
```

Read `required_bots`, `optional_bots`, and `bot_lists_provenance` off the returned `params` object (defaults: `""`, `""`, `never_asked`). Each list is a comma-joined string split at read time — bind `{participating_set}` to the union of the non-empty, whitespace-trimmed tokens from BOTH lists. When the `plan-marshall:automatic-review` step is not present in the manifest (e.g. a plan whose preset excludes it), do NOT apply the skip-label.

- **`{participating_set}` is non-empty** (the common case — at least one bot classified): do NOT apply the skip-label. Bind `{label_args}` to the empty string.
- **`{participating_set}` is empty AND `bot_lists_provenance` is `never_asked`**: do NOT apply the skip-label. Bind `{label_args}` to the empty string. **A never-asked posture does NOT mean "skip review"** — it means the operator has not yet been asked, and defaulting an unanswered question into review-suppression would silently disable review on every fresh project. Fail toward being reviewed.
- **`{participating_set}` is empty AND `bot_lists_provenance` is `answered` or `migrated`**: the operator explicitly classified no bots at all. Bind `{label_args}` to `--label skip-bot-review`, applying the shared `skip-bot-review` label on the created PR as a suppression signal.

**Why the label now carries the whole weight.** Under the two-list model the participation knobs classify rather than admit: a comment from a bot in neither list is still INGESTED (the warn-but-ingest rule — see [`../../automatic-review/standards/bot-participation-contract.md`](../../automatic-review/standards/bot-participation-contract.md)). Empty lists therefore no longer suppress anything at the producer boundary, so the `skip-bot-review` label is the ONLY suppression signal on this path — not, as before, a secondary layer over an authoritative producer gate. That matters because the bots honor the label asymmetrically: CodeRabbit honors it centrally, and Sourcery only via a per-repo `.sourcery.yaml`. Expect a bot without label support to review anyway; its comments will be ingested and reported as unclassified. Applying a remote PR label is not a source mutation, so this step's `mutates_source` stays `false`.

#### Step 3.7: Consult `pr_strategy` for ride-vs-split

marshall-steward-owned artifact changes (executor regeneration, marshal.json migrations) and in-plan follow-up work produced during this plan **ride THIS PR** rather than opening a separate one when the `pr_strategy` policy says so. Consult the first-class decision verb to resolve the ride-vs-split verdict against the `{changed_files}` set already resolved in Step 1:

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config project pr-decision \
  --changed-files {N}
```

`{N}` is the total changed-file count of `{changed_files}`. Read `decision` off the returned TOON:

- **`decision: ride`** — the steward artifacts and in-plan follow-up work ride THIS PR; do not open a separate one.
- **`decision: split`** — the `pr_strategy` is `distinct`, or the changed-file count exceeds the compact ceiling; those changes belong in their own separate PR.

Reference the verb by its canonical invocation (see `manage-config` Canonical invocations → `project pr-decision`) rather than restating the strategy/ceiling comparison here. This is a read-only consultation note — the step still always creates the plan's own PR — so `mutates_source` stays `false`.

#### Step 4: Create PR via CI abstraction

```bash
python3 .plan/execute-script.py plan-marshall:tools-integration-ci:ci --project-dir {worktree_path} pr create \
  --title '{pr_title}' --plan-id {plan_id} --base {base_branch} {label_args}
```

`{pr_title}` is free text a person wrote, so it is substituted into the single-quoted argument per [§ "Free text in command arguments"](#free-text-in-command-arguments).

The `pr create` subcommand reads the body from the prepared scratch file, creates
the PR, and deletes the scratch on success. `{label_args}` is either empty or the
`--label skip-bot-review` fragment resolved in Step 3.6; the `--label` flag is a
repeatable passthrough to `gh pr create --label`.

**Positive shape requirement.** This call is usable when and only when the returned TOON carries `status: success` **and** a non-empty `pr_number`. That is the same positive shape the pre-merge review barrier already requires of its own reads, applied at the call that creates the object every later step addresses.

Every other shape — a non-zero exit, an exit-0 `status: error`, or a `status: success` whose `pr_number` is absent or empty — STOPS this step with an error TOON and returns it to the orchestrator. On the exit-0 `status: error` shape that error TOON carries the stdout error envelope verbatim — every field it carries, not a fixed subset — per the § "Exit-code convention for every script call" middle clause. Stderr is typically empty there, so the envelope is the only account of the cause, and which diagnostic fields accompany `status` and `error` depends on which arm failed (`operation` and `context` on a provider-call failure, `message` / `plan_id` / `plan_dir` plus `hint` and `hint_caveat` when the `--plan-id` did not resolve). Such a shape MUST NOT reach `Log PR creation` and MUST NOT reach `Mark Step Complete`: there is no `--outcome done` branch below that is reachable with an absent `pr_number`. The reason this requirement is explicit rather than implied by the exit-code convention is that `ci_base.output_error` prints `status: error` and still returns exit 0, so an exit-code-only reading would mark the step `done` and record a `pr_number` fact for a PR that does not exist — after which review and merge address a PR number nothing created.

Only once the shape holds, read `pr_number` and `pr_url` from the TOON output.

### Log PR creation

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  work --plan-id {plan_id} --level INFO --message '[ARTIFACT] (plan-marshall:phase-6-finalize) Created PR #{pr_number}: {pr_url}'
```

## Persist the PR number to `references.json`

**Runs on BOTH branches** — the newly created PR (Branch A) and the reused open PR (Branch B). Bind `{pr_number}` to whichever branch produced it, then write it:

```bash
python3 .plan/execute-script.py plan-marshall:manage-references:manage-references set \
  --plan-id {plan_id} --field pr_number --value {pr_number}
```

**This write is load-bearing, not bookkeeping.** `references.pr_number` is the key the shared footprint resolver's PR-landing tier resolves a squash / merge-queue landing from (see [`../../plan-retrospective/scripts/_footprint_resolver.py`](../../plan-retrospective/scripts/_footprint_resolver.py)). On the async merge-queue path `default:branch-cleanup` writes neither `realized_footprint` nor `merge_commit_sha`, so those tiers fail together and the PR number is the ONLY key left that can resolve the landing — and it is the only selector that survives the head-branch deletion the queue performs as it merges. Without this write the tier has nothing to key on and every downstream footprint consumer reports the landing unmeasurable.

Write it **here**, at creation, rather than at merge time: this is the first and only moment the number is known for certain, and a plan that never reaches `branch-cleanup` still leaves the key recorded.

Both branches MUST write it. Skipping the write on Branch B would leave a reused PR unrecorded — the run would have a live PR whose number `references.json` does not carry, which is exactly the unresolvable state this key exists to prevent.

Per the exit-code convention above, a non-zero exit STOPs the step. A `status: error` in the returned TOON is likewise not ignorable: the key is a required input for the landing resolution, so a failed write must not pass silently.

## Mark Step Complete

Before returning control to the finalize pipeline, record that this step ran on the live plan so the `phase_steps_complete` handshake invariant is satisfied at phase transition time.

Pass a `--display-detail` value alongside `--outcome done` so the output-template renderer can surface the PR outcome. The payload differs by branch:

**Branch A — new PR created** (from "Create PR via CI abstraction"): `{pr_number}` is the PR number returned by `pr create`.

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status mark-step-done \
  --plan-id {plan_id} --phase 6-finalize --step create-pr --outcome done \
  --fact pr_number={pr_number} \
  --display-detail '#{pr_number}'
```

**Branch B — existing PR re-used** (from "Check if PR already exists"): `{pr_number}` is the PR number returned by `pr view`.

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status mark-step-done \
  --plan-id {plan_id} --phase 6-finalize --step create-pr --outcome done \
  --fact pr_number={pr_number} \
  --display-detail 'existing PR #{pr_number}'
```

Both branches record `pr_number` as a typed fact. It is declared in `records_facts` because a consumer — the terminal `default:emit-landing` step, whose `landing-facts` block carries a required `pr` key — otherwise has to re-parse it out of the `display_detail` prose, and the two branches word that prose differently (`#{pr_number}` vs `existing PR #{pr_number}`). The consumer question the key earns: *"which PR did this run open or reuse?"*

Note: there is no "skipped" branch — when the manifest excludes `create-pr`, the dispatcher does not run this document at all, so no step record is written. The renderer treats absent records as "not configured" rather than "skipped".

## Output

```toon
status: success | error
display_detail: "<#{pr_number} or 'existing PR #{pr_number}'>"
pr_number: {pr_number}
branch: {branch}
```

The `display_detail` value (≤80 chars, ASCII, no trailing period) is forwarded verbatim via `mark-step-done --display-detail` above; it is the same string the orchestrator surfaces.
