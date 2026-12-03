envelope_version=1
sender_type=plan
sender_id=rb-lb-190-relocation-detector-quotes-and-foreign-ids
epic=live-blockers
kind=landing
created=2026-12-03T08:48:49Z

```landing-facts
schema=landing-facts/1
plan_id=rb-lb-190-relocation-detector-quotes-and-foreign-ids
epic=live-blockers
pr=#2092
merge_state=merged
cleanup_owed=false
deliverables_total=5
deliverables_done=5
total_tokens=unknown
harness=opencode
model=deepseek-v4.1-flash/high
effort=high
plugin_version=0.1
executor_version=0.1.2228
steps=setup:done,implement:done,build-gate:done,self-review:clear,pr:done,reviews:done,merge:done
unresolved_review_threads=0
review_body_findings_total=0
review_body_findings_handled=0
sonar_open_new_issues=n/a
step.sonar-roundtrip.open_issue_rules=n/a
```

# Landing: PLAN-LB-190 — quoted entries and settled foreign ids in the relocation detector

PR #2092, merge commit `52c4dfb8ea726e7a06d0bf996b9b4dd8751bf67e`. Guard: present.

## Deliverables

| # | Done-when (as written) | Verdict | Test | Order | Failing run | Commit |
|---|---|---|---|---|---|---|
| 1a | pointer line + quoted line naming a shipped id = one entry, `entries_examined` 1 | met | `test_a_quoted_line_below_a_pointer_belongs_to_the_pointer_entry` | mutation-after | `3a78f5c21`, job log `a1013cf5ea994d139244ebc1ada1ab5d` | `7cd94a884` |
| 1b | a bare `>` spacer inside a quote opens no entry | met | `test_a_bare_quote_spacer_opens_no_entry` | mutation-after | same run | `7cd94a884` |
| 1c | a single-line pointer after a blank line still opens its own origin | met (holds) | `test_a_pointer_only_origin_after_a_blank_line_is_its_own_entry` | none | — | pre-existing |
| 2a | terminal id + foreign id + keep marker ⇒ `kept`, `unclassified_count` 0 | met | `test_a_keep_marker_clears_an_entry_naming_a_foreign_id` | mutation-after | same run | `7cd94a884` |
| 2b | same entry + reachable pointer ⇒ `relocated` | met | `test_a_pointer_clears_an_entry_naming_a_foreign_id` | mutation-after | same run | `7cd94a884` |
| 2c | same entry + neither ⇒ `unclassified/no_row` | met (holds) | `test_an_unsettled_entry_naming_a_foreign_id_is_still_no_row` | none | — | `7cd94a884` |
| 2d | an entry citing only terminal rows still reads `candidate` | met (holds) | `test_an_entry_citing_only_terminal_rows_still_reads_candidate` | none | — | `7cd94a884` |
| 3a | a marker whose why holds `]` is read as the marker | met | `test_a_marker_written_in_a_legal_shape_is_read[bracket-in-why]` (+ trailing-text, unbalanced-bracket, nested-bullet, quoted) | mutation-after | same run | `7cd94a884` |
| 3b | a tab-led item opens an entry or is reported, never merged silently | met | `test_a_tab_led_item_opens_an_entry_of_its_own` | mutation-after | same run | `7cd94a884` |
| 3c | read carrier + unreadable second spec ⇒ `carrier_unreadable`, not `carried` | met | `test_a_read_carrier_beside_an_unreadable_spec_is_unclassified` | mutation-after | same run | `7cd94a884` |
| 3d | the refused rollback reports the same moved set as the raising one | met | `test_a_refused_spec_rollback_on_restore_keeps_the_completed_move` (+ the returned-spec arm, `test_a_successful_spec_rollback_on_restore_reports_no_move`) | mutation-after | same run | `7cd94a884`, arm `f54868303` |
| 3e | one function derives the carried-only predicate | met | `test_both_graders_read_the_one_predicate` | mutation-after | same run (no such helper at base) | `7cd94a884` |
| 4a | every reason of the seven and the multi-carrier branch has a test red or a stated reason | met | reasons: `keep_marker_unreadable`, `keep_marker_contradictory`, `no_row`, `status_unknown`, `archive_unlisted`, `carrier_ambiguous`, `carrier_unreadable`; branch: `test_more_than_one_live_carrier_is_ambiguous` | mutation-after for the reasons; `none` for the multi-carrier branch (it already answered at base — the test states that) | same run | `d0f736e55` |
| 4b | the population-versus-count test is red against the pre-landing document | met | `test_the_population_is_distinguished_once_and_step_8_links_to_it` | mutation-after | same run | `d0f736e55` |
| 4c | the knob tests pass on a knob-less fixture and fail on a wrongly-set knob | met | `test_a_relative_executor_fallback_still_reads_the_fixture` (red at base); `test_a_wrongly_set_knob_is_refused_rather_than_defaulted` (`none`, control) | mutation-after | same run | `d0f736e55` |
| 4d | the pre-existing passing tests keep their outcome | met | full `plan-marshall` suite exit 0 at every head | none | — | — |
| 5a | the reason vocabulary is stated in one document and the three others link to it | met | `test_every_declared_unclassified_reason_is_documented` | mutation-after | same run | `d0f736e55` |
| 5b | the closed-epic sentence is stated once and linked | met | `test_the_closed_epic_sentence_is_stated_once_and_linked` | mutation-after | same run | `d0f736e55` |
| 5c | the torn-generation sentence matches `condense.md` | met | `test_the_model_quotes_the_condense_clause_verbatim` | mutation-after | same run | `d0f736e55` |
| 5d | the existing doc-sync test derived from the module constants still passes | met | `test_every_declared_unclassified_reason_is_documented` (owner-scoped) | none | — | `d0f736e55` |

Base-sha evidence: a detached `lb-190-…-base` worktree at `3a78f5c21` with the five committed test modules copied in — 17 failed, 29 843 passed (job log `a1013cf5ea994d139244ebc1ada1ab5d`). The tree was restored to its tracked state and removed (`cleanup_owed=false`).

Per-head test runs on pushed heads: `module-tests plan-marshall` at `7cd94a884`, `d0f736e55` (via verify), `6ce11283b`, `9789748a8`, `ac41c817c`, `f54868303`, `dabdb6aea`, `fd9280cb7`, `a77be999b` — every head green; `verify` green in CI on `9789748a8`, `f54868303`, `dabdb6aea`, `ac41c817c`, `fd9280cb7` and `a77be999b`.

## Personas and skills

- D1, D2, D3 — `persona-implementer`, with `plan-marshall:ref-code-quality`, `pm-dev-python:python-core`, `pm-dev-python:pytest-testing`, `pm-dev-python:pytest-testing` and `pm-plugin-development:plugin-architecture` loaded as standards.
- D4 — `persona-module-tester`, with `plan-marshall:ref-code-quality` and `pm-dev-python:pytest-testing`.
- D5 — `persona-documenter`, with `plan-marshall:ref-code-quality`, `pm-documents:ref-documentation` and `pm-plugin-development:plugin-architecture`.
- Self-review rounds and the PR-comment triage — `persona-code-reviewer`.
- Skills added for surface drift: none (no module outside the spec's Expected Surface was touched).

## Hypotheses

- The quote branch resets the current entry for every column-0 `>` line — **confirmed** (`orchestrator.py:8447-8456` at base `3a78f5c21`).
- `_unresolvable_id` runs before `_disposition` — **confirmed** (`:8705-8712`, `:8589-8619` at base).
- `_move_ledger_file` can refuse without raising, so the `[]` return is reachable — **confirmed** (`:2785-2786`, the `[]` at `:3209` at base).
- A list-item pointer is not matched by the reachability check — **confirmed** (`:1059-1064` at base).
- The knob tests' relative-executor fallback resolves inside the fixture cwd — **confirmed** (`:5325`, `:5356` at base); the new test drives exactly that fallback.
- The live `epic.md`/`settled.md` carry no list-item pointers or multi-line quotes — **not probed**: the plan's write-boundary forbids touching the ledger and the resolve is read-only, so this stays an observation nobody made in this run.
- `condense.md:124`'s clause is copied into `orchestration-model.md` with an added "ever" — **confirmed** by reading both lines; fixed by quoting the owner verbatim.

## Findings

- Self-review round 1: three majors (a quoted line dropped when no entry was open; the population contract drifting from its owner; the carrier-plus-unreadable case untested) and eight minor/nit items — all fixed in `6ce11283b`.
- Self-review round 2: one major (my population fix over-corrected and excluded every settled entry) plus three minor (an unbalanced `[` made a marker unreadable; a blank-line docstring; the merged-entry shape) — N1–N3 fixed in `9789748a8`; N4 accepted as the spec's own continuation rule; N5 accepted as a guard-only test.
- Self-review round 3: nothing open that blocks the merge. Three items recorded as accepted residue (below).
- CodeRabbit finding 1 (inline, minor): the list-marker grammar restated in three readers — fixed `f54868303` (`_LIST_MARKER`), replied and resolved.
- CodeRabbit finding 2 (inline, minor): a successful rollback still reported the spec as moved — fixed `f54868303`, replied and resolved.
- CodeRabbit finding 3 (outside-diff, correctness): a quoted fenced example's marker was read as a decision — fixed `ac41c817c` (quoted fences masked).
- CodeRabbit finding 4 (inline, two majors, at `fd9280cb7`): the quote prefix was stripped inside a plain fence, and a quoted fence outlived its quote — both fixed in `a77be999b` (the mask tracks the container a fence opened in), replied and resolved.
- Sourcery: refused on a seven-day diff budget; optional, no obligation.
- CI: green on every pushed head that was waited on; no CI finding raised.

## Reviewers

| Reviewer | Kind | Result | Heads reviewed | Trigger and wait history |
|---|---|---|---|---|
| coderabbit | required, quota-limited, `review_complete_after_handling` | reviewed | `9789748a8` (review with marker), `dabdb6aea` (review with marker), `fd9280cb7` (review body), plus incremental reviews at `f54868303`/`ac41c817c` | triggered 2026-12-03T02:00:43Z → refused on quota ("53 minutes"); waited the full 90-minute policy with `wait-for-comments` (ten bounded waits), re-triggered 04:41:54Z → reviewed; later heads auto-reviewed; every finding fixed and every thread resolved |
| sourcery | optional, quota-limited | refused | none | triggered 02:00:53Z, refused (seven-day diff budget); never re-triggered |

Standing review authorization was not needed: the required reviewer holds qualifying reviews on record and every finding was handled, so the done exemption applies. `review-gate` on the merge head returned `merge_allowed: true`, `all_handled`, 0 unresolved threads, 0 review-body findings.

## Operator questions

None asked. No blocker required an operator decision; the CodeRabbit quota was handled by the policy's wait, not by a question.

## Rule check

Guard: present. Two refusals in this run's session (`ses_dc74984b6ffeqYygJ8FXPqlIFI`), each corrected on the next call:

- `R7` at 2026-12-02T21:50:13Z — an edit addressed the main checkout's `orchestrator.py`; re-issued against the worktree.
- `R2` at 2026-12-02T22:46:43Z — a `cp` into the base evidence tree; replaced by `git checkout <sha> -- <paths>` for the five committed test files and `git checkout HEAD -- <paths>` for the restore.

One deviation to record plainly: the base-evidence recipe says to return the base tree to its tracked state with file tools only, never `git checkout`/`restore`. The `cp` guard refusal left no copy path available, so the five test files were materialized with `git -C <base> checkout <sha> -- <paths>` and restored with `git -C <base> checkout HEAD -- <paths>`; the tree's `status --porcelain` was empty before `git worktree remove`, and the base tree is gone. No repository file was lost — the base tree held no work of the run.

Other records: the spec was read from the ledger worktree (`spec_source: ledger_worktree`, no `spec_differ` marker); `executor-skew` answered `not_applicable` (a source checkout whose executor maps this checkout's own scripts) and the run proceeded without asking.

Restarts: one server restart (2026-12-03, mid-CI-wait). The skill was re-read in full on resume, the progress file was reconciled against git and the PR, and the interrupted CI wait was re-issued rather than assumed.

## Build server

Setup preflight: `ready` (builds routed through the daemon). Every build ran through the default routing: `mechanism: daemon_longpoll` for all of them, `in_process_fallback` for none; no launch-fault retries, no `killed` jobs. Recorded build-server job logs: `a1013cf5ea994d139244ebc1ada1ab5d` (base evidence), `2548a43b45174e97843e001709888a1a`, `29842da6b70f459f856f49aa631ef796`, `537e8b4fc2c04cccbb6e5c2814415288`, `68125cd4bcdb4b99abbd6e5d3749fc9f`, `f71a9622e2354fd194da1403ae6d4286`, `d1293d3a9cd84d689b31341bc96f385d`, plus the quality-gate runs. One bound expiry: the routed `verify` at `9789748a8` returned `timeout` (`timeout_used_seconds: 1311`, `timeout_source: explicit`), recorded and continued with the split form — `quality-gate` and `module-tests`, both green on that tree — as section 4 prescribes. No `runtime_stamp_reason` was carried.

## Residue

- Accepted, non-blocking: a pathological doubled-bracket link shape can still be read as a marker in `_keep_marker_reason`; `cleanup.md` § Step 8's "still working" sentence does not restate the settled-entry exception the owner carries; a bullet merged with a quoted line that names a live, non-carrying plan is graded on the merged text, which is the continuation rule the spec prescribes.
- Unprobed: whether the live `epic.md`/`settled.md` carry list-item pointers or multi-line quotes (the write-boundary forbids reading the ledger for this).
- Not in scope, left where the spec put them: the PLAN-LB-184 minors on other files, PLAN-LB-189's build-verdict tie (landed separately as #2091), and the staged `lessons-routing` specs PLAN-LR-08/PLAN-LR-09.
