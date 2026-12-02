envelope_version=1
sender_type=plan
sender_id=rb-lb-188-relocation-detector-silent-drop
epic=live-blockers
kind=landing
created=2026-12-02T16:31:33Z
revision=1
amended=2026-12-02T16:32:18Z

```landing-facts
schema=landing-facts/1
plan_id=rb-lb-188-relocation-detector-silent-drop
epic=live-blockers
pr=#2087
merge_state=merged
cleanup_owed=false
deliverables_total=5
deliverables_done=5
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

guard: present (3 refusals, all corrected at once — see Rule check)

# PLAN-LB-188 landing — relocation detector reports what it cannot classify

PR #2087, merge commit `3a78f5c217d672389c0bc00240c8060121883902`. Branch, worktree and base-sha tree removed; the main checkout is at the merge commit.

## 1. Deliverables

All 5 met; every Done-when as written. The full per-Done-when table (test name, order, failing run, commit) is in the PR body and in `.plan/temp/rb-lb-188-relocation-detector-silent-drop/progress.md`. Summary:

- **D1 (met)** — `_relocation_candidates` reports `unclassified` with an `unclassified_reason` for `no_row`, `status_unknown`, `archive_unlisted`, `carrier_ambiguous`, `carrier_unreadable`, `keep_marker_unreadable`, `keep_marker_contradictory`; `keep_reason` is empty unless `kept`. Tests: `TestUnclassifiableEntries` (7 cases).
- **D2 (met)** — every list marker opens an entry; a column-0 `>` line always opens its own origin; the pointer and marker match only on a line of their own with only whitespace after the marker bracket. Tests: `TestEntryBoundaries` (5 cases).
- **D3 (met)** — `OSError` names its class; the UTF-8 wording stays for decode only; a closed epic starts no configuration subprocess (`_script_payload` never called); the restore-side rollback is inside a `try` and reports the half state. Tests: `test_an_oserror_reading_epic_md_names_its_class_and_not_utf8`, `test_a_closed_epic_starts_no_configuration_read`, `test_a_raising_spec_rollback_on_restore_is_reported_not_raised`.
- **D4 (met)** — the mixed-entry module reads every case through `compact` with a matched unsplit control; the three helper-only tests replaced; the knob cases read a fixture checkout; `test_a_pointer_wins_over_a_marker` renamed. Mutation evidence: `_disposition` forced to `relocated` → 4 failed / 0 passed (job log `261ec2ecb61e46938e5ffd87262e5fd7`), reverted.
- **D5 (met)** — the knob row in both configuration tables; `analyze.md`'s Output names both archive fields (with `unknown` on a refused scan); the full reason vocabulary published in `cleanup.md` and `SKILL.md` and guarded by a doc-sync test derived from the module constants; history narration removed; the compaction stage states the no-gate rule once and `history.md`'s append-only rule carries `condense`'s torn-generation exception.

Order is `mutation-after` for every test-first clause: the failing output came from running the committed tests against `77b2b6d25` in a detached base worktree (verbatim copies of the committed test modules), plus the by-hand `_disposition` mutation. Base job logs: `25738cdad40a4dcc85812eb027da8fa8`, `4b570576915b411782b851009031bb5e`, `3c4859eb500841a09917f837cb733180`. Five tests added after that base run extend clauses already evidenced there and were not re-run against `77b2b6d25` (stated in the PR body).

Per-head tests: detector 47 → 50, report 13 → 14, mixed 4, size-flag 17, archive-plan 59, all green at their commits; `verify` 34875 (`aaa9243ad`) → 34877 (`a98475f0c`) → 34879 (`e31ff251a`) → 34892 (merge head `e9bc43f42`).

## 2. Personas and skills

- persona-implementer for D1/D2/D3; persona-module-tester for D4; persona-documenter for D5 (the spec's declarations, honoured).
- Domain skills as the spec named them: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-architecture (D1–D3); plan-marshall:ref-code-quality, pm-dev-python:pytest-testing (D4); plus pm-documents:ref-documentation (D5).
- Skills added for surface drift: none — every changed path was inside the spec's Expected Surface plus `plan-orchestrator/SKILL.md`, `workflow/orchestrate.md` and `manage-config/standards/data-model.md` (the documents that publish the same contracts; the review required them, and the drift is recorded here).

## 3. Hypotheses

- "the subprocess `resume-summary` starts carries `timeout=120`" — **confirmed**, `orchestrator.py:5356` (`subprocess.run(..., timeout=120)`).
- "the test named 'a marker wins over a pointer' asserts that the pointer wins" — **confirmed**, and the test is renamed `test_a_pointer_wins_over_a_marker`.
- "the restore-side conflict rollback of `archive-plan` is outside any `try`" — **confirmed** (base `orchestrator.py:3177-3190`); now inside one.
- "`orchestration-model.md` states both that a relocation needs operator confirmation and that it needs none, and states append-only without the torn-generation exception" — **confirmed**; the no-gate rule is stated once and the exception is cross-referenced.
- Every OBSERVED claim was re-read at its cited line and held.

## 4. Findings

Self-review (3 rounds, persona-code-reviewer sub-agent, read-only):

- Round 1: 7 should-fix (population/count wording; `keep_marker_unreadable` on a readable contradictory marker; `no_row` over an unlisted archive; the cross-project citation; `SKILL.md`'s stale row schema; the closed-epic threshold contract; the anchored pointer narrowing the invariant) + 6 nits → fixed in `5259c966b`/`e117cfdcf`; nits fixed or recorded.
- Round 2: 2 new should-fix (analyze.md vs cleanup.md cross-project remedy; `orchestrate.md` Step 2 closed-epic reading) + 2 coverage gaps (population pin; `archive_unlisted` for a present archive with an unreadable row) → fixed in `fe424a3be`.
- Round 3: **NOTHING OPEN** (nits only). Its five substance nits (carrier exclusion, archive scope, readable-vs-unreadable status, own-line marker, restore contract) were applied as `a98475f0c` without another round — the lane's three-round limit was reached and none of them contradicted a Done-when.

CodeRabbit review of `a98475f0c` (merge risk low, no blocking finding): 7 threads / 9 findings.

- Fixed in `e31ff251a`: marker must end its line (a Markdown link label is not a marker); both causes of `carrier_ambiguous` documented; an `absent` archive is a complete read (only `unlistable` or an unreadable row qualifies the zero); `unknown` archive fields on a refused scan; a doc-sync test derives the reason vocabulary from the module constants.
- Declined with a stated reason and resolved: (a) "do not discard unresolved carrier evidence" — a single read carrier is a true answer, so `candidate`/`unclassified` there would withhold it; `carrier_ambiguous`/`carrier_unreadable` answer only when no carrier was read. (b) "include marker failures in the population count" — the sentence names a row the detector could not PLACE; a marker failure qualifies and IS counted, which is exactly what the docs say.

CI: all required checks green at every head; the only red runs were the local, intentional ones above.

## 5. Reviewers

- **coderabbit** (required, quota-limited, review-complete-after-handling): first trigger refused on quota at 2026-12-02T00:22Z ("next included review available in 18 minutes"); re-triggered at 02:27Z after the 90-minute policy wait (not at the bot's 18-minute notice); review delivered 02:37Z on `a98475f0c` (formal COMMENTED review + the `final_review_risk_coverage` marker naming that commit). Every finding handled; no re-trigger posted for the later heads, per the `review_complete_after_handling` exemption.
- **sourcery** (optional): refused on a 7-day budget (another review in 3d15h); not retried, and it does not gate the merge.

## 6. Operator questions

None asked — no blocker, no rule bend, no reviewer that could not be obtained.

## 7. Rule check

- **Guard: present.** `.plan/temp/guard.log` holds 3 refusals for this run's session (`ses_dcc796a9dffevWrmYYWN7Fp6L1`): R1 at 21:37:43Z (`grep … | head`), R7 at 21:38:44Z (an edit addressed to the main checkout instead of the worktree), R2 at 22:02:26Z (`cp` of a test file into the base tree). Each was corrected on the next call by the sanctioned means (file tools, worktree path, Write). No rule was bent to work around them.
- Read-class shell file operations issued by the run: `wc -l` three times (test modules, two workflow docs, the guard log) — these were count queries; file CONTENT was only ever read with the read/grep tools. No `cat`, `ls`, `find`, `head`, `sed`, `git grep`, and no `python3 -c`.
- Builds: every build was routed — `mechanism: daemon_longpoll` on each `[BUILD-SERVER]` line; **0** in-process, **0** `degraded` fallbacks, **0** launch-fault retries, **0** killed jobs, **0** timeouts. One build waited ~14 minutes in the queue behind a sibling plan (`queued_seconds: 846`) — the gate serializes on the machine-global slot, nothing was skipped.
- `spec_source: ledger_worktree`, `spec_differ` absent on both resolves — the read copy and the main checkout's copy agreed.
- `executor-skew: not_applicable` (source checkout; executor 0.1.2216) — recorded, never treated as a match.
- Base evidence: one detached tree at `77b2b6d25`, owner marker written, three verbatim test modules run there, tree restored to its tracked state with file tools and removed with `git worktree remove` (no force); `cleanup_owed=false`.
- Staged by name, never `git add -A`; no stash, restore, checkout-of-path, rebase or force-push. The main checkout was moved only by `switch-and-pull`.
- Model/effort: single model (`deepseek-v4.1-flash/high`) for the whole run; no switch, so no operator message.

## 8. Build server

Setup preflight `ready` (registered, version 1). All builds routed to the daemon and waited in-call: mechanism `daemon_longpoll`, no in-process fallback. The failures (2 argument-shape errors, 2 formatting-only gate runs that were green on re-run, 3 red test runs while iterating, 3 intentionally red base-tree runs, 1 deliberately mutated run, 1 red review-fix run, 1 base-run re-execution) were read from their logs, never blind-retried; the two red base-evidence runs and the mutated run are the evidence, not defects.

## 9. Residue

- The landing check reports `complete: false` on ONE key: `total_tokens`. The harness exposed no token total for the run, so the fence carries `unknown` rather than a guess, and the orchestrator's check reads that sentinel as a gap by design. Everything else in the fence is supplied.
- Two nits recorded and deliberately not acted on: a column-0 prose blockquote in an examined section opens its own entry (documented in `_narrative_entries`; no live instance — the epic's two pointers are preceded by blank lines and were already separate entries at base); and `_unclassified_reason` re-derives a predicate `_disposition` also evaluates (they agree today; a future change to the contradiction rule must touch both).
- A cross-project plan id quoted in an entry (`PLAN-V2-224` at `epic.md:217`) now reads `no_row`. `cleanup.md` names it as a citation to leave in place; the epic's own `relocation_unclassified_count` will read `1` on the next `analyze`/`cleanup` until the ledger is next reviewed. Reported rather than hidden, per ADR-019.
