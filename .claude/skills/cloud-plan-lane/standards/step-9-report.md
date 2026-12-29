## Step 9 — Final step: verify this contract was followed

**The last committed action of every run.** Its report sections (this contract-check and the "what
have we learned" below) are written and pushed at Step 8 condition 4, as the final pre-merge commit,
because they must land in the PR — a queued branch can no longer be pushed to. Only the merge-landing
confirmation happens after, recorded to the operator rather than into the report. Re-read this skill
and check each step against what actually happened, confirming both that the step was performed and
that its artifact exists on disk:

| Step | Artifact that proves it |
|---|---|
| 1 Skills loaded | Named in the report |
| 2 Branch | Branch exists **on `origin`** — the harness-assigned `claude/*` branch, or one this run cut from `origin/main` with a prefix from the closed set; the report names which |
| 3 Plan directory | `doc/plans/{epic}/{plan-name}/plan.md` exists, and opens with the first-instruction block |
| 4 Implement | Commits carry the trailer; deliverables addressed |
| 4 Per-commit gate | Every commit touching `*.py` was preceded by a clean quality gate — a `total_issues: 0` / empty `errors[]` executor log, or the direct `./pw` tools each reporting clean (`ruff`/`mypy`/SPDX passed) |
| 4 Pushed | No unpushed commit remains (`git status -sb` reports no `ahead`) |
| 5 Build gate | Report states the git-derived Python-change verdict and the build outcome |
| 6 Verification sub-agent | Findings and dispositions in the report; **which of the two exits ended the loop** — named with the same `verifier-clear` / `budget-exhausted` token the report header carries, plus the `non-converging` qualifier where it applies (§ Report) — the **budget that applied** (five, or the plan's) with **every extension and who granted it**, and the round that stopped it. Where the budget ran out with an operator reachable, that the boundary question was **put to them** and what they answered; where it ran out headless, that fact and the fallback taken. On the verifier exit: **the verifier's own last answer** — never the author's verdict — and the **evidence stronger than a read** it rests on, named. On the budget exit: that fact, with everything A forbids **fixed** regardless and what closing each remaining B survivor would take. Either way: each survivor — and each behavioural finding left `deferred` — listed individually with its (a) proof or (b) bound and confirmation it was **re-put to the verifier** in the stopping round; whether the late rounds' findings were **narrower and not merely fewer**; the **residue to assume remains**; and `Outcome` still reporting the deliverables, not the loop (§ Step 6, "When the loop stops") |
| 7 PR cycle | PR exists; every comment dispositioned in the report; the participation table carries a verdict per reviewer and a `Reopens?` value wherever § Report requires one, and every `silent` verdict records one of three: what its recovery check found; that the PR carried `skip-bot-review` when the reviewers were triggered **and still carries it** and this reviewer honours the label, so no recovery was owed; or that the label was applied immediately after creation (`applied-late`), so the reviewers fired but no recovery was owed once it was on. The row also records the coverage-loss phrase for the label state, per § Step 7: **PR-open review missed** where the label was on at PR-open, **post-open reviews suppressed** where the PR was created open and labelled after. Take the phrase from the state, never from whether a removal happened later — a PR that was `applied-late` and then stripped is still the second phrase. An `unreadable` verdict means condition 3 is NOT established — the row is reported as **not done**, whatever the merge outcome |
| 8 Merge gate | Conditions 1–4 and 6 met and auto-merge armed; where the base had advanced, the report names the shape used, the merge commit tested, and the gate's result on it (condition 2) — and a condition 2 that failed closed is reported as **not established**, with nothing armed. Either `state: MERGED` was confirmed after arming, **or** the session could not self-wake to watch the queue (§ Cloud session affordances) and delegated the landing to the orchestrator's collect — both are completed, neither is partial (§ Step 8). The merge commit is recorded to the operator, not in the pre-merge report |
| 8 Bridge | No **status or bookkeeping** write landed under `doc/plans/` outside this plan's own directory — no ledger, no status file, no other plan's directory was touched; a **declared-deliverable** edit to a shared lane doc (e.g. a `README.md`) is permitted — and the report carries the PR number and per-deliverable outcome the orchestrator will collect from |
| 9 This check | Its result appended to the report |
| 9 What have we learned | A contract-change proposal presented to the operator, or a recorded "none, because …" |

Any step that was skipped, or whose artifact is missing, is reported as **not done** — do not
retroactively narrate it as complete. If a step can still be completed, complete it and re-check.

**Re-verify every report claim about the working tree.** Claims about the *diff* are re-derived by the
sweeps in § Step 6; claims about the *filesystem* are not — and the run's own build gate mutates the
very tree the report describes. No gate can catch this, because the claim is about the filesystem
rather than the code: the suite stays green while the sentence goes false. The build gate itself
creates `.plan/execute-script.py` and `.plan/temp/`, for example.

**Re-verify every HISTORY claim too, whenever this run rebased.** A commit SHA quoted anywhere — a
prior `report-NN.md`, this run's own report, a commit message, the PR description — is a claim about
the branch under review, and a rebase makes every one of them false at once (§ Step 2, "A run resumed
in a NEW session"). It is the same shape as the tree claim above and equally invisible: the suite
stays green, the diff is unchanged, and only the citations rot. Re-derive each against the
current branch at the moment of the claim.

So three claim classes, and only one is covered for free: **diff** claims are re-derived by the § Step
6 sweeps; **tree** and **history** claims are not, and are re-checked here.

### What have we learned

Then ask the second question: **should this contract itself change?** The run just exercised it end
to end, which is the only moment its gaps are visible.

Propose a change only where **this run produced the evidence** — a step that was ambiguous in
practice, a step whose artifact could not be produced as written, a command that did not work in the
actual environment, a failure mode the contract does not catch, or a step that turned out to be
unnecessary. Speculative improvements are not proposals; a proposal names what happened.

If there is something worth changing:

1. **Present it to the operator** with the evidence from this run and the concrete proposed edit.
   Never self-approve a change to the contract that governs you.
2. On approval, ship it as a **separate PR** — its own `chore/` branch, touching only the skill (and
   `AGENTS.md` or `CLAUDE.md` if the change reaches them):

   ```bash
   gh pr create --title "chore(cloud-plan-lane): {what changed}" --body-file {file} \
     [--label skip-bot-review, if the table says so]
   ```

   On the MCP path that command is the draft route — create as draft, label, undraft (§ Step 7) —
   because the label must be on before the PR is visible to the reviewers.

   **Run § Step 7's decision table for the label** — do not assume the answer, and do not reason
   about which class these paths fall in from here; the table says. Whatever it gives, the remaining
   scrutiny here is step 1 above: this is the one PR the operator approved before it was written.

Keep it out of the plan's own PR. Two changes with different review audiences in one diff means
neither gets read properly, and it couples a contract amendment to whether the plan lands.

Record the outcome in the report either way — including "no contract change proposed", with the
reason. A run that examined the contract and found nothing is a different fact from a run that never
looked.

## Report

**Write one report per run**, as the run proceeds — not reconstructed at the end. Persist it at:

```text
doc/plans/{epic}/{plan-name}/report-NN.md
```

`NN` is the next free two-digit ordinal in that directory (`report-01.md`, `report-02.md`, …).
Selecting "next free" and then writing is not atomic — two concurrent runs can pick the same ordinal
and one silently overwrites the other's findings. **Create the file exclusively** (fail if it
exists, then retry the next ordinal) rather than checking-then-writing. A
resumed or re-entered run gets its **own** report; never overwrite an earlier one.

The report is committed on the plan's branch, so it lands with the PR.

Required content:

```markdown
# Run report — {plan-name} (run NN)

**Date (UTC):** …    **Branch:** …    **PR:** …    **Outcome:** completed | partial | blocked

> **Verification loop exit:** `{exit}` [`, non-converging`]

**The schema is a primary exit plus an optional qualifier — not a three-value enum.** `{exit}` is
exactly one of **`verifier-clear`** or **`budget-exhausted`**, because § Step 6 defines exactly two
ways the loop ends. **`non-converging`** is a *qualifier* appended to either, and it is appended
whenever the late rounds' findings were not narrower — which § Step 6 already requires the stop record
to state. It is a qualifier rather than a third exit because it answers a different question: the exit
says *what stopped the loop*, the qualifier says *whether the loop was still finding things when it
stopped*. Both combinations are real — a budget can run out on a converging loop, and a verifier can
answer "nothing remains" on a loop whose previous round was still finding defects.

Write it exactly as `**Verification loop exit:** budget-exhausted, non-converging` or
`**Verification loop exit:** verifier-clear`. Use these same two tokens and this same qualifier in the
§ Step 6 stop record and the § Step 9 contract-check row; do not paraphrase them into other wording.

## Skills loaded
…

## Deliverables
Per deliverable: what was done, in which commit, and its verification state.

## Collateral
Every file the branch changed that the plan's § Expected surface does not name. **Derived, never
recalled**: run `git diff --name-only {base}...HEAD` against the branch base and subtract the
Expected surface; whatever is left is this section, one row per path with why it changed. Naming the
substrate is part of the record — the diff command and the § Expected surface it was reconciled
against — so a later reader can re-run the subtraction rather than trust the list.

An empty section states the two populations it was derived from (`N` changed paths, `M` expected),
never a bare "none": a subtraction that was never performed and one that came out empty are
indistinguishable otherwise. A production file touched in passing — a resolver a fix reached through,
say — is the case this exists to catch: it is invisible to a Deliverables section organized by
deliverable, and it is exactly what a reviewer of the next change needs to know was moved.

## Build gate
The `git diff --name-only origin/main...HEAD -- '*.py'` verdict, and the build result — or
"no buildable footprint, build skipped".

Then the stale-base re-verification (§ Step 8 condition 2): the `git rev-list --count HEAD..origin/main`
figure at the gate, and — when it was non-zero — which shape was used (merged on the branch and pushed,
or gated on a throwaway branch with the PR head left untouched), **the merge commit that was tested**,
and the gate's result on that merged tree. A zero count is recorded as the measurement it is ("base
current at the gate"), not left unstated: an absent line is indistinguishable from a check that was
never run. Where the condition failed closed — a failed fetch, a conflicting merge, a red merged-tree
gate — the report names the command that failed and states that condition 2 was **not established**.

## Findings
Every finding from the verification sub-agent, from CI, and from PR review — each with source,
description, and disposition (fixed / rejected-with-reason / deferred / **survivor**). An empty
section states what was checked to reach it.

⛔ **A disposition that survives only on the PR thread is NOT recorded.** Answering a reviewer in the
conversation and moving on feels like closing the finding, and it closes nothing: the branch is
deleted after merge, the orchestrator's collect step reads this report and never opens the thread, and
a review comment is not part of the diff. The reply is a courtesy to the reviewer; the row here is the
record. So **every** review-cycle disposition is carried into this table **before the merge gate** —
that is, before the pre-merge report commit (§ Step 8 condition 4), because the report is frozen the
moment auto-merge is armed and a thread-only disposition can no longer be rescued after it. A finding
answered on the thread and absent from this table is reported as **not dispositioned**, whatever the
thread says.

The same holds for a finding a reviewer raised and the run declined: `rejected-with-reason` belongs
here with its reason, not only in the reply that carried it.

Then the stop record (§ Step 6, "When the loop stops"):

- **which of the two exits ended the loop**, named with the header's own token (`verifier-clear` or
  `budget-exhausted`, plus `non-converging` where it applies) — the verifier's answer, or a spent budget no operator
  extended — the budget that applied (five, or the plan's), every extension granted and by whom, and
  which round stopped it. A budget exhausted with a reachable operator records the boundary question
  and its answer; one exhausted headless records that there was nobody to ask;
- on the **verifier exit**: **the verifier's own last answer**, since the run does not assert the stop
  on its own authority, and **the evidence stronger than a read** that answer rests on — the
  differential run, fuzz sweep, mutation campaign or branch enumeration, named;
- whether the late rounds' findings were **narrower and not merely fewer** — about the run's own
  report and plan documents rather than the shipped change — or were not: stated as the observation
  it is, never as a licence to stop;
- one row per **survivor, and per behavioural finding left `deferred`**, each either (a) proved
  equivalent, with the proof, or (b) bounded, with the bound and the promise it stays outside of, and
  each confirmed **re-put to the verifier** in the stopping round rather than carried forward unread;
- **what residue to assume remains** — the deliverables should be read as still carrying defects of
  the kind the last round found, and the report says so rather than implying the last round exhausted
  them;
- on the **budget exit**: that the rounds ran out and were not extended — naming which case it was,
  an operator who answered "stop" or no operator to ask — with everything A forbids fixed regardless,
  and what closing each remaining B survivor would take. `Outcome` is unaffected either way: it
  reports the deliverables, not the loop.

A run that fixed everything says so, and has no survivor rows.

### Mutation register

Where a round's evidence was a mutation campaign, register **which mutations were actually applied
and what each one did to the suite** — one row per mutation, composed from the sweep's **observed
failure list**: the names of the tests that went red under it. ⛔ Never from a count written beside
the result. "3 of 4 mutations caught" is a summary of a list the report does not carry, so nothing
downstream can check it, and it reads identically whether the sweep ran or the sentence was typed.

| Mutation (what was changed, where) | Tests observed red | Verdict |
|---|---|---|
| … | the test names, or `none` | `caught` / `survived` / `not re-derivable` |

A mutation whose effect **cannot be re-derived against the landed tree** takes `not re-derivable` and
says why — the code it mutated was itself rewritten later in the run, the sweep ran against a tree the
branch no longer contains. That is a stated outcome, not a reason to carry the earlier verdict
forward: a `caught` copied from a superseded tree is a claim about code that no longer exists.

**Both derived figures here and in § Collateral are taken AFTER the review cycle closes**, immediately
before the pre-merge report commit (§ Step 8 condition 4) — not at the moment the sweep ran. Review
fixes change the diff and can change what a mutation does, so a figure measured mid-cycle describes a
tree the PR does not contain, and no gate can catch it: the suite stays green while the row goes
false.

⭐ **The exit belongs in the report HEADER, not only in this stop record.** `Outcome` reports the
deliverables and says nothing about the loop, so a run that stopped because it ran out of rounds
carries the same `Outcome: completed` as one that stopped on a verifier's all-clear — and `Outcome` is
what a collector reads. Naming the exit in the header (above) costs one line and makes the difference
visible without hunting for this section. **A `non-converging` loop is the case that most needs
saying**: the useful signal is not "verification finished" but *"each round is still finding defects at
the same rate, and the rate is not decaying."*

## Reviewer participation
The expected reviewer population **derived from configuration** — the `author_login` of each
`marketplace/bundles/plan-marshall/skills/automatic-review/standards/{bot_kind}.md` registry doc —
never a list transcribed here. One row per
reviewer, each verdict derived from the stored comment bodies (§ Step 7), never from a check state or
a summary:

| Reviewer (`author_login`) | Class — ⛔ **do not enumerate the values here**: read them from § Step 7's *Record per-reviewer participation* subsection, which is their single definition | Verdict — ⛔ **do not enumerate the values here either**: read them from the verdict table in that same § Step 7 subsection. Annotate `(suppressed by label)` where § Step 8 condition 5 calls for it | Reopens? — ⛔ **do not enumerate the values here**: read them from § Step 7's *Every verdict that reports no review also records whether it reopens* subsection, which is their single definition. Blank for a completed review, and blank where the label suppressed this reviewer's invitation and was still in place at the gate — a PR-open-only reviewer on an `applied-then-removed` PR takes `no`, not blank | Body evidence / reason — including **which publish surfaces this verdict was read from** (§ Step 7; a verdict naming none is `unreadable`, not `silent`), and for an **errored-surface** `unreadable`, the surface and the error, plus whatever positive control was taken |
|---|---|---|---|---|
| … | … | … | … | … |

State the coverage as the three named ratios § Step 8 condition 5 defines — required, optional, and
overall, each written against its own denominator — never as one bare figure, and state whether the
§ Step 8 shortfall disclosure fired and what it said.

Where a reviewer was `rate-limited` with `Reopens? yes`, add its **retry log** — one row per attempt,
each carrying the time, the notice the attempt drew, and the wait-plus-jitter that preceded it:

| # | Waited before it | Attempt time | Notice returned |
|---|---|---|---|
| … | window + jitter | … | … |

An attempt that was made and refused is different evidence from one that was never made, and only
this log distinguishes them. State the budget that applied (six, per § Step 7) and how many attempts
were spent.

**On every PR, labelled or not, name which arm of § Step 8 condition 6 was satisfied** — the arm
**token**, in that condition's spelling. ⛔ **Do not enumerate the arms here**: a list at this
distance goes stale. Read them from condition 6. A record that cannot name the
arm cannot be checked against the gate. Some arms are reached with no retry log at all; the log's
presence is not what names the arm.
Where a `silent` verdict triggered the recovery check (§ Step 7), record what the check found and
whether the reviewer was recovered; where the PR carried `skip-bot-review` when the reviewers were
triggered, record that instead — no check was owed. Add the coverage-loss phrase for the label state
alongside the arm — **PR-open review missed** where the label was on at PR-open, **post-open reviews
suppressed** where the PR was created open and labelled after (§ Step 7 — they name opposite losses,
and the phrase follows the state, not a later removal). Where a verdict is `unreadable`, state plainly that merge-gate
condition 3 was **not established** and say whether the merge proceeded anyway on an operator
instruction — an overridden gate is reported as overridden, never as met.

## Cost
What the run cost, each figure carrying its **population** — a bare number that merely looks
comparable is worse than none:

- **Tokens:** … (source named) — or "not available to the agent in this session", stated plainly.
- **Wall-clock:** … (source named — e.g. run start/end timestamps).
- **Population:** what these figures count (e.g. "this single Claude Code cloud session's usage as the
  harness counts it"). ⛔ This is **NOT comparable** to a plan-marshall `metrics.toon` total: a
  `metrics.toon` total counts the orchestrator-plus-agent dispatch tree under plan-marshall's own
  per-task billing boundary, which a single interactive cloud session does not share. If the figures
  cannot be made comparable, **say so here** rather than presenting a number that implies parity.

## Contract check (Step 9)
Per-step verdict, and any step reported as not done. Which GitHub access path was used, and which
branch form was used (harness-assigned or run-created). The `skip-bot-review` decision, as five
facts: **(1)** the state — `applied-at-creation`, `applied-late` (the PR-open trigger had already
fired), `not-applied`, or `applied-then-removed` (with what triggered the removal); **(2)** the arm
token from § Step 7's decision table, in that table's spelling (⛔ do not enumerate the arms
here); **(3)** whether the label was read back; **(4)** where a label was applied, whether suppression was **verified**
or **unverified** (§ Step 7's draft route, where the governing config could not be read) — `n/a`
where no label was applied; and
**(5)** the disclosure made to the operator before creation — or that no operator was reachable. The creation-time half of it cannot be taken back — the
reviewers fire on open — so it leaves a record even though the label itself can later be removed
(§ Step 7). A cloud run **never owes** a
`/sync-harnesses` — it is a machine-local build step, not a debt a cloud run records (§ Scope and
precedence).

## What have we learned (Step 9)
The proposed contract change and its evidence from this run, and whether the operator accepted it —
or "none proposed", with the reason.

## Residue
Anything left open, and where it should go next.

An **empty** § Residue names the population it was derived from — the finding rows scanned, the
review comments read, the survivor rows carried — never a bare "none". "Nothing left open" over a set
nobody enumerated reads exactly like "nothing left open" over a set that was checked, and this is the
section a collector trusts to decide whether the plan is finished.
```

A finding is recorded **per instance**, not bundled: three occurrences of one defect are three rows.
