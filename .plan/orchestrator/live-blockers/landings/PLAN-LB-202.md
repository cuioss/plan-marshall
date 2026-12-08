# Landing Analysis: PLAN-LB-202 — An operator-approved outline decision binds through execute

epic: live-blockers
workstream: WS-01
pr: #2112 (merge commit e5424ceb89c8714b6c33809b5c955a7ef911c63b, merge queue, base main)

> Landing record for one shipped plan. Runbook lane, sender `rb-lb-202-approved-outline-decision-binds-execute`,
> inbox message `-001`. The landing narrative was treated as a lead and corroborated against git, the CI
> abstraction and the merged code.

## Deliverable Fidelity vs Spec

PR state read through the CI abstraction: `state: merged`, merge commit `e5424ceb8`, base `main`. `git show --stat`
shows 5 files, +1040/-8. Review numbers re-read from the provider with `runbook_lane review-gate --pr-number 2112`:
0 unresolved threads, 0 review-body findings, `merge_allowed: true` — equal to the landing's claims, so there is no
difference to classify. `review_body_findings_handled` is 0 of 0, so there is nothing to re-verify.

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| D1 rule in `execute-task` and phase-5 workflow, naming the sources | shipped-as-specified | `execute-task/SKILL.md:55-65` (contract, three sources named); `workflow.md:66-68` (cross-reference) |
| D2 reversal check, deterministic, `not_checkable` for prose | shipped-modified | New script `phase-5-execute/scripts/reversal_check.py`, not the hypothesised `scope_creep_check.py` (H2 refuted, confirmed by reading); one of the four edges is not a visible field, see L2-3 |
| D3 tests | shipped-as-specified | `test_reversal_check.py`: 31 functions, one parametrized x4, so 34 collected — matches the narrative; the PR body's "21 tests" is stale |

## Three-Layer Analysis

The landing was read on three layers by one read-only leaf (`execution-context-level-5`, resolved on the
`orchestrator.analyze` surface), and the orchestrator re-read the `checked` points listed below at their
`file:line` before writing them here. The reading is **by reading, no build, no test run, no write**.

- **Dispatch:** one read-only leaf per landing — reason: reading ~1,000 merged lines across a script, its tests and two
  skill documents is the depth the dispatch rule exists for, and one landing's read must not share context with another's.
- **Re-read by the orchestrator:** `reversal_check.py:195-324` and `:395-470`, `workflow.md:62-111`,
  `execute-task/SKILL.md:53-68`, all at the merge commit. Points not re-read are marked below.
- **Verdict:** layer 1 findings (1 major, premise strength); layer 2 findings (2 minor); layer 3 findings (1 major,
  4 minor in code, 5 minor in docs) — a layer-3 defect is present.

### Layer 1 — Specified

| Finding | Claim | Verdict | Polarity | Evidence (file:line) |
|---------|-------|---------|----------|----------------------|
| L1-1 (major) | H1 "approved decisions are recorded in an enumerable form" was confirmed only narrowly. The one enumerable record, the criteria snapshot's `authorized_changes`, holds criterion rewrites and retirements, not code invariants; no plan artifact records a decision as `{kind,path,value}`. Every checkable decision is therefore translated by the same leaf the check polices, so the script is deterministic only over leaf-authored input. The spec's verify-first clause (narrow D2 when no checkable record exists) was arguably triggered. | checked | refutes | `execute-task/SKILL.md:62`, `workflow.md:79` — re-read |
| L1-2 | H2 refutation holds: `scope_creep_check.py` is a single-purpose residual-drift guard, a new sibling script is consistent. | checked | confirms | `scope_creep_check.py:3` — not re-read |
| L1-3 | The premise that `execute-task` lines 183-192 forbade batched destructive checkout and were silent on re-deciding holds (now lines 195-204 after the 12-line insert). | checked | confirms | `execute-task/SKILL.md:195` — not re-read |
| L1-4 | "No binding-decision rule existed in phase-5-execute" was checked against the new headings only; the parent tree was not searched exhaustively. | not_shown_by_reading | none | `workflow.md:66` |

L1-1 is a judgement about the lane's own "confirmed" conclusion, not a claim of the spec's text that a corpus claim names
unambiguously, so no `corpus set-verdict` call was made; the spec leaves the live corpus with this reconciliation.

**Layer 1 verdict:** findings — 1 (L1-1); not shown by reading — 1 (L1-4)

### Layer 2 — Implemented

| Deliverable | Code trace | Test that can fail | Unexplained file / unborne claim | Verdict |
|-------------|------------|--------------------|---------------------------------|---------|
| D1 | `execute-task/SKILL.md:55-65`, `workflow.md:66-68` | none (documentation) | none | checked |
| D2 | `reversal_check.py` | `test_reversal_check.py` | `phase-5-execute/SKILL.md` (canonical-invocation registration) is explained by D2; it was not in the spec's declared surface | checked |
| D3 | — | 34 collected | the narrative's 34 matches; the PR body's 21 is stale | checked |

- **L2-1 (minor):** the check is not invoked anywhere. No script, numbered workflow step or finalize-step record calls it;
  `workflow.md:108` states that no finalize-step reads its verdict. Enforcement depends on the leaf running it
  voluntarily. The lane declined this review item as out of its surface. Re-read at `workflow.md:79,108`.
- **L2-2 (minor):** test gaps — every diff fixture is a single block, so no test covers multi-block state reset;
  untested: a header with no `a/` `b/` prefix, an empty diff with checkable decisions, CRLF or U+2028 content,
  copy-from/copy-to blocks. These are exactly where the layer-3 defects sit. Not re-read.
- **L2-3 (minor):** the "four edges visible" claim holds for three. An untouched decided path (`reversal_check.py:413-416`)
  and a touched-but-not-reversed one (`:438-444`) both only increment `checkable_count`, so the third edge is not a
  consumer-visible field. Re-read.
- The rewritten exit-code section of `workflow.md` is explained: it now invokes a non-`manage-*` script, which the
  convention requires to carry the cross-reference heading.
- Not shown by reading: that the 34 tests pass at the merge commit; whether the generated executor mapping resolves
  `plan-marshall:phase-5-execute:reversal_check`.

**Layer 2 verdict:** findings — 3 (L2-1..3); not shown by reading — 2

### Layer 3 — Correct

| Defect | File:line | Triggering input | Effect | Severity |
|--------|-----------|------------------|--------|----------|
| L3-1 | `reversal_check.py:286` | An unparseable `diff --git` header, for example `git config diff.mnemonicPrefix=true`, which makes the documented `git diff --no-renames {sha}` emit `c/` and `w/` prefixes. `_diff_git_path` returns `None` and `current` is set to `None` with no error; `_strip_diff_prefix` (`:207`) strips only `a/` and `b/`. | Every decision misses (`:412-416`), so the run reports checkable and clean with zero reversals — a fail-open pass against the spec's "never counted as a pass" constraint. The docstring at `:259-262` claims an ambiguous header is refused. With `diff.noprefix=true` a binary or empty-file deletion is dropped. | major |
| L3-2 | `reversal_check.py:278`, `:463` | A diff content line containing `\x0b`, `\x0c`, `\x1c-\x1e`, `\x85`, U+2028/2029, or a lone `\r` (universal newlines in `read_text`). | `splitlines()` fragments the line; a fragment beginning `diff --git ` opens a phantom block that re-attributes later hunks, and a value spanning such a character never matches, a silent clean. | minor |
| L3-3 | `reversal_check.py:291` | A diff produced with `-C`/`--find-copies`: only `rename from/to` is refused, `copy from/to` is accepted. | The copied file shows only its delta against the source, so a `line_absent` value in the copied content is never seen as added. Silent clean. | minor |
| L3-4 | `reversal_check.py:288` | A diff cut mid-hunk or missing trailing blocks: truncation is detected only for a header with no following line (`:271-276`); any following line, even blank, sets `block_content`. | The missing paths parse as clean. The documented producer uses a shell redirect (docstring `:66`), so a leaf that captures output and writes it can hand in a truncated diff. | minor |
| L3-5 | `workflow.md:79` | — | The rule text is repeated despite `:68` "stated once ... do not restate": the three sources and the hand-back disposition recur at `workflow.md:79,83,86-87` and `execute-task/SKILL.md:59-65`. Breaks the spec's "rule text lives once" and the no-duplication standard. | minor |
| L3-6 | `workflow.md:74-77` | — | The canonical command is restated inline although `phase-5-execute/SKILL.md:1603` says consuming docs xref the Canonical invocations section. | minor |
| L3-7 | `workflow.md:108` | — | The new bold paragraph sits inside the two-item "Guard-before-report ordering" list, splitting it; the End-of-phase bullet follows with no blank line. | minor |
| L3-8 | `workflow.md:84` | — | The recipe uses `git -C {worktree} diff` in the phase-5 cwd-pinned context, where plain `git` is prescribed. | minor |
| L3-9 | `execute-task/SKILL.md:61-63` | — | The decision sources are named only as raw `.plan/local/plans/{plan_id}/...` paths, with no sanctioned `manage-*` read verb, so a literal reader reads `.plan/` directly against the hard rule. | minor |

Re-read and confirmed: L3-1 (`:218-240`, `:278-287`), L3-3 (`:291-295`), L3-4 (`:271-289`), L3-5/6/7/8 (`workflow.md:62-111`),
L3-9 (`execute-task/SKILL.md:59-65`). L3-2 was re-read at `:278` (the call) but the character set was not re-run.

Info, confirmed by the leaf, not re-read: the check reports and never writes; output is deterministic; the regex has no
catastrophic backtracking; a file-to-symlink typechange reports a false positive (reporting direction); a removed and
re-added `line_absent` value is a finding while the `line_preserved` twin is `not_checkable` (conservative direction).

**Layer 3 not shown by reading:** whether the harness truncates a leaf's captured Bash output on the diff-capture path;
whether `serialize_toon` quotes C1/U+2028 or comma/quote-bearing values in the findings table so the envelope stays parseable.

**Layer 3 verdict:** findings — 9 (1 major, 8 minor); not shown by reading — 2

### Conformance to the Project's Own Rules

| Rule source | Rule | Verdict | Evidence |
|-------------|------|---------|----------|
| CLAUDE.md | No version history / timestamps in docs | conforms | `execute-task/SKILL.md:55-65`, `workflow.md:66-87,108` |
| CLAUDE.md | No duplication, cross-reference instead | deviates | `workflow.md:79,83,86-87,74-77` (L3-5, L3-6) |
| spec | Rule text lives once | deviates | `workflow.md:79` (L3-5) |
| spec | Check reports and never reverts | conforms | `reversal_check.py:348,463,451,474` (read and print only) |
| spec | Unreadable decision is `not_checkable`, never a pass | conforms | `reversal_check.py:398-408,424-428,433-437` |
| spec | Never pass on unreadable input (diff side) | deviates | `reversal_check.py:286` (L3-1) |
| spec | A consumer-visible field per edge | deviates | `reversal_check.py:413-416` vs `:438-444` (L2-3) |
| exit-code convention | Operation failure is `status: error` at exit 0 | conforms | `reversal_check.py:449-452`; `workflow.md:86` |
| `phase-5-execute/SKILL.md:1603` | Consuming docs xref the canonical block | deviates | `workflow.md:74-77` (L3-6) |
| persona git-targeting | Plain `git` in a cwd-pinned context | deviates | `workflow.md:84` (L3-8) |
| CLAUDE.md | `.plan/` access only through `manage-*` scripts | deviates | `execute-task/SKILL.md:61-63` (L3-9) |
| python-core / script architecture | SPDX header, typed signatures, `allow_abbrev=False`, error taxonomy | conforms | `reversal_check.py:2,95-106,491-501` |
| CLAUDE.md | Tests and quality-gate green | not_shown_by_reading | no run; build logs cited by the commit were not read |

## Minors kept here (no deliverable)

Under the default plan profile no minor or info finding becomes a deliverable on its own; they stay in this record.

| Finding | Severity | File:line |
|---------|----------|-----------|
| L2-1, L2-2, L2-3 | minor | `workflow.md:108`, `test_reversal_check.py:52`, `reversal_check.py:415` |
| L3-2, L3-3, L3-4 | minor | `reversal_check.py:278`, `:291`, `:288` |
| L3-5, L3-6, L3-7, L3-8 | minor | `workflow.md:79`, `:74`, `:108`, `:84` |
| L3-9 | minor | `execute-task/SKILL.md:61` |

## Metrics and Anomalies

- Tokens: `unknown` — the harness measured none, which the runbook lane records as `unknown` rather than a guess; it is an
  unobserved fact, not a zero. The drain-completeness check reads `unknown` as a missing key, so the landing is
  `complete: false` on `total_tokens` alone, which is no defect (ruling 2026-10-23 item 4); no Open Defect is
  recorded for it.
- Duration: not supplied.
- Model: `deepseek-v4.1-flash/high` on harness `opencode`, effort `high`, executor `0.1.2247`.
- Anomalies: the message's `created` stamp (05:43:03Z) is three hours after the merge commit's committer date
  (02:43:49 +0000), so the lane appears to have written local time as UTC; the build server was `down`
  (`unreachable`), so every build ran `in_process_fallback` and two full `module-tests` runs hit the 1820s bound at about 90%;
  `.plan/temp/guard.log` carries no line for this run's sessions although `resolve` reported `guard: present`; the lane
  reports one shell file operation (`tail -n 5` of a build log). The lane also states it read the spec from the ledger
  worktree (`spec_source: ledger_worktree`).

## Routing and Merge Behavior

- Review: coderabbit (required) reviewed `4c867ce8a` and re-reviewed `88ce31f7a`, all findings handled, rate-limited at
  `340f22348` with a qualifying review on record; sourcery (optional) reviewed twice, then quota-refused until 8 December.
  Two PR review rounds (26 and 11 threads) were fixed or declined with a reason; the five declined items are the ones
  the leaf re-found as L2-1 and the accepted residuals. Review numbers re-read from the provider: 0 / 0 / 0, equal to the
  landing.
- CI/merge: merged through the merge queue, `verify` green on `340f22348` per the landing; one CI round failed on
  `test_exit_code_convention_population` and was fixed in `88ce31f7a`.
- Sonar: `n/a` — Sonar is not enabled for this project (`sonar_open_new_issues=n/a`, no figure to compare).
- Collisions: none observed. The surface this plan actually touched (`phase-5-execute/SKILL.md`, `reversal_check.py`,
  `workflow.md`, `execute-task/SKILL.md`, one test file) overlaps none of PLAN-LB-200, 201, 203 or 204.

## Reconciliation Actions

- [x] row `status` → `shipped` — `orchestrator queue --transition PLAN-LB-202 --status shipped`
- [x] row `pr` stamped — `#2112`
- [x] row `landing` stamped — `landings/PLAN-LB-202.md`
- [x] row `plan_marshall_plan_id` stamped — `lb-202-approved-outline-decision-binds-execute`
- [x] epic.md narrative reconciled (landing decision entry, one Open Defect for the layer-3 major and the two layer-1/2 majors' residue)
- [x] resume anchor updated in `resume_anchor.md`
- [x] `queue-view.md` regenerated

## Follow-Ups

Routing applied: the epic's plan profile is `default` (`standards/plan-profiles/default.md`). A layer-3 defect is reported
to the operator at once and is never staged without the operator's word.

- **L3-1 (major, fail-open diff parsing) — reported, not staged.** Two changes close it: refuse a header that
  `_diff_git_path` cannot split, and pin `--default-prefix` (or `--src-prefix=a/ --dst-prefix=b/`) in the documented diff
  recipe. This is one small fix plan if the operator wants it; it would also carry L3-2, L3-3 and L3-4 on the same file.
- **L1-1 (major, premise strength) — reported, not staged.** Whether the check should be backed by a recorded
  `{kind,path,value}` form for approved decisions, or whether D2 should be narrowed, is the operator's decision.
- **L2-1 (no invocation point)** — reported; it overlaps the closing `finalize-step` enforcement the lane declined as out of
  its surface.
- L3-5..L3-9 are doc defects in the same two skill files; with L3-1 they would form one doc-and-script fix plan.
