envelope_version=1
sender_type=plan
sender_id=rb-lb-185-epic-md-compaction-detector
epic=live-blockers
kind=landing
created=2026-12-01T15:11:10Z

```landing-facts
schema=landing-facts/1
plan_id=rb-lb-185-epic-md-compaction-detector
epic=live-blockers
pr=#2081
merge_state=merged
cleanup_owed=false
deliverables_total=4
deliverables_done=4
total_tokens=unknown
harness=opencode
model=deepseek-v4.1-flash/high
effort=high
plugin_version=0.1
executor_version=0.1.2216
steps=setup:done,implement:done,build-gate:done,self-review:clear,pr:done,reviews:done,merge:done
unresolved_review_threads=0
review_body_findings_total=0
review_body_findings_handled=0
sonar_open_new_issues=n/a
step.sonar-roundtrip.open_issue_rules=n/a
```

guard: present on this harness (opencode), and its log carries one line for this run.

## Deliverables

Four deliverables, all fully met. Every Done-when was driven test-first: the test was written and run against the unmodified source before the change, and the failing output is recorded under `.plan/temp/rb-lb-185-epic-md-compaction-detector/`.

**D1 — relocation-candidate detector in `compact`** (`5a58d9e01`, surface doc `7b5c3360f`).
- "on a ledger holding one settled landing record the detector lists it as `candidate`" — met; `test_a_settled_landing_record_is_a_candidate`; order test-first; failing run `0f2a77e9` (`d1-red.txt`, 20 `KeyError`s on the fields the unmodified source never emits).
- "after the record is relocated with its pointer it reports it `relocated` and `compact` stays green" — met; `test_a_relocated_record_reports_relocated_and_compact_stays_green`; order test-first; failing run `0f2a77e9`.
- "an entry carrying a keep marker reports `kept` with its reason" — met; `test_a_keep_marker_reports_kept_with_its_reason` (parametrized over all three reasons); order test-first; failing run `0f2a77e9`.
- "each is red against the unmodified source and green after" — met; order test-first; the module's 31 cases were red at `0f2a77e9` and green at `5a58d9e01` (`d1-red.txt`).
- The `kept` marker's encoding was the outline's decision: `[keep: {reason} — {why}]` in the entry, with the reason from the closed vocabulary, stated in `workflow/cleanup.md` Step 8 and `orchestration-model.md` § Ledger-Compaction Stage, and pinned by a doc test.

**D2 — `cleanup` report** (`88f865a4d`, field completions `4f3cb9421`, `851534511`).
- "the `cleanup` Output block and Step 8 name the new fields" — met; `test_the_output_block_names_every_relocation_field`, `test_step_8_carries_the_detector_output`; order test-first; failing run `5a58d9e01` (`d2-red.txt`, 3 doc assertions).
- "a run with zero relocated and zero candidates reports `examined` with a non-zero population" — met; `test_a_zero_candidate_run_reports_examined_with_a_non_zero_population`; order test-first; failing run `5a58d9e01`.
- "a run that could not read `epic.md` reports `not_examined`" — met; `test_a_run_that_could_not_read_epic_md_reports_not_examined`; order test-first; failing run `5a58d9e01`.

**D3 — triggers** (`83c63291d`).
- "with `epic.md` above the knob, `status`, `next` and `resume-summary` each report the flag and name `cleanup`" — met, with the evidence form stated: `resume-summary` is code, pinned by `test_above_the_knob_flags_cleanup_and_names_the_remedy`; `status` and `next` compose their reports from that payload, so their half is pinned by document structure — `test_orchestrate_documents_the_flag_in_both_verbs_output_blocks` slices each verb's own `toon` fence and `test_orchestrate_instructs_both_verbs_to_carry_the_flag` checks Step 2 — not by executing an agent. Order test-first; failing run `88f865a4d` (`d3-red.txt`, 12 errors).
- "below it they report none" — met; `test_below_the_knob_reports_none`; order test-first; failing run `88f865a4d`.
- "`analyze.md` Step 4 names the read" — met; `test_analyze_step_4_names_the_relocation_read`; order test-first; failing run `88f865a4d`.
- "the knob is documented where the other `orchestrator` knobs are" — met; `test_the_knob_is_documented_where_the_orchestrator_knobs_are`; order test-first; failing run `88f865a4d`.
- "each is red against the unmodified source and green after" — met; order test-first, plus a reverted-branch run for the `set` coercion (`' 90000 ' == 90000`), both in `d3-red.txt`.
- The default was the outline's decision: `80000`, pinned as a LOWER-HALF property over the report's two published measurements (69,499 compacted / 108,721 uncompacted) so an epic that has grown past a compaction with the next pass deferred still trips it.

**D4 — mixed entries** (`64cdb589c`).
- "a fixture entry holding both a settled landing narrative and an owed-outside fact ends as one register row plus a pointer with the full original text present in `history.md` and the register" — met; `test_the_two_fragments_are_the_whole_entry_body` (the fixture's two fragments ARE the whole entry body, so nothing can hide), `test_each_half_lands_in_exactly_one_destination`, `test_the_owed_fact_is_exactly_one_register_row`, `test_the_origin_keeps_a_pointer_and_none_of_the_original_text`; order test-first; failing run `83c63291d` (`d4-red.txt`, 4 assertions).
- "the detector reports it `relocated`" — met; `test_the_split_entry_reads_relocated_and_compact_stays_green`; order test-first; failing run `83c63291d`.
- "`compact` stays green" — met; same test, both invariants `ok`.

Per-head test runs: `0f2a77e9` (D1 red), `5a58d9e01` (D1 green, 25 cases), `88f865a4d` (D2), `83c63291d` (D3, 1485 cases in the `test_orchestrator` sweep; 665 in `defaults`), `64cdb589c` (D4), `3b6ed7fc4` (whole-tree `module-tests`, 872 s), `b30ca387b` (whole-tree `module-tests`, 872 s), `cfc5a4cc0`/`5bf7b85c0`/`851534511` (targeted sweeps, plus CI `verify / verify` green on the head).

## Personas and skills

- Persona applied: `persona-implementer` for every deliverable (the spec's own `Persona:` line), with `persona-code-reviewer` for both self-review rounds and for triaging every review comment.
- Domain skills per deliverable, as declared: `plan-marshall:ref-code-quality`, `pm-dev-python:python-core`, `pm-dev-python:pytest-testing`, `pm-plugin-development:plugin-architecture` — all loaded before the first deliverable and applied across the four.
- `skills added: manage-config's own scalar-knob surface (SKILL.md, standards/data-model.md, standards/api-reference.md, scripts/_cmd_orchestrator.py) and extension-api/standards/marshal-json-reference.md plus plan-marshall/standards/effort-roles.md, reason: the knob lives on that surface and its `set` verb, and its enumeration is restated in those documents — leaving them stale would be contract drift the change itself introduced.` No skill was dropped.

## Hypotheses

- "`compact` verifies pointer reachability only and reports no candidate, keep reason or size" — CONFIRMED at `orchestrator.py` `_compact_stage` (the report carried `view_written`, `invariants[]`, `abstained[]` only).
- "The entry shape is uniform enough to parse by script" — CONFIRMED against `.plan/orchestrator/live-blockers/epic.md` `## Open Defects` / `## Watches`: column-0 bold-lead bullets, nested notes indented two spaces, plan ids in prose.
- "The `orchestrator` configuration block is the right home for the size knob" — CONFIRMED at `_config_defaults.py` `DEFAULT_ORCHESTRATOR` / `ORCHESTRATOR_KNOWN_KEYS` and the `orchestrator get/set --field` scalar seam.
- The spec's "sizes `corpus epics` enumerates" — REFUTED: `orchestrator corpus epics` emits roots, counts and slug lists and no sizes at all. The default was derived from the report's two published measurements instead, and the substitution is stated in the code comment, the standard and this landing.
- The one-pass figures (13 relocated / 36 left / 7 kept) — not re-measured here; they are the reporter's and the spec says so.

## Findings

Self-review round 1 (4 major, 7 minor, 3 info). Fixed: the 90000 default left this repository's own deferred `live-blockers` epic (87,390 bytes) unflagged — 80000 now, pinned by the lower-half property; `analyze.md` keyed on `epic_md_compaction_flag`, which `compact` never emits; D4's "no text is lost" test echoed its own fixture writes and was replaced by a partition test over ONE original entry; five enumerations of the orchestrator scalars still said four. Also: the carrier check became terminator-guarded, `relocation_population[]` reached the analyze Output fence, the unlistable-archive / `not_found` / `invalid_slug` cases were added, and the knob smoke test was renamed to what it can actually catch. Declined with reason: treating a bold-lead PARAGRAPH as an entry would count each section's intro prose as an entry.

Self-review round 2 verified those fixes and found four residuals, all closed: the `get_default_config` comment still listed four knobs; the 87,390 live snapshot was copied into source, standard and test (replaced by the lower-half property over the two published figures, which a live file's growth cannot falsify); `cleanup.md` claimed every relocation heading carries a plan id; D4's fragments did not cover the entry's bold lead (the two fragments ARE the whole body now, with a non-vacuity guard).

CodeRabbit posted 10 actionable findings across three rounds; all ten are fixed and every thread carries a reply naming the commit:
- `25ed0ee0f`: carrier-only entry kept for `live_plan_not_carrying` → `unclassified`; a blank line now defers its entry boundary so a column-0 pointer opens its own entry; `analyze.md` gained `relocation_scan_reason`; the `next` doc test slices its own fence.
- `5bf7b85c0`: a level-one heading ends the examined section; an indented marker under a blank line stays with its entry; an undecodable `epic.md` is refused as `epic_unreadable`; `relocation_unclassified_count` exists so an unclassified-only scan is not a clean zero; the `live_plan_not_carrying` wording names the prose case.
- `4f3cb9421`, `851534511`: the unclassified count reached Step 8 as well as the fence (CI caught this one — my local filter never matched that module); the archive state and the archived unreadable-row count reached the report, so a zero the archive could not complete is qualified.

Sourcery refused on SIZE (the diff is over its 150,000-character limit); it is the optional bot, and this is not a quota wait.

## Reviewers

- `coderabbit` (required): reviewed `b30ca387b`, `3850a8a6b`, `4f3cb9421` and `851534511`; 10 findings, all fixed and all threads resolved. `review_complete_after_handling` holds: its `3850a8a6b` and `4f3cb9421` summaries carry the `final_review_risk_coverage` marker naming that commit with `kind=reviewed`, and every finding is handled, so the review stands for the later heads and no re-trigger was posted. One trigger comment was posted at PR open; no escalated trigger and no quota wait were needed.
- `sourcery` (optional): refused on diff size; not gating.

## Operator questions

None asked. Every decision the spec deferred to the outline (the keep-marker encoding, the knob's default, the register's home) was settled here and recorded above and in the documents. No free-text operator messages were received during the run.

## Rule check

`guard: present` on this harness, and `.plan/temp/guard.log` carries exactly one line for this run's session tree (`ses_dcf881690ffeYHoMsFn5R3h11R`, and none for the self-review leaf): an R7 refusal at 07:34:55Z on my FIRST edit, which targeted `marketplace/.../orchestrator.py` in the MAIN checkout. The guard refused it, I re-issued the same edit against the worktree, and every later repository edit went there. That refusal is the only guard line for this run.

Beyond the guard's own record, counted by the run's own actions: `wc -c` on two `epic.md` files and `wc -l` on the guard log (size measurements taken before the detector existed, to choose the knob's default and to size the audit read) and one `printenv OPENCODE_SESSION_ID`, used to attribute guard lines to this session tree. Everything else used the sanctioned routes: every script through `python3 .plan/execute-script.py`, every build through the resolved `build` map, every CI action through `plan-marshall:tools-integration-ci:ci`, every file read/search through the file tools, and `git worktree remove` (no force) for the cleanup step.

Restarts: none. Killed sub-agents: none. The self-review leaf was dispatched once and re-prompted once in the same session; it re-read the diff each round and re-ran nothing.

Spec read: `spec_source: ledger_worktree` (the shared ledger worktree's copy), with no `spec_differ` marker — the main checkout's copy did not disagree.

`executor-skew`: `not_applicable` — a source checkout, where the executor maps the checkout's own scripts, so the lane text cannot name a verb those scripts lack. Recorded and not asked about.

## Build server

Setup preflight: `ready`. Every build used the default routing and was submitted (`mechanism: daemon_longpoll`), no `in_process_fallback` and no degraded result. Two launch-fault retries: none. One bound expiry: the routed `verify` returned `timeout` with `timeout_used_seconds: 1260`, `timeout_source: explicit`; the gate continued with the split form (`quality-gate` then `module-tests`), and every later `module-tests` run passed an explicit higher `--timeout` so the daemon floor could not cut it. One `killed` job: none.

## Residue

- Sourcery's size refusal means this PR's diff never received the optional bot's review.
- `analyze.md`'s Step 4 read calls `compact`, which regenerates `queue-view.md`; over a current view it writes nothing, and the document says so, but the verb is not read-only in the strict sense.
- `resume-summary` now spawns one `manage-config orchestrator get` subprocess per call (and therefore per `status` / `next` / `analyze`), degrading to `unknown` when the executor or config is absent. Accepted so the seeded default keeps one home.
- The keep reason `live_plan_not_carrying` is reachable only for an entry whose own plan ids are terminal and which names a live successor in prose; naming the successor as a plan id makes the entry non-terminal instead. Stated in both documents.
- `relocation_candidates[]` reports entries that qualify; an entry that names a live plan not yet carrying it is outside the population by the spec's own definition and is not counted anywhere.
