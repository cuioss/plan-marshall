envelope_version=1
sender_type=plan
sender_id=rb-lb-197-verify-links-unexamined-inputs
epic=live-blockers
kind=landing
created=2026-12-05T14:27:08Z

```landing-facts
schema=landing-facts/1
plan_id=rb-lb-197-verify-links-unexamined-inputs
epic=live-blockers
pr=#2104
merge_state=merged
cleanup_owed=false
deliverables_total=5
deliverables_done=5
total_tokens=unknown
harness=opencode
model=deepseek-v4.1-flash/high
effort=high
plugin_version=0.1
executor_version=0.1.2241
steps=setup:done,implement:done,build-gate:done,self-review:clear,pr:done,reviews:done,merge:done
unresolved_review_threads=0
review_body_findings_total=0
review_body_findings_handled=0
sonar_open_new_issues=n/a
step.sonar-roundtrip.open_issue_rules=n/a
```

# Landing: PLAN-LB-197 — verify-links reads image targets and names what it did not examine

PR #2104 merged into `main` as `993c3356948c9353e706f426758a0af66f6d294b`. Branch `fix/lb-197-verify-links-unexamined-inputs` and its remote ref were pruned; the main checkout is at the merge commit.

## Deliverables

| # | Done-when (as written) | Verdict | Order | Test | Failing run | Commit |
|---|---|---|---|---|---|---|
| 1 | Missing `image::absent.svg[]` → one `broken` issue with file, line and target | met | test-first | `test_verify_links_a_missing_image_target_is_broken` | `8852e16b5`, log `3d92a2a17a68463399f2397f0276014f` | `40e0fff49` (+ `5a0eb20b4`, `1b072710c`) |
| 2 | Present image → no issue, counted in `total_links` (and `valid_links` when opened) | met | test-first | `test_verify_links_a_present_image_target_is_counted_and_clean` | `8852e16b5`, log `3d92a2a17a68463399f2397f0276014f` | `40e0fff49` |
| 3 | URL / attribute-bearing / absolute image → `unchecked_link_classes`, never `broken` | met | test-first | `test_verify_links_an_{external,attribute_bearing,absolute}_image_target_is_classed_not_broken` | `8852e16b5`, log `3d92a2a17a68463399f2397f0276014f` | `40e0fff49` |
| 4 | Directory with one `.adoc` + two `.md` → Markdown row of count 2 with the first path | met | test-first | `test_verify_links_reports_markdown_files_beside_adoc` | `8852e16b5`, log `3d92a2a17a68463399f2397f0276014f` | `40e0fff49` |
| 5 | Directory of only `.adoc` → empty unexamined list (holds at base) | met | none | `test_verify_links_reports_an_empty_unexamined_list_for_adoc_only` | holds at `8852e16b5` | `40e0fff49` |

All five Done-when clauses are met as written. `deliverables_done=5`.

Per-head test runs: scoped `pm-documents/ref-asciidoc` module-tests passed at `40e0fff49` (106), `d7d4e7856` (110), `527caa7ce` (110), `5a0eb20b4` (115); full `verify` passed at `1fd5b0591` (35102), `527caa7ce` (35102), `1b072710c` (35107). CI `verify` passed on `527caa7ce`, `5a0eb20b4`, and the merge head `1b072710c`; the merge-group run `47527687399` passed before the merge.

## Personas and skills

- D1–D3 (production code): `persona-implementer`; skills `pm-dev-python:python-core`, `plan-marshall:ref-code-quality`.
- D4 (documentation): `persona-documenter`; skill `pm-plugin-development:plugin-architecture`.
- D5 (tests): `persona-module-tester`; skills `pm-dev-python:pytest-testing`, `pm-dev-python:python-core`, `plan-marshall:ref-code-quality`.
- Every self-review round and every PR finding: `persona-code-reviewer`.
- `skills: none added` — no surface drift beyond the spec's Expected Surface.

## Hypotheses

- `:imagesdir:` rebases relative image targets — **confirmed** (Asciidoctor document-global semantics; the repo's own `lessons-routing-073:50-61` records the rebase; implementation is `_cmd_verify_links.py` `_IMAGESDIR_RE`/unset forms).
- `_cmd_stats.py` already carries a shareable image grammar — **partially**: it counted `image::` tokens at `_cmd_stats.py:53` but held no target grammar; the grammar is now shared once in `_image_macros.py` and used by both.
- `classify-links` needs no change for a new `broken` image issue — **confirmed** (`_cmd_classify_links.py:11-24` categorizes by the issue `link` string only).
- The reporter's probe reproduces at HEAD — **confirmed for the image part**: the base run reported `total_links: 0` for an image-only document; the full six-link probe was not re-run.

## Findings

Self-review (3 rounds, `persona-code-reviewer`):
- Round 1: stale "three patterns" docstring; stale `_spanning_macro` docstring; nested-Markdown scope/docs; `no_files` discarded the rows; image "read" was unreachable; `_cmd_stats` semantic change unpinned — all fixed at `d7d4e7856`. Image-branch duplication and the `doc_references.py` mirror accepted as preferences.
- Round 2: two documentation drifts the round-1 read fix introduced (`SKILL.md` fragment-less-open paragraph; `_unreadable_issue` docstring) — fixed at `527caa7ce`, with the FIFO/TOCTOU read hardened.
- Round 3: nothing open.

PR reviews (25 threads, 14 unresolved at the gate; all disposed):
- Fixed at `5a0eb20b4`: image targets with a URI query/fragment (`chart.svg#overview`); a `target` path component outside the scanned directory dropping in-scope files.
- Fixed at `d7d4e7856` / `527caa7ce`: image read enforcement (non-regular, FIFO), `:imagesdir:` unset forms, `no_files` carrying the skipped rows, nested-Markdown scope and docs, test paths strengthened.
- Dispositioned with a stated reason (threads replied-to and resolved): absolute `:imagesdir:` stays a named `absolute-path` unchecked class; a leading `#` is a fragment, not a rebased filename; AsciiDoc conditionals are not evaluated for any reference form; the `.get` in the empty-list test is required by the spec's "holds at base" clause; the three docs are required by deliverable 4; backslash parity mirrors the link grammar; read enforcement is covered by the dedicated unreadable/FIFO tests; a mask in the middle of a target is the pre-existing PLAN-LB-122 L3-1 spelling shared with links; spaces in image targets would break the shared no-whitespace grammar.

## Reviewers

| Reviewer | Required | Role | Head reviewed | History |
|---|---|---|---|---|
| coderabbit | yes | reviewed | `527caa7ce` (`final_review_risk_coverage` kind=reviewed) | triggered once at PR open (comment 7437624185); 5 findings + 5 actionable items handled; `review_complete_after_handling` exemption applied on later heads; quota-limited but not re-triggered because a qualifying review was on record |
| sourcery | no | reviewed | `527caa7ce` (review 6202878030) | triggered at PR open (comment 7437626820); 10 findings handled; optional and non-gating; no new review posted on later heads |

Standing review authorization was not needed: the CodeRabbit done-exemption applied with a qualifying review on record and every finding handled.

## Operator questions

None asked. No `question`-tool call was made; no free-text operator message was received during the run.

## Rule check

- `guard: present` on this harness. Guard log `.plan/temp/guard.log` for this run's session tree records **1 refusal**: `R2` shell file operation — the `cp` that would have copied the committed test into the base worktree (`2026-12-05T10:20:54Z`). It was replaced with the Edit tool: the same test block was appended to the base copy and removed afterwards with file tools. No other guard refusal.
- Shell file operations issued by the run: 1 (refused, above). Read-class shell file operations: 0 (files read with the file tools).
- Routed builds: 16, all `daemon_longpoll`. No launch fault, no `degraded`, no retry.
- Operator messages/model switches: 0.
- Restarts, killed sub-agents, re-dispatches: 0. The self-review sub-agent ran one session across 3 rounds.
- Spec read: `spec_source: ledger_worktree`; no `spec_differ` marker was reported.
- `executor-skew`: `not_applicable` (source checkout), recorded rather than asked.

## Build server

- Setup preflight: `ready`.
- Mechanisms: `daemon_longpoll` 16, `in_process_fallback` 0.
- Fallbacks/retries: none — every build was submitted and none needed an in-process retry.
- Killed jobs: none.
- Two build failures were non-plan reasons and are recorded for accuracy: one `verify` at `1fd5b0591`'s predecessor failed mypy on the test helper (fixed), and one `verify` failed a target-tree generation race in `test/plan-marshall/plan-marshall/test_target_tree_foundational_skill_freshness.py` (untouched module; the retry was green once the tree was populated).

## Residue

- Accepted, non-blocking preferences: the image verification branch mirrors the existing xref/link resolution blocks; `doc_references.py` does not mirror image extraction (images are assets, not cross-document edges); the `no_files` rows sit at the result root while success nests them under `data`.
- Pre-existing grammar limitations preserved intentionally (shared with `link:`/`xref:`): a mask in the middle of a target (PLAN-LB-122 L3-1), conditional-branch references, backslash parity, and whitespace-free targets.
- No base worktree remains (`cleanup_owed=false`); no leftover branches or remote refs.
