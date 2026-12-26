# Landing Analysis: PLAN-LB-227 — asciidoc validate can report only the findings a change introduced

epic: live-blockers
workstream: WS-06
pr: #2193 (https://github.com/cuioss/plan-marshall/pull/2193)

> Landing record for one shipped plan. Lives at `landings/PLAN-LB-227.md`. Written by the
> `analyze` verb after verifying claims against ground truth (actual code, artifacts,
> PR state) — a pasted claim is a lead, never a fact.

PR #2193 is merged: merge commit `16affe78cc63edf8f08660186c0f382096423ce2`, parent `3fff3a207` (#2194). `git show --stat` reads 7 files, +962/-9, against 4 declared: `asciidoc.py`, `_cmd_validate.py` and `ref-asciidoc/SKILL.md` were touched; a new module `_git_baseline.py` and three new test files stand in place of an edit to `test_asciidoc.py`. PR checks: `verify / conclusion` SUCCESS, CodeRabbit and Sourcery SKIPPED by the `skip-bot-review` label. `review-gate --pr-number 2193` re-read after the merge: 0 threads, 0 body findings, `merge_allowed: true`. The missing bot review is the operator's instruction for this batch and is not a gap.

`inbox landing-check` reports `complete: false` on `total_tokens` and `effort`, both `unknown` because the harness measured none: no defect (ruling 2026-10-23 item 4). The `surface_delta` is `unmeasured`, so the comparison above is the orchestrator's own `git show --stat`.

**`deliverables_done=1` is a wording effect, not missing work.** The unmet clause asks that a control passes before the change. For a new option no control can: the old parser refuses the option itself. The clause is the orchestrator's (reworded with the 223 landing) and fits only a change to existing behaviour.

**Halt-answer provenance:** none to read; a runbook lane has no halt store and the message records no operator question.

## Deliverable Fidelity vs Spec

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| 1. `--baseline-ref REF` | shipped | `compare_with_baseline`, `select_new_findings`, `list_findings` in `_cmd_validate.py`, `GitBaseline` in `_git_baseline.py` (all re-read) |
| 2. Document the option | shipped | `ref-asciidoc/SKILL.md` § validate (re-read); the workflow above it gives no action for `undecided` (L3-3) |

Spec hypothesis: confirmed (`check_content_compliance` works on text).

## Three-Layer Analysis

Read on three layers by one read-only `execution-context-level-5` leaf for this landing alone. By reading: no build, no test run, no write. The orchestrator re-read the two scripts and the document at `16affe78c`.

- **Verdict:** no blocker, no major. Layer 3: 3 minors, 3 infos.

| Id | Layer | Severity | Finding | Evidence |
|----|-------|----------|---------|----------|
| L3-1 | 3 | minor | A file stored through git-lfs is compared with its pointer text, which lacks every required attribute, so a newly missing attribute counts as old and the answer can be a false `success` | `_git_baseline.py` § `read_text`, `_cmd_validate.py` § `list_findings` (re-read) |
| L3-2 | 3 | minor | A file the ref does not hold is always a new file. A directory run also walks ignored output and nested clones, so their old findings are reported as new. Safe direction | `_git_baseline.py` § `read_text`, `_cmd_validate.py` § `cmd_validate`, `rglob` (re-read) |
| L3-3 | 3 | minor | The validate-format workflow accepts a baseline ref and knows only PASS, WARNINGS and FAILURES, so a caller filling its report has no entry for `undecided` | `ref-asciidoc/SKILL.md` Steps 4 to 7 (re-read) |
| L3-4 | 3 | info | A tracked `.adoc` symlink is always unreadable at the ref, so its directory never reaches `success` | `_git_baseline.py` § `read_text` (re-read) |
| L3-5 | 3 | info | git's ownership refusal is reported as `not_a_git_repository`, with git's own text | `_git_baseline.py` § `_resolve_root` (re-read) |
| L3-6 | 3 | info | One git process per file, 60 s limit each, no limit for the whole run | `_git_baseline.py` § `_run_git` (re-read) |

Confirmed by the leaf: the matching key separates different content and counts duplicates; a git failure is never taken for a new file or a clean baseline; the ref cannot be read as an option and cannot forge an output line; the output without the option is unchanged; no other document passes the option, so no consumer meets `undecided`.

**Not shown by reading:** the lane's run results; whether `git ls-tree -r` fails when only a subtree object is missing.

### Conformance to the Project's Own Rules

| Rule source | Verdict | Evidence |
|-------------|---------|----------|
| ADR-019 | conforms, L3-1 is the one gap | unreadable files are named and make the answer `undecided` |
| python-security | conforms | argument list, `--end-of-options`, later commands use object ids |
| CLAUDE.md Commit Trailer | deviates | not added, because the session's system instructions forbid attribution lines; disclosed by the lane |

## Metrics and Anomalies

- Tokens unknown. Three self-review rounds, clear at round 3. One CI failure on the way (a mypy error in a test helper that `quality-gate` does not see).

## Collisions with plans in flight

- None.

## Reconciliation Actions

- [x] row `shipped`; `pr` 2193; `landing`; `plan_marshall_plan_id`
- [x] epic.md Decisions entry; inbox message archived; row and spec archived; view and anchor updated

## Follow-Ups

- Nothing staged (default profile). Older than this plan and reported by the lane: `review-orchestration.md:365-375` promises exit code 1 on format errors, `ref-asciidoc/SKILL.md` Step 4 parses `Line [0-9]+`, which the output does not contain; `test_target_tree_foundational_skill_freshness.py` races on creating the tool environment when parallel workers start in a fresh worktree (also seen by 221, 225 and 226).
- OWED: `/apply-changes`.
