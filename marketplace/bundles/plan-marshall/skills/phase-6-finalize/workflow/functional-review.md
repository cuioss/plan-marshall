---
lane:
  class: adversarial
  cost_size: L
name: default:functional-review
description: Functional review before push — checks that the plan delivered every outline deliverable and success criterion with evidence, changed only what it was asked to change, and reported its own work truthfully; a blocking finding loops back to execute or finalize
order: 6
mutates_source: false
head_dependent: true
default_on: true
presets: []
records_facts:
  - acceptance
  - may_close
  - work_performed
  - round_kind
  - deliverables_reviewed
  - criteria_checked
  - files_read
  - deliverables_met
  - deliverables_met_with_residuals
  - deliverables_not_met
  - deliverables_superseded
  - deliverables_retired
  - criteria_unevidenced
  - unrequested_changes
  - false_self_reports
  - blocking_count
  - advisory_count
  - override_closed_heads
requires_prompt_fields:
  - attribution
  - verdict_file
implements:
  - plan-marshall:extension-api/standards/ext-point-execution-context-workflow
  - plan-marshall:extension-api/standards/ext-point-finalize-step
---

# Functional Review

The `functional-review` finalize step answers one question about the plan's change before it is pushed: **did the plan deliver what it was asked to deliver?** It grades every outline deliverable and every success criterion against evidence, audits the change for files no deliverable asked for, and checks the plan's own reports of its work — task notes, commit messages, decision-log entries, document lines — against what the change actually does.

How a finding is graded, what counts as evidence, where a blocking finding loops back to, what the verifier answers, and when a round may close are stated once, in [`../standards/review-rubric.md`](../standards/review-rubric.md). This document states what the step examines, in what order, and how it records the outcome; for grading, loop-back targets, the verifier questions and the delta-then-closing-round rule it cites the rubric section rather than restating it.

The procedure is the same for every language and build system: the step reads the plan's own record of what it was asked to do and compares it with the change, so no step here branches on the kind of file a plan changed.

## Exit-code convention for every script call

The exit-code contract for every `python3 .plan/execute-script.py` call in this document — of EVERY notation, not only `manage-*` — is stated once in [`tools-script-executor/standards/exit-code-convention.md`](../../tools-script-executor/standards/exit-code-convention.md); it is not restated here.

## Shell-safe free text in command templates

Several command templates below interpolate free text into a shell argument — a finding's or an advisory's title and ref, a verifier's reason, a rendered verdict line. The review writes that text, not this document, and it routinely carries backticks, `$` and quotes. This section is the one statement of the rule for both review steps: it governs the command templates of this document and of [`code-review.md`](code-review.md), which cites it rather than restating it. Every `manage-logging` `--message`, every `manage-findings` `--title` and `--detail`, and every `manage-status mark-step-done` `--display-detail` in either document is therefore written as ONE single-quoted shell argument, and the text is substituted into it by these rules:

1. **Single-quote the argument**: `--message '… {title}'`. Between single quotes the shell expands nothing — no backtick command, no `$(…)`, no `$VAR` — so the text reaches the verb byte for byte.
2. **Escape each embedded single quote as `'\''`** before substituting the value: close the quoted run, add an escaped quote, reopen the run. A title `don't` is substituted as `don'\''t`.
3. **Never put interpolated text in double quotes.** Inside double quotes the shell still runs a backtick or `$(…)` substitution and expands `$VAR`, and an embedded double quote ends the argument early, so a rendered command can run a substitution or break before the decision-log line or the finding is recorded.

None of the verbs these templates call — `manage-logging decision`, `manage-findings qgate add` and `qgate resolve-by-rule`, `manage-status mark-step-done` — takes the text from a file (each verb's `--help` lists the text only as an argument), so the single-quoted argument is the one safe form, and every template in both documents uses it. Each template that interpolates text names this section.

## Activation

This document carries no activation logic. The manifest composer decides whether the step runs (see [`../../manage-execution-manifest/standards/decision-rules.md`](../../manage-execution-manifest/standards/decision-rules.md)): the `commit_push_disabled` pre-filter drops it when the run will not push, the `scope_gated_finalize` pre-filter drops it on a surgical scope unless the step carries a declared lane, and the `functional_review` ceremony gate — this step's own `lane` — forces it out (`off`) or in (`minimal`) independently of every other review. When the dispatcher reaches the step, the step runs to one of the terminal branches of Step 6.

## Who does what

The step is **orchestrator-owned**: the phase-6-finalize dispatcher runs it in its own inline context, never as a dispatched leaf, because the step issues dispatches of its own and a dispatched leaf cannot (see [`../../ref-workflow-architecture/standards/agents.md`](../../ref-workflow-architecture/standards/agents.md)).

| Role | What it does | Where it runs |
|------|--------------|---------------|
| **Dispatcher context** | Resolves the round's scope (Step 1), chooses where the author runs (Step 2), validates the verdict (Step 4), dispatches the verifier (Step 5) and records the outcome (Step 6). | The inline phase-6-finalize context. |
| **Author** | Reads the plan's inputs and writes the verdict file (Step 3). | A dispatched envelope, or the inline context when the Step 2 gate keeps it inline. |
| **Verifier** | Answers the two questions of [`review-rubric.md`](../standards/review-rubric.md) § 7 about the author's verdict. Files no finding and edits no file. | Always a separate dispatch, issued from the inline context — on both author arrangements. |

**The author records nothing.** Its brief ends when the verdict file is written and its return names the file. The step outcome is recorded by the inline dispatcher context in Step 6, AFTER the verifier of Step 5 has answered — the party that wrote the verdict never records the round, and no outcome exists before the verifier has spoken.

When the author runs inline, the dispatcher context is itself the author, so the verifier MUST still be the Step 5 dispatch: running it inline would put author and verifier in one party.

## HEAD-dependency

The step declares `head_dependent: true`. Its verdict is a reading of the plan's diff, so a later commit produces a diff this step never examined. Capture `git -C {worktree_path} rev-parse HEAD` immediately before EVERY terminal `mark-step-done` call of Step 6 and forward it as `--head-at-completion {sha}`. The only branch that may omit it is Branch C, and only when the `rev-parse` itself fails.

The recorded SHA is also what the next firing's delta round is measured from: `review_support attribution --delta-step functional-review` reads this step's own record to decide between a full and a delta round.

**Verdict-input surface — deliberately undeclared.** The step declares no `verdict_inputs`. Its inputs are the plan's request, outline, task records and decision log — none of them in the tree difference — plus every file the change touches, which is derived at run time from the plan's own footprint. That is the discovered-input shape [`../standards/verdict-currency.md`](../standards/verdict-currency.md) § "The classification" names as having no sound static subset, so the step keeps the unconditional re-fire on every HEAD advance.

## Verdict-currency freeze — judge against outline approval

The judgment criteria are frozen at outline approval, and the round judges the change against the frozen criteria — never against a later rewrite of them. The frozen record is the criteria snapshot the outline phase writes at its 3-outline approval step (`work/criteria-snapshot.json`, through the outline skill's `snapshot-criteria` verb): the request's Done-when text, each outline deliverable's success-criteria text in outline order, and each spec deliverable's OWN Done-when clause. Step 3a reads the same success criteria through `manage-solution-outline read`, and Step 4's validator compares that reading with the frozen record before it grades: a plan that predates the freeze carries no snapshot, and there is then nothing to compare against.

- **Criteria rewrites and deletions are blocking.** A success-criterion text the frozen record holds that the current outline no longer carries verbatim — reworded, narrowed, dropped or replaced after approval — is graded by the validator as a blocking finding, one per criterion (`criterion_rewritten` when its place is taken by different text, `criterion_deleted` when it is gone). The finding cites the frozen sentence and the current sentence so the loop-back re-authoring restores the approved wording. Deleting a specified check requires a logged operator decision. The authorization is recorded against the snapshot and the decision is logged only after that record lands, through the outline skill's `criteria-authorize` verb — a log that cannot be written withdraws the authorization, and a withdrawal that itself fails is reported rather than claimed — invoked as `python3 .plan/execute-script.py plan-marshall:manage-solution-outline:manage-solution-outline criteria-authorize --plan-id {plan_id} --deliverable-number {n} --criterion "{frozen criterion text}" --decision "{operator decision}"`. The verb refuses an empty decision (nothing is authorized without one) and a criterion the snapshot did not freeze; once it returns `status: success`, the next `run_validate` no longer reports that criterion as `criterion_deleted` or `criterion_rewritten`, while a criterion deleted with no such record stays a blocking finding. The same verb records WHAT the operator decided, through `--decision-type`: `rewrite` (the default) covers the change this bullet describes, and `retirement` is the decision a `retired` verdict closes on — see the `retired` route below.
- **An uncovered spec Done-when is blocking too.** Each spec deliverable's own Done-when is frozen as its OWN clause, so a later pass that merges several spec deliverables into one outline deliverable cannot collapse two clauses into one criterion. A clause no current outline criterion covers is graded `spec_criterion_missing` — the PLAN-LB-42 shape, where four spec deliverables merged into one outline deliverable, three generic criteria were graded and the fourth clause's Done-when never was. The outline answers it by carrying the clause.
- **Infeasible verdicts name the work-order sentence.** A deliverable graded `not_met` on the grounds that it cannot be built as written is blocking only when its entry names the work-order sentence that makes it infeasible — the frozen criterion sentence plus the tree fact that blocks it. A bare infeasible claim with no cited sentence is graded `unevidenced`.
- **Weakened existing tests are blocking.** A recorded test that passed before the change and now asserts less — a removed assertion, a narrowed check, a dropped negative case, an added filter or skip — is a blocking finding, one per weakened test, and the entry names the test and what it no longer checks. Step 3e enumerates the removed and filtered cases through the review's own `test-integrity` verb, and the verb also catches a net-count evasion (an assertion removed from one test and added to another). A RELAXED assertion that keeps its count (`assert x == 5` rewritten to `assert x is not None`) and a FIXTURE changed in the same commit as the rule it exercises are the author's reading of the change, reported the same way: the fixture case stays a reviewer-judgement clause, never a mechanical detection (operator decision on PLAN-LB-70 D4c). Beside that record: a criterion's change or deletion is authorized only through `criteria-authorize` (the command in the bullet above), and a re-freeze of the frozen snapshot only through `criteria-refreeze-authorize`; `verify-first` — re-running the check before the verdict may grade it — is not a path, because it would record a pre-fix evidence run as a second acceptance route to the same decision the authorization already owns (operator decision on PLAN-LB-70 D3e).
- **Head capture at step start with compare-and-rerun.** The dispatcher captures `git -C {worktree_path} rev-parse HEAD` at Step 1 alongside the attribution call and holds that SHA as the round's start head. Immediately before every terminal `mark-step-done` call of Step 6 it resolves HEAD again through the same call and compares: on equality it records with the re-resolved SHA; on mismatch the tree moved under the round, so it discards the verdict and re-runs the round from Step 1 against the new HEAD instead of recording a verdict about a tree it never examined.

## Inputs of the dispatched author

| Prompt-body field | Required | Description |
|-------------------|:--------:|-------------|
| `plan_id` | Yes | Plan identifier. |
| `WORKTREE` | Yes | Working-directory path of the plan's worktree. |
| `attribution` | Yes | The TOON the dispatcher's Step 1 `review_support attribution` call returned, forwarded verbatim: the round kind, the deliverables in scope with their attribution source, the per-deliverable file set, the base ref, the unrequested-change candidates and — on a delta round — the accepted candidates carried forward (`carried_forward_accepted`). The author does NOT re-run attribution. |
| `verdict_file` | Yes | Absolute path of the verdict file the author writes (Step 1 resolves it). On a delta round the file still holds the previous round's verdict, which the author reads before overwriting it. |

Skills the caller forwards in `skills[]`: `plan-marshall:persona-plan-marshall-agent`.

## Step 1: Resolve the round's scope (inline)

Resolve which deliverables this round covers:

```bash
python3 .plan/execute-script.py plan-marshall:phase-6-finalize:review_support attribution \
  --plan-id {plan_id} --delta-step functional-review
```

Branch on the returned TOON:

- **`status: error`** — the outline, the change ledger or the step record could not be read. Nothing can be evaluated: go to **Step 6 Branch C** with the returned `error` as the reason.
- **`unrequested_candidates` absent** (`footprint_source: unresolved`) — the realized footprint could not be derived, so the unrequested-change audit cannot run. Go to **Step 6 Branch C** with reason `footprint_unresolved`. An absent candidate list is never read as an empty one.
- **`status: success`** — capture the whole TOON as `{attribution_toon}`, and `round_kind`, `deliverable_count` and `base_ref` from it.

**Capture the round's start head.** Immediately after the scope resolves, capture the worktree HEAD the round will examine, so Step 6 can refuse to record a verdict about a tree that moved under the round (see § "Verdict-currency freeze — judge against outline approval" → "Head capture at step start with compare-and-rerun"):

```bash
git -C {worktree_path} rev-parse HEAD
```

Capture stdout as `{start_head}` and carry it through Steps 2–5. `{worktree_path}` is the dispatcher's Step 0 resolution, already in scope.

Resolve the two file paths the round uses:

```bash
python3 .plan/execute-script.py plan-marshall:manage-files:manage-files mkdir \
  --plan-id {plan_id} --dir work
```

```bash
python3 .plan/execute-script.py plan-marshall:manage-files:manage-files exists \
  --plan-id {plan_id} --file work/functional-review-verdict.json
```

```bash
python3 .plan/execute-script.py plan-marshall:manage-files:manage-files exists \
  --plan-id {plan_id} --file work/functional-review-verifier.json
```

Capture each returned `path` as `{verdict_file}` and `{verifier_file}`, and the first call's `exists` as `{verdict_exists}`. These two files are the only `.plan/` files this step reads or writes directly; every other plan input is read through a `manage-*` verb.

**A delta round needs the previous verdict.** On `round_kind: delta` the author carries forward the rows of the deliverables outside the delta, so it needs the previous round's verdict file. When `{verdict_exists}` is `false` on a delta round, re-run the attribution call above WITHOUT `--delta-step` and use that full-round TOON instead.

**Read the operator-closed heads before anything else.** Read this step's previous record:

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status read \
  --plan-id {plan_id}
```

Locate `metadata.phase_steps.6-finalize.functional-review`. When its `facts.may_close` is `operator_override`, the operator closed the review past its round cap at that record's `head_at_completion` (see [`review-rubric.md`](../standards/review-rubric.md) § 8). That head is already in the plan's list of override-closed heads: `manage-status loop-back close` is the list's owning writer and records the head when the override is made, so this step records nothing. A generic `metadata --set` or `--set --append` naming `functional_review_override_heads` is refused — do not reintroduce one. Read the list back and capture it comma-joined as `{override_heads}` (empty when the field is absent):

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status metadata \
  --plan-id {plan_id} --get --field functional_review_override_heads
```

The list lives in the plan's status metadata rather than only on the step record because `manage-status loop-back close` writes a fresh record at each override, so a head recorded only there would be lost at the next one.

## Step 2: Choose where the author runs (inline)

The author runs inline when the round covers at most 3 deliverables (`deliverable_count <= 3`) and in a dispatched envelope otherwise. The gate is a cost optimization only: both arrangements write the same verdict file in the same schema, and Steps 4-6 do not know which one produced it. Log the decision, quoting the text per [§ Shell-safe free text](#shell-safe-free-text-in-command-templates):

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  decision --plan-id {plan_id} --level INFO \
  --message '(plan-marshall:phase-6-finalize:functional-review) Author {INLINE|DISPATCH} — round_kind={round_kind}, deliverables in scope={deliverable_count}'
```

**Inline**: run Step 3 in the dispatcher context, then continue with Step 4.

**Dispatch**: resolve the target through the role resolver. The `--workflow` value is this step's registry entry — the `default:functional-review` row of the [`../SKILL.md`](../SKILL.md) § "Built-in Step Dispatch Table", whose document is `workflow/functional-review.md` — written as its notation. Quote it from there; never compose a notation by hand:

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  effort resolve-target --phase phase-6-finalize \
  --workflow plan-marshall:phase-6-finalize/workflow/functional-review.md \
  --plan-id {plan_id} --caller plan-marshall:phase-6-finalize
```

The resolve carries the dispatch context, so it emits the `[DISPATCH]` work-log line and its paired decision-log record itself (see [`dispatch-logging.md`](../../ref-workflow-architecture/standards/dispatch-logging.md) § Emission contract). Do NOT hand-write a `[DISPATCH]` line. Extract `target` and dispatch:

```text
Task: plan-marshall:{target}
  prompt: |
    name: functional-review-author
    plan_id: {plan_id}
    skills: [plan-marshall:persona-plan-marshall-agent]
    workflow: plan-marshall:phase-6-finalize/workflow/functional-review.md
    attribution: |
      {attribution_toon}
    verdict_file: {verdict_file}
    WORKTREE: {worktree_path}
```

**A dispatched author executes Step 3 ONLY.** Loaded with `attribution` and `verdict_file` in its prompt body, this document's Step 3 is the whole of its task: it does not run Steps 1, 2, 4, 5 or 6, issues no dispatch, records no step outcome, and files no finding. It returns the § "Author return" TOON once the verdict file is written.

On an author return of `status: error`, or no parseable return, go to **Step 6 Branch C** with reason `author_failed`.

## Step 3: Author the verdict

The author reads the inputs, grades every deliverable in scope, runs the two audits, and writes the verdict file.

### 3a. Read the inputs

Read the plan's record of what it was asked to do and what it reports having done. Every input comes through a `manage-*` verb or git:

```bash
python3 .plan/execute-script.py plan-marshall:manage-plan-documents:manage-plan-documents \
  request read --plan-id {plan_id} --section clarified_request
```

```bash
python3 .plan/execute-script.py plan-marshall:manage-solution-outline:manage-solution-outline \
  read --plan-id {plan_id}
```

The outline carries, per deliverable, its success criteria, its affected files and its change notes, and it carries the plan's out-of-scope statements — a change the outline puts out of scope is an unrequested change even when a deliverable's file set reaches it.

The task records carry each task's description, steps, verification commands and the outcome each one recorded. List every task of a deliverable in scope, then read each one:

```bash
python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks list \
  --plan-id {plan_id} --deliverable {number} --status all
```

```bash
python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks read \
  --plan-id {plan_id} --task-number {task_number}
```

The recorded verification runs — the evidence form a criterion may cite — are the execution log of the plan's manifest:

```bash
python3 .plan/execute-script.py plan-marshall:manage-execution-manifest:manage-execution-manifest \
  read --plan-id {plan_id}
```

The realized footprint — every file the change touches:

```bash
python3 .plan/execute-script.py plan-marshall:manage-references:manage-references compute-footprint \
  --plan-id {plan_id} --worktree-path {worktree_path}
```

The decision log and the commit messages are where the plan reports its own work:

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  read --plan-id {plan_id} --type decision
```

```bash
git -C {worktree_path} log {base_ref}..HEAD
```

The change itself, per file in a deliverable's file set (the `files` rows of `{attribution_toon}`):

```bash
git -C {worktree_path} diff {base_ref}...HEAD -- {path}
```

Read the change as whole files and whole functions, not as hunks: open every changed file with the `Read` tool and read the function or section around each hunk in full. A criterion is judged against what the file now says, not against what the diff added.

### 3b. Grade every deliverable in scope

For each deliverable in the `deliverables` rows of `{attribution_toon}`, write one verdict row:

- Grade the deliverable `met`, `met_with_residuals`, `not_met`, `superseded` or `retired` by [`review-rubric.md`](../standards/review-rubric.md) § 2.
- Write one criterion entry per success criterion, in the outline's order. A criterion is `met` only with evidence in a form [`review-rubric.md`](../standards/review-rubric.md) § 4 lists. The plan's own report that it met a criterion is the thing being checked, so it is never the evidence.
- On `met_with_residuals`, name every residual and say whether it is part of what the deliverable was asked to deliver (`consequential`).
- On `superseded`, `superseded_by` must open with the CLOSING deliverable that takes the work over — `D3`, `D 3`, `Deliverable 3`, `Deliverable #3`, `Deliverable D3`, or one of those wrapped in a backtick, bold/italic markers or a parenthesis — because the value is what closes the criteria. The cited deliverable must exist in the outline, must not be this deliverable itself, must not form a supersede cycle, and must be graded `met` or `met_with_residuals`; a value that fails any of these is a validation error that names which one, and a reference buried inside prose is not a citation. A deliverable retired by operator decision with no successor is not superseded — grade it `retired`, and only once every criterion of that deliverable carries the operator's own RETIREMENT decision, one decision each, recorded through the outline skill's `criteria-authorize --decision-type retirement` (`--decision-type` defaults to `rewrite`, so a decision recorded to approve a rewrite is not a retirement decision and a `retired` verdict resting on one is refused with a validation error naming the criteria still missing theirs). The verdict records the operator's decision, the retirement decisions are what close the criteria, and the completion gate re-derives the same precondition through the one predicate the validator uses. State the operator decision or the refutation after the reference when a reader needs it.
- Give every blocking item a `fix_kind` — `implementation` when the fix needs work the change does not contain yet, `correction` when it is an amendment to the diff in hand ([`review-rubric.md`](../standards/review-rubric.md) § 6).

**On a delta round**, grade only the deliverables in scope and copy every other deliverable's row verbatim from the previous verdict in `{verdict_file}`. A row is carried forward only because no file it declares or is attributed changed since the round that wrote it.

### 3c. Audit for unrequested changes

Every path in `unrequested_candidates` is a file the change touches that no deliverable declares or is attributed. Write exactly one `unrequested_changes` entry per candidate: read its diff, say why it changed in `reason`, and grade it by consequence (`consequential`) as [`review-rubric.md`](../standards/review-rubric.md) § 2 states. On a delta round the candidates are narrowed to the changed paths; copy every previous entry for a path outside them. A candidate the delta rule narrows out whose path and content hash are in the accepted-scope set is carried forward with its acceptance in the attribution payload's `carried_forward_accepted`, and a previous entry the review copies for that path is listed with the acceptance and files no finding — `validate` matches the acceptance before it reads `consequential`. A narrowed-out path whose accepted content has moved is raised as a candidate again rather than read as accepted.

### 3d. Audit the plan's self-reports

Collect the claims the plan makes about its own work — the task closing notes and step outcomes, the commit messages, the decision-log entries, and every changed document line that states what the code does. Write one `self_reports` entry per claim checked: its `source`, the `claim`, whether it `holds` against the change, and — for a claim that does not hold — whether a reader would act on it (`reader_acts_on`). A claim that holds is listed and graded nothing. A claim stale against a later commit is a claim that does not hold.

### 3e. Audit the tree's own gates

Two of the plan's own rules are graded from the tree rather than from a document, and both are reported as blocking findings on the verdict:

```bash
python3 .plan/execute-script.py plan-marshall:phase-6-finalize:review_support test-integrity \
  --plan-id {plan_id}
```

Every row it returns is one weakened test — a changed test whose assertions the branch removed, relaxed or filtered, or one that gained a skip marker. The branch is read as one test set, not path by path: a test file the branch MOVED, RENAMED or SPLIT carries its tests and assertions with it, so it is not a loss. A FILE that moved is not a loss; a test FUNCTION that disappears — renamed included — is a named test that appears in no after-file, and is reported. A test file whose per-test headers the count does not parse (a test class in another language) is counted at file level, one identity per class header. A test is named by an identity that does not depend on its file path: `class::function` where a class and its method are declared, the bare function name at the top level (`async` functions and indented methods included), the quoted name for an `it`/`test` call qualified by its enclosing `describe` (`suite::renders`), and the class name where no method arm applies. The pre-image is read at `git merge-base {base} HEAD`, the same tree the changed set describes, so an assertion the base branch gained after the branch point is never reported as removed. The after-image is the working tree's text, falling back to `HEAD:{path}`: for a path the branch has committed a change to, a further uncommitted edit is still graded. A loss is reported in exactly four cases: the set total drops, a named test disappears from every after-file, one test's count drops while that test still exists, or a surviving path's own total drops and no identity accounts for it. A deleted test identity is a move only when its assertion CONTENT reappears in an after-file: a bare name there proves nothing, so a same-named test in another changed file cannot absorb a loss, while a function moved with its assertions is not a loss. A RELAXED assertion that keeps its count, a narrowed check and a fixture change are not caught by this count; they stay what the author finds while reading the change. A plan that runs without a worktree (`use_worktree: false`) is graded against the main checkout's diff to the base only when that checkout's HEAD is neither at nor behind the base tip, is on the branch the plan record names when it names one, and is clean; otherwise the check refuses with `evidence_root_unresolved` rather than passing an empty diff. A git timeout or a failed `git show` is `test_integrity_not_run`, a diff that cannot be read is `diff_unavailable`, a missing merge base is `merge_base_unresolved`, and a non-ASCII path is read literally. The step's own `validate` verb consumes these rows and raises each as a `weakened_test` blocking finding, so a removed assertion blocks even when the author never mentions it. The finding stands until the assertion is restored or an operator override closes the step — or until the removal was declared or accepted, under the rule below.

**Declared and accepted removals.** A declared removal is accepted, and an undeclared one blocks until an operator accepts it. An outline deliverable that declares the tests it removes, through its `**Tests to remove:**` bullets, records those identities in the accepted-removal set when the snapshot is frozen — a declaration added after the freeze is not an acceptance route, and a re-freeze needs its own authorization. An operator close of a `weakened_test` finding records the identities that finding removed in the same set. Both key the accepted set by what the entry NAMES: a test identity plus its removed count, a filter's paired `{test, marker}` set, or a path-level row kind (mixed residual / file total / set total) plus its count. A declaration without a count decides a removal only, never a drop of a surviving test. `validate` raises no `weakened_test` row when every removed identity is in the set — it lists them in the payload as `accepted_removals`. A row whose removed set grows or changes is raised again; an unchanged set is not asked about at another head. A row that carries no identity at all — the set-total row, a file-total row, or a `test_filtered` row — carries an explicit path-level key instead, and the key names what the row IS: a mixed residual, a file total and a set total are three different claims that never accept one another even at the same count, and a filter acceptance names its paired `{test, marker}` set, so a later skip of a further test in the same file is a new row. No row is unacceptable by construction.

**Accepted scope for unrequested changes.** An unrequested change has the same accepted-set model, with entries of its own in the same status-record store. Two writers record one: an operator close of an `unrequested_change` finding records the file the finding names, and `accept-scope` records a file the OPERATOR requested as a declared scope amendment:

```bash
python3 .plan/execute-script.py plan-marshall:phase-6-finalize:review_support accept-scope \
  --plan-id {plan_id} --path {path}
```

Each entry names the file's path plus a SHA-256 of its bytes at acceptance, so no acceptance is path-only. `validate` raises no `unrequested_change` finding when an entry's path AND current content hash match the candidate — it lists it in the payload as `accepted_unrequested_changes` — and raises the file again when the hash moved, when the file was renamed, when it was deleted, and when its hash cannot be computed. The set reuses the accepted-removal storage and key discipline, and the two sets never accept one another. `accept-scope` reports a path it could not hash under `rejected` and records nothing for it; an accepted set that did not land in the status record is reported, never read as recorded. The close refuses a scope acceptance — with `accepted_scope_head_unvalidated`, `accepted_scope_head_not_reviewed`, `accepted_scope_head_mismatch`, `accepted_scope_head_unreadable`, `accepted_scope_tree_unreadable` or `accepted_scope_worktree_dirty` — when the functional review carries no validated head, when the close is at a head that review never graded, when the evidence tree's checked-out HEAD is not the closing head (a later commit or another detached commit) or that HEAD cannot be read, when the tree cannot be inspected, or when a named file carries uncommitted changes, because each of those would bind the acceptance to bytes the review never graded.

### 3f. Write the verdict file — and seal it

Write the verdict with the `Write` tool to `{verdict_file}`, as JSON in the § "Verdict schema" below, listing in `files_read` every file this round read. Then seal it with the review's own verb, which stamps the reviewer's recorded output onto the file:

```bash
python3 .plan/execute-script.py plan-marshall:phase-6-finalize:review_support author-verdict \
  --plan-id {plan_id} --kind functional --verdict-file {verdict_file}
```

The seal is what makes the verdict the reviewer's: the file's content is bound to the digest the verb recorded, so a later edit of the file — a hand rewrite that turns an unevidenced criterion into a met one — no longer matches, and Step 4 refuses it. Where the freeze applies — the plan carries a criteria snapshot — a verdict the review's own verb did not seal is refused in the same way; a plan predating the freeze has no snapshot and nothing to check the verdict against. Then return the § "Author return".

## Verdict schema

The verdict file is the schema `review_support validate --kind functional` checks — the schema documented in `scripts/review_support.py`, restated here because the author writes it:

```json
{
  "deliverables": [
    {
      "number": 1,
      "verdict": "met | met_with_residuals | not_met | superseded | retired",
      "criteria": [
        {
          "criterion": "the success-criterion text",
          "criterion_id": "C1 — optional; D1.C1 is also accepted",
          "status": "met | unevidenced | not_met",
          "evidence": ["path/to/file.py:42", "test/module/test_file.py::test_name"],
          "fix_kind": "implementation | correction"
        }
      ],
      "residuals": [
        {"description": "what is missing", "consequential": true, "fix_kind": "implementation | correction"}
      ],
      "superseded_by": "D2 | Deliverable 2 — the existing CLOSING successor: not this deliverable, not a cycle, graded met/met_with_residuals",
      "fix_kind": "implementation | correction"
    }
  ],
  "unrequested_changes": [
    {"path": "path/to/file", "consequential": false, "reason": "why it changed", "fix_kind": "implementation | correction"}
  ],
  "self_reports": [
    {"source": "TASK-3 closing note", "claim": "the claim", "holds": false, "reader_acts_on": true, "fix_kind": "implementation | correction"}
  ],
  "files_read": ["path/to/file.py"]
}
```

`deliverables` carries exactly one row per outline deliverable. `residuals` belongs on a `met_with_residuals` row and `superseded_by` on a `superseded` row, where it names an existing closing successor (not the row's own deliverable, not a cycle, graded `met` or `met_with_residuals`). A VALID `retired` row's `criteria` grades are not read — a delta round may carry the previous round's rows forward — so the verdict closes nothing on them; it is accepted only when every frozen criterion of its deliverable carries the operator's own retirement decision, recorded through `criteria-authorize --decision-type retirement`, and it files no `deliverable_not_met` finding. A refusal whose precondition fails is not such a row: the criteria it does carry are graded, a row carrying none is reported as evaluating no criterion, and the verdict closes nothing. `fix_kind` is required on every item that grades `blocking`; a `not_met` deliverable and an `unevidenced` criterion default to `implementation` when it is omitted.

A criterion row answers its frozen criterion by `criterion_id` first, then by exact normalised text. Position is never a match. When the row's `criterion` text is a paraphrase rather than the frozen wording, carry the criterion's id (`C1`; the deliverable-qualified `D1.C1` is also accepted and is checked against the row's own deliverable). A paraphrased row without the id leaves the criterion ungraded and the validator reports the row as `unmatched_criterion` — unless the row's text is a criterion the current outline carries, which is the author grading the outline as it now reads (an operator-authorized rewrite lands there). A verdict sealed before `criterion_id` existed whose row paraphrases a frozen criterion is therefore reported unmatched and cannot close: re-run the round and include the id.

## Author return

```toon
status: success | error
verdict_file: {verdict_file}
message: "<what went wrong — present only on error>"
```

## Step 4: Validate the verdict (inline)

```bash
python3 .plan/execute-script.py plan-marshall:phase-6-finalize:review_support validate \
  --plan-id {plan_id} --kind functional --verdict-file {verdict_file}
```

Branch on the returned TOON:

- **`status: error`** — the verdict file or the outline could not be read. Go to **Step 6 Branch C** with the returned `error` as the reason.
- **`valid: false`** — the verdict breaks the schema. Repair it ONCE, in the inline context: read the returned `errors[]`, re-read through the Step 3a verbs whatever input an error concerns, correct the verdict file with the `Write` tool so it answers each error, re-seal it through the Step 3f verb, and validate again. The repair is author work, so the verifier of Step 5 is still a separate dispatch. A verdict still invalid after that one repair goes to **Step 6 Branch C** with reason `verdict_invalid` and the first error.
- **`valid: false` on an authorship error is NOT repairable.** When an error says the verdict was not written by the review's own verb, or that it was modified after the reviewer wrote it, the file no longer holds what the reviewer recorded and re-sealing it would only launder the edit. Go straight to **Step 6 Branch C** with reason `verdict_modified` and that error. The review runs again from Step 1 with a verdict the author writes and seals afresh.
- **Criteria drift is a finding, not a schema error.** A `valid: true` verdict whose findings carry `criterion_rewritten` or `criterion_deleted` is a round that found work for the next round; it goes through Step 5 like every other blocking round.
- **`valid: true`** — capture `findings`, `facts` and `loop_back_target`. Every `rewrites[]` entry is a criterion the author called `met` without evidence; log it, because the grading changed under the author (quoted per [§ Shell-safe free text](#shell-safe-free-text-in-command-templates)):

  ```bash
  python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
    decision --plan-id {plan_id} --level INFO \
    --message '(plan-marshall:phase-6-finalize:functional-review) Criterion D{deliverable}.C{criterion} claimed met without evidence — graded unevidenced'
  ```

**A clean delta round is followed by the closing round.** When `round_kind` is `delta` and `facts.blocking_count` is `0`, the round does not close on its own evidence — [`review-rubric.md`](../standards/review-rubric.md) § 8. Run the closing round in this same firing: repeat Step 1's attribution call WITHOUT `--delta-step`, then Steps 2, 3 and 4 over every deliverable, and continue to Step 5 with the closing round's result. A delta round WITH a blocking finding needs no closing round; it continues to Step 5 as it is.

## Step 5: Verifier (dispatch from the inline context)

The verifier fires on every round that reached this point, on both author arrangements. Resolve the target exactly as Step 2 does — the resolve emits this firing's own `[DISPATCH]` record:

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
  effort resolve-target --phase phase-6-finalize \
  --workflow plan-marshall:phase-6-finalize/workflow/functional-review.md \
  --plan-id {plan_id} --caller plan-marshall:phase-6-finalize
```

The verifier carries `instructions`, not `workflow`: its task is the adjudication written below, and it reads only the verdict file and the evidence that file cites.

```text
Task: plan-marshall:{target}
  prompt: |
    name: functional-review-verifier
    plan_id: {plan_id}
    skills: []
    instructions: |
      You are the VERIFIER for one round of the functional review. You did not
      author the verdict and must not re-author it: file no finding, edit no file,
      and grade no deliverable the author did not grade.

      The author's verdict is the JSON file {verdict_file}. Read it with the Read
      tool. The validator graded it as follows:

        round_kind: {round_kind}
        blocking: {blocking_count}
        advisory: {advisory_count}
        findings: {findings_rendered}

      Decide TWO questions, in this order.

      (1) IS THE GRADING SUPPORTED BY THE CITED EVIDENCE?
      For each criterion graded met, open the evidence it cites and check that the
      evidence shows the criterion holds. For each deliverable, unrequested change
      and self-report, check that its verdict follows from what the change says.
      Answer false when any grading is not supported, and name it in reason.

      (2) MAY THE ROUND CLOSE?
      Answer true only when no blocking finding remains, the round_kind is full,
      and your answer to (1) is true. Answer false otherwise and name which of the
      three decided it.

      Return exactly this TOON and nothing else:

        status: success
        grading_supported: true | false
        may_close: true | false
        reason: "<one line, <=200 chars, naming what you checked and what decided it>"
    WORKTREE: {worktree_path}
```

`{findings_rendered}` is one line per `findings` entry of the Step 4 return, carrying its `ref`, `kind`, `severity`, `fix_kind` and `title`.

On a parseable return, write the two answers and the reason with the `Write` tool to `{verifier_file}` as JSON:

```json
{"grading_supported": true, "may_close": true, "reason": "the verifier's reason"}
```

On a failed dispatch or an unparseable return, write nothing to `{verifier_file}` and continue — the validator then reads the verifier as absent, which closes nothing. Then validate again with the verifier's answer:

```bash
python3 .plan/execute-script.py plan-marshall:phase-6-finalize:review_support validate \
  --plan-id {plan_id} --kind functional --verdict-file {verdict_file} --verifier-file {verifier_file}
```

On a dispatch that wrote nothing, omit `--verifier-file`. Capture `verifier` (`accepted` / `declined` / `absent` / `malformed`), `may_close`, `loop_back_target`, `findings` and `facts` from this return — they are the round's final answer. `accepted` follows the verifier's first answer: it confirmed the grading. On a round with a blocking finding its `may_close: false` is the answer question (2) requires, so the round still reads `accepted`; `declined` means the verifier rejected the grading, or refused closure on a round without a blocking finding. Log the verifier's answer on the decision log before Step 6 branches — `{reason}` is the verifier's own free text, quoted per [§ Shell-safe free text](#shell-safe-free-text-in-command-templates):

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  decision --plan-id {plan_id} --level INFO \
  --message '(plan-marshall:phase-6-finalize:functional-review) Verifier {verifier}; may_close={may_close} — {reason}'
```

## Step 6: Record the outcome (inline)

Every branch resolves the worktree HEAD immediately before its `mark-step-done` call:

```bash
git -C {worktree_path} rev-parse HEAD
```

Capture the full SHA as `{sha}`.

**Compare against the round's start head before recording.** Compare `{sha}` with the `{start_head}` Step 1 captured: on equality the round examined the tree it records against, so continue to the branch table below with `{sha}`. On mismatch the tree moved under the round (a commit landed between scope resolution and recording) — discard the verdict and re-run the round from Step 1 against the new HEAD instead of recording a verdict about a tree never examined. Log the discard. The `--message` below interpolates the two SHAs, so it is single-quoted per [§ Shell-safe free text](#shell-safe-free-text-in-command-templates) (SHAs are hex, but the rule is structural, not per-value):

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  work --plan-id {plan_id} --level WARNING \
  --message '[WARNING] (plan-marshall:phase-6-finalize:functional-review) HEAD moved under the round ({start_head} -> {sha}) — discarding the verdict and re-running from Step 1'
```

A re-run re-resolves the scope (a delta round over the new paths, or a full round when the record cannot anchor one), re-dispatches the author and verifier, and returns here. Record nothing on the discarded pass — no `mark-step-done`, no finding resolution — so the re-run starts from the step's previous terminal record.

Every branch with a non-empty `{override_heads}` forwards `--fact override_closed_heads={override_heads}`, so a retrospective can name every head that shipped past the round cap without a review. A branch with an empty list omits the fact.

| Validator `may_close` | Final round | Branch |
|-----------------------|-------------|--------|
| `true` | full | A — the round closes |
| `false` | any | B — the round loops back |

`may_close: true` already requires a valid verdict with no blocking finding and an accepted verifier, and Step 4 never lets a clean delta round reach this point, so the final round of a closing firing is always a full one.

### Branch A — the round closes

Resolve the findings earlier rounds of this review filed, which this round's verdict no longer holds as blocking — first the blocking findings, then the state findings, each `--detail` quoted per [§ Shell-safe free text](#shell-safe-free-text-in-command-templates):

```bash
python3 .plan/execute-script.py plan-marshall:manage-findings:manage-findings qgate resolve-by-rule \
  --plan-id {plan_id} --phase 6-finalize --rule functional-review \
  --resolution taken_into_account \
  --detail 'functional review closed at {sha}: the verifier accepted a verdict with no blocking finding'
```

```bash
python3 .plan/execute-script.py plan-marshall:manage-findings:manage-findings qgate resolve-by-rule \
  --plan-id {plan_id} --phase 6-finalize --rule functional-review-state \
  --resolution taken_into_account \
  --detail 'functional review closed at {sha}: the verifier accepted the verdict and answered may_close=true'
```

On a non-`success` return from either call, do NOT record `done`: surface the returned error and halt.

Advisory findings are not filed — a pending finding blocks the merge — and reach the reader through the step's facts and the decision log, one line each — `{title}` is the review's free text, quoted per [§ Shell-safe free text](#shell-safe-free-text-in-command-templates):

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  decision --plan-id {plan_id} --level INFO \
  --message '(plan-marshall:phase-6-finalize:functional-review) Advisory {kind} at {ref} — {title}'
```

On a non-`success` return from any advisory line — a `status: error` TOON or a non-zero exit — do NOT record `done`: surface the returned error and halt. The decision log is the only place an advisory reaches the reader, so a close recorded over a line that was not written would drop the advisory without trace.

Then record the close, with `--display-detail` quoted per [§ Shell-safe free text](#shell-safe-free-text-in-command-templates):

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status mark-step-done \
  --plan-id {plan_id} --phase 6-finalize --step default:functional-review --outcome done \
  --display-detail 'functional review clean: {deliverables_reviewed} deliverables, {advisory_count} advisory' \
  --fact acceptance={verifier} --fact may_close=true --fact work_performed=true \
  --fact round_kind={round_kind} \
  --fact deliverables_reviewed={deliverables_reviewed} --fact criteria_checked={criteria_checked} \
  --fact files_read={files_read} --fact deliverables_met={deliverables_met} \
  --fact deliverables_met_with_residuals={deliverables_met_with_residuals} \
  --fact deliverables_not_met={deliverables_not_met} --fact deliverables_superseded={deliverables_superseded} \
  --fact deliverables_retired={deliverables_retired} \
  --fact criteria_unevidenced={criteria_unevidenced} --fact unrequested_changes={unrequested_changes} \
  --fact false_self_reports={false_self_reports} \
  --fact blocking_count={blocking_count} --fact advisory_count={advisory_count} \
  --fact override_closed_heads={override_heads} \
  --head-at-completion {sha}
```

Every `{…}` count is the value of the same-named key in the Step 5 validator `facts`. The `--fact override_closed_heads` line is conditional: include it only when `{override_heads}` is non-empty, and drop it otherwise.

### Branch B — the round loops back

The round does not close. File the blocking findings before the outcome is recorded.

**On a full round**, first resolve the blocking findings earlier rounds filed — this round re-examined every deliverable, so its blocking set is the whole of what still blocks, and a finding it still holds is re-filed below as pending (`--detail` quoted per [§ Shell-safe free text](#shell-safe-free-text-in-command-templates)):

```bash
python3 .plan/execute-script.py plan-marshall:manage-findings:manage-findings qgate resolve-by-rule \
  --plan-id {plan_id} --phase 6-finalize --rule functional-review \
  --resolution taken_into_account \
  --detail 'superseded by the functional review round at {sha}'
```

A delta round resolves nothing: it examined only part of the change, so a finding outside its scope still stands.

**A pre-marker `taken_into_account` record is `kept` on a re-file.** A record resolved before `resolution_source` existed carries no marker, so an identical re-file is `kept` — the fail-closed direction, because an operator Hold and a legacy rule supersession are indistinguishable by data. The escape is explicit: `qgate resolve --plan-id {plan_id} --phase 6-finalize --hash-id {hash_id} --resolution pending --detail "<why>"`, then file it again (or accept it).

File every `findings` entry whose `severity` is `blocking`, one call each — `{ref}` and `{title}` are the review's free text, so `--title` and `--detail` are quoted per [§ Shell-safe free text](#shell-safe-free-text-in-command-templates):

```bash
python3 .plan/execute-script.py plan-marshall:manage-findings:manage-findings qgate add \
  --plan-id {plan_id} --phase 6-finalize --source qgate --type bug \
  --title '{kind} at {ref}' --detail '{title} [fix_kind {fix_kind}]' \
  --rule functional-review --component plan-marshall:phase-6-finalize --severity error
```

Advisory findings are not filed — a pending finding blocks the merge — and reach the reader through the step's facts and the decision log, one line each, quoted per [§ Shell-safe free text](#shell-safe-free-text-in-command-templates):

```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \
  decision --plan-id {plan_id} --level INFO \
  --message '(plan-marshall:phase-6-finalize:functional-review) Advisory {kind} at {ref} — {title}'
```

On a non-`success` return from any advisory line — a `status: error` TOON or a non-zero exit — do NOT record the loop-back: surface the returned error and halt. The decision log is the only place an advisory reaches the reader, so a loop-back recorded over a line that was not written would drop the advisory without trace.

**When the verifier did not accept**, also file one state finding naming which situation it was — `verdict_refused` (`verifier: declined`), `verifier_unavailable` (`verifier: absent` or `malformed`). The fixed rule key is what lets the closing round, or an operator close, resolve it. `{reason}` is the verifier's free text, quoted per [§ Shell-safe free text](#shell-safe-free-text-in-command-templates):

```bash
python3 .plan/execute-script.py plan-marshall:manage-findings:manage-findings qgate add \
  --plan-id {plan_id} --phase 6-finalize --source qgate --type bug \
  --title '{state} at functional-review' --detail '{reason}' \
  --rule functional-review-state --component plan-marshall:phase-6-finalize --severity warning
```

On a return from any `qgate add` that is not in `QGATE_PERSIST_OK` — the partition of `success`, `deduplicated`, `reopened` and `kept`, which all mean the finding IS in the store — do NOT record the loop-back: surface the returned error and halt — a loop-back whose findings are not in the store points the next round at nothing. A re-filed blocking finding comes back `reopened`, because the round's own rule-keyed `taken_into_account` resolution is a supersession (`resolution_source: rule`); the re-file is therefore pending and an operator close can accept it. A `taken_into_account` record an operator Hold wrote carries no such source and is kept.

**Select the target.** The target is the validator's `loop_back_target` when it is `5-execute` or `6-finalize`. A round with no blocking finding that loops back only because the verifier did not accept has `loop_back_target: none`; its target is `6-finalize` — the next round is a re-review of the diff in hand.

**On target `5-execute`**, every blocking finding with `fix_kind: implementation` becomes one fix task. Allocate each through the two-step add:

```bash
python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks prepare-add \
  --plan-id {plan_id}
```

Write the fix task's definition to the returned path with the `Write` tool, in the task-definition format `manage-tasks` documents for `prepare-add`: a title naming the finding's `ref`, a description carrying its `title` and the deliverable it belongs to, and that deliverable's number. Then commit it:

```bash
python3 .plan/execute-script.py plan-marshall:manage-tasks:manage-tasks commit-add \
  --plan-id {plan_id}
```

The correction findings ride along with the fix tasks ([`review-rubric.md`](../standards/review-rubric.md) § 6). Then move the plan back to execute BEFORE the outcome is recorded:

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status set-phase \
  --plan-id {plan_id} --phase 5-execute
```

On target `6-finalize`, make no `set-phase` call — the dispatcher replays this step inline.

**A correction committed on that replay names this step.** A correction-only round — a false note, a stale document line, a one-line amendment — reaches `6-finalize`, where the correction is applied to the branch in hand ([`review-rubric.md`](../standards/review-rubric.md) § 6). Whichever party applies it commits it through the gate-bearing `git-workflow commit` verb with `--step default:functional-review`, so the `6-finalize` source-commit gate sanctions the commit under the step that owns the review. The same rule binds the code review's correction replay, which passes `--step default:code-review`. Neither id is improvised: both name a step of the plan's composed manifest, which is the only step source the gate accepts.

Record the loop-back. `{acceptance}` is the validator's `verifier` value, and `--display-detail` is quoted per [§ Shell-safe free text](#shell-safe-free-text-in-command-templates):

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status mark-step-done \
  --plan-id {plan_id} --phase 6-finalize --step default:functional-review --outcome loop_back \
  --loop-back-target {target} \
  --display-detail '{verdict}' \
  --fact acceptance={acceptance} --fact may_close=false --fact work_performed=true \
  --fact round_kind={round_kind} \
  --fact deliverables_reviewed={deliverables_reviewed} --fact criteria_checked={criteria_checked} \
  --fact files_read={files_read} --fact deliverables_met={deliverables_met} \
  --fact deliverables_met_with_residuals={deliverables_met_with_residuals} \
  --fact deliverables_not_met={deliverables_not_met} --fact deliverables_superseded={deliverables_superseded} \
  --fact deliverables_retired={deliverables_retired} \
  --fact criteria_unevidenced={criteria_unevidenced} --fact unrequested_changes={unrequested_changes} \
  --fact false_self_reports={false_self_reports} \
  --fact blocking_count={blocking_count} --fact advisory_count={advisory_count} \
  --fact override_closed_heads={override_heads} \
  --head-at-completion {sha}
```

The `--fact override_closed_heads` line is conditional here as well: include it only when `{override_heads}` is non-empty.

`{verdict}` is `functional review found {blocking_count} blocking over {deliverables_reviewed} deliverables, {advisory_count} advisory` when the round has a blocking finding, and `functional review not closed: verifier {verifier}` when it has none.

A loop-back is a productive non-completion, not a failure: the round examined the change and handed back work for the next round. It is never recorded `failed`.

### Branch C — the review could not run

Reached when an input could not be read, the author failed, or the verdict stayed invalid after its one repair. Nothing was evaluated, so the step records the **not-run** state of [`review-rubric.md`](../standards/review-rubric.md) § 11 — never a clean verdict — with `work_performed=false`.

The outcome is `loop_back` to `6-finalize`, and the choice is load-bearing. A `done` would close a review that never ran. A `failed` leaf record does not stop the dispatcher's step loop, so `push` would run next and ship the change unreviewed. `loop_back` is the outcome that stops the loop advancing past this step and re-fires it on the next entry, bounded by this step's round budget — so an input that stays unreadable halts the run for the operator rather than letting the push through.

File the not-run state first, so the store carries it and an operator close resolves it with the other state findings. `{reason}` may be a script's error text, so `--detail` here and `--display-detail` below are quoted per [§ Shell-safe free text](#shell-safe-free-text-in-command-templates):

```bash
python3 .plan/execute-script.py plan-marshall:manage-findings:manage-findings qgate add \
  --plan-id {plan_id} --phase 6-finalize --source qgate --type bug \
  --title 'not_run at functional-review' --detail '{reason}' \
  --rule functional-review-state --component plan-marshall:phase-6-finalize --severity warning
```

```bash
python3 .plan/execute-script.py plan-marshall:manage-status:manage-status mark-step-done \
  --plan-id {plan_id} --phase 6-finalize --step default:functional-review --outcome loop_back \
  --loop-back-target 6-finalize \
  --display-detail 'functional review not run: {reason}' \
  --fact work_performed=false \
  --head-at-completion {sha}
```

When `rev-parse` itself failed, omit `--head-at-completion` rather than forwarding an unresolved value, and append `; HEAD unresolvable` to the detail.

## Operator override and the rounds that follow it

When this step's round budget is spent, the operator either grants another round or closes the review with `manage-status loop-back close --step functional-review`, which records `may_close=operator_override` at the head the operator judged and resolves this step's `functional-review-state` findings. The override closes ONLY that head ([`review-rubric.md`](../standards/review-rubric.md) § 8):

- A later fix commit advances HEAD past the override-closed record, so the dispatcher's HEAD-dependency check re-fires this step, and `attribution` scopes the firing as a delta round over the files the commit touched. The re-fire comes from the HEAD advance, not from a loop-back admission, so it spends no round from this step's budget.
- Step 1 READS the override-closed heads that `manage-status loop-back close` records when the operator closes the review; the close is the list's owning writer, and every later record carries the list as `override_closed_heads`.

## Round-loop termination

The step's record holds exactly one of four things, and they are different records:

- **Closed** — Branch A: a full round with no blocking finding that the verifier accepted (`may_close=true`).
- **Looped back** — Branch B: the round found work for the next round, or the verifier did not accept (`may_close=false`, `work_performed=true`).
- **Not run** — Branch C: nothing was evaluated (`work_performed=false`, outcome `loop_back`), so the run cannot advance to the push until the review runs.
- **Closed by the operator** — `manage-status loop-back close`, recorded with `may_close=operator_override`. This is not a closed review and is never reported as one.
