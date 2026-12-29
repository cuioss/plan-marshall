## Step 4 — Implement

Work the plan's deliverables in order. Commit in coherent units with conventional-commit subjects.

**The rule for every commit: gate, then commit, then push.** Eager pushing must never carry
unverified work to the remote.

### Gate before committing

When a commit touches any `*.py` — the **same** predicate Step 5 uses to decide whether to build —
run the quality gate first:

```bash
python3 .plan/execute-script.py plan-marshall:build-pyproject:pyproject_build run --command-args "quality-gate"
```

A lane run without the generated executor — the ordinary cloud case, since the executor is git-ignored —
runs the same gate directly:

```bash
./pw quality-gate
```

**Read the tool output, not the exit code** — the gate can report a green summary while failing, so
the exit code proves nothing. How you read "clean" depends on which of the two commands above you ran,
because they emit different things:

- **Executor path** (`.plan/execute-script.py … pyproject_build`) emits a TOON result: open the
  `log_file` it names and confirm `total_issues: 0` **and** an empty `errors[]`. `status` with
  `total_issues` alone is one field short of the repository-wide rule, which names `errors[]` too (a
  build can report a green status and zero issues while `errors[]` is non-empty), so all three are
  checked.
- **Direct `./pw quality-gate` path** (the ordinary cloud case) emits **no** such structured log — it
  streams the tools' own output. Confirm each reports clean instead: `ruff … All checks passed!`,
  `mypy … Success: no issues found`, and the `SPDX-header check passed` line.

Commit only when the path you used reports genuinely clean, then push.

Two points in the run need **no** gate, because neither changes source: Step 2's initial push of an
empty branch, and Step 3's plan-directory move (a `git mv`, no content change).

This is the cheap per-commit gate. It does not replace Step 5's `./pw verify` over the whole branch
diff before the PR — that one stays.

### Commit and push

Every commit message ends with exactly this trailer, and **no** "Generated with …" footer. The
identity names the system that produced the commit, never the assistant or vendor behind it. A local
run resolves it through `manage-run-config commit-trailer get`; this lane has no executor to run that
resolver with, so it writes the resolver's default directly:

```text
Co-Authored-By: plan-marshall <noreply@cuioss.de>
```

**Stage the deliverable paths explicitly — never `git add -A`.** A `./pw` build (§ Step 5) run under a
session interpreter older than the project's floor rewrites `uv.lock` as a side effect; `git add -A`
then sweeps that churn into a deliverable commit. It was observed in two consecutive cloud runs, each
caught only because it looked. So name the paths you actually changed when you stage, and check
`git status` for stray generated-file churn — a lone `uv.lock`, a regenerated lockfile — **before**
committing; back it out rather than shipping it.

**Push after every commit** — not once at Step 7:

```bash
git push
```

An unpushed commit is lost work the moment the VM is reclaimed (§ Step 2, "The remote is the only
durable storage").

### When `git push` stops working mid-run

Every durability instruction above is a `git push`, so a run whose push stops working has no way to
satisfy them as written. That state is real: an observed run pushed sixteen commits, then began failing
every push with `fatal: could not read Username for 'https://github.com'` — inside the sandbox and
outside it — with no credential helper in `.git/config`, no token in the environment, and `add_repo`
`access: push` returning `already_present` for a workspace path that did not exist. Reads kept working
throughout, because the git proxy serves them anonymously, so `git fetch` succeeding proves nothing
about push.

**Diagnose it, and do not let it become a reason to keep working locally.** A local commit is not
storage (§ Step 2). Establish which cause holds — helper absent, token absent, attach record stale —
and record it in the report as a finding.

**The MCP API is the fallback write path, and its cost is asymmetric.** `create_or_update_file` and
`push_files` take the **full content of every file written** as a parameter, so the price of a write
scales with the size of the files touched, not with the size of the diff. A small diff over small files
ships normally; the same diff over large files may not, because every line must pass through the
agent's context twice — once read, once written. When the deliverable does not fit, ship the **diff**:
a patch file committed to the plan directory costs a fraction of the files it reconstructs. Record in
the report that it must be applied and then deleted. **A patch file is a durability workaround, never a
deliverable, and must not reach `main`.**

**Re-test the push before planning around its absence.** The same run recovered credentials later with
no intervention, which retired the workaround entirely — so a run that plans around a dead push without
re-checking may be paying for a constraint that has already lifted.

### The push cadence versus review integrity — resolved on the commit side

The per-commit push above collides with a second rule the run also owes: **do not needlessly
supersede an in-flight review or CI run.** Each push to an open PR (a) supersedes the running `verify`
via GitHub Actions concurrency, emitting a spurious `verify / conclusion` cancellation, and (b)
changes the head mid-review, which aborts a bot's in-progress review *and consumes its rate window*.
Both are real costs — but they are the **lesser** cost. A reclaimed VM loses unpushed work
irrecoverably; an aborted review is re-triggerable. **Durability therefore outranks review
cleanliness, and no finished commit is ever held back to spare a reviewer or a running check.**

Because durability MUST NOT be weakened, the conflict is resolved entirely by *how you commit*, never
by delaying a push:

- **Batch at the commit boundary, not the push boundary.** Commit in coherent units (above), not in a
  flurry of tiny commits. Ten trivial commits mean ten pushes and ten chances to abort a review; the
  same work in one coherent commit means one push — at **zero** durability cost, because nothing is
  left uncommitted. Fewer commits ⇒ fewer pushes ⇒ fewer disruptions. This is the only lever, and it
  never trades work-loss risk for review cleanliness.
- **The one forbidden move:** leaving a *completed* unit uncommitted-and-unpushed to protect a review.
  That re-introduces the exact work-loss failure durability exists to prevent, and this rule does not
  permit it. "Batch the commits" is not "delay the push."

The review-side half of this rule — how to read a superseded CI run, and what to do about a review a
push already aborted — lives at § Step 7, so the run meets it while working the review cycle.
