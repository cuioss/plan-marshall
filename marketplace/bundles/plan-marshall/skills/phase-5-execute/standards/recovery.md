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

The envelope running a task whose write target is a large file returns `blocked`/`context_budget_exhausted`, or a re-dispatch of the same task closes no task (`completed_delta=0`) while that file is still in scope **and the return shows context exhaustion** — the explicit budget status, or a no-progress reclassification by [`../../plan-marshall/workflow/execution.md`](../../plan-marshall/workflow/execution.md) § B7. Classify the failure as **`partial_envelope`** — a named cause, not an opaque budget error. The cause is that the task's edit spans more of the file than one envelope can hold, not that the task or its verification failed; the re-dispatched envelope repeats the same overrun because nothing narrowed its surface. A zero completion without that evidence — a handed-back build, a verification failure, a triage return — is not this cause and takes its own path.

**Remedy — apply the batch split.** Re-dispatch the remaining work as narrow batches, one method or region group per run, instead of re-running the whole-file task:

1. Partition what remains by method (source code) or region (documentation, configuration) using the region-declaration shape owned by [`../../phase-4-plan/standards/large-file-task-split.md`](../../phase-4-plan/standards/large-file-task-split.md) § "Region declaration shape". That standard is also the single owner of the threshold that defines a large file — the number is not repeated here. A single method too large for one envelope is split at statement-block boundaries inside the method, and the batch that completes the method carries the verification.
2. Each batch reaches a verified, committable state on its own — compile / test / lint / documentation check for the files it names — so every envelope closes at least one task instead of returning a completed-delta of zero. The commit itself follows the plan's normal per-deliverable chain-tail (Step 10a, [`../SKILL.md`](../SKILL.md)), which for an ordered batch chain is the last batch; a batch does not promise its own commit. A change that spans files (a rename and its callers) is one batch: no batch lands with a repository that does not build. A planned-failure implementation batch follows [`../../phase-4-plan/standards/breaking-refactor-task-split.md`](../../phase-4-plan/standards/breaking-refactor-task-split.md) § (c).
3. Batches of one file run in order; only batches of different files may run in parallel.
4. Replace the stalled task rather than resuming it. Mark it `infeasible` (`manage-tasks update --status infeasible`) — terminal, so the loop-exit guard never re-selects it — persist the batches as replacement tasks under the same deliverable, and re-point every dependant of the stalled task to the last batch through the Step 11 "For infeasible blocks" re-point procedure in [`../SKILL.md`](../SKILL.md). An unre-pointed dependant waits forever on a terminal task, so the phase never exits.

The durable fix is at planning time: phase-4-plan's large-file split prevents this failure by partitioning the task when it is created. This recovery section applies the same partition when planning missed it. It is a reading of a status the dispatcher already returns, so it adds no runtime check to the task runner.
