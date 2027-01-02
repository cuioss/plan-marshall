# Recovery Patterns

First-line responses for recovering an active plan worktree when external state shifts during phase-5-execute.

## Symptom: origin/main advances mid-plan, same files in disjoint regions

`origin/main` advances while the plan is mid-flight, and the new commit modifies the same files the plan is editing — but in different functions, sections, or blocks. A naive `git rebase origin/main` triggers conflict prompts even when there is no semantic conflict, and ad-hoc "fix the conflict" rounds regularly drop staged work or introduce regressions.

## Solution: stash + merge + pop

A repeatable three-move recovery handles the common case (same files, disjoint regions) cleanly without merge-conflict UI:

```bash
git -C {worktree_path} stash push -u -m "pre-merge-recovery"
```

```bash
git -C {worktree_path} merge origin/main
```

```bash
git -C {worktree_path} stash pop
```

`stash push` captures the plan's working-tree edits (including new untracked files via `-u`); `merge origin/main` brings the unmodified regions of the touched files up to date; `stash pop` re-applies the plan's edits on top. When the regions are disjoint, git's three-way merge of the stashed working tree resolves automatically with no conflict markers.

Each command is a separate Bash invocation — the one-command-per-call hard rule prohibits chaining with `&&`, `;`, or newlines.

## When this works

- Both sides modify the SAME files but in DISJOINT regions (different functions, different sections, different blocks).
- The plan's edits are still in the working tree (uncommitted) — they are exactly what `stash push` captures and what `stash pop` re-applies.
- `-u` is essential when the plan has produced new untracked files (new task files, generated artefacts, new test fixtures) that must survive the merge.

## When this does NOT work

- Both sides edit the SAME region of the SAME file. `stash pop` will surface a real conflict that needs human resolution. Use the same merge-conflict tooling you would use for any in-region collision; the stash-and-pop pattern provides no shortcut.
- The plan's edits are already committed on the working branch. Use `git -C {worktree_path} merge origin/main` (or `git -C {worktree_path} rebase origin/main`) directly — the stash dance is unnecessary and `stash pop` would be a no-op.
- The merge has destructive intent (e.g. you want origin/main to overwrite the plan's edits). Stash + merge + pop preserves the plan's edits; pick a different recovery if that is wrong.

## Why prefer this over rebase

`git rebase origin/main` rewrites every plan commit, which on a long-running plan means re-resolving the same disjoint-region case once per commit. The stash-and-pop sequence applies the resolution exactly once, against the working tree, and leaves history unchanged. For phase-5-execute mid-run recoveries this is the lower-risk path; rebases remain appropriate for pre-PR cleanup of commit history during phase-6-finalize.

## When to fall back

Keep these as explicit fallbacks when the disjoint-region precondition above does not hold:

- `git -C {worktree_path} rebase origin/main` — appropriate for pre-PR history cleanup, or when the plan has already committed its edits.
- Manual conflict resolution with the project's preferred merge tooling — the only correct path when both sides edit the same region of the same file.

## Symptom: a task over a large file exhausts its envelope (`partial_envelope`)

The envelope running a task whose write target is a large file exhausts its context, observed in one of two ways: a no-progress reclassification by [`../../plan-marshall/workflow/execution.md`](../../plan-marshall/workflow/execution.md) § B7 (the dispatch closed no task and consumed the budget), or a `harness_cancellation` whose recorded reason names the host context-window limit. Classify the failure as **`partial_envelope`** — a named cause, not an opaque budget error. The cause is that the task's edit spans more of the file than one envelope can hold, not that the task or its verification failed; the re-dispatched envelope repeats the same overrun because nothing narrowed its surface. A zero completion without that evidence — a handed-back build, a verification failure, a triage return, or a cancellation for another reason — is not this cause and takes its own path.

**Remedy — apply the batch split.** Re-dispatch the remaining work as narrow batches, one verification-boundary group per run, instead of re-running the whole-file task:

1. Partition what remains by method (source code) or region (documentation, configuration) using the region-declaration shape owned by [`../../phase-4-plan/standards/large-file-task-split.md`](../../phase-4-plan/standards/large-file-task-split.md) § "Region declaration shape". That standard is also the single owner of the threshold that defines a large file — the number is not repeated here. Split only down to a **verification boundary**: a method too large splits across complete statement groups (each leaves the method compilable), a documentation section at paragraph boundaries, a configuration block at top-level key groups, and a method whose edit cannot be partitioned at a compilable boundary is not split further — report that blocker instead of producing batches that cannot pass verification. Before creating anything, check the task ledger for replacements an interrupted recovery already created for this stalled task (same deliverable and stall) and reuse them; adding a second set would double the work.
2. Each batch reaches a verified, committable state on its own — compile / test / lint / documentation check for the files it names — so every envelope closes at least one task instead of returning a completed-delta of zero. Every batch, including each within-method statement group, must meet this rule; a group that would not verify on its own belongs to the batch it needs. The commit follows the chain-tail predicate on the batch's own edges (Step 10a, [`../SKILL.md`](../SKILL.md)): an ordered same-file chain commits at its last batch, while independent batches of different files each reach their own chain-tail and commit there; a batch does not promise a mid-chain commit. A change that spans files (a rename and its callers) is one batch: no batch lands with a repository that does not build. A planned-failure implementation batch follows [`../../phase-4-plan/standards/breaking-refactor-task-split.md`](../../phase-4-plan/standards/breaking-refactor-task-split.md) § (c).
3. Batches of one file run in order; only batches of different files may run in parallel.
4. Replace the stalled task rather than resuming it, in this fixed order so the queue is never left empty:
   1. Persist the batches as replacement tasks under the same deliverable through `manage-tasks commit-add` (or `batch-add` for the whole set) — there is no `add` verb. Creation joins the lowest envelope with capacity and, when a task opens a trailing envelope, raises the manifest's `phase_5.envelope_count`.
   2. Give every replacement its own envelope: assign a distinct `--envelope-id` with `manage-tasks update`. When the id is above the manifest's `phase_5.envelope_count`, the same call raises the manifest number to it and changes nothing else in the manifest; its result says so in `envelope_assignment` (`manifest_updated`, and `manifest_reason` when the number was not raised). The orchestrator dispatches exactly that many groups, so a `manifest_updated: false` with a reason other than `already_covers` stops the recovery: report it instead of dispatching.
   3. Re-point every dependant of the stalled task to EVERY terminal batch of the replacement graph — a batch no other replacement depends on — preserving the dependant's other `depends_on` entries. Re-pointing to one "last" batch is wrong when independent cross-file batches can finish in any order. Where the replacement graph contains a planned-failure implementation batch, a test-contract task that fixes its planned failure keeps a DIRECT `depends_on` on that batch as well; the replacement graph, including that edge, is persisted to the task ledger before any replacement runs, so the edge is declared for the replacement work rather than inferred after it.
   4. Only then mark the stalled task `infeasible` (`manage-tasks update --status infeasible`) — terminal, so the loop-exit guard never re-selects it. An interruption before this step leaves the stalled task pending or in progress, so the phase stays open; an interruption after it leaves the replacement batches pending. The Step 11 "For infeasible blocks" re-point procedure in [`../SKILL.md`](../SKILL.md) is the same mechanism, applied here in the safe order.

The durable fix is at planning time: phase-4-plan's large-file split prevents this failure by partitioning the task when it is created. This recovery section applies the same partition when planning missed it. It is a reading of a status the dispatcher already returns, so it adds no runtime check to the task runner.
