## Step 2 — Resolve and check out the branch

**The branch comes before any change to the plan tree.** Step 3 moves files with `git mv`; done on
whatever the session happens to have checked out, that move lands on the wrong branch and can drag
unrelated working-tree state into the plan's history.

First, refuse to start on a dirty tree — this precondition also underwrites the Step 5 and Step 6
diffs, both of which see only committed work:

```bash
git status --porcelain
```

Non-empty output means stop and report the run **blocked**, naming the dirty paths. Do not stash,
do not commit unrelated changes.

Then resolve **one** branch name and reuse it for the rest of the run — creation, pushes, and PR
alike.

**A cloud session MUST keep its harness-assigned branch.** Claude Code cloud sessions pre-assign a
branch named `claude/{slug}-{hash}` and **bind the session to it**. Renaming it breaks session
resume: a cloud VM is reclaimed on inactivity, its replacement re-clones from the remote, and the
harness then cannot find the renamed branch. That is not hypothetical — it is how one observed run
lost its work entirely, with the branch present on no remote. When the session arrives on such a
branch, **use it as-is**; do not create a prefixed branch, do not rename, and do not ask.

Keeping the assigned name costs nothing, because the closed prefix set does not govern whether the
PR is verified.
`.github/workflows/python-verify.yml` applies its branch filter to the `push:` trigger only; the
`pull_request:` trigger filters on the **base** branch (`main`), so a PR from any head branch runs
verify and produces the required `verify / conclusion` check. A non-prefixed branch loses its
push-triggered build, nothing more. See `AGENTS.md` § "Git".

The closed prefix set applies to branches **the run itself creates** — every local run, and a cloud
run where no branch was pre-assigned. There, choose the prefix from what the plan actually does
(`feature/` for a new capability, `fix/` for a bug fix, `chore/` for maintenance, refactoring, or
documentation). Do not default to `feature/`.

Record in the run report which branch form was used — harness-assigned or run-created.

```bash
git fetch origin main
```

A first run creates the branch from freshly-fetched `origin/main`:

```bash
git checkout -b {prefix}/{plan-name} origin/main
```

A **resumed** run checks the existing branch out instead — `checkout -b` fails when the branch
already exists, so branching unconditionally breaks every resume:

```bash
git checkout {prefix}/{plan-name}
```

Determine which case you are in before acting (`git rev-parse --verify --quiet {prefix}/{plan-name}`
succeeds when the branch exists).

### A run resumed in a NEW session, on a DIFFERENT assigned branch

The two arrivals above are "first run" and "resumed run", and the second silently assumes the resumed
run is bound to the **same** branch name. A cloud session halted mid-run and picked up later is not:
the replacement session is pre-assigned its **own** `claude/{slug}-{hash}`, while the work sits on the
previous session's branch. Neither arrival covers that, and the two rules that do apply point in
opposite directions — *keep your assigned branch* (§ "A cloud session MUST keep its harness-assigned
branch") and *the remote is the only durable storage* (so the earlier work must be carried forward,
not abandoned).

**Resolve it in favour of both: carry the work onto the branch this session is bound to.**

⛔ **Establish the precondition BEFORE resetting anything.** `checkout -B` force-moves an existing
local branch, and the assigned branch may already carry commits — its own, or a previous attempt's.
Resetting it discards them silently, which is the exact work-loss failure this contract exists to
prevent, committed by the step written to prevent it. Check first:

```bash
git fetch origin main {previous-branch}
git ls-remote --heads origin {assigned-branch}
git log --oneline origin/main..{assigned-branch}     # empty ⇒ safe to reset
```

Then act on what you found:

- **The assigned branch has no unique commits** (the ordinary case — a fresh session's branch sits at
  `main`): reset it and rebase.
- **It has unique commits**: do **not** reset. They are unpushed or unreviewed work belonging to this
  session; rebase the previous branch's commits **on top of** them, or stop and report the run
  **blocked**, naming both sets. Never choose silently between two lines of real work.
- **It already exists on `origin` with commits**: the push below will be rejected as a non-fast-forward.
  That rejection is information, not an obstacle to force past — resolve it as the case above, and do
  not reach for `--force` to make the symptom go away.

```bash
git checkout -B {assigned-branch} origin/{previous-branch}
git rebase origin/main
git push -u origin {assigned-branch}
```

A plain checkout of the previous branch is not an option — it leaves every later commit somewhere this
session's harness cannot find after a VM reclaim. A fast-forward often is not available either: once
`main` has taken any commit the older branch predates, the two have diverged and `merge --ff-only`
refuses. **Leave the previous branch on `origin` untouched**; it costs nothing and is the only copy of
the pre-rebase history.

⛔ **A rebase changes the SHA of every commit it REPLAYS, and any document quoting one then cites a
commit on no branch under review — a condition-A defect the run manufactured by following this very
step.** Scope that precisely rather than overstating it: the replayed set is what the branch carries
and `main` does not. A SHA already reachable from `origin/main` keeps its object id and stays valid,
so **rewrite only references you have proven stale** — checking each with
`git cat-file -e {sha}` against the current branch, or `git merge-base --is-ancestor {sha} HEAD`.

**Pair old to new by patch content, not by subject.** Subjects repeat, conflict resolution edits them,
and a rebase can drop or squash a commit, so subject-and-order matching is a guess dressed as a method:

```bash
git range-diff origin/main...{previous-branch} origin/main...{assigned-branch}
```

Its output pairs each old commit with its replayed counterpart and marks any that were dropped or
changed — a commit with no counterpart must be reported, never silently remapped to a neighbour.

**Two surfaces hold quoted SHAs and they are not equally fixable.** Run documents (`report-NN.md`,
`actual-state.md`) and the **PR description** are editable — correct them here, and say in the new
run's report that you did. **Commit messages are not**, short of another history rewrite; a stale SHA
in an already-written commit message is therefore accepted and disclosed, not chased. The practical
consequence is forward-looking: **do not quote a same-branch SHA in a commit message** on a branch that
may still be rebased.

Record in the report which arrival this run was.

### Get the branch onto the remote before any work

**The invariant, independent of how the branch came to be: no work proceeds until the branch exists
on `origin`.** Not one edit, not one commit.

This covers a harness-assigned branch too: a branch you were handed is no more published than one you
cut.

So decide which arrival you are in, and act:

- **You created the branch** (`git checkout -b …` above) — push it immediately, before any edit:

  ```bash
  git push -u origin {branch}
  ```

- **You arrived on a harness-assigned branch** — it exists *locally*; that says nothing about the
  remote. Check, and treat pushing it as your **first action** if it is absent:

  ```bash
  git ls-remote --heads origin {branch}
  ```

  Empty output means the branch is not on the remote. Push it before anything else:

  ```bash
  git push -u origin {branch}
  ```

  Non-empty output means it is already published; carry on, and Step 4's per-commit push keeps it
  current.

### The remote is the only durable storage

A cloud VM is reclaimed on inactivity, and its replacement **re-clones** — the filesystem does not
persist across that boundary. Anything that exists only in the working tree, or only in a local
commit, is gone. The run report is itself committed on the branch, so it is lost along with the work
it describes, leaving no record that the run happened at all.

So the branch is pushed the moment it exists — see the invariant above — and pushed again after every
commit (§ Step 4). Step 7 opens the PR on an already-published branch; it is not the first push.

This per-commit push cadence is in direct tension with review integrity: each push to an open PR can
supersede the in-flight `verify` run and change the head mid-review, aborting a bot's in-progress
review and consuming its rate window. The tension is **resolved without weakening durability** — the
reconciling rule is stated at § Step 4 ("Commit and push") and its review-side handling at § Step 7.
Read neither as licence to leave a finished commit unpushed: durability is absolute, and the
resolution lives entirely on the commit side.

**A path outside the git working tree is not storage.** The scratchpad directory, `$TMPDIR`, `/tmp`,
the home directory: every one of them is on the same reclaimed filesystem as the working tree, and
none of them is any more durable than an uncommitted file. Writing something aside preserves nothing.

The consequence is sharper than it looks: content that never enters the working tree is **invisible
to "commit and push"**. No amount of pushing saves it, because there is nothing to push. So an
artifact worth keeping is written **into the repository**, committed, and pushed — and if it is not
worth committing, it is not worth treating as kept. That is not a licence to commit scratch: the
`AGENTS.md` rule keeping temp files out of the repository still binds, and the choice a run faces is
between committing an artifact deliberately and accepting that it is disposable. What it may not do
is call a scratch path durable.
