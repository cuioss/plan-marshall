# Landing Analysis: PLAN-LB-206 — the reversal check fails closed on a diff it cannot read, and its docs follow the contract

epic: live-blockers
workstream: WS-01
pr: #2126 (merge commit 5ddbb6ce483e62ed7ac71186552389c53bec9589, merge queue, base main)

> Landing record for one shipped plan. Runbook lane, sender `rb-lb-206-reversal-check-fail-closed-diff-parsing`, inbox
> message `-001`. The landing narrative was treated as a lead and corroborated against git, the CI abstraction, the lane's
> progress file and the merged code.

## Deliverable Fidelity vs Spec

PR state read through the CI abstraction (`ci pr view --pr-number 2126`): `state: merged`, merge commit `5ddbb6ce4`.
`git merge-base --is-ancestor` confirms the merge commit is on `origin/main`; it sits directly on `ee1ba9613` (#2124,
PLAN-LB-205), so the plan merged on top of the previous landing. `git show --stat` reads 4 files, +1023/-98, which matches the
four files of the declared Expected Surface (the `HYPOTHESIS` surface `phase-5-execute/SKILL.md` was not touched, consistent
with the lane's "no new error code" outline decision). Review numbers re-read from the provider with
`runbook_lane review-gate --pr-number 2126 --required-reviewer coderabbit`: 0 unresolved threads, 0 review-body findings,
`merge_allowed: true`, `all_handled` — equal to the landing's claims, so there is no difference to classify; the handled count
is 0 of 0 on both sides. The lane's progress file (`.plan/temp/rb-lb-206-.../progress.md`, read directly) records D1-D4
commits, three self-review rounds, the operator's choice at the review limit, and the PR rounds.

Two small mismatches are recorded as leads, not contradictions:

- The PR body (`ci pr view`) states "Green at final head `e98724f9e`", but the lane kept pushing after it (`cab2580c2`,
  `449729c2`, `8b1b9843c`, `5a6848a1b`, and per the landing message `a98b1840a` and `0151efe4e`, all of which exist in the
  object store). The body describes the PR as of its first push, not as merged.
- The progress file's last line is the `5a6848a1b` verify failure on an untouched module; the later heads named by the message
  (`a98b1840a`, `0151efe4e`) and the CodeRabbit round on `a98b1840a` are not in the file. Which head the queue merged cannot be
  read after the squash. The review gate was read at the merged state and is clean.

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| D1 fail-closed parser: unsplittable header, copy block, cut block, separator-fragmented line | shipped-as-specified; the separator refusal is redundant with the new LF-only split (L1-1) and a block cut exactly at a block boundary is undetectable (L1-2) | `_parse_diff` `reversal_check.py:384-676`, the line split `:326-355` (re-read), the `+++`/`---` header checks `:636-657` (re-read), the no-header refusal `:671-675` (re-read) |
| D2 one count per named edge, `checkable_count` unchanged | shipped-as-specified | `untouched_decided_path_count` and `touched_not_reversed_count` incremented at `:780`, `:788`, `:809`, `:815` beside the unchanged `checkable_count` increments (all four sites re-read); emitted at `:860-861` (leaf) |
| D3 pinned recipe and corrected docs | shipped-as-specified in letter; the leaf has no stated hand-back for `status: error` (L3-1) and the recipe leaves two silent-clean edges (L3-2, L3-3) | `workflow.md:76-86` (re-read), `execute-task/SKILL.md:59-67` (re-read), the list whole at `workflow.md:103-108` (re-read), plain `git` at `execute-task/SKILL.md:30` (re-read) |
| D4 tests for every refused shape, each count, the mnemonic repository | shipped, with weak spots: one refusal branch is unreached, three tests do not bear the property they name (L2-1 to L2-5) | `test_reversal_check.py:496-547`, `:570-601`, `:714-724`, `:757-765`, `:984-1019` (re-read) |
| Adjacent (HYPOTHESIS in the spec) | confirmed, all three | `git -C {worktree}` conflicts with `persona-plan-marshall-agent/SKILL.md:127` (leaf; the `execute-task` and `workflow.md` text now use plain git); the prefix pin restores `a/`/`b/` under `diff.mnemonicPrefix` (the lane ran git under both settings per its progress file; the test only covers mnemonic, `diff.noprefix` through git is `not shown by reading`); one existing code `diff_unrecognized` for the new refusals, no registration change (leaf, `reversal_check.py:123-127`) |

## Three-Layer Analysis

The landing was read on three layers by one read-only leaf (`execution-context-level-5`, resolved on the
`orchestrator.analyze` surface), and the orchestrator re-read the `checked` points listed below at their `file:line` before
writing them here. The reading is **by reading, no build, no test run, no write**.

- **Dispatch:** one read-only leaf per landing — reason: the change replaces the parser of a safety check with a state machine
  of 18 mutable variables, adds ten-plus refusal branches, rewrites two skill documents that other leaves follow, and adds ~550
  test lines; whether any input still reads as a silent clean, and whether each test can fail for the shape it names, is the
  depth the dispatch rule exists for, and one landing's read must not share context with another's.
- **Re-read by the orchestrator:** `reversal_check.py:326-355`, `:636-676`, `:770-817`; `execute-task/SKILL.md:26-71`;
  `workflow.md:64-111`; `test_reversal_check.py:496-547`, `:570-601`, `:712-724`, `:750-770`, `:984-1019`; the pre-merge
  parser at `ee1ba9613:reversal_check.py:266-300`; a grep of `_COPY_DIFF` uses; the diff of `execute-task/SKILL.md` between
  `ee1ba9613` and `5ddbb6ce4` (the snapshot-state text is new). Points not re-read are marked below.
- **Verdict:** layer 1 findings (2 minor, 4 info shown); layer 2 findings (6 minor, 2 info); layer 3 findings (1 major,
  4 minor, 7 info).

### Layer 1 — Specified

| Finding | Claim | Verdict | Polarity | Evidence (file:line) |
|---------|-------|---------|----------|----------------------|
| L1-1 (minor) | The spec's premise that a separator character must be refused does not hold once the split is LF-only: the lane splits on `\n` only (`text.split('\n')`), so a line carrying VT, FF, NEL, U+2028 or U+2029 can no longer fragment, and the refusal only adds false refusals. The module docstring says "a lenient splitter would fragment that line", but the splitter is not lenient. Input: a task diff whose hunk context contains a form feed, which this repository tracks. Effect: `status: error` for the whole check. The lane implemented the spec's literal refusal, and put the trade-off to the operator, who chose to proceed | checked | refutes | `reversal_check.py:326-355` re-read (`:334` split, `:341-347` refusal) |
| L1-2 (minor) | D1's "trailing blocks missing" cannot be detected from the diff text when the cut falls on a block boundary: a correct two-block diff cut after block 1's last line is itself a well-formed diff, so every hunk count is satisfied and block 2's reversal is silently missing. Only an unterminated last line and a cut inside a block are detectable, and the docstring claims only those | checked | refutes | `reversal_check.py:443`, `:450-494` (leaf; follows from the format, not re-read at the line) |
| L1-3 (info) | The spec's OBSERVED claims held at `ee1ba9613`: the unsplittable header set `current = None` and the parse went on; only `rename` was refused, `copy` fell through; truncation was detected only for a header with no following line; `splitlines` over `read_text` fragmented a line; the touched-decided-path edges moved `checkable_count` only | checked | confirms | the pre-merge parser `ee1ba9613:reversal_check.py:266-300` re-read (header handling, `block_content`, rename-only refusal); the rest leaf |
| L1-4 (info) | The prefix-pin hypothesis holds for `diff.mnemonicPrefix` (the git-driven test shows `c/`/`w/` unpinned and `a/`/`b/` pinned) and is `not shown by reading` for `diff.noprefix` through git (no test exercises it) | not_shown_by_reading | none | `test_reversal_check.py:984-1019` re-read (only the mnemonic setting is configured) |
| L1-5 (info) | The plain-`git` hypothesis holds: `persona-plan-marshall-agent/SKILL.md:127` prescribes plain git in a cwd-pinned phase-5 context | checked | confirms | leaf; the merged docs re-read |
| L1-6 (info) | One error code is enough: no `ERROR_*` constant was added and the existing registration stays accurate | checked | confirms | `reversal_check.py:123-127`, `phase-5-execute/SKILL.md` registration (leaf) |

The spec leaves the live corpus with this reconciliation (it archives in the same drain), so no `corpus set-verdict` call was
made; the claims the leaf settled have no consumer once the spec is archived.

**Layer 1 verdict:** findings — 2 minor (L1-1, L1-2), 4 info shown

### Layer 2 — Implemented

| Deliverable | Code trace | Test that can fail | Unexplained file / unborne claim | Verdict |
|-------------|------------|--------------------|---------------------------------|---------|
| D1 | `reversal_check.py:326-355`, `:636-676` | `_REFUSED_SHAPES` (`test:665-699`, leaf) covers mnemonic, noprefix, quoted-mnemonic, copy, cut-before-hunk and the shape after a valid block (the state reset); the `+++` branch is unreached (L2-2) | none | checked |
| D2 | `reversal_check.py:770-817`, `:860-861` | `test_each_edge_has_its_own_count` (`:536-547`), the partition test; the no-decisions and prose-only cases are indistinguishable (L2-4) | none | checked |
| D3 | `workflow.md:66-86`, `:103-108`; `execute-task/SKILL.md:59-67` | the mnemonic-repository test hard-codes its own copy of the flags (L2-5) | `execute-task/SKILL.md:62` adds snapshot-state handling no deliverable asked for (L2-6) | checked |
| D4 | `test_reversal_check.py` | see L2-1 to L2-5 | the 34 pre-existing tests keep their meaning: two detail assertions added, one fixture's `index` widened to the full blob with its assertion unchanged, no test deleted (leaf) | checked |

- **L2-1 (minor, a refused shape whose test fails only on the detail text):**
  `test_a_content_line_separator_is_refused` (`test:757-765`, re-read) asserts `status: error`, `diff_unrecognized` and the new
  detail. The fragment sits on the last line, so the PRE-merge parser, which split on `splitlines`, opened a header-only
  phantom block and already returned `status: error` / `diff_unrecognized` (re-read, `ee1ba9613:...:266-300`: `_close_block`
  refuses a block with no content). The test therefore fails against the old parser only on the detail string; the silent-clean
  premise (a phantom block swallowing later reversal lines) is never exercised.
- **L2-2 (minor, one refusal branch is reached by no test):** the `+++` path-mismatch refusal (`reversal_check.py:651-657`,
  re-read) is not reached by `_MISMATCHED_FILE_HEADER_DIFF` (`test:594-596`, re-read): its `---` line already names
  `src/other.py` against the `diff --git` path `src/x.py`, so the `---` branch (`:636-640`) refuses first. A regression in the
  `+++` branch stays green, which contradicts the narrative's "mismatched headers" coverage.
- **L2-3 (minor, two refusals lack a single-variable control):** the copy shape (`test:579`) has no well-formed control at all
  (`_COPY_DIFF` is used only in the refused list at `:668`, and `_SPLITTABLE_COPY_DIFF` at `:778-785` is a second refusal; grep
  re-read), and the mnemonic shape (`:575`) is paired with `_WELL_FORMED_BLOCK`, which also differs in its context line and hunk
  counts (leaf; the second half not re-read). The lane's claim "every refused shape has a matched control" is overstated.
- **L2-4 (minor, the count test cannot tell two edges apart):** the `no-decisions` and `prose-only` cases both expect
  `(0, 0, 0, 0)` (`test:501-502`, re-read) and the test body asserts only the four counts (`:541-547`, re-read), not
  `decisions_count` or `not_checkable`, so the test that claims "one count per edge" cannot distinguish the two edges. Older
  tests at `test:86-111` assert them (leaf).
- **L2-5 (minor, the recipe pin is not tied to the document):** `test_documented_recipe_reads_a_mnemonic_prefix_repository`
  builds its `pinned` command from a hard-coded flag list (`test:1004-1014`, re-read) and never reads `workflow.md:79`, so a
  drift in the documented recipe would not turn it red. The narrative's "the recipe itself is pinned by the test" is overstated.
- **L2-6 (minor, text no deliverable explains and a named read that does not exist):** `execute-task/SKILL.md:62` (re-read;
  the diff between `ee1ba9613` and `5ddbb6ce4` adds it) now carries snapshot-state handling — `frozen`/`present`/`tampered`/
  `deleted`, "with no freeze recorded in its status" — that no deliverable asked for, and it names no verb that reports the
  state or the freeze flag; the named read, `manage-files read`, returns the raw JSON only. D3's "sanctioned read path per
  source" is met for the content, not for the state the instruction depends on.
- **L2-7 (info):** D2 traces to code: the four buckets `not_checkable + untouched + touched_not_reversed + findings` cover
  every decision at the four increment sites (`reversal_check.py:776-817`, re-read), and `checkable_count` is incremented at
  the same sites as at `ee1ba9613` (leaf for the old sites). D3: each of the three decision sources now names a `manage-*`
  read (`execute-task/SKILL.md:61-63`, re-read), the reversal-guard paragraph sits after both list items
  (`workflow.md:103-108`, re-read), and plain `git` is used (`execute-task/SKILL.md:30`, re-read). The recipe additions beyond
  the spec (`--no-ext-diff`, `--no-textconv`, `--full-index`, `--submodule=short`) are neighbouring hardening: `--no-textconv`
  closes a real silent shape and `--full-index` backs the exact empty-blob rule (leaf).
- **L2-8 (info):** no test covers the SHA-256 empty-blob entry (`reversal_check.py:288-290`); a typo in the 64-hex value would
  go unnoticed (leaf, not re-read).
- Not shown by reading: the lane's mutation runs (28 failed at `dadb0dc95`, 1 at `e98724f9e`) and the test counts; that
  `quality-gate` and CI `verify` pass; the SHA-1/SHA-256 behaviour under a real repository.

**Layer 2 verdict:** findings — 6 minor (L2-1 to L2-6), 2 info; not shown by reading — 3

### Layer 3 — Correct

One major, four minors, several infos. The major is a documentation omission, not a defect of the script: the script fails
closed on every unreadable diff and exits 0 with `status: error`.

| Defect | File:line | Triggering input | Effect | Severity |
|--------|-----------|------------------|--------|----------|
| L3-1 | `execute-task/SKILL.md:67`, `workflow.md:86` | the check returns `status: error` on any refused diff — which this repository can hit through the deliberate separator refusal (`reversal_check.py:341-347`) on a file with a form feed or U+2028 in a hunk | `execute-task/SKILL.md:67` states the disposition only for a reported reversal (hand back) and for a `not_checkable` decision (confirm by reading); `workflow.md:86` says only to preserve the stdout envelope and not branch on the exit code. No document says what the leaf does on `status: error`, so a leaf may proceed to the closing `finalize-step`, against the plan's own standing constraint that an input the check cannot read is never counted as a pass. `:62` states "stops the task and hands back" only for an unreadable decision SOURCE, not for a refused diff. Both docs re-read. Whether a leaf would in fact proceed is not shown by reading | major |
| L3-2 | `workflow.md:79`, `reversal_check.py:671-675`, `:776-781` | the recipe redirects stdout to `{diff_file}`; `git diff` fails (an unknown `{task_start_sha}`, exit 128), and the shell has already created an empty file | an empty diff is read as clean: the no-header refusal fires only when `text.strip()` is non-empty (`:671`, re-read), so every decision falls to `changes.get(path) is None` and lands in `untouched_decided_path_count` with `status: success`. Neither document tells the leaf to check git's exit status. The plan's own silent-clean shape, reached through the producer instead of the parser | minor |
| L3-3 | `workflow.md:79` | `color.ui=always` or `color.diff=always` in the user's git configuration | the recipe pins the prefixes but not `--no-color`: every line carries ANSI codes, no line starts with `diff --git`, and every run is refused (`reversal_check.py:671-675`). Fails closed, but repeats the local-config-changes-shape problem D3 set out to remove | minor |
| L3-4 | `reversal_check.py:773-776` | a `path_preserved` decision naming a directory (`src/legacy/`) and a diff that deletes every file under it | `changes` is keyed by file path and looked up exactly, so the directory never matches and counts `untouched` with `status: success`: a silent pass whose field name claims the path was not touched. Re-read the lookup; predates the merge | minor |
| L3-5 | `execute-task/SKILL.md:30`, `:44` | a reader following the section | line 30 switches to plain `git` in a cwd-pinned context while line 44 still sends the reader to `worktree-handling.md` for the "`git -C` rule", so two git-targeting instructions sit in one section. The lane reports `worktree-handling.md` and `operations.md` as outside its surface | minor |

Info, leaf-checked unless stated: a cut hunk followed by one stray blank line reads as complete (the blank consumes the
remaining `(1,1)` as a context line), so a cut plus an appended blank loses a reversal silently (`reversal_check.py:532`);
unrecognised lines before the first `diff --git` and in a block's header area are skipped silently (`:523-524`, a mixed file
whose leading part is a plain `diff -u`; the documented recipe never produces one); a file-to-symlink type change is written
as a delete block plus a create block for the same path, `setdefault` merges them and `deleted=True` stays, so a
`path_preserved` decision is reported reversed while the path exists (errs toward reporting; predates the merge, `:609`); the
docstrings (`:93`, `:417`) say an incomplete `Binary files` marker is refused, but no branch refuses it (`:600-608`), it is
refused only through the index and no-marker rules; paths with spaces, quotes and non-ASCII are read correctly under the
documented recipe, an unsplittable header is refused, never read as clean (`:250-277`); the `newline=''` read behaves as the
narrative says — CRLF drops its CR, a lone or unterminated CR is refused, one trailing blank line after a complete hunk is
tolerated (`:333-355` re-read, `test:865-873`).

**Layer 3 not shown by reading:** whether any real task diff in this repository trips the separator refusal (the narrative says
tracked files contain such characters; that is a grep, not a run, and was not made); whether a leaf following the two
documents proceeds on `status: error` (L3-1); the behaviour under `diff.noprefix` through a real git.

**Layer 3 verdict:** findings — 1 major (L3-1), 4 minor (L3-2 to L3-5), 7 info shown; not shown by reading — 3

### Conformance to the Project's Own Rules

| Rule source | Rule | Verdict | Evidence |
|-------------|------|---------|----------|
| spec Standing Constraints | the check reports and never reverts, writes or repairs; deterministic | conforms | no write or revert in the script; output built from ordered lists (`reversal_check.py:854-866`, leaf) |
| spec Standing Constraints | an unreadable input is never a pass | deviates | L3-2 (an empty diff from a failed `git diff`) and L3-4 (a directory path); the parser itself conforms |
| spec Standing Constraints | `checkable_count` keeps its meaning; fields added, none renamed | conforms | increment sites `:779`, `:784`, `:805`, `:811` re-read; two fields added at `:860-861` |
| CLAUDE.md Documentation Standards | no duplication | deviates | the recipe flag list appears four times (`workflow.md:79`, `:82`, `reversal_check.py:68`, `:72-74`) plus a fifth copy in the test (`test:1004-1014`); check timing and hand-back are stated at `execute-task:65`, `:67` and `workflow.md:108` (leaf; the `workflow.md:79`/`:82` and test copies re-read) |
| CLAUDE.md Documentation Standards | current state only, no timestamps; cross-reference | conforms | no history or dates in the changed docs; `workflow.md:72` and `:74` link their targets (re-read) |
| CLAUDE.md hard rule | `.plan/` access through `manage-*` scripts only | not_shown_by_reading | the three sources name `manage-*` reads, but the snapshot-state and freeze-flag checks at `execute-task:62` name no verb (L2-6) |
| CLAUDE.md hard rule | Bash one command, no shell constructs | not_shown_by_reading | the recipe is one command with a `>` redirect; whether the hook allows it is a runtime question |
| persona-plan-marshall-agent `:127` | plain `git` in a cwd-pinned phase-5 context | conforms | `execute-task:30`, `workflow.md:79` and `:82`; residual pointer at `execute-task:44` (L3-5) |
| python-core | type hints, Google docstrings, narrow `except`, context managers | conforms | every function annotated; `ValueError` and `(OSError, UnicodeDecodeError)` handlers only; the read inside `with ...open(newline='')` (leaf) |
| plugin-script-architecture | exit-0 `status: error` envelope; canonical invocation registered | conforms | `_emit_error` returns 0; `phase-5-execute/SKILL.md` registration unchanged (leaf) |
| pytest-testing | module budget (400 lines), test body (~15 lines), subprocess timeout, matched control per guard | deviates | `test_reversal_check.py` is 1026 lines at the merge (already over before it); the mnemonic-repository test spans `:967-1025`; the `_git` helper at `:988-991` re-read has no `timeout`; L2-3 (leaf for the line counts) |
| ref-code-quality | every refusal branch reached by a test | deviates | `reversal_check.py:651-657` (L2-2) |
| ref-code-quality | complexity and refactoring triggers | deviates | `_parse_diff` spans `:384-676`, 18 mutable state variables, two closures, more than 40 branches (leaf, not re-counted) |

## Minors kept here (no deliverable)

Under the default plan profile no minor or info finding becomes a deliverable on its own; they stay in this record.

| Finding | Severity | File:line |
|---------|----------|-----------|
| L1-1, L1-2 | minor | `reversal_check.py:326-355`, `:443` |
| L2-1 to L2-6 | minor | `test_reversal_check.py:757-765`, `:594-596`, `:575-579`, `:501-502`, `:1004-1014`; `execute-task/SKILL.md:62` |
| L3-2 to L3-5 | minor | `workflow.md:79`; `reversal_check.py:671`, `:773-776`; `execute-task/SKILL.md:30`, `:44` |

## Metrics and Anomalies

- Tokens: `unknown` — the harness measured none; recorded as an unobserved fact. The drain-completeness check reads `unknown`
  as a missing key, so the landing is `complete: false` on `total_tokens` alone, which is no defect (ruling 2026-10-23 item 4);
  no Open Defect is recorded for it.
- Duration: not supplied.
- Model: `deepseek-v4.1-flash/high` on harness `opencode`, effort `high`, executor `0.1.2247`, plugin `0.1`.
- Anomalies: the setup preflight read the build server `ready` and every build reported `daemon_longpoll`; one full
  `module-tests` run hit the daemon's supervisory bound at `timeout_used_seconds: 1200` and was re-submitted with `--timeout
  2400` (1008 s). Self-review ran three rounds and ended `budget-exhausted`; the operator was asked and chose to proceed with
  the separator trade-off reported (L1-1). Guard refusals attributable to the run: R1 (a `grep | head` pipeline, main session),
  R2 (`mkdir -p`), and in the round-3 self-review sub-agent R1 twice, R4 and R5; all corrected, none worked around
  (self-reported, the guard log not re-read). One CI `verify` failure on an untouched module (`test_executor_recovery.py`,
  pytest-timeout over 300 s) was rerun green: the same family as the merge-queue flaky-test lead already on the epic.
  CodeRabbit: rounds on `e98724f9e` (5 inline), `449729c2` (2), `a98b1840a` (11), all handled; Sourcery (optional): refused
  on its quota, then 14 findings on `cab2580c2`, 8 fixed and 4 declined with reasons. The `execute-task` surface is read by
  every task leaf, so the L3-1 gap reaches every plan run once the bundle is applied.

## Routing and Merge Behavior

- Review: coderabbit (required) reviewed three heads and every thread was replied to and resolved; review numbers re-read from
  the provider: 0 / 0 / `merge_allowed: true`. sourcery (optional) reviewed `cab2580c2`.
- CI/merge: merged through the merge queue as `5ddbb6ce4`.
- Cleanup: `cleanup_owed=false`, so no Watch is owed for cleanup.
- Sonar: `n/a` — Sonar is not enabled for this project.
- Collisions: none observed. The four files touched are the four declared; no other live or staged spec declares them
  (PLAN-LB-205 had already landed).
- Evidence for the running plans: the bundle change reaches a task leaf only after `/apply-changes`; it is owed for this
  landing together with 197-205. The reversal check has no call site (L2-1 of the PLAN-LB-202 landing, still open), so this
  change alters no run until the operator decides that.

## Reconciliation Actions

- [x] row `status` → `shipped` — `orchestrator queue --transition PLAN-LB-206 --status shipped`
- [x] row `pr` stamped — `#2126`
- [x] row `landing` stamped — `landings/PLAN-LB-206.md`
- [x] row `plan_marshall_plan_id` stamped — `lb-206-reversal-check-fail-closed-diff-parsing`
- [x] epic.md narrative reconciled (landing decision entry; one Open Defect for the layer-3 major, the minors stay here)
- [x] resume anchor updated in `resume_anchor.md`
- [x] `queue-view.md` regenerated

## Follow-Ups

Routing applied: the epic's plan profile is `default` (`standards/plan-profiles/default.md`). A layer-3 defect is reported to
the operator at once and is never staged without the operator's word.

- **L3-1 (major, no stated disposition for `status: error`) — reported, not staged.** The fix is a sentence in
  `execute-task/SKILL.md` § Approved-Decision Binding Contract ("a `status: error` from the check is a refused diff: the task
  stays not-done and hands back, never a pass") with the matching cross-reference in `workflow.md:86`; it would naturally carry
  L3-2 (check git's exit status, or refuse an empty diff when the task has a baseline), L3-3 (`--no-color`), L3-5, L2-6 (name
  the verb that reports the snapshot state) and the missing tests (L2-1 to L2-5), if the operator wants it. The same plan could
  decide L1-1 (drop the separator refusal now that the split is LF-only) — an operator decision the lane already put once and
  the operator answered "proceed and report".
- The empty-diff and directory-path edges (L3-2, L3-4) are the same silent-clean class the plan set out to close; they ride the
  same follow-up if it is staged.
