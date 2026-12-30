envelope_version=1
sender_type=plan
sender_id=rb-lb-235-refusal-way-out-and-handover-leftovers
epic=live-blockers
kind=landing
created=2026-12-30T08:18:34Z

```landing-facts
schema=landing-facts/1
plan_id=rb-lb-235-refusal-way-out-and-handover-leftovers
epic=live-blockers
pr=#2229
merge_state=merged
cleanup_owed=false
deliverables_total=5
deliverables_done=5
total_tokens=unknown
harness=claude
model=unknown
effort=unknown
plugin_version=0.1
executor_version=0.1.2360
steps=setup:done,implement:done,build-gate:done,self-review:budget-exhausted,pr:done,reviews:done,merge:done
unresolved_review_threads=0
review_body_findings_total=0
review_body_findings_handled=0
sonar_open_new_issues=n/a
step.sonar-roundtrip.open_issue_rules=n/a
```

guard: present

# PLAN-LB-235 — refusal way out and handover leftovers: landed

PR #2229, merge commit `5f6265e2cdfa71e48d71688919d19d3a51774a83` (merge queue, merge_group run 52705310730 green). Merge head `4c760967e`. The order of every piece of evidence below is also in the PR body's **Test evidence** section, which is where a later reader checks it now that the branch is gone.

## 1. Deliverables

All five met. Failing runs ran through the build server against the unfixed code with the new tests in the working tree.

- **D1** (commit `848e414b8`, later hardening `86e36ccdc`, `f5cef7dbf`, `4c760967e`)
  - Edited acknowledged opening after a refusal gives `thread_concern_remains`, older and newer; a later "Review thread resolved." gives `all_handled` — met; `test_an_acknowledgement_in_the_opening_never_lifts_a_refusal_in_a_reply`; order test-first; failing run `c6ae376a9` + tests, job `3ab9e9df52aa4c0e8ed693c361d60bb9`, log `plan-marshall/python-2026-12-29-222102.log`.
  - Refusal in the opening is still placed by position — met; `test_an_objection_in_the_opening_itself_is_placed_against_its_acknowledgement`; order none (behaviour unchanged).
- **D2** (commit `f079003aa`)
  - Comment-only line ends the negation window, with its four negative cases — met; `test_a_line_that_holds_only_html_comments_ends_the_statement_a_negation_counts_in`; order test-first; same failing run as D1.
- **D3** (commit `a96b522a2`, guard `78b645b4e`)
  - A refusal and a concern phrase that wrap inside an alert refuse; the same in a plain quote does not — met; `test_a_statement_that_wraps_inside_an_alert_blocks`; order test-first; same failing run as D1.
  - An acknowledgement inside an alert discharges nothing — met; `test_an_acknowledgement_inside_an_alert_discharges_nothing`; order none (unchanged behaviour, guard). `test_a_statement_that_ends_on_the_first_line_below_an_alert_blocks` is an edge guard, order none.
- **D4** (commit `b11241121`)
  - A handover job whose start cannot be stored does not start, ends `killed`/`handover_void`, both ways the handover stays; a job for the same directory starts after it; the `daemon.log` line — met; `test_only_a_job_of_a_handover_that_stays_does_not_start_when_its_start_cannot_be_stored`, `test_a_job_that_did_not_start_frees_its_directory_and_its_slot`, `test_the_daemon_log_names_the_job_that_did_not_start_and_the_cause`; order test-first; failing run `14d9af635` + tests, job `678f77c3d0464b3281aa280f03bf1704`, log `plan-marshall/python-2026-12-30-003541.log`.
  - A server that starts after a kill finds no job that was built — met; `test_a_server_that_starts_after_a_kill_sends_no_session_to_build_a_job_that_was_built`; order test-first; failing run `14d9af635` + tests, job `b0117c5b9fb5491a95584d162160c6c5`, log `plan-marshall/build-server/python-2026-12-30-010420.log` (answered built by the server AND sent to its session).
  - A normally submitted job still starts — met; the two `control-a-normal-submit-…` cases; order none (unchanged).
- **D5** (commit `9c287c7c7`)
  - Both shutdown cases green with one second more per job — met; `test_no_queued_job_starts_during_the_shutdown` run with a hand-inserted `await asyncio.sleep(1)` in the `jobs` fixture (taken out again); order test-first: in job `678f77c3…` both cases passed with the delay and a copy of the old fixed-wait control failed.
  - The control fails with its message at the bound — met; `test_the_wait_for_the_end_of_the_jobs_fails_with_a_message_at_its_bound`; order none (new helper).
- **Whole `verify` green before the PR was opened** — met: job `3996273cb506442dad51a58ea18f0bd7` on the tree of `78b645b4e`.

Per-head full runs (each a whole `verify`, run on the tree before its commit, committed unchanged): `78b645b4e` job `3996273c…`; `f5cef7dbf` job `38120500ec9a4571b4033345eb9996bc`; `4c760967e` job `d23449f313ed4582847893441657e851`. Earlier heads: module-tests at `a96b522a2` (job `9c52c1f4…`), all bundles at `14d9af635` (job `6072da1f…`), build-server tests at `9c287c7c7` (job `b4726340…`). Heads `848e414b8`, `f079003aa`, `86e36ccdc`, `8558fa52d` had a quality gate but no test run of their own; `02ef764be` had a verify that failed on two of my new tests (job `81339bde…`), fixed in `78b645b4e`.

The main merge the operator asked for mid-run: `origin/main` `78f0c1758` merged as `14d9af635` (clean), quality gate green on it, no new mypy error in the plan's files.

## 2. Personas and skills

- D1–D4: `persona-implementer`; D5: `persona-module-tester` (the spec's `Persona:` lines). Self-review and PR triage: `persona-code-reviewer`.
- Skills as the spec named them: `ref-code-quality`, `python-core`, `pytest-testing`, `plugin-script-architecture` (D1–D4), `plugin-architecture` (D1–D3). `build-server-client` loaded for the bounded wait.
- Surface drift: D4's tests are a new module `test_handover_job_whose_start_is_unstorable.py` in the same test directory; no further module, so no skills added.

## 3. Hypotheses

- D1: a refusal in the last bot reply is passed over when the opening holds a later-edited acknowledgement — confirmed (`runbook_lane.py`, base lines 5431–5485).
- D1: `_opening_answers_an_objection` has one caller and `_COMMENT_TIME_RE` one use — confirmed (base lines 3198, 5431, 5441, 5485).
- D2: the negation window starts at the last sentence mark and knows no line — confirmed (`_acknowledgement_end`, base line 5384).
- D3: an acknowledgement in an alert stays unread once the mark is dropped for refusals and concerns — confirmed by construction (`_leads_up_to_an_acknowledgement`).
- D4: no job of a handover starts between the bind and the end of the handover — confirmed (`marshalld.py` `_serve_bound`).
- D4: the three faults together build a job twice — confirmed by the failing two-server test.
- D4 (Expected Surface): `_build_server_handover.py` and `_build_daemon_fixtures.py` need a change — refuted; neither changed.

## 4. Findings

- **Self-review**: three rounds (the limit). Round 1: 6 should-fix, 11 nits; round 2: 5 nits; round 3: 2 should-fix, 1 nit. All fixed or kept with a reason (kept: `handover_void` line written before the outcome, `_handover_stays` never reset, `void_handover()` inside `_admit_ready`, one alert control with two variables). The round-3 fixes were not re-reviewed by a further self-review round, so the step is `budget-exhausted`; no finding is known open, and CodeRabbit reviewed the later heads.
- **CodeRabbit, review of `78b645b4e`** (6 inline, all Minor, all real, fixed in `f5cef7dbf`): kept results not retried after an unstarted job; a job without a journal record still started; a closing tag inside an attribute value closed the element; a refusal lapsed on a restated concern followed by another bot; `wait-for-comments` cannot see a resolved thread (doc); hard-coded live statuses in a test.
- **CodeRabbit, review of `f5cef7dbf`** (2 inline, Minor, both regressions of my fixes, fixed in `4c760967e`): an opener with a quotation mark in an unquoted value was not read; a concern phrase hidden in an HTML comment kept a refusal.
- **My own find at `4c760967e`**: the new tag pattern could backtrack exponentially on many unquoted values with no tag end; fixed with a lookahead and a timed test before the commit.
- **Gate refusal on the merge head**: `review-gate` answered `thread_concern_remains` for thread `PRRT_kwDOQ3xasM7KUo9y`. The reviewer had written "Confirmed as addressed by @…" under a comment that quotes "The defect still applies"; the gate reads neither that wording as an acknowledgement nor the quotation as a quotation. I asked the reviewer in the thread; its reply opened the gate. **Leftover candidate**: CodeRabbit's "✅ Confirmed as addressed by @user" marker is not a recognised acknowledgement.

## 5. Reviewers

| Reviewer | Result | Head reviewed | History |
|---|---|---|---|
| coderabbit (required, `review_complete_after_handling`) | reviewed | `78b645b4e` (formal review), then `f5cef7dbf` on its own | triggered once at the PR's creation; no re-trigger. Merge head `4c760967e` was not reviewed (its hourly allowance was used; check NEUTRAL); the two reviews on record with every finding handled are the review. 8 threads, all fixed, answered and resolved. |
| sourcery (optional) | refused | none | triggered on `78b645b4e` and on `f5cef7dbf`; both refused: monthly open-source line quota used up until 1 January 2027. Not triggered on `4c760967e`. |

## 6. Operator questions

None asked. Free-text operator message (pasted mid-run): take main in now (#2227), let the running build end, commit D3, merge with the step-7 command, run the build gate on the merged head before D4, fix new mypy errors only in the plan's files, record it. Done as `14d9af635`. At the self-review round limit I did not ask "continue at the limit": nothing was open to continue on (my reading).

## 7. Rule check

- `spec_source: ledger_worktree`, no `spec_differ` marker. `executor-skew: not_applicable` (source checkout, executor 0.1.2360).
- Guard log `.plan/temp/guard.log`: 0 lines name this plan (a count by plan name from the guard log alone, not by session tree).
- Not kept, mine: the Grep tool was unavailable, so file searches ran as single shell `grep` calls (the harness names it the equivalent), some over several files and one recursive; two harness-persisted tool outputs outside the repository root were read (the PR comment listings, both my own calls' output). Head `4c760967e` was not followed by a Sourcery re-trigger. The two review-fix commits carry more than one deliverable in their subject (`(D1-D5)`, `(D1, D2)`).
- Not kept, sub-agents (count as mine): round 1 read its persisted diff output outside the repository root and used two non-plain `grep` calls; round 2 ran one whole-branch `git diff --stat` and one two-path diff; round 3 read lane section 1 only to line 584.
- Two context compactions; the lane text was re-read after each (recorded). One `git worktree remove` was moved to the background by the harness after 120 s and ended with exit 0.
- Test-first was not used for the ten tests written for self-review round 1–2 hardening and for the eight review-fix tests (order none, each with a control); the PR body lists them.

## 8. Build server

- Setup preflight: `ready`. All builds `daemon_longpoll` (about 35 run, plus 4 cancelled; the count is from my progress notes, not from the daemon journal); no fallback, no launch fault, no in-process build.
- Bound expiry: `verify` at `14d9af635` hit the explicit 846 s bound in its test stage; continued with the split form, then with `--timeout 2400`.
- `killed` jobs: four, all cancelled by me while queued because the head had moved or a wider run replaced them (`a8fb5ffa`, `1cd5532b`, `d1fb5cec`, `ceeb1fce`); none of them is a red build.
- Queue waits of 5–31 minutes behind other sessions' builds; a `verify` took 15–20 minutes.
- Runtime stamp: `model` and `effort` are `unknown` (the resolve result could not measure them).

## 9. Residue

- Leftover candidate from section 4: the gate does not read CodeRabbit's "✅ Confirmed as addressed by @user" as an acknowledgement, and reads a concern phrase the reviewer quotes as an example as its own.
- `ci pr wait-for-comments` cannot end on a reply in a resolved thread (`_github_pr.py` reads unresolved threads only); this plan documented it and did not change the provider script.
- `test_a_tag_that_cannot_be_read_to_its_end_may_open_an_element`: a tag the pattern cannot read now counts as an open element, so text such as `a <b c` above a comment-only line keeps the negation window open (the refusing direction).
