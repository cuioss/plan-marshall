envelope_version=1
sender_type=plan
sender_id=rb-lb-206-reversal-check-fail-closed-diff-parsing
epic=live-blockers
kind=landing
created=2026-12-08T18:17:04Z

```landing-facts
schema=landing-facts/1
plan_id=rb-lb-206-reversal-check-fail-closed-diff-parsing
epic=live-blockers
pr=#2126
merge_state=merged
cleanup_owed=false
deliverables_total=4
deliverables_done=4
total_tokens=unknown
harness=opencode
model=deepseek-v4.1-flash/high
effort=high
plugin_version=0.1
executor_version=0.1.2247
steps=setup:done,implement:done,build-gate:done,self-review:budget-exhausted,pr:done,reviews:done,merge:done
unresolved_review_threads=0
review_body_findings_total=0
review_body_findings_handled=0
sonar_open_new_issues=n/a
step.sonar-roundtrip.open_issue_rules=n/a
```

## Deliverables

- **D1 — fail-closed diff parsing: met.** Every named shape refuses with the `diff_unrecognized` envelope and a specific detail, and a well-formed multi-block diff still parses. `order: mutation-after`; tests `test_a_diff_the_parser_cannot_read_is_refused`, `test_an_invalid_hunk_is_refused`, `test_a_content_line_separator_is_refused`, `test_a_copy_line_in_a_splittable_block_is_refused`, `test_invalid_utf8_diff_is_a_structured_error` (and the other refused-shape cases); failing run with the fix reverted at commit `dadb0dc95`, job log `81ae8a2067fb4980b6a5f18b20a8dfe5` (`failed: 28`). The trailing-blank tolerance was separately reverted at `e98724f9e`, job log `64f3a269620846eda1ec0320c7a635e9` (`failed: 1`). Green at the final head.
- **D2 — every edge visible: met.** `untouched_decided_path_count` and `touched_not_reversed_count` are added beside an unchanged `checkable_count`; the five edges each have their own count and the partition invariant is tested. `order: mutation-after`; test `test_each_edge_has_its_own_count`, `test_the_counts_partition_every_decision`; failing run (fields removed) `dadb0dc95`, job log `81ae8a2067fb4980b6a5f18b20a8dfe5` (`KeyError`). Green at the final head.
- **D3 — pinned recipe and corrected docs: met.** The recipe carries `--no-renames --no-ext-diff --no-textconv --full-index --submodule=short --src-prefix=a/ --dst-prefix=b/`; the three sources, enumeration scope, coverage rule, write location and hand-back disposition live once in `execute-task`; `workflow.md` cross-references them and the canonical invocation; the guard-ordering list is whole; the plain-`git` form is used. `order: none` (documentation and recipe text; no failing output claimed). The recipe itself is pinned by `test_documented_recipe_reads_a_mnemonic_prefix_repository`, which proves the `c/`/`w/` hazard and the readable pinned diff.
- **D4 — tests: met.** Every refused shape has a test with a matched control; the count fields and the recipe are covered; the 34 pre-existing tests keep their meaning (one fixture's abbreviated `index` line was widened to the full empty-blob name because the new exact-identity rule requires it; the assertion is unchanged). `order: mutation-after`; the same failing run `dadb0dc95` (job log `81ae8a2067fb4980b6a5f18b20a8dfe5`). Caveat, stated rather than hidden: the mutation run covered the 78 tests present at `dadb0dc95`; the tests added afterwards (mismatched headers, half mode, non-empty creation, backslash, lone CR, overlong count, zero-line hunk, unterminated diff, incomplete binary marker, missing new header, abbreviated index) were verified green at the final head but were not re-run against a reverted fix.
- Per-head test runs recorded: `2dbca37be`, `9ff743662`, `dadb0dc95`, `cab2580c2`, `449729c2`, `5a6848a1b`, `a98b1840a`, `0151efe4e` (full `module-tests` plus `verify`; CI green at each pushed head except a rerun of `5a6848a1b`).

## Personas and skills

- Production code (D1, D2): `persona-implementer`; skills `plan-marshall:ref-code-quality`, `pm-dev-python:python-core`, `pm-plugin-development:plugin-script-architecture`.
- Documentation (D3): `persona-documenter`; skills `plan-marshall:ref-code-quality`, `pm-documents:ref-documentation`, `pm-plugin-development:plugin-architecture`.
- Tests (D4): `persona-module-tester`; skills `plan-marshall:ref-code-quality`, `pm-dev-python:pytest-testing`.
- Every self-review round and every PR-comment triage: `persona-code-reviewer`.
- `skills added: none`; no surface drift beyond the four Expected-Surface files.

## Hypotheses

- "An unsplittable `diff --git` header leaves `current = None` and the parser continues" — **confirmed**, pre-fix `reversal_check.py:286`; "only rename is refused, copy falls through" — **confirmed** `:291-295`; "`splitlines` over `read_text` fragments a line" — **confirmed** `:278`/`:463`.
- "The touched-decided-path edges increment `checkable_count` only" — **confirmed**, pre-fix `:413-416` and `:438-444`.
- "The documented recipe's `git -C {worktree}` conflicts with the cwd-pinned rule" — **confirmed**, `persona-plan-marshall-agent/SKILL.md:127`; the single correction was applied.
- "`--src-prefix=a/ --dst-prefix=b/` restores `a/`/`b/` under `diff.mnemonicPrefix` and `diff.noprefix`" — **confirmed** by running git under both settings (`c/x w/x` unpinned, `a/x b/x` pinned).
- Verify-first clause resolved at outline to one existing error code (`diff_unrecognized`) for the newly refused shapes, keeping `diff_rename_shape`; no new code, so no invocation-registration change.

## Findings

- Self-review round 1: the binding rule (enumeration scope, authoring rule, coverage rule, write location) had been deleted rather than moved — restored into `execute-task` and the recipe redirect added; docstring/code refusal parity, detail-text assertions, untested refusal branches, weak controls, a duplicate copy test, name/doc granularity and several nits — all fixed (`9ff743662`).
- Self-review round 2: a blank context line was refused as truncated — fixed with a test; the spec's literal separator refusal was implemented; rename/no-header detail assertions, marker-only/empty/CRLF/bare-count/invalid-UTF-8 paths, the separator control, and the stale `git -C` enforcement rule — fixed (`dadb0dc95`). The `not_checkable` disposition was refuted as already stated at `execute-task`.
- Self-review round 3: nothing blocking; a benign trailing blank line was refused — fixed with a test (`e98724f9e`); the separator refusal's strictness on legitimate diffs carrying U+2028/U+0085 was raised and put to the operator, who chose to proceed with it reported.
- CodeRabbit and Sourcery PR findings (all handled; every thread replied with a commit or a stated reason and resolved): legacy snapshot read; non-canonical decision paths (declined — pre-existing documented behaviour outside the plan's surface); textual headers without a hunk; quoted mnemonic prefix; non-hermetic fixture; `git add -N --`; partial-diff read (declined — a sequential shell redirect completes before the check); approval race (declined — out of scope, the spec's L1-1 open question); mismatched file headers; half mode; non-empty creation; backslash marker; lone CR; int overflow; diff filters; duplicate refusal list; control strength; raw-read contract; mode-and-content; exact empty blob; tampered snapshot; recheck after verification; `diff.submodule`; unterminated diff; zero-line hunk; blank-context bounds; duplicate marker list; incomplete binary marker; trailing spaces; both file headers; inherited Git location variables — all fixed (`449729c2`, `8b1b9843c`, `5a6848a1b`, `0151efe4e`).
- CI: one verify run failed on `test/plan-marshall/tools-script-executor/test_executor_recovery.py::test_the_printed_command_recovers_the_executor` (pytest-timeout >300s) — an untouched module, rerun green.

## Reviewers

- `coderabbit` (required, quota-limited, review-complete-after-handling): triggered 2026-12-08T12:42Z; reviewed `e98724f9e` (5 inline), `449729c2` (2), `a98b1840a` (11); re-triggered by the pushes; all findings handled; a qualifying review with the `kind=reviewed` marker naming `a98b1840a` is on record. No further trigger needed for later heads.
- `sourcery` (optional, quota-limited): triggered; first attempts refused on the monthly quota; later auto-reviewed `cab2580c2` (14 findings, all handled or declined with reasons). Its remaining re-reviews were not needed.

## Operator questions

- "How should I continue at the review limit?" — options: proceed to the PR and report the trade-off / run a 4th self-review round / narrow the separator refusal to a lone CR (a rule-bending choice, not recommended). Selected: "Proceed to the PR, report the trade-off (Recommended)".
- Free-text operator messages: none.

## Rule check

- Guard: `guard: present` on this harness. Guard-log refusals attributable to this run: `rule=R1` (a `grep … | head` pipeline, main session), `rule=R2` (`mkdir -p .plan/temp/prefix-check`, main session); and, in the round-3 self-review sub-agent whose breaks count as this run's, `R1` twice (a `grep -rl … | head` pipeline and a `cd … && … | tail` compound), `R4` (a direct `python3 -m pytest`), `R5` (`python3 -c`). All were corrected to the sanctioned form; none was worked around. Also recorded, not rule breaks: two argparse rejections on my own invocations (`ci checks logs --pr-number`, and a misspelt `--pool`), corrected instead of forcing the verb.
- Spec read: `spec_source=ledger_worktree`, no `spec_differ`.
- Executor skew: `not_applicable` (source checkout) — answered and recorded, not asked.
- `.plan/` writes: the progress file and this landing under `.plan/temp/`, the `ci` body slot at a path `prepare-*` returned, and the one inbox message.

## Build server

- Setup preflight: `ready` (registered).
- Every build ran with the default routing and reported `mechanism=daemon_longpoll`; no build fell back in-process and no launch-fault retry occurred.
- One full `module-tests` run hit the daemon's supervisory bound at `timeout_used_seconds: 1200`; per the split rule it was re-submitted with `--timeout 2400` and passed in 1008s.
- No `killed` job.

## Residue

- The separator refusal is deliberately strict, as deliverable 1 states: a diff line carrying U+2028, U+0085, a vertical tab/form feed, `\x1c`–`\x1e` or a lone CR is refused, and this repository tracks files containing such characters, so a task diff over one is refused (fail-closed, never a false clean). Dropping the refusal would let the newline-only splitter handle those lines intact; that is an operator decision, recorded because it was put to the operator and accepted as-is.
- Non-canonical decision paths still match only as Git writes them (pre-existing, documented); the new `untouched_decided_path_count` is the visibility the plan adds. Normalizing or refusing them is a follow-up candidate.
- A decision recorded by an operator after the leaf enumerates and before `finalize-step` is not re-read (out of scope; belongs with the spec's L1-1 open question).
- The referenced `worktree-handling.md` / `operations.md` still show the older `git -C {worktree}` form; reconciling them is outside this plan's declared surface.
