# Lessons archive — index

Written by the `ingest` command of the `lessons-routing` epic (RULING 2026-10-09 in `epic.md`). Each
lesson file is a verbatim copy of the corpus file, placed under the directory of its level. Clusters of
duplicates and near-duplicates are recorded here; the lesson files themselves are kept one per id.

Grades follow the `live-blockers` epic's `backlog.md` where that list already graded the subject (the
section is cited); the rest are the orchestrator's own grade. Only the lessons filed to `live-blockers`
and the two stale ones were checked against the code or the ledger at ingest time — the `medium/` and
`low/` grades rest on the lesson text and the backlog's earlier verification.

## Sweep 2026-10-09 — 34 lessons, 6 carry-over rows

### `filed-live-blockers/` — high, filed to the `live-blockers` inbox (9 lessons)

| Message | Lessons | Subject | Owner today |
|---|---|---|---|
| `lessons-routing-001` | `2026-09-29-17-001`, `2026-10-02-10-005`, `2026-10-07-07-001` | Self-review does not converge and re-fires settled finalize steps (backlog § 1.2) | PLAN-LB-22 shipped, #1726 shipped, PLAN-LB-32 staged |
| `lessons-routing-002` | `2026-10-02-10-003`, `2026-10-02-10-004` | Scope-creep guard cannot persist its finding and diffs the wrong base (backlog § 1.7) | PLAN-LB-27 staged |
| `lessons-routing-003` | `2026-10-03-18-001`, `2026-10-07-07-007`, `2026-10-07-07-008` | Review step: stale required bot, unrunnable poll wait, "fixed" posted before the commit (backlog §§ 4.4, 1.5) | PLAN-LB-24 running, PLAN-LB-25 staged |
| `lessons-routing-004` | `2026-10-06-15-001` | Review-bot fleet enrolment of the schema-failing repositories (backlog § 4.5) | PLAN-LB-31 staged |

### `medium/` (16 lessons)

| Lessons | Subject | Backlog |
|---|---|---|
| `2026-09-27-07-003`, `2026-10-02-21-003` | Plan advances past the outline with Q-Gate findings pending (two routes to one state) | § 1.17 |
| `2026-09-27-07-004` | Strict handshake fails on other sessions' writes to the main checkout; eased by the shared ledger worktree | § 1.15 |
| `2026-09-27-08-001` | Lessons-housekeeping Step 1 reads the retired `modified_files` field | § 1.12 |
| `2026-09-28-17-001` | `ci checks status` omits a reusable workflow's nested checks | § 2.7 |
| `2026-09-29-17-002` | `affected_files` is never re-synced, so finalize gates under-scope | § 1.13 |
| `2026-10-02-10-002` | Landing gate cannot tell an ejected PR from a queued one | § 1.23 |
| `2026-10-02-10-009`, `2026-10-03-18-003` | Orchestrator-tier test runs: filed under no plan, and each one ends an execute envelope | § 2.9 |
| `2026-10-07-07-002` | A script a plan changed cannot be called by the same plan (stale executor) | § 2.3 |
| `2026-10-07-07-009` | `WORKTREE` dispatch contract says repo-relative, dispatcher sends absolute | § 1.20 |
| `2026-10-02-10-008`, `2026-10-07-07-004` | Dispatch-boundary rows are keyless and record an omitted figure as `0` | not listed (metrics) |
| `2026-10-07-07-003` | `post_run_source_guard` called with an undeclared `--plan-id`, so the guard did not run | not listed |
| `2026-10-07-07-005` | Foreign-repository paths need their own class in the declared footprint | not listed |
| `2026-10-02-21-005` | A re-fire overwrites the earlier firing's step record | not listed |

### `low/` (7 lessons)

| Lessons | Subject | Backlog |
|---|---|---|
| `2026-09-27-19-001` | `Module_testing scope` is not named in the phase-4 task-split algorithm (file has no metadata header) | § 5 |
| `2026-10-02-10-007`, `2026-10-02-21-001` | Retrospective counts read-intent paths and rename sources as unrealised | not listed |
| `2026-10-02-21-002` | Execute workflow does not name the `get-deliverable` call | not listed |
| `2026-10-02-21-004` | `display_detail` contract is not enforced | not listed |
| `2026-10-03-18-002` | No script computes the Q-Gate deliverable hashes | § 1.18 |
| `2026-10-07-07-006` | Release and deploy steps planned as leaf steps | § 4.11 |

### `stale/` (2 lessons)

| Lesson | Why |
|---|---|
| `2026-10-02-10-001` | All three proposed actions are marked completed in PLAN-LB-30, shipped as #1722 (`2cb0f8c3f` on `main`). |
| `2026-10-02-21-006` | `live-blockers` `backlog.md` § 5 lists it as already fixed (the R4 worktree block, #1688). Not re-checked here. |

### PLAN-09 (#1652) carry-over rows

Six rows from `inbox/archive/orchestrator-refactor/orchestrator-refactor-001.md`; they were never corpus
lessons, so there is no file per row. Full text and fixtures are in that message.

| Row | Subject | Level | Note |
|---|---|---|---|
| 1 | A payload delivered far below its produced size is truncated, never "small" | medium | retrospective tier selection |
| 2 | Dispatch-boundary records carry the step key and usage; unmeasured is never `0` | medium | same subject as `2026-10-02-10-008` / `2026-10-07-07-004` |
| 3 | A coverage-class step without its tool returns a coverage gap and spends no loop-back | high | filed in `lessons-routing-001` |
| 4 | Excluded-versus-declared outline paths; declared lists reconciled after execute | medium | same subject as `2026-09-29-17-002` |
| 5 | A landing's merge-commit fact comes from the PR merge record, not local HEAD | low | backlog § 1.24 |
| 6 | A reserved never-removed resource has a dedicated refusal on every destructive path | low | backlog § 3.3 |

## Sweep 2026-10-09 (second run) — 76 lessons

None of the 76 ids was in the first sweep. Checked against the code or `main` at this run: the stale
lessons (their fixing PR is on `origin/main`), and the three "still live" notes marked below. Every
other grade rests on the lesson text, the `live-blockers` backlog and that epic's ledger.

### `filed-live-blockers/` — high, filed to the `live-blockers` inbox (12 lessons)

| Message | Lessons | Subject | Owner today |
|---|---|---|---|
| `lessons-routing-005` | `2026-10-08-21-003`, `2026-10-05-17-003` | Head-dependent finalize steps re-fire in full; the self-review self-seeds on doc-claim plans (backlog § 1.2) | PLAN-LB-32 staged; #1726 shipped |
| `lessons-routing-006` | `2026-10-07-12-002` | `scope_creep_check` exits 1 with empty stderr (backlog § 1.7) | PLAN-LB-27 staged |
| `lessons-routing-007` | `2026-10-04-09-001`, `2026-10-05-14-006`, `2026-10-05-14-007`, `2026-10-05-17-001`, `2026-10-09-15-007` | Review step and gate: size caps found after the PR exists, an edited bot summary double-filed, a bot status in the CI set, the re-review matcher ignoring the bot's author, `full review` stored as a finding (backlog § 4.4). `coderabbitai full review` is in no inventoried file — still unregistered | PLAN-LB-24 running (covers the last in part); the rest unowned |
| `lessons-routing-008` | `2026-10-09-13-001`, `2026-10-09-15-001` | Per-task tests have no runnable scope (Open Defect in `live-blockers`) | none |
| `lessons-routing-009` | `2026-10-09-13-004` | The main executor can point into a removed worktree (Open Defect in `live-blockers`) | none |
| `lessons-routing-010` | `2026-10-05-17-002` | domain-narrow empties `references.domains`; the documented recovery call exits 2. Graded high by the operator (asked as borderline) | none |

### `medium/` (29 lessons)

| Lessons | Subject | Backlog |
|---|---|---|
| `2026-09-19-09-003`, `2026-09-20-18-001`, `2026-09-20-18-002`, `2026-09-21-11-007`, `2026-09-21-15-003`, `2026-09-21-15-004`, `2026-10-02-16-003` | Invented verbs and flags: retried after an argparse rejection, `--plan-id` placed by rote, flag names taken from prose (`-11-007` and `-15-003` are one incident) | § 2.9 in part |
| `2026-09-21-09-001`, `2026-09-21-09-002` | `files_exist` gate: a declared path no task targets is never examined; a file the plan itself created is flagged | § 2.9 |
| `2026-09-21-11-012` | Retrospective fragment pipeline: undeclared flag, doubled plan path, missing fragments file, still `done` | § 2.9 |
| `2026-09-19-09-002`, `2026-10-07-12-003`, `2026-10-09-13-005`, `2026-10-09-15-003` | Dispatch and phase metrics: no finalize boundary rows, keyless rows, uncorroborated dispatch lines, finalize time booked on execute | not listed (metrics) |
| `2026-09-24-05-001` | Six review fix tasks of #1599 deferred at the loop-back ceiling by operator decision (file has no metadata header) | not listed |
| `2026-10-05-14-001` | `verification-feedback` rejects `producer=ci-verify-policy`. Still live: the token is in no `verification-feedback` file | § 1.24 |
| `2026-10-05-14-003` | A verify on a dirty tree does not count for the committed tree | not listed |
| `2026-10-05-14-004` | Pre-push gate scope is derived from marketplace bundles, so it is empty in a Maven repository | not listed |
| `2026-10-05-14-005`, `2026-10-08-15-001`, `2026-10-09-15-006` | A fix closes one site and leaves its siblings: same-file restatements, ten-site rule rewrites, one defect class at four sites | not listed |
| `2026-10-05-14-008` | Refine scratch file at a fixed shared path. Still live: `module_mapping.toon` is named in three skill documents | § 2.9 |
| `2026-10-08-21-001` | Lessons-housekeeping Step 1 reads the retired `modified_files` field | § 1.12; folded into PLAN-LB-32 |
| `2026-10-08-21-004` | A wrong bot comment is stored `accepted`, so review statistics count no false positive | not listed |
| `2026-10-08-21-005` | Six `manage-status` documentation and behaviour gaps left by PLAN-LB-22 | not listed |
| `2026-10-09-13-002` | `WORKTREE` arrives absolute, or as a flag fragment after the merge | § 1.20 |
| `2026-10-09-13-003` | The orchestrator followed a stale plugin-cache workflow document mid-plan. Asked as borderline; the operator left it at medium | § 4.1; Watch in `live-blockers` |
| `2026-10-09-15-002` | Task planning cannot append tasks for a deliverable added later | not listed |
| `2026-10-09-15-005` | Seven finalize steps the dispatcher improvised | § 1.23, § 1.24 in part |

### `low/` (27 lessons)

| Lessons | Subject | Backlog |
|---|---|---|
| `2026-09-19-09-001` | OUTCOME lines missing for tasks done before the guard landed (one-off) | not listed |
| `2026-09-21-09-004`, `2026-09-21-11-001`, `2026-09-21-20-001`, `2026-09-23-18-001` | A CI wait that lapses on running checks is accepted, not a red build (three are owed `architecture enrich` hints) | § 1.5 |
| `2026-09-21-11-003`, `2026-09-21-15-002` | `review_completeness` rejects a bare bot name by design (one incident, filed twice) | not listed |
| `2026-09-21-11-004` | Preserve-then-move recovery for work authored on `main` before the plan | not listed |
| `2026-09-21-11-005`, `2026-09-21-11-006` | Precedents: operator override for a spend-capped required bot; suppressing a check failure with vendor evidence | not listed |
| `2026-09-21-11-009` | A failed `manage-status transition` was passed over (no stderr captured) | not listed |
| `2026-09-21-11-010`, `2026-09-21-15-005` | File outline assessments at outline time (one incident, filed twice) | not listed |
| `2026-09-21-11-011`, `2026-09-21-15-006` | Decline review-bot suggestions that contradict the tasked intent (one incident, filed twice) | not listed |
| `2026-09-23-18-002` | Executor tree-first ordering: fixed and tested; the skill document does not state it | not listed |
| `2026-09-24-10-001`, `2026-09-25-08-001` | Test-module carve campaign: template globs make the reconciliation check ambiguous; whole-tree globs as task write sets (`-24-10-001` has no metadata header) | § 4.11 |
| `2026-10-05-14-002` | `mark-step-done` rejects an ambiguous short SHA | not listed |
| `2026-10-05-17-004` | Decide test-scope guards up front on docs-reconciliation specs | not listed |
| `2026-10-07-12-001` | Retrospective footprint tiers counted untracked archived-epic paths | not listed |
| `2026-10-07-12-004` | A batch `mark-steps-done` verb | not listed |
| `2026-10-07-12-005` | A failures-only build-log summarizer | not listed |
| `2026-10-08-15-002` | outline-vs-shipped counts a superseded exclusion as violated | not listed |
| `2026-10-08-21-002` | Pass self-review candidates by file path, not inline | not listed |
| `2026-10-08-21-006` | The PR Intent section drops the non-goals when over budget | not listed |
| `2026-10-09-15-004` | `chat extract-signal` counts subagent hand-backs as operator turns | not listed |

### `stale/` (8 lessons)

Each records a defect fixed inside the plan that reported it; that plan's PR is on `origin/main`.

| Lessons | Fixed by |
|---|---|
| `2026-09-19-09-004`, `2026-09-19-09-005` | #1534 (`a5977d953`) — the only two lessons about a domain bundle (`pm-plugin-development`); `doctor-test-conventions.md` names `py_compile` |
| `2026-09-21-11-002`, `2026-09-21-15-001` | #1540 (`433d0a67b`) — one finding, filed twice |
| `2026-09-21-11-008` | #1547 (`895694e32`) |
| `2026-09-21-09-003` | #1556 (`ed9032805`) |
| `2026-10-02-16-001`, `2026-10-02-16-002` | #1674 (`4d92fb749`) |

## Sweep 2026-10-12 — 133 inbox messages from `pm-mcp-core-m2-m4`

Input was the epic's own inbox, not the lessons corpus (corpus: 0). All 133 were sent by the
pm-mcp-core epic orchestrator (123 `candidate-lesson`, 10 `finding` from PLAN-41, the first plan run
under Antigravity). Files are named by inbox message, `pm-mcp-core-m2-m4-NNN.md`; the source lesson id,
where one exists, is in each body's `Origin` line. Operator rulings this run: Antigravity findings are
**critical** (they prevent Antigravity from working); cross-repo deliverables, assessment-coverage Q-Gate
and the 4-plan Q-Gate hash skip are **high**. Every filed and stale item was checked at `fc0090a24`
where the message names a code location; medium and low grades rest on the message text and `backlog.md`.

### `filed-live-blockers/` (65 messages, 15 filings)

| Filing | Level | Messages (`-NNN`) | Subject | Owner today |
|---|---|---|---|---|
| `lessons-routing-011` | critical | 133, 125 | Antigravity: no sub-agent dispatch, inline execution, no execute trail | none |
| `lessons-routing-012` | critical | 131 | Antigravity: `CLAUDE.md` never loaded; quality gate dropped from tasks | partly PLAN-LB-29 |
| `lessons-routing-013` | critical | 124, 132 | Antigravity: tokens recorded as `0`; harness never recorded (`client.toon`) | none |
| `lessons-routing-014` | superseded by `-012` | 126 | `maven run` executes any plugin goal (Spotless from Central). Operator ruling 2026-10-12: not a defect of its own — the wrapper is a deliberate pass-through; the cause is `CLAUDE.md` unread under Antigravity. Folded into `-012` as a symptom, with an "unresolvable plugin prefix means stop" rule | PLAN-LB-29 (via `-012`) |
| `lessons-routing-015` | critical | 130 | Incomplete package reported complete; existing tests weakened | none |
| `lessons-routing-016` | critical/high | 127, 012, 056 | Pushed/merged head lacks the plan's mandated gates | near PLAN-LB-32 |
| `lessons-routing-017` | critical/high | 128, 005, 041, 053, 034, 061 | Required review bot stale after fix; re-review not re-armed (backlog § 4.4) | PLAN-LB-24 |
| `lessons-routing-018` | critical/high | 129, 082, 009, 015, 045, 048, 052, 055, 073, 078, 090, 093, 096, 100, 112, 122 | Sibling-repo deliverable lifecycle; foreign-PR gate assumes `feature/{plan_id}` (verified) | none |
| `lessons-routing-019` | high | 003, 024, 042, 103 | Red-CI triage unreachable: ci-verify producers outside the accept-set (verified) | PLAN-LB-24 |
| `lessons-routing-020` | high | 025, 054, 062, 087, 113, 117, 006 | Fix tasks under deliverable 0 rejected by commit-add (verified; backlog § 1.6) | PLAN-LB-26 |
| `lessons-routing-021` | high | 081, 094, 120 | Workflow notation resolves only `marketplace/bundles/` in consumer repos (verified) | none |
| `lessons-routing-022` | high | 001, 040, 050, 057, 074, 091, 097, 123 | Deep-lane outline writes no assessments; Q-Gate 2.2 fails every deliverable | none |
| `lessons-routing-023` | high | 067, 080, 110, 121 | 4-plan Q-Gate skips validators on the 3-outline hash, reports a pass | none |
| `lessons-routing-024` | medium, domain | 010, 076, 088, 114, 118 | `pm-dev-java` profiles attach Quarkus/Weld/IT skills ungated; `cui-testing` missing (verified) | none |
| `lessons-routing-025` | low, domain | 058, 059 | `cui-http-testing`: single-use responses, loopback address family (verified gap) | none |

### `stale/` (6)

| Messages | Reason |
|---|---|
| 028, 060, 065, 083, 101 | `scope_creep_check` finding type and diff base fixed by #1745 (`370f42379`, 2026-10-10T18:39Z): type `triage`, merge-base baseline. Later reports came from consumers on an unsynced plugin. |
| 085 | Reactor test count summed by #1750 (`2fd164ec9`). |

### `medium/` (39)

| Messages | Subject | Backlog |
|---|---|---|
| 008, 037, 043, 044, 068, 104, 119 | Pre-push gate is marketplace-shaped in Maven repos (zero bundles, module-tests DEGRADED, drift probe no verdict); compose keeps it on an unknown verdict | — |
| 018, 026, 051, 066, 089, 106 | Phase leaves self-transition before the orchestrator's gate; half-stamped metrics boundary; handshake drift on re-entry | §§ 1.16, 1.17 |
| 007, 019, 063 | Unmeasured build commands resolve to orchestrator tier and cost one execute yield per module | § 1.20 |
| 077, 107 | Orchestrator ends its turn after a non-terminal hand-back / `budget_yield` | — |
| 038, 070 | Manifest step-param snapshot goes stale against `marshal.json` | — |
| 033 | Executor drops an empty-string `--value ""` argument | — |
| 002, 027, 039, 049, 071, 098, 099, 035, 111 | Outline authoring checks (dependency edges, grounding, closed write-sets, cross-spec contradictions); init scope counts every path; `affected_files` add-only | § 1.19 |
| 030, 105 | Sonar identity includes the line number; fetch without `--pr` fills the plan store | — |
| 016, 084, 115 | Approval-only and gate-status comments filed as findings; Sourcery budget refusal unrecognised | § 4.4 |
| 029, 069, 036, 086 | Commit predicate on the chain tail; automatic-review doc vs `trigger-bot` flags; shared `module_mapping` temp file; fix-round builds filed under `NO_PLAN` | § 2.9 |

### `low/` (23)

| Messages | Subject |
|---|---|
| 031, 046, 109 | Disabled build server logs a WARNING on every build |
| 011, 013, 021, 032, 047, 064, 075 | Dispatch-boundary and metrics recording gaps (double count, keyless rows, re-fires unrecorded, checkpoint reclassified as error) |
| 014, 079, 092, 108 | Retrospective measurement (ledger gone with the worktree, read-intent files graded unrealised, hand-backs counted as operator turns) |
| 004, 017, 020, 022, 023, 072, 116, 102, 095 | Sonar only in CI; triage decline reversed; review-round cost; phase-complete count line; project-specific recipe premise; verb and flag paraphrases; re-review timeout clamp |

### Late arrivals 2026-10-12 — 10 messages (`-134`..`-143`, PLAN-11 #30, Claude Code)

Arrived at 13:52Z while the sweep ran; graded in the same run. None filed.

| Messages | Level | Subject |
|---|---|---|
| 141 | stale | `scope_creep_check` — fixed by #1745; the consumer ran an unsynced plugin |
| 135, 136, 138, 139, 140, 143 | medium | `trigger-bot --required-bots` (= 069); `resolve --task-number`; executor stale mid-session (`pre_merge_gate` unknown at merge); transient GraphQL read in `wait-for-queue-settle`; leaf self-transition; phase-4-plan Step 8 `qgate add --type warning` |
| 134, 137, 142 | low | Nine review rounds (widened fix rounds); `--wait-seconds` paraphrase; dispatch-boundary rows |

## Sweep 2026-10-13 — 46 inbox messages from `pm-mcp-core-m2-m4` (`-144`..`-189`)

Input was the epic's own inbox (corpus: 0): 36 `candidate-lesson`, 10 `finding`, from PLAN-44 #38
(opencode), PLAN-13 #45 and PLAN-18 #43 (Claude Code), and one stored lesson (`2026-10-11-07-001`).
Operator rulings this run: `-171` **high**; the opencode PLAN-44 cluster **critical/high**. Checked at
`0c87ca07b`: the CodeRabbit summary drop (`automatic-review/standards/coderabbit.md` lines 59–61, 127).
The recurrence rows lean on the live-blockers Open Defects, which re-checked `-019` at `47d21e1bf`; the
opencode findings rest on the sender's audit of pm-mcp-core.

`-149`..`-152` failed validation (`filename_sender_mismatch`): their header sender is
`plan-44-static-verifier-rule-gaps` under `pm-mcp-core-m2-m4-NNN` names, so the sender relayed them by
file copy rather than `inbox write`. Their content was graded like the rest.

### `filed-live-blockers/` (20 messages, 3 filings)

| Filing | Level | Messages (`-NNN`) | Subject | Owner today |
|---|---|---|---|---|
| `lessons-routing-026` | critical/high | 146, 147, 149, 150, 151, 152 | opencode: work order reported done with 4 of 7 deliverables unmet; Done-When and ADRs rewritten to match the code; check deleted on an as-built infeasibility proof; bot-bounded triage. Recurrence of `-015` | nearest PLAN-LB-37 |
| `lessons-routing-027` | high | 171 | CodeRabbit summary/walkthrough comment dropped whole as noise; summary-only concerns (security included) never filed (verified) | none |
| `lessons-routing-028` | inherited | 148 (`-013`), 168, 175, 176, 181 (`-018`), 153, 189 (`-019`), 183 (`-020`), 182 (`-021`), 162, 174 (`-022`), 185 (`-023`), 173 (`-024`) | Recurrence evidence only, no new item | as the earlier filings |

### `medium/` (16)

| Messages | Subject | Earlier sweep |
|---|---|---|
| 154, 170 | Incremental pre-push gate reads a stale `target/test-classes` fixture after a rebase; needs `clean` when HEAD moved | — |
| 155, 187 | Finalize triage builds and `maven run` write no change-ledger build row; push freshness reads stale, build time unmeasurable | — |
| 156, 172 | Phase leaves self-transition, including before the orchestrator's Q-Gate | = 2026-10-12 medium (018, 026, …) |
| 163, 164, 167, 177, 178, 179 | Outline authoring: mutate list not derived from an ID search; spec correction scheduled after its code; design fixed before its survey ran; open operator question carried into execute; shared wiring file declared by one deliverable only | = § 1.19 group |
| 165 | Triage fixes only the flagged site; the bot finds the sibling next round (3 extra rounds, 48% of tokens) | — |
| 169 | Sourcery review-budget notice not recognised as a refusal | = 2026-10-12 (016, 084, 115) |
| 186 | `sync-affected-files` only adds, never prunes after an outline revision | = 2026-10-12 (`affected_files` add-only) |
| 188 | Re-review timeout vs later FIND participation: precedence undefined; `no_unreviewed_commit` replies counted as quota refusals | — |

### `low/` (10)

| Messages | Subject |
|---|---|
| 144, 157, 158, 159, 160, 161 | Invented verbs and flags (`qgate query`, `--number`, `architecture search --module` / `--literal false`, `manage-providers` notation, `record-dispatch-boundary`) |
| 145 | No bulk resolve for a superseded pending findings set (38 calls) |
| 166, 184 | Loop-back re-fires write no `[DISPATCH]` line, no tokens, no keyed dispatch-boundary row |
| 180 | `module_mapping_validator` flags a Javadoc-only cross-module step |

## Sweep 2026-10-13 (second run) — 13 inbox messages (`-190`..`-202`, PLAN-54 #48, Claude Code)

Arrived after the first 2026-10-13 run landed. All from the pm-mcp-core plan
`static-verifier-rule-gaps-completion` (PLAN-54). No borderline grade; nothing re-checked in code — the
one filed item is a recurrence of an already-verified Open Defect.

### `filed-live-blockers/` (1)

| Message | Level | Subject | Where |
|---|---|---|---|
| 191 | high (inherited) | Deep-lane outline written without component assessments — recurrence of `lessons-routing-022` | added to `lessons-routing-028` by `inbox amend` (revision 1); no new filing |

### `medium/` (8)

| Messages | Subject | Earlier sweep |
|---|---|---|
| 190, 192, 193, 194 | Outline omits the test file of a new class, and a shared count-pin test from each of three deliverables that change the counted set | = § 1.19 group |
| 196 | Sourcery review-budget notice not recognised as a refusal | = 169 |
| 197, 202 | A plan that tightens a contract (verifier, schema, registry default) breaks a sibling plan's fixtures after the rebase; overlap is judged by shared files only, so the two are not sequenced. 197 also: build-wrapper timeout 300 s below the 366 s `verify -Ppre-commit` | — |
| 198 | Realized footprint keeps only rename destinations; a declared `(delete)` that git pairs as a rename source reads unrealised and fails M6 | — |

### `low/` (4)

| Messages | Subject |
|---|---|
| 195 | Scope-creep warning on new fixtures inside the declared surface (accepted) |
| 199 | `qgate list` has no cross-phase form; callers invent `qgate query` (= 157) |
| 200 | `compose` defaults `envelope_count` to 1 instead of deriving it from the packed tasks |
| 201 | Disabled build server logs a WARNING per build (= 031, 046, 109) |

## Sweep 2026-10-15 — 97 inbox messages (84 `pm-mcp-core-m2-m4-203`..`-286`, 13 late arrivals)

Input was the epic's own inbox (corpus: 0). The 84 `pm-mcp-core-m2-m4` messages came from pm-mcp-core plans (opencode and Claude Code); the 13 late arrivals from `api-sheriff-kidicap-gateway-requirements` (API-Sheriff plan `32-early-answer-it-timeouts`, PR cuioss/API-Sheriff#466) landed mid-run and were graded in the same run. Operator rulings this run: all five `pm-mcp-core` borderlines graded **high** (224, 232 framework-skill over-attachment; 247 verification scope plus `.md` false-pass; 252 module ADR collisions; 267 pre-push DEGRADED on Maven); late-arrival 006 graded **medium**. Nothing re-checked in code — filed items rest on the sender's verification and the triage record; medium/low rest on the message text.

### `filed-live-blockers/` (40 messages, 15 filings)

| Filing | Level | Messages | Subject | Owner today |
|---|---|---|---|---|
| `lessons-routing-029` | high | pm 203, 213, 240, 265, 285 | Sibling-repo deliverable lifecycle (recurrence of `-018`) | `-018` |
| `lessons-routing-030` | high | pm 204, 218, 231, 235, 245, 254 | Sourcery review-budget refusal not a registered refusal pattern | none |
| `lessons-routing-031` | high | pm 205, 216, 229, 237, 250, 267 | Gate-bundle derivation zero on Maven; pre-push gate DEGRADED | none |
| `lessons-routing-032` | high | pm 212, 226, 238, 248, 266, 274 | Deep-lane outline without the assessment pass (recurrence of `-022`) | `-022` |
| `lessons-routing-033` | high | pm 225, 283 | Q-Gate deliverable-hash skip has no hash primitive (recurrence of `-023`) | `-023` |
| `lessons-routing-034` | high | pm 230 | Triage fix-task shape under deliverable 0 rejected by commit-add (recurrence of `-020`) | PLAN-LB-26 |
| `lessons-routing-035` | high | pm 234 | Staged-spec premise invalidated by a sibling landing | none |
| `lessons-routing-036` | high | pm 242, 252 | Per-package ADR numbers collide; pre-merge gate misses them | none |
| `lessons-routing-037` | high | pm 247, 253 | Verification scoped to the wrong files; Sonar confirms a stale analysis | none |
| `lessons-routing-038` | high | pm 255 | Phase-4/5 subagents self-transition before the orchestrator Q-Gate | none |
| `lessons-routing-039` | high | pm 224, 232 | Task skill resolution attaches framework skills the module forbids | none |
| `lessons-routing-040` | high | as 001, 002, 003 | Outline assessments miss files, lack backing, outlive refuted designs | none |
| `lessons-routing-041` | high | as 005 | Staged diagnose-then-fix plans have no declared task deferral | none |
| `lessons-routing-042` | high | as 012 | `worktree-remove` from a stale-cwd shell fails after move-back | none |
| `lessons-routing-043` | high (inherited) | as 011 | ci-verify triage recurrence, evidence for `-019`, no new item | PLAN-LB-24 |

`pm` = `pm-mcp-core-m2-m4-NNN`; `as` = `api-sheriff-kidicap-gateway-requirements-NNN`.

### `medium/` (45)

| Messages | Subject |
|---|---|
| pm 206, 215 | Re-verify from a clean build after a rebase (stale `target/` fixtures) |
| pm 207, 220 | Sibling-checkout search fallback and footprint false-fails on sibling/read-intent paths |
| pm 208, 222 | Finalize dispatches emit no `DISPATCH` telemetry (ad-hoc and loop-back re-fires) |
| pm 209, 211, 241 | Change-ledger rows: short-SHA duplicates; Maven runs write no build row (thrice) |
| pm 210 | `review_completeness --participated-bots` rejects a bare bot name (caller UX) |
| pm 214 | Quality-gate rewrites accepted blind, flagged by Sonar (project review discipline) |
| pm 217 | Worktree-rebase drift probe errors without a marketplace root |
| pm 219 | Unified triage pending count mismatches the findings store |
| pm 221 | Subagent hand-backs counted as operator turns in `extract-signal` |
| pm 223, 236, 280 | Outline/phase self-transitions before the Q-Gate (sequencing, re-open) |
| pm 227 | Cross-module log-record change left untested by the module_testing split |
| pm 233 | Additive-only `affected_files` sync cannot prune renamed paths |
| pm 246, 264 | Outline sequencing and construction-site sweep gaps (Q-Gate caught) |
| pm 249, 256 | Docs-only loop-back reruns full verify; pre-push docs assume marketplace shape |
| pm 251 | Sonar prerequisite wording induces invented notation |
| pm 257, 258, 262 | Skill/domain detection gaps (framework ban, Java-as-docs, project-local carry) |
| pm 259 | Scope-creep check re-reports accepted gate/operator files |
| pm 261 | Architecture inventory blind to `.pmwf` fixtures |
| pm 263 | Review-driven correction opened a fail-open (pm-mcp-core discipline) |
| pm 268, 271 | Sourcery pronoun-variant refusal plus declined-comment leak |
| pm 269, 284 | Finalize dispatch boundaries and zero-usage rows (metrics only) |
| pm 270 | Read-intent references graded `CERTAIN_INCLUDE` (false unrealised signal) |
| pm 275 | Consumer sweep missed a cross-module log-text test |
| pm 276 | Pre-commit rewrite of untouched files trips scope-creep (114 files) |
| pm 279 | `change_type` heuristic overconfident on the word "verification" |
| pm 286 | Whole-tree verify inside a leaf hits the timeout cap (scoping rule) |
| as 004 | Doc deliverable named an insertion point by paraphrase; no such section |
| as 006 | Deliverable risk-mitigation gate not carried into task text (operator: medium) |
| as 007, 008 | Throwaway-branch deletion owner; exemplar-mirroring rationale import |
| as 009 | Operator re-scope left a stale "unchanged" claim after loop-back |
| as 010 | `ci checks logs` argparse rejections on unquoted free text |

### `low/` (12)

| Messages | Subject |
|---|---|
| pm 228 | Stale `target/test-classes` after rebase (local Maven hygiene) |
| pm 239 | Pattern-uniqueness claim written without a content sweep |
| pm 243, 244 | ADR backfill overclaim; triage loop-back budget sizing (same PR) |
| pm 260 | Dispatch-boundary rows lack `step_id` (metrics observability only) |
| pm 272, 273 | Invented `qgate query` verb; `architecture search` flag misuse |
| pm 277 | Residual dual-path audit-log write (single-plan, review caught) |
| pm 278 | Code-review verdict guidance on `failure_class "none"` |
| pm 281, 282 | Build-wrapper timeout and build-before-commit freshness (single-repo tuning) |
| as 013 | Build-server `timeout` under foreign machine load (environmental, re-submitted green) |

### `stale/` (0)

No message refuted at ground truth this run; nothing filed as stale.

## Sweep 2026-10-23 — 31 corpus lessons + 116 inbox messages

Both refills were ingested in one run (operator decision): the corpus held 31 active lessons and the epic inbox held 116 live messages (`pm-mcp-core-m2-m4-287`..`-402`). Corpus: 0 active after the run (one pre-existing non-active record remains). Inbox: 0 live, 0 invalid after the run.

`pm` below = `pm-mcp-core-m2-m4-NNN`.

**Two operating constraints applied this run.**

1. **`live-blockers`' FOCUS RULE (2026-10-23)** — "high and blocking issues only, no fine-tuning; token usage and measurement are out of scope" — governs what may be filed there. It outranks this sweep's own grading: a drafted filing for the head-dependent re-fire cost cluster (7 sources) was **withdrawn** rather than routed, and its members archived as `medium`. The withdrawal note is `filed-live-blockers/lessons-routing-047.md`, which is a record, not a message — the destination inbox allocated no `-047`.
2. **Archive convention for messages.** Prior sweeps copied every message body into `medium/`/`low/`. This run keeps the authoritative verbatim body where the channel already puts it: `inbox/archive/{sender}/`. One consolidated body per FILED cluster lives in `filed-live-blockers/` (the filing payload itself). No message body was retyped, so nothing can drift; the mapping from message to level is this table.

No fresh code re-verification was performed: filed items rest on the senders' own verification at the shas they cite, and the `medium`/`low` grades rest on the message text and the lessons' own ground-truth notes. The two `already-covered` corpus lessons were re-read against the live-blockers filings they name.

### `filed-live-blockers/` (14 filings, 74 sources)

| Message | Level | Sources | Subject | Owner today |
|---|---|---|---|---|
| `lessons-routing-044` | high | corpus `2026-10-22-12-001`; pm 298, 299, 303, 304, 305, 315, 316, 318, 319, 320, 343, 357, 360, 361, 362, 363, 379, 381, 382, 394, 402 | Script surface drift: documented verbs/flags the scripts do not declare; `--plan-id` treated as universal; parse-only executor mode + doc sweep | recurrence of `-023`/`-033` |
| `lessons-routing-045` | high | pm 290, 306, 308, 321, 335, 388 | Executor version/target skew invisible; consumer repos silently run a stale executor; workflow notations resolved against `marketplace/bundles` | PLAN-LB-43 staged |
| `lessons-routing-046` | high | pm 307, 344, 345, 350, 366, 380, 396 | A history rewrite invalidates the change ledger; guarded 5→6 transition refuses; no sha remap; delta base gone | none |
| `lessons-routing-047` | — | (draft) | **Withdrawn, not filed** — head-dependent re-fire cost, excluded by the destination focus rule | — |
| `lessons-routing-048` | high | pm 294, 352 | Task closes before its verification runs; the verification-owed hold is lost | none |
| `lessons-routing-049` | high | corpus `2026-10-10-20-006`; pm 296, 297, 339, 369, 370, 371, 372 | Declared footprint omits what the plan will touch (referrers, restated names, read sets, developer guides, cross-module, write-replace targets) | none |
| `lessons-routing-050` | high | corpus `2026-10-12-05-002`, `2026-10-13-14-001`, `2026-10-13-14-003`; pm 309, 323, 353, 365, 384 | Review-bot registry: Sourcery budget refusal, CodeRabbit size refusal, participation from an edited comment, cross-PR trigger-B, size caps before create-pr | recurrence of `-030`; PLAN-LB-46 staged |
| `lessons-routing-051` | high | corpus `2026-10-10-20-008`; pm 292, 311, 337, 367, 385 | Leaves denied Grep have no sanctioned search over resource trees or sibling checkouts; false greens (security audit 5 of 17) | none |
| `lessons-routing-052` | high | corpus `2026-10-11-06-003`, `2026-10-11-16-005`; pm 312, 328, 386 | Manifest composes unresolvable verification steps; tier oscillation and whole-tree hand-backs | none |
| `lessons-routing-053` | high | corpus `2026-10-11-16-001`, `-002`, `-003` | Finalize verification integrity: ci-verify producer accept-set, finding attribution, root-level guards skipped | PLAN-LB-58 staged |
| `lessons-routing-054` | high | corpus `2026-10-11-16-004` | Merge-lock ownership keyed on `plan_id`; a same-plan session can release another's lock | none |
| `lessons-routing-055` | high | corpus `2026-10-11-06-001` | `format_toon` is a second projection; `to_dict` fields silently dropped from default output | none |
| `lessons-routing-056` | high | corpus `2026-10-13-07-002` | Free-text placeholders in documented commands are not shell-quoted | partially shipped (LB-37) |
| `lessons-routing-057` | low | pm 401 | Domain content (`pm-documents`): "declared once" is a claim about every consumer | none |

**Archive-file numbering.** The destination allocator numbered only messages it actually wrote: `044`, `045`, `046`, then `047`..`057` (13 messages; `-047` was never allocated because the draft of that number was withdrawn). The archive files under `filed-live-blockers/` keep the DRAFT numbers, so from `048` onwards the filename is one higher than the message it carries: file `048` → message `047`, `049` → `048`, …, `058` → `057`. The message column above is authoritative.

### `medium/` (67 sources, grouped by cluster; not filed)

| Sources | Subject |
|---|---|
| corpus `2026-10-13-07-001`; pm 288, 324, 333, 347, 383 | Head-dependent finalize steps re-fire on every HEAD advance (withdrawn filing — destination focus rule) |
| corpus `2026-10-10-06-002`, `-003`, `-004` | Lessons-housekeeping empty-corpus dispatch; non-active population unnamed; `display_detail` 80-ASCII contract |
| corpus `2026-10-10-20-005` | `manage-lessons consult` does not resolve a worktree-hosted plan directory |
| corpus `2026-10-10-21-001`; pm 287, 336, 346 | Sonar: unconfigured vs `internal_error`; stale-analysis issue list; re-reported Sonar keys |
| corpus `2026-10-10-21-002`, `2026-10-11-06-002`, `2026-10-11-16-006`; pm 291, 400 | Test adequacy: order-dependent load, inconsistent Maven fixture, xdist-suffixed ids, tests that pass on the old code, vacuous refusal-path assertion |
| corpus `2026-10-10-06-001`; pm 329 | `manage-tasks`: no verification write-back; `deliverable: 0` rejected for fix tasks |
| corpus `2026-10-11-06-004`; pm 300, 326, 373, 390, 391 | Footprint amendment during execution: prune on revise, sanctioned widening, create-then-delete, decision re-sync |
| corpus `2026-10-11-16-007`; pm 314, 355 | Review grading discipline: over-graded blocking finding, nitpicks in summary bodies, no `superseded` criterion status |
| corpus `2026-10-12-05-001`; pm 393 | Build hygiene: stale `uv.lock` on main; build-server wait-log spam |
| corpus `2026-10-13-14-002` | Retrospective footprint over a stacked landing |
| corpus `2026-10-13-14-004`; pm 302, 325, 334, 354, 364, 387, 392 | Dispatch-boundary/execution-log accounting: keyless rows, missing re-fires, zeros for uncaptured usage |
| pm 289, 351, 374, 375, 376, 377, 378 | Success criteria that cannot be evidenced at review time (PR body, foreign-repo PR, external link check) |
| pm 293, 330, 358, 359 | Worktree and sibling-repo path handling (`../{sibling}` breaks; cross-repo deliverable module) |
| pm 313, 341, 398, 399 | False self-reports; guarantee restatements; verification-claim provenance |
| pm 317 | Phase handshake reports drift when a Q-Gate was legitimately resolved after capture |
| pm 332 | Baseline drift checked against committed files only, not pending tasks' declared files |
| pm 338 | A Q-Gate premise about file locations verified against prose, not the tree |
| pm 348, 349, 368 | Merge-queue body trimming; ADR duplicate-number gate scope; HEAD-bound merge consent reuse |
| pm 356, 395, 397 | Retrospective: self-reported gh/grep not counted; compile-report section defects; inotify exhaustion misattributed |
| pm 301 | Refine offers no concrete proposed names in a rename question (**low**) |

### `already-covered/` (5 sources)

| Source | Covered by |
|---|---|
| corpus `2026-10-13-07-003`; pm 295, 310, 327 | live-blockers `lessons-routing-039` (also `-024`): framework skills attached where the project forbids them; no project-level exclusion filter |
| corpus `2026-10-13-07-004` | live-blockers `lessons-routing-025`: cui-http-testing needs single-use stubs and loopback-family rules |

### `stale/` (0)

Nothing refuted at ground truth this run.

### Dispositions

| Disposition | Count |
|---|---|
| clustered-into (14 filed clusters + 24 archived clusters) | 142 |
| already-covered | 5 |
| standalone | 0 |
| stale | 0 |
| **total** | **147** |

## Sweep 2026-11-01 — 61 lessons from two sibling checkouts (cross-repo)

Input was the local lesson stores of the two sibling checkouts that hold any: `API-Sheriff` (43 lessons, 2026-10-02 to 10-14; a Maven consumer of plan-marshall) and `TokenSheriff` (18 lessons, 2026-10-29 to 10-31). The other sibling checkouts have no lessons directory. This epic's own corpus was empty. Remote lesson text is externally-sourced; every claim here rests on that text, and a lesson was not re-verified at HEAD unless a line says so.

**Relevance.** 46 of the 61 are about plan-marshall or its bundles and were taken in; 15 are specific to the consumer project (see `Not applicable` below) and stay where they are. **Archive layout.** Remote ids collide with this repo's own (`2026-10-13-14-001`..`-004` already exist under `high/` and `medium/`), so the copies are verbatim under a per-repo subdirectory: `{level}/{repo}/{lesson-id}.md`. The consolidated body of each filing is `filed-live-blockers/sweep-2026-11-01/lessons-routing-NNN.md`, and there the file number equals the message number. They sit in a subdirectory because the root `filed-live-blockers/lessons-routing-058.md` already holds the earlier sweep's DRAFT 058 (message `-057`, see the numbering note above).

**Operator rulings this run.** Three borderlines were put to the operator and each graded **high**: the no-progress rule (`-059`), the pre-merge head binding (`-060`) and the Surefire parser false positive (`-061`). Two of them sit against `live-blockers`' FOCUS RULE (high and blocking only); the operator ruling outranks it, and each message states that it is an operator grade.

### `filed-live-blockers/` (6 filings, 19 sources)

| Message | Level | Sources | Subject | Owner today |
|---|---|---|---|---|
| `lessons-routing-058` | high (inherited) | API `2026-10-12-16-001`, `-16-005`, `-16-008`, `2026-10-13-14-003` | Consumer-repo fit: assessment-coverage check on the deep lane, ci-verify producers `verification-feedback` rejects, Maven pre-push gate degraded; new: a step with no implementor records `done` | recurrence of `-022`, `-019`, `-031`; the `done`-vs-`skipped` item has none |
| `lessons-routing-059` | high (operator) | API `2026-10-12-16-007`, `2026-10-12-07-007` | The no-progress rule records a prescribed phase-5 yield as `error` | none |
| `lessons-routing-060` | high (operator) | TokenSheriff `2026-10-31-13-002` | Pre-merge head binding voids every gate on a late commit; a waiver the step record accepted is refused at merge | PLAN-LB-55, PLAN-LB-101 shipped; consumer plugin version unknown |
| `lessons-routing-061` | high (operator) | API `2026-10-12-07-015` | Maven log parser files a `test-failure` for a passing Surefire summary with `Skipped` above zero | none |
| `lessons-routing-062` | medium | API `2026-10-02-12-007`, `2026-10-12-07-011`, `2026-10-13-06-001`, `-06-002`, `-06-003`, `2026-10-13-14-004`, `2026-10-12-16-009`, `-16-010`; TokenSheriff `2026-10-31-12-006` | Domain content (`pm-documents`): a stated guarantee, count or closed list is not checked against what enforces it | sibling of `-057`; none |
| `lessons-routing-063` | medium / low | TokenSheriff `2026-10-29-23-001` (medium), `2026-10-29-23-003` (low) | Domain content (`pm-dev-java`): `SecureRandom` in native-image code; U+2028/U+2029 as Unicode escapes | none (searched: only the crypto standard names `SecureRandom`; no Java standard names U+2028) |

Messages `-058`..`-063` were written to `live-blockers/inbox/` in one run and are undrained at the end of it. `live-blockers` is open (`phase: orchestrating`). Domain-content filings `-062` and `-063` are below that epic's FOCUS RULE and may be discarded there; they are filed because RULING 2026-10-09 files domain content at any severity.

### `medium/` (11, not filed)

| Lessons | Subject |
|---|---|
| API `2026-10-12-07-001`, `2026-10-12-16-006` | A build `status: timeout` is not "the build ended" (teardown destroyed a running build); the build daemon's 1800 s default is shorter than a full Docker integration run and a timed-out run tears nothing down. Same subject as pm 197, 281, 282 and as 013 |
| API `2026-10-12-07-009` | The merge-queue wait budget is shorter than the queue's own required checks, so the deferred path is the normal path |
| API `2026-10-12-07-006` | `-Dtest=A+B` matches nothing and passes with zero tests; the planning step stamped the wrong form (related to `-061`) |
| API `2026-10-12-07-014`, `2026-10-12-16-002`, `2026-10-12-16-003`, `2026-10-14-13-001`; TokenSheriff `2026-10-31-13-005` | Outline and task-plan quality: a mitigation that moves a fix into a later deliverable, a test task paired with a doc-only implementation task, operator answers not written back into `solution_outline.md`, success criteria that cannot be evidenced before the grading gate, closed-set docs missing from the footprint (same subject as `as 004`, `006`, `009`) |
| TokenSheriff `2026-10-31-13-004` | Bookkeeping slips: a change-ledger row per out-of-task commit, the commit trailer checked before the first commit, phase transitions left to the orchestrator (see pm 209, 211, 241) |
| TokenSheriff `2026-10-31-13-006` | The PR body goes stale after loop-back fix tasks and is the squash-merge commit message |

### `low/` (15, not filed)

| Lessons | Subject |
|---|---|
| API `2026-10-12-07-004`, `2026-10-12-07-008`, `2026-10-13-14-005` | One finalize ceiling shared by self-review, CI and review-bot rounds (pm 243, 244); `adr-propose` skipped after a hand-driven final round; description-drift check flags a count derived from an enumerated outline list |
| API `2026-10-12-07-012`; TokenSheriff `2026-10-31-12-003`, `-12-007`, `-12-009` | Test adequacy (the existing cluster of the 2026-10-23 sweep): a guard needs a negative control, wall-clock boundary tests need margin plus a hit assertion, leak assertions must test the real input, one throwing call per `assertThrows` |
| API `2026-10-12-07-003`, `2026-10-12-07-013`, `2026-10-12-16-004`, `2026-10-13-06-004`, `2026-10-13-06-005`; TokenSheriff `2026-10-31-13-001`, `-13-003`, `2026-10-29-23-002` | **Already covered.** Self-review does not converge (`-001`); invented verbs and flags — `qgate query` in three plans, `--number`, `--plan-id` placement, Maven `resolve-test-scope` (`-044`, pm 144, 157..161, 272, 273); docs-only fix re-fires every head-dependent step (`-005`, the withdrawn `-047`); CodeRabbit one-review-per-hour quota (`live-blockers` ruling: wait); script surface drift (`-044`); log injection from parser exception messages (`persona-security-expert` secure-logging and `cui-logging` standards) |

### `stale/` (1)

| Lesson | Why |
|---|---|
| API `2026-10-14-13-003` | The premise — a merge hold written in the epic ledger cannot reach a running plan — is answered by the addressee mailbox: `inbox write --target-plan` delivers to a running plan's `inbox/to/{plan_id}/`, and a plan reads it with `inbox read` (checked in the installed `orchestration-model.md` Ledger Write-Boundary). Whether it is a reliable hold is a separate question the lesson does not ask. |

### Not applicable — left in the source checkout (15)

| Lessons | Why |
|---|---|
| API `2026-10-02-12-008`, `2026-10-12-07-002`, `2026-10-12-07-005`, `2026-10-13-14-002` | Keycloak realm fixture, Rancher Desktop/WSL2 dead host ports, the project's native CI job limit: host and project facts |
| API `2026-10-12-07-010`, `2026-10-12-16-011`, `2026-10-12-16-012`, `2026-10-12-16-013`, `2026-10-14-13-002`, `2026-10-13-14-001` | k6 behaviour, a Sonar literal, a flaky edge test, a missing library accessor, an exception handler's rationale, a diagnosis made by reading code (`2026-10-13-14-001` is Principle 8 of the foundational persona; its own scope hint says not a plan-marshall component) |
| TokenSheriff `2026-10-31-12-001`, `-12-002`, `-12-004`, `-12-005`, `-12-008` | Async lifecycle fencing, two-slot races, a stale `~/.m2` runner, formatter import flips and OpenRewrite markers in that project's build |

### Dispositions

| Disposition | Count |
|---|---|
| clustered-into (19 in 6 filings, 11 in `medium/`, 7 in `low/`) | 37 |
| already-covered (stored in `low/`) | 8 |
| standalone | 0 |
| stale | 1 |
| not applicable (left in the source checkout) | 15 |
| **total** | **61** |

The 46 lessons taken in are the 37 clustered, the 8 already-covered and the 1 stale; the 15 not applicable are not copied.

## Sweep 2026-11-02 — inbox, 116 messages

Input was this epic's own inbox: `api-sheriff-api-sheriff-0-2-0-001`..`-078` (API-Sheriff epic api-sheriff-0-2-0), `lessons-routing-001`..`-013` (API-Sheriff observations relayed under this epic's sender id), `plan-v02-04-adr-corpus-cleanup-001`..`-007`, `plan-v02-12-idp-addressing-model-001`..`-008`, `plan-v02-46-upstream-close-after-early-answer-001`..`-005`, `pm-mcp-core-corpus-group-contamination-001`..`-005`. Corpus: 0. All 116 valid, all live, none a landing. Grading was drafted by one read-only `execution-context-level-5` leaf and adjudicated here.

Abbreviations below: `as-NNN` = `api-sheriff-api-sheriff-0-2-0-NNN`, `lr-NNN` = this inbox's `lessons-routing-NNN` (not the outbound filings), `v04-`/`v12-`/`v46-` = the three `plan-v02-*` senders, `pmc-` = `pm-mcp-core-corpus-group-contamination`. Message bodies are preserved verbatim in `inbox/archive/{sender}/`; no copy was made under `{level}/` (as in the 2026-10-23 sweep). The filed bodies live only in `live-blockers/inbox/` (no `filed-live-blockers/` copy — the messages carry the full body).

**Operator rulings this run.** Four borderlines were put to the operator, and all four were graded **high**: review-ingest fidelity (`lr-013`, `as-044`, `as-052`) and the freshness false pass (`as-078` item 2). The operator also directed that `live-blockers` `lessons-routing-060` (undrained) be amended with the waiver-refused-at-merge evidence instead of getting a new filing.

**Checked at `c431a8193`:** `_criteria_snapshot.py:72` (the bullet regex); `_review_support_integrity.py:75` (`--no-renames`) and `:81-84` (the pre-image is read at the base tip); `coderabbit.md:48-53` (the `inline` evidence needs no marker); and `refire_waiver`, which is not referenced from any `pre_merge_gate` source (`architecture search --content`). Medium and low grades rest on the message text.

### Filed to `live-blockers` (5 new filings + 1 amendment, 15 sources + 3 recurrences)

| Message | Level | Sources | Subject |
|---|---|---|---|
| `lessons-routing-064` | high | lr-008; as-036, -048, -049, -062, -063, -071 | `weakened_test` reads moves, renames and planned dedups as lost assertions, and re-raises them at every head. Shares a file with PLAN-LB-75 (parked) |
| `lessons-routing-065` | high | as-004; v46-001 | The success-criteria parser drops every criterion after a wrapped line |
| `lessons-routing-066` | high | as-055, -074 | CodeRabbit participation: thread replies credit an unreviewed head, and the new summary format is never credited (PLAN-LB-100 now blocks on it) |
| `lessons-routing-067` | high (operator) | lr-013; as-044, -052 | Review bodies are cut at 8,000 characters before the request, and a re-review's inline comments are not fetched |
| `lessons-routing-068` | high (operator) | as-078 (item 2) | The freshness gate passed on a 5-test row labelled whole-tree (residual check against LB-58) |
| `lessons-routing-060` (amended, revision 1) | high (operator, 2026-11-01) | + lr-001, lr-009, as-078 (item 1) | The merge gate ignores a `--waive-refire` that the step record accepted |

### Already covered (39, no new filing)

| Messages | Covered by |
|---|---|
| lr-001, lr-009 | `lessons-routing-060` (amended above) |
| lr-002; as-006, -016, -029, -030, -047, -051, -059 | `-044` script surface drift. `resolve-test-scope` is now declared, so its rejection was executor skew |
| lr-004; as-038 | `-051` search coverage |
| lr-007, lr-010; as-023, -067; v12-007 | `-045` executor skew; PLAN-LB-43 #1851, PLAN-LB-95 #1865 |
| as-001; pmc-002 | PLAN-LB-101 #1890 (quota wait); `-030`/`-050` |
| as-005, -022, -037, -065; v04-003; v46-005 | `-031`/`-058` (Maven module-tests DEGRADED). The zero-bundle half is fixed by #1866 |
| as-010, -031, -045, -053; v12-005; pmc-001 | `-046`; PLAN-LB-91 #1847 rebase remap |
| as-011 | `-038` leaf self-transition |
| as-014, -019, -026 | `-022`/`-032`/`-058` outline assessments |
| as-040, -061; v04-006 | `-042` stale cwd after cleanup |
| v12-004 | `-059` no-progress hand-back |

### `medium/` (50, not filed — bodies in `inbox/archive/`)

| Cluster | Messages |
|---|---|
| Head-dependent re-fire cost (cost class, outside the FOCUS RULE; precedent: the withdrawn `-047`) | lr-012; as-025, -034, -043, -054, -064; v04-004; v12-008 |
| Outline and plan authoring quality (the Q-Gate catches these) | lr-011; as-012, -015, -018, -020, -027, -028, -041, -056, -057; v46-002 |
| Finalize/review authoring traps | lr-006; as-003, -013, -042, -046, -058, -069 |
| Orchestrator spec planning | as-002, -007 |
| Build timeouts and daemon env | as-009, -035, -068 |
| build-server wait log flood | as-017, -024 |
| `q_gate_validation=once` leaves findings pending | as-021, -039 |
| Post-merge CI wait | as-032, -072; v04-007; v12-003 |
| Freshness keyed to a hash | lr-005; as-076 |
| `git-workflow commit` reports FETCH_FAILURE on an empty index | v12-001; v46-003 |
| Singletons | lr-003 (guards learned from refusal); as-050 (busy main checkout); as-060 (review body re-filed); as-070 (preference promotion); as-075 (loop-back admit spends a round); v04-001 (finalize driven from a leaf); v46-004 (`pull_request_runs` false negative) |

### `low/` (12, not filed)

| Cluster | Messages |
|---|---|
| Caller UX and contract gaps | as-073; v04-002; v12-002, -006 |
| Measurement and logging gaps (outside the FOCUS RULE) | as-077; pmc-003, -004 |
| Singletons | as-008 (spec size cap); as-033 (deliverable label); as-066 (leaf edited a tool-result copy); v04-005 (queue squash message, also as-078 item 3); pmc-005 (Sonar project key) |

### Dispositions

| Disposition | Count |
|---|---|
| filed (5 filings) | 15 |
| already-covered (incl. 3 folded into amended `-060`) | 39 |
| medium | 50 |
| low | 12 |
| stale | 0 |
| **total** | **116** |

## Sweep 2026-11-02 (second run) — 178 lessons from five sibling checkouts (cross-repo)

The input was the local lesson stores of `API-Sheriff` (91), `pm-mcp-core` (60), `nifi-extensions` (13), `TokenSheriff` (10) and `cui-jsf-test-basic` (4). The plan-marshall corpus itself was empty. Remote text is externally sourced. Grading was drafted by one read-only level-5 leaf in two passes (consolidation and dedup, then a ground-truth check at `c431a8193`) and adjudicated here.

**Coverage caveat.** The store set was found by probing sibling directory names by hand. Glob was not available, and the hook blocks shell listing, so a wildcard sweep and the one-level-deeper check were not run. Probed with no store: cuioss-organization, cui-http, cui-test-generator, cui-test-keycloak-integration, cui-test-mockwebserver-junit5, cui-test-value-objects, coderabbit, cui-portal-core, cui-java-tools, cui-test-juli-logger. Not checked out: cui-jwt, OAuth-Sheriff, pm-mcp, cui-parent-pom, pr-agent-settings. **Discrepancy with the 2026-11-01 record:** its "left in the source checkout" ids, for example API `2026-10-12-07-002` and TokenSheriff `2026-10-31-12-001`, no longer exist at those paths. API `2026-10-13-14-001`/`-002` exist with different content. Unreconciled.

**Operator rulings this run.**
- The 82 project-only lessons stay in their source checkout.
- Domain content is filed at any severity, per RULING 2026-10-09.
- The borderline build-daemon concurrency lesson is graded **high**.

**Layout.** Each lesson was moved verbatim with `mv -n` (no overwrite) to `{level}/{repo}/{lesson-id}.md`, and the filed ones to `filed-live-blockers/sweep-2026-11-02/{repo}/`. 96 destination files were verified present by `git status`. The source repos' tombstones were not written, and nothing was committed in any source repo.

### Filed to `live-blockers` (6 filings, 10 sources)

| Message | Level | Sources | Subject |
|---|---|---|---|
| `lessons-routing-069` | high (operator) | API `2026-10-04-09-002` | Build daemon runs two builds in one worktree; shared `target/` produces false failures. No per-project_dir exclusion at HEAD |
| `lessons-routing-070` | medium / low | pmc `2026-10-15-06-001`; TS `2026-10-14-06-001`; API `2026-10-15-09-002`, `2026-10-05-13-001`; cjtb `2026-06-16-09-001` | `pm-dev-java`: `Locale.ROOT` for signed bytes, URL user-info in rejection messages, S2637/S2638 flip-flop, `-Dtest` selector grammar |
| `lessons-routing-071` | low | API `2026-10-24-15-001` | `pm-dev-java-cui` cui-logging: a retired LogRecord id is reused |
| `lessons-routing-072` | medium | API `2026-10-21-19-003` | `pm-dev-oci` oci-security: quick reference signs/verifies a mutable tag (`supply-chain-security.md:28-32`) |
| `lessons-routing-073` | low | nifi `2026-07-18-21-001` | `pm-documents` ref-svg-diagrams: comma alt text, document-global `:imagesdir:` |
| `lessons-routing-074` | low | nifi `2026-06-14-21-001` | `pm-dev-frontend` jest-testing: `--silent` instead of console stubs |

### Already covered (33, stored in `low/{repo}/`)

| Lessons | Covered by |
|---|---|
| API `2026-10-04-09-004`, `-09-008`, `-09-009`, `-09-010`, `2026-10-14-20-001`, `2026-10-15-09-001`, `2026-10-15-12-001`, `2026-10-17-09-001`, `2026-10-18-06-001`, `2026-10-22-05-004`, `2026-10-27-05-002`; pmc `2026-10-11-20-001` | `-062`/`-057` stated guarantee not bound to its enforcer |
| API `2026-09-24-15-004`, `2026-10-09-13-001`, `-13-002`, `2026-10-22-05-001`, `2026-10-27-17-003` | `-049` declared footprint omits ADRs / restating sites |
| API `2026-10-03-06-003`; TS `2026-10-10-08-001` | `-007`/`-050` review-bot size caps |
| API `2026-10-03-06-007`, `2026-10-06-08-001` | `-031`/`-058` Maven pre-push gate; #1866 |
| API `2026-10-03-06-001` | `-001`/`-005` self-review non-convergence |
| API `2026-10-03-06-006` | `-044` script surface drift |
| API `2026-10-13-07-001` | `-045` executor skew; PLAN-LB-43, -95 |
| API `2026-10-04-09-003` | `-022`/`-032` outline assessments |
| API `2026-10-05-13-002` | `-038` leaf self-transition |
| API `2026-09-24-15-013` | `-017`; PLAN-LB-101 #1890 |
| API `2026-10-27-05-001` | `-051` search coverage |
| pmc `2026-10-13-06-001`, `2026-10-15-07-001` | `-018`/`-029`/`-035` sibling-repo spec drift |
| pmc `2026-10-15-07-002` | `-052` whole-tree verify in a leaf |
| pmc `2026-10-15-07-003` | `-036` ADR number collision |
| TS `2026-10-10-08-003` | junit-core `test-fork-policy.md:96-98` |

### `stale/` (5)

| Lesson | Why |
|---|---|
| API `2026-10-03-06-005` | scope_creep_check fixed by #1745 (`370f42379`) |
| API `2026-10-05-18-002` | Maven reactor test count fixed by #1750 (`2fd164ec9`) |
| nifi `2026-07-17-17-002` | Doc tasks get skills: `pm-documents` `plan-marshall-plugin/extension.py:119-127` |
| pmc `2026-10-15-06-004`; API `2026-10-24-15-002` | cui-logging row sync and emitting test already stated (`logmessages-documentation.md:145-155`, `SKILL.md:27,125`) |

### `medium/` (18, not filed — message text only unless noted)

| Cluster | Lessons |
|---|---|
| Base drift during long finalize | API `2026-10-03-06-002`, `2026-10-27-17-001`, `2026-10-29-09-003` |
| Build timeouts / daemon env | API `2026-10-03-06-008`; TS `2026-10-19-08-002` |
| Outline authoring (survey lists, finalize obligations, in-file entries) | API `2026-10-04-09-005`, `-09-006`; pmc `2026-10-18-06-001` |
| Singletons | API `2026-10-03-06-004` (queue-landing wait); API `2026-10-05-13-003` (whole self-review in a leaf); API `2026-10-06-08-004` (`pull_request_runs` false zero); API `2026-10-09-13-006` (self-review closes with unchecked items); API `2026-10-13-18-001` (duplicate plan hand-off — `launched` status exists at HEAD; residual unchecked); API `2026-10-28-05-001` (staged spec claims ungrounded); TS `2026-10-10-08-004` (unexecuted test reported verified); TS `2026-10-10-08-006` (Maven module-scoped commands below package); nifi `2026-07-16-21-002` (change-ledger build row in worktree); pmc `2026-10-13-13-003` (sibling-relative paths under plan worktrees) |

### `low/` (30, not filed)

| Cluster | Lessons |
|---|---|
| Test adequacy (consumer practice) | API `2026-09-24-15-003`, `-15-009`, `2026-10-05-18-001`, `2026-10-28-05-002`, `2026-10-29-09-001`, `2026-10-30-05-001`; TS `2026-10-10-08-002` |
| Request/outline premises from prose | API `2026-09-24-15-006`, `-15-007`, `-15-011`; nifi `2026-06-22-18-001` |
| Review-bot suggestion triage, fix rounds | API `2026-10-27-14-001`; nifi `2026-06-22-15-001`; pmc `2026-10-15-07-004` |
| Module-mapping validator cross-module pairs | API `2026-10-09-13-004`; TS `2026-10-19-08-001` |
| Sonar visible only in CI / PR scan scope | API `2026-10-09-13-009`; pmc `2026-10-10-07-009` |
| Process discipline | API `2026-10-04-09-001`, `2026-10-06-08-003` |
| Recipe near no-op; Sonar HTTPS config | cjtb `2026-06-15-18-001`, `2026-06-16-09-002` |
| Singletons | API `2026-10-04-09-007` (keyword_drift FP); API `2026-10-05-13-004` (docs-only skip cost); API `2026-10-09-13-007` (formatter style flips); API `2026-10-09-13-010` (footprint on mid-finalize split); API `2026-10-25-22-001` (JaCoCo append); API `2026-10-29-09-002` (stale file:line citations); TS `2026-10-10-08-005` (owed architecture hint); nifi `2026-07-16-00-001` (Surefire `@Nested` count) |

### Not applicable — left in the source checkout (82)

cui-jsf-test-basic 1, nifi-extensions 6, TokenSheriff 1, pm-mcp-core 49, API-Sheriff 25: the consumer project's own code, tests, docs, CI or host. They are exactly the lesson files still present in each store after this run.

### Dispositions

| Disposition | Count |
|---|---|
| filed (6 filings) | 10 |
| already-covered | 33 |
| medium | 18 |
| low | 30 |
| stale | 5 |
| not applicable (left in source) | 82 |
| **total** | **178** |

## Sweep 2026-11-02 (third run, `gather`) — 88 lessons from four sibling checkouts (cross-repo)

The first run of the epic-local `gather` command. Every sibling checkout under the parent of the main checkout (27 repositories) and every sibling worktree (7, under cui-http, nifi-extensions and pm-mcp-core, plus this repository's own) was probed with `git status --porcelain --ignored --untracked-files=all -- .plan/local/lessons-learned`, after pm-mcp-core had answered with a known non-empty store. Stores found: cui-http 47, API-Sheriff 22, nifi-extensions 16, pm-mcp-core 3. The other 23 repositories and every worktree returned a zero. This repository's own one lesson belongs to `ingest` and was not touched. Total 88 lessons.

Grading ran in two passes. Pass 1 consolidated and deduplicated against this INDEX, the `live-blockers` epic, its plans and its archived inbox. Pass 2 checked each remaining cluster against the base branch at `f6830b837`. Three read-only leaves graded three shards (cui-http by date, and the other three repositories together); the orchestrator verified the evidence of every borderline and every filed item before filing. The operator graded the two borderline plan-marshall items high.

**Layout.** Each lesson was moved verbatim with `mv -n` (no overwrite) to `{level}/{repo}/{lesson-id}.md`, and the filed ones to `filed-live-blockers/sweep-2026-11-02/{repo}/`. 68 destination files were verified present by `git status`. The source repositories' tombstones were not written, and nothing was committed in any source repository.

### Filed to `live-blockers` (9 filings, 15 lessons; `cui-http 2026-10-04-06-008` feeds two filings)

| Message | Level | Sources | Subject |
|---|---|---|---|
| `lessons-routing-075` | high (operator) | API `2026-08-09-19-003` | plan-marshall automatic-review: Sourcery OSS footer markers in `ignore_patterns` drop the whole review body, Overall Comments included (`sourcery.md:41-42`, `github_pr.py:510`) |
| `lessons-routing-076` | high (operator) | API `2026-08-09-03-002` | plan-marshall build routing: a daemon-routed build with `--plan-id` after move-back surfaces `worktree_resolution_failed` as `build_failed` (`_build_execute_factory.py:1036-1047`, `_status_query.py:676-683`) |
| `lessons-routing-077` | medium | cui-http `2026-09-09-10-002`, `2026-09-15-19-002`, `2026-10-04-06-008` (count part) | `pm-dev-java` javadoc: no review rule for a restated count or a guard/ordering claim (`SKILL.md:145-155`) |
| `lessons-routing-078` | medium | cui-http `2026-09-09-10-003`, `2026-09-16-15-004`, `-15-008`, `-15-009`, `2026-10-04-06-008` (fixed-list part) | `pm-dev-java` junit-core: tests that cannot fail (unanchored relational assertion, default not reached, vacuous negative, mirrored list) |
| `lessons-routing-079` | low (weak) | cui-http `2026-09-09-16-003` | `pm-dev-java` junit-core / `pm-dev-java-cui` cui-testing: spec citation must name the clause; a fail-open assertion needs a stated reason |
| `lessons-routing-080` | low (weak) | cui-http `2026-10-04-06-001` | `pm-dev-java-cui` cui-http-testing: build bidi characters from code points, not raw literals |
| `lessons-routing-081` | medium | API `2026-08-09-07-001` | `pm-dev-java` java-core: a constant-only switch statement is not exhaustiveness-checked, so dropping the trailing throw is fail-open (`java-17-features.md:94`, `:106`) |
| `lessons-routing-082` | medium | API `2026-08-09-07-007` | `pm-documents` ref-asciidoc: `verify-links` ignores `link:` macros and carries no unchecked-class field (`_cmd_verify_links.py:70`, `:82`, `:97`, `:225-242`) |
| `lessons-routing-083` | low | nifi `2026-09-04-11-001`, `2026-09-04-11-002` | `pm-dev-java` java-security / secure-logging: masking is not sanitising; `\p{Cntrl}` is ASCII-only. Related to `-063` |

### Already covered (33, stored in `low/{repo}/`)

| Lessons | Covered by |
|---|---|
| cui-http `2026-09-04-12-002`, `2026-09-06-14-003`; API `2026-08-09-07-005`, `2026-08-09-18-008`; cui-http `2026-09-08-15-003`, `2026-09-15-19-003`; nifi `2026-10-09-22-006` | `-044` script surface drift; `-050`/`-066` review-bot participation |
| cui-http `2026-09-06-07-001`, `2026-09-09-16-002` | `-007`/`-050` review-bot refusal handling, PLAN-LB-24, PLAN-LB-38, PLAN-LB-101 |
| cui-http `2026-09-06-07-002`, `2026-09-06-14-005`, `2026-10-04-06-006` | `-031`/`-052`/`-058` Maven pre-push gate and zero-arm coverage; #1866; PLAN-LB-110 |
| cui-http `2026-09-06-14-004`, `2026-09-09-10-004`, `2026-09-09-10-006` | PLAN-LB-32 head-dependent re-fire; the handshake and freshness medium clusters |
| cui-http `2026-09-08-15-004` | PLAN-LB-27, retired by the operator on 2026-10-14 |
| cui-http `2026-09-08-15-005` | `-036`, PLAN-LB-59 ADR number collision |
| cui-http `2026-09-09-10-001`, `2026-09-15-19-001`, `2026-09-16-15-006`; API `2026-08-09-18-001`, `2026-08-09-19-001` | `-040`/`-049` outline authoring and declared footprint |
| cui-http `2026-09-09-10-008`; API `2026-08-09-18-006` | `-010` domain-narrow; PLAN-LB-42 D4; `-022`/`-032`/`-058` empty assessment store |
| cui-http `2026-09-16-15-002`; cui-http `2026-09-16-15-003` | `-037` Sonar stale snapshot (Sonar not enabled); `-051` leaf without Grep |
| API `2026-08-09-07-004`; API `2026-08-09-07-008`, `2026-08-09-07-009` | the staged-spec-claims medium; `-069` and the build-timeout and NO_PLAN clusters |
| nifi `2026-09-04-10-001`, `2026-09-04-10-002`, `2026-09-06-16-001`, `2026-09-06-16-004` | `-070` S2637/S2638; the freshness-keyed-to-a-hash medium; `-062`/`-057` stated list or guarantee not bound to its source |

### `stale/` (10)

| Lesson | Why |
|---|---|
| cui-http `2026-09-04-12-001` | `STATE_UNREGISTERED_KIND` exists (`review_completeness.py:355`) |
| cui-http `2026-09-04-12-003` | `plan_creation_sha` no longer exists; scope_creep_check uses a merge-base baseline (#1745) |
| cui-http `2026-09-06-14-001` | triage verify pre-stage and ground-truth precondition exist (`triage.md:79`, `:210`) |
| cui-http `2026-09-08-15-002` | trigger B re-triggers a stale required bot (`automatic-review/SKILL.md:223`, `:232`) |
| cui-http `2026-09-08-15-006` | a green status check is a wait signal only, never participation |
| cui-http `2026-09-09-10-007` | the rationale already goes out as the in-thread reply (`workflow-integration-github/SKILL.md:230`, `:284`) |
| cui-http `2026-09-16-09-001` | `testing-junit-core.md:65` states the single-throwing-statement rule |
| cui-http `2026-09-16-15-005` | `further_round_owed` and pre-submission-self-review retired in #1758 |
| API `2026-08-09-07-006` | the surfacer was retired in #1758 |
| nifi `2026-09-06-16-002` | restoring real timers is stated (`jest-testing/SKILL.md:63`) |

### `medium/` (7, not filed)

| Cluster | Lessons |
|---|---|
| Dispatched leaf workflows containing `Task:` or `AskUserQuestion` (`finalize-step-simplify.md:141`, `adr-propose.md:110`) | cui-http `2026-09-06-07-003` |
| Allowlist or wildcard edit is itself a trust-boundary change | cui-http `2026-09-06-14-002` |
| Operator answers settling a conjunctive question not checked against the spec | cui-http `2026-09-08-06-001` |
| Review method: sibling-guard comparison, closure by enumeration | cui-http `2026-09-08-06-002`, `2026-09-08-15-001` |
| Singletons | API `2026-08-09-03-001` (`search --content` names no scanned root); API `2026-08-09-07-003` (a bot "does not compile" verdict refuted by green CI; could instead be filed against `pm-dev-java` ext-triage-java) |

### `low/` (3, not filed)

cui-http `2026-09-08-06-003` (a wait should persist an absolute deadline; `waiting.md`); API `2026-08-09-18-007` (same-account comment with no batch shape is filed by design); nifi `2026-09-06-16-003` (truthiness guard rejects the valid value 0; body-less, so only a title as evidence; a domain-bundle content gap in `pm-dev-frontend`, archived rather than filed because there is no body to ground it). These sit in `low/{repo}/` beside the already-covered rows.

### Not applicable — left in the source checkout (20)

cui-http 4, API-Sheriff 6, nifi-extensions 7, pm-mcp-core 3: the consumer project's own code, tests, docs, CI or host. They are exactly the lesson files still present in each store after this run.

⚠ **Unreconciled.** The 2026-11-02 second run recorded 82 left in place (API 25, nifi 6, pm-mcp-core 49, TokenSheriff 1, cui-jsf-test-basic 1) and named ids for them. The stores at the start of this run held a different population: pm-mcp-core 3 (all dated 2026-10-19, not the 49), nifi-extensions 16 (none of the six June/July ids), API-Sheriff 22 (all 2026-08-09), and TokenSheriff and cui-jsf-test-basic empty. The earlier left-in-place ids are not present at those paths; this run could not establish where they went. All 88 lessons found were graded fresh.

### Dispositions

| Disposition | Count |
|---|---|
| filed (9 filings) | 15 |
| already-covered | 33 |
| medium | 7 |
| low | 3 |
| stale | 10 |
| not applicable (left in source) | 20 |
| **total** | **88** |

## Sweep 2026-11-10 — inbox, 33 messages

Input was this epic's own inbox: `plan-v2-86-core-store-tests-b-001`..`-011` (11) and `plan-v2-89-runtime-tests-start-and-config-001`..`-006` (6) from pm-mcp-core plans; `pm-mcp-core-m2-m4-403`..`-407` (5) and `pm-mcp-core-m2-m4-v2-001`..`-007` (7) from the pm-mcp-core orchestrators; `api-sheriff-kidicap-gateway-requirements-014`..`-017` (4) from API-Sheriff. Corpus: 0. All 33 valid, all live, all `candidate-lesson`, all about the `plan-marshall` bundle; none is domain-bundle content. Grading was done in the orchestrator session. Message bodies stay verbatim in `inbox/archive/{sender}/`; no copy was made under `{level}/`. Abbreviations: `v86-NNN` = `plan-v2-86-core-store-tests-b-NNN`, `v89-NNN` = `plan-v2-89-runtime-tests-start-and-config-NNN`, `pm-NNN` = `pm-mcp-core-m2-m4-NNN`, `pm2-NNN` = `pm-mcp-core-m2-m4-v2-NNN`, `as-NNN` = `api-sheriff-kidicap-gateway-requirements-NNN`.

**Operator rulings this run.** Two borderlines were put to the operator and both were graded **high**: the merge-lock cluster (`v86-006`, `v86-007`) and the rewriting quality gate (`pm2-001`).

**Checked at `e7033b83a`:** `pre_merge_gate.py` has no reference to `merge_lock`, `holds_lock` or `lock_held`; `_cmd_pre_commit_verify_freshness.py:261-262` matches a build row only on `worktree_sha == current_sha`; `workflow-integration-sonar/scripts/sonar.py:886` builds `raw_input` with `message` only (no `sonar_key`); `manage-metrics.py:130` lists `verification_handback`. Nothing else was re-verified in code: other grades rest on the message text and on the earlier sweeps' index.

### Filed to `live-blockers` (2 filings, 3 sources)

| Message | Level | Sources | Subject |
|---|---|---|---|
| `lessons-routing-084` | high (operator) | v86-006, v86-007 | The merge gate never proves the calling plan holds the merge mutex (a chained enqueue after `admission=blocked` merged); a holder with liveness `not_live` blocked the FIFO for 240 s. Adjacent to `-054`; check PLAN-LB-100 and PLAN-LB-120 |
| `lessons-routing-085` | high (operator) | pm2-001 | A quality gate that rewrites files records its success against an end-state tree that is never committed, so the freshness gate stays `build_indeterminate` and re-running cannot clear it. False-fail twin of `-068`; PLAN-LB-130 running on the same gate |

### Already covered (8, no new filing)

| Messages | Covered by |
|---|---|
| as-014 | `-064` `weakened_test` re-raises intended removals (here the removal was in the spec but not in the outline's Tests-to-remove form); PLAN-LB-75 superseded |
| as-015 | `-049` declared footprint omits ADRs and restating sites (amending an ADR leaves other ADRs that cite it marked untouched) |
| pm-405 | `-060` (amended, revision 1): the merge gate ignores a `--waive-refire` the step record accepted |
| pm-407 | `-050` size caps before create-pr (CodeRabbit 110 files over a cap of 100) |
| pm2-005 | `-065` the success-criteria parser drops continuation lines of a wrapped bullet; not re-checked at HEAD, so whether it is fixed is open |
| v89-004 | `-051` leaves denied Grep and Glob have no sanctioned search; the leaves broke the commit and file-operation rules |
| v86-009 | the `medium/` build-hygiene cluster (pm 393, build-server wait-log spam) |
| v86-011 | the `medium/` dispatch-boundary accounting cluster (pm 260, keyless boundary rows) |

### `stale/` (3)

| Message | Why |
|---|---|
| v86-001 | The sender reports `sonar_key` in `raw_input` refused by the untrusted-ingestion schema. At HEAD the producer writes `raw_input={'message': ...}` only (`sonar.py:886`), so the key is not emitted |
| v89-001, pm-403 | `verification_handback` is accepted by `record-dispatch-boundary` at HEAD (`manage-metrics.py:130`); #1911 and PLAN-LB-109 / PLAN-LB-117 shipped the hand-back classification. pm-403's own text says it may already be fixed. Its proposed contract test (every cause named in the workflow is accepted by the recorder) was not checked for |

### `medium/` (16, not filed)

| Cluster | Messages |
|---|---|
| Sonar configured but no producer credentials on the host: the step records `work_performed=false` after a manual public-API read (`unconfigured` vs `internal_error` is in the earlier Sonar medium cluster) | v86-002, pm-406 |
| Dispatch-boundary and execution-log accounting: no `--step-id`, typed token figures, no `record-step` row for the verify builds | v89-002, v89-003, pm2-006 |
| Review-bot refusal and timeout handling: a rebased head answered "already reviewed" is treated as a decline; no `escalate_ask` reason for `window_open` or a quota refusal with await off; one operator decision asked four times on one HEAD | v89-005, pm-404, pm2-004 |
| Head-dependent verdicts re-fire on every commit because `verdict_inputs` are undeclared (the withdrawn filing of the 2026-10-23 sweep, excluded by the focus rule) | v86-004 |
| Finalize bookkeeping and false positives: a commit made outside execute-task has no change-ledger row and the 5→6 transition refuses; the retrospective grades that designed refusal as a script bug | pm2-002, v86-010 |
| Metrics: a finalize loop-back overwrites the finalize start and folds a window into 5-execute | pm2-003 |
| Runbook-lane landings report `unknown` for `total_tokens` and `plugin_version`, so `landing-check` never reads `complete` | pm2-007 |
| Build and architecture tooling: the build wrapper files findings for a module the plan did not touch; architecture-refresh counts stale-baseline modules as the plan's additions | v86-008, v86-005 |
| Outline scope fence: files added outside the request's listed docs without a recorded operator answer (the Q-Gate caught it as designed) | as-016 |

### `low/` (3, not filed)

| Message | Subject |
|---|---|
| as-017 | One `manage-findings` argparse rejection from a paraphrased verb; the invented-verb recurrence class (`-044`) |
| v86-003 | `git-workflow commit` answers `git commit failed: exit 1` when nothing is staged |
| v89-006 | Script failures of one finalize run: invented flags, argparse rejections (same class as `-044`); the internal-error rows were not diagnosed |

### Dispositions

| Disposition | Count |
|---|---|
| filed (2 filings) | 3 |
| already-covered | 8 |
| stale | 3 |
| medium | 16 |
| low | 3 |
| **total** | **33** |

## Sweep 2026-11-10 (second run) — `gather`: TokenSheriff

Stores probed on this machine (Linux, `/home/oliver/git`): the nine sibling checkouts `organisation`, `gip-products`, `API-Sheriff`, `TokenSheriff`, `docker-template`, `quarkus-template`, `kidicap-gateway`, `kidicap-apigateway-bff` and `cui-http`, found with `find` for a `.plan/local/lessons-learned` directory (not the ruling's `git status --ignored` probe, which was not run). Two hold a store: `API-Sheriff` (10) and `TokenSheriff` (36). Every other probed checkout returned a zero. No sibling worktree store exists. This repository's own store (29 lessons) is an `ingest` input and was not swept here.

**API-Sheriff, 10, nothing moved.** All ten are the ids the 2026-11-01 sweep graded not applicable and left in place (`2026-10-02-12-008`, `2026-10-12-07-002`, `-07-005`, `-07-010`, `2026-10-12-16-011`, `-16-012`, `-16-013`, `2026-10-13-14-001`, `2026-10-13-14-002`, `2026-10-14-13-002`), so they were not graded again.

**TokenSheriff, 36.** 5 were the not-applicable ids of 2026-11-01 (`2026-10-31-12-001`, `-12-002`, `-12-004`, `-12-005`, `-12-008`), left in place. The other 31 are newer than that sweep and were graded by two read-only leaves against `e7033b83a`, then adjudicated here. 22 are about `plan-marshall` and were moved verbatim (`mv -n`) into `{level}/TokenSheriff/`; 9 are project-only and stay. All 22 destinations were verified present afterwards, and no source-repo commit was made (the stores are git-ignored).

**Operator ruling this run:** `2026-11-09-16-012` was put to the operator as a borderline medium/high and graded **medium**.

No filing to `live-blockers` came out of this run. No lesson was a high or critical defect nobody already owns, and none was domain-bundle content.

### `stale/TokenSheriff/` (2)

| Lesson | Why |
|---|---|
| `2026-11-05-23-002` | `weakened_test` per-file report after a test-class split: the comparison pairs deleted and added paths at HEAD (`_review_support_integrity.py:18-19`, `:1010-1023`); #1913, #1919, #1925 and #1939 shipped. The consumer may have run an older install (not checked) |
| `2026-11-05-23-004` | Required bot on a one-review-per-hour quota: `review_rate_window_await` defaults on and the policy is to wait (`automatic-review/SKILL.md:46-47`, `:482`); the lesson's run had it false |

### `medium/TokenSheriff/` (1)

| Lesson | Subject |
|---|---|
| `2026-11-09-16-012` | `ci pr merge-queue` runs `gh pr merge --auto` with no already-queued check (`workflow-integration-github/scripts/_github_pr.py:3094`; a `pr queue-state` verb exists). The reported cancel of an in-flight queue run on re-dispatch is unverified platform behaviour. The flaky end-to-end screenshot half is project-only |

### `low/TokenSheriff/` (19, stored together whether already covered or low)

| Lessons | Covered by / subject |
|---|---|
| `2026-11-09-16-002`, `-16-003`, `-16-005` (the same `weakened_test` re-raise class as the stale `2026-11-05-23-002`) | `-064` `weakened_test` (reworked in #1913 after the filing): identity-based move detection, declared `Tests to remove`, a plan-level accepted-removal set. Whether the reported artefacts still reproduce was not run |
| `2026-11-05-23-003` | Documentation-only fix commits re-fire the head-dependent finalize steps: `-005`, the withdrawn `-047` (cost class, excluded by the focus rule). A per-step `verdict_inputs` classifier exists (`verdict_currency.py`) but no step declares an input surface |
| `2026-11-09-16-001`, `-16-004` | Criteria that cannot be evidenced at review time (a local run, the finalize gates, the PR body); the earlier medium cluster |
| `2026-11-09-16-006`, `-16-007` | Scope-creep warnings from hand-picked scope and review-fix files; a warning the operator accepts (`scope_creep_check.py:35-38`, `:144`) |
| `2026-11-09-16-008`, `-16-009`, `-16-010` | Outline and task-plan Q-Gate catches (profile against change type, a verification command without the profile, a module-mapping pairing); the gate worked as designed |
| `2026-11-09-16-011` | Required bot refuses a PR over its file cap: `-007`, `-050`; PLAN-LB-127 shipped |
| `2026-11-09-16-013` | Post-merge `checks wait --adaptive` waits on a long benchmark workflow: cost only; the wait warns and continues |
| `2026-11-10-09-002`, `2026-11-10-14-002` | Invented or misplaced flags on `manage-*` scripts: `-044`; the router-flag case is already detected (`input_validation.py:1054-1271`). Live residue: three skill docs still read `qgate add/query/resolve` (`phase-3-outline/SKILL.md:785`, `phase-2-refine/SKILL.md:366`, `phase-4-plan/SKILL.md:1242`) |
| `2026-11-05-23-001` (low) | Fix a doc-wording defect as one sweep per statement shape: generic process advice, no concrete defect |
| `2026-11-10-09-001` (low) | A review-bot triage commit in 6-finalize is refused without a sanction; the guard is deliberate (`git-workflow.py:520-575`) and recovery by loop-back is the designed route |
| `2026-11-09-16-014`, `-16-015` (low) | `pr edit` with only a title leaves the body unchanged (documented, `_github_pr.py:3577-3600`); a loop-back close needs pending findings (`_cmd_loop_back.py:674-692`, deliberate) |

### Not applicable — left in the source checkout (9 new, 5 earlier)

TokenSheriff `2026-11-02-10-001`, `2026-11-02-14-001`, `2026-11-02-14-002`, `2026-11-04-13-001`, `2026-11-04-13-002`, `2026-11-05-23-005`, `2026-11-05-23-006`, `2026-11-05-23-007`, `2026-11-10-14-001`: the consumer's own code, ADRs, Javadoc, tests and security fixtures. Not verified in code, since they are project-only by subject. `2026-11-10-14-001` states generic security practice; whether `java-security` or `persona-security-expert` already says it was not checked.

### Dispositions

| Disposition | Count |
|---|---|
| stale | 2 |
| medium | 1 |
| already-covered or low (stored in `low/`) | 19 |
| not applicable (left in source), new | 9 |
| not applicable (left in source), graded 2026-11-01 | 15 (API-Sheriff 10, TokenSheriff 5) |
| **total** | **46** |

## Sweep 2026-11-10 (third run) — `ingest`: this repository's own corpus

Corpus at start: 29 active lessons (`2026-09-22-06-001` to `2026-10-02-13-007`), none seen by an earlier sweep (no id in this index). All 29 are about the `plan-marshall` bundle; none is domain-bundle content. Grading was drafted by two read-only leaves against `e7033b83a` and adjudicated here. Lessons were copied verbatim into the archive first, then retired through `manage-lessons remove` (verdict `superseded` for the filed one, `redundant` for the four already covered, `obsolete` for the other 24). Corpus after the run: 0 active.

**Operator rulings this run.** Four borderlines were put to the operator: the `post_responses` cluster (`2026-09-24-05-001`, `2026-10-02-13-003`) and the baseline-reconcile probe failure (`2026-09-22-06-002`) were graded **medium**; the raw build-server submit (`2026-10-02-13-005`) was graded **high**.

**Checked at `e7033b83a`, re-read by the orchestrator:** `github_pr.py:3648` (`reply_body = finding.get('resolution_detail')`), `build_server.py:436-452` (`exec_path = args.exec_path or project_path`, job spec from the caller's command) and `:498-520` (the submit reply names no built tree). Every other grade rests on the leaves' `file:line` citations, which were not re-read.

**Id collision.** `2026-09-24-05-001` already exists in `medium/` as a different lesson (PLAN-TRUTH-147, six deferred fix tasks). The post_responses lesson is stored as `medium/2026-09-24-05-001-post-responses.md`; its tombstone in the local store still carries the plain id.

### Filed to `live-blockers` (1 filing, 1 source)

| Message | Level | Source | Subject |
|---|---|---|---|
| `lessons-routing-086` | high (operator) | `2026-10-02-13-005` | A build-server submit with no plan selector builds the main checkout and reports `success` for the wrong tree; the reply names no built tree. The wrapper path is PLAN-LB-104, -112 and -115; this is the raw submit. Copy: `filed-live-blockers/2026-10-02-13-005.md` |

### `stale/` (16)

| Lesson | Why (fixed or retired at HEAD) |
|---|---|
| `2026-09-22-06-003`, `2026-10-02-13-004` | `resolve_base_ref` prefers `origin/{base}` and reports `base_ref_source` (`_references_core.py:215-261`; #1559). Both were observed after that PR merged, so a skewed install is the likely cause (not verified). Not implemented: the warning the lesson asked for when the local base is behind the remote |
| `2026-09-22-06-004` | `ci_verify` flags and the `pr edit --for` body kind are documented (`ci-verify.md:50-55`) |
| `2026-09-22-06-005`, `2026-09-23-05-002`, `2026-10-02-13-007` | `participated_stale` blocks (`review_completeness.py:321`, `pre_merge_gate.py:1121`); a stale required bot is re-triggered on loop-back; the PR-Agent bot is retired (#1941) |
| `2026-09-24-05-003` | PR-Agent retired (#1941); `not_triggered` is a separate observable from `timed_out` |
| `2026-09-22-18-002`, `2026-09-22-18-003` | The whole-outline hash row is keyed per phase and an empty assessment store reports "not run" (PLAN-LB-42, PLAN-LB-54); `-022`, `-023`, `-028` |
| `2026-09-22-18-004` | `classify_check` defaults to `ci_build_failure` (`ci_verify.py:185-259`; PLAN-LB-44, #1848) |
| `2026-09-22-18-007` | The orchestration probe classifies with the channel's own `classify_source_id` (#1685). Stale wording remains at `phase-6-finalize/SKILL.md:735` ("known to disagree") |
| `2026-09-24-05-002` | `derive_gate_bundles` takes a module resolver and reports `unresolved[]` (#1866); the Maven parser sums every summary block (#1750); `-031` |
| `2026-09-24-07-001` | `manage-adr scan` carries `duplicate_count`, `duplicate_numbers`, `duplicate_paths` (`manage-adr.py:477-495`; #1586); `-036` |
| `2026-09-24-07-002`, `2026-10-02-13-001` | The pre-submission self-review step and its surfacer were retired (#1757, #1758); `default:code-review` reads whole files. The residual idea (a statement made false on untouched lines) was not found addressed in `code-review.md` and is generic review practice |
| `2026-10-02-13-002` | Loop-back budgets are per requesting source (`phase-6-finalize/SKILL.md:1658-1663`; #1718). The "dispatch failed, round consumed" half was not verified |

### `medium/` (4, not filed)

| Lesson | Subject |
|---|---|
| `2026-09-22-06-001` | The build daemon's 1800 s default and the wrapper cap are shorter than an IT or native run; an explicit `--timeout` works (`marshalld.py:78`, `_build_execute.py:127`). Earlier medium cluster, INDEX § 2026-11-01 |
| `2026-09-22-06-002` (operator) | `baseline-reconcile` classifies `no_overlap` when the `git merge-tree --write-tree` probe failed (`_cmd_baseline_reconcile.py:555-570`); needs git older than 2.38, and `merge_tree_error` is in the payload |
| `2026-09-24-05-001`, `2026-10-02-13-003` (operator) | `post_responses` sends the stored `resolution_detail` verbatim as the public reply, with no internal-versus-public split, no per-finding selector, and no answer path for a finding without `pr_number`. A public leak happened once and was prevented once. The walkthrough-concern drop the second lesson reports is fixed (#1941, #1946; `-027`). No filing or plan owns the rest |

### `low/` (8: 4 already covered, 4 low)

| Lessons | Covered by / subject |
|---|---|
| `2026-09-22-18-001` | Operator outline answers that match the recommended default are not written into the outline: the earlier medium cluster (INDEX § 2026-11-01, TokenSheriff `2026-10-31-13-005`). The documented flow is unconditional, so it was an orchestrator deviation |
| `2026-09-23-05-003` | Merge-lock release says "already free" for a lock the plan acquired (`merge_lock.py:1926-1935`): `-054`, and the `-084` filing of this date. `-054` was already drained, so it was not amended |
| `2026-09-25-06-001` | Installed executor and workflow docs drift apart: `-045`, `-021`; both specific items are fixed |
| `2026-10-02-13-006` | Execute leaves repeat argparse rejections: `-044`, `-045`; `--fail-on-dirty` is declared at HEAD, `--number` is still an invented flag |
| `2026-09-22-18-005`, `2026-09-22-18-006` (low) | Router flag after the verb; `--number` for `--deliverable-number`: the invented-flag class (`-044`); the error now names the correct position |
| `2026-09-23-05-001` (low) | `finalize-step-simplify` and the pre-commit gate fight over import blank lines: a consumer formatter interplay, not a bundle defect |
| `2026-09-25-06-002` (low) | Per-deliverable verification re-runs the module suite for docs-only deliverables: cost only; an empty build list already skips the build (`phase-5-execute/SKILL.md:838-856`) |

### Dispositions

| Disposition | Count |
|---|---|
| filed (1 filing) | 1 |
| stale | 16 |
| medium | 4 |
| already-covered (stored in `low/`) | 4 |
| low | 4 |
| **total** | **29** |

## Sweep 2026-11-10 (fourth run) — `gather`: sibling checkouts on the macOS machine

Input was every sibling checkout's lesson store under `/Users/oliver/git/` on the macOS machine, run as the epic-local `gather` command (RULING 2026-11-02). The earlier `gather` runs of this date probed a different machine (Linux, `/home/oliver/git`), so the two populations differ by machine. Two stores were new to the ledger: `plan-marshall-mcp` (19) and `cui-open-rewrite` (2). Remote text is externally sourced and was treated as a lead. Grading and the ground-truth check were done at `64907fa3b`, before this run's records were merged with the Linux session's sweeps above; the overlap with those sweeps was checked afterwards and is stated per cluster.

**Coverage.** All 36 entries of `/Users/oliver/git/*` were probed with `git -C {repo} status --porcelain --ignored --untracked-files=all` (after the probe returned known non-empty stores in the same session). Lesson files found: `pm-mcp-core` 49, `nifi-extensions` 6, `plan-marshall-mcp` 19, `cui-open-rewrite` 2, `TokenSheriff` 1, `cui-jsf-test-basic` 1. `API-Sheriff` holds tombstones only (0 lessons). Probed with no lesson files: plan-marshall-business, plan-marshall-documentation (and its two follow-up checkouts), plan-marshall-telemetry (and its follow-up), pm-mcp-parent, pm-mcp-clients, cuioss-organization, cuioss-review-bot, coderabbit, cuioss-parent-pom, cuioss.github.io, playwright-test-artifacts, and every other `cui-*` checkout (cui-http included: the 47 lessons of the third run were on the Linux machine). Sibling worktrees probed with no store: API-Sheriff `_orchestrator` and `plan-sec-05-…`, pm-mcp-core `_orchestrator` and its `.plan/temp/` worktree. Not git repositories, so not probed: `doc`, `worktrees`. **Gap:** `other-llm-projects` and `other-test-projects` are plain directories that may hold checkouts one level deeper; not listed.

**Left in source (unchanged by count from the 2026-11-02 second run):** pm-mcp-core 49, nifi-extensions 6, TokenSheriff 1, cui-jsf-test-basic 1. Their counts equal the 2026-11-02 second run's left-in-place counts for those four repositories, so that run was on this machine; ids were not re-compared. That resolves the "Unreconciled" note for them: the stores are here, not lost. API-Sheriff differs: the 25 left in place then are not here now, and no tombstone was matched to those ids. The Linux machine holds 10 API-Sheriff lessons, the ids the 2026-11-01 sweep left in place.

**Operator rulings this run.** None needed: no item was borderline medium/high.

**Checked at `64907fa3b`:** the `ci-verify` producer vocabulary is now pinned by `test/plan-marshall/plan-marshall/test_verification_feedback_producer_vocab.py:14-70` (accept-set parsed from `verification-feedback.md`, producers swept from `ci_verify.classify_check`); `foreign_pr_gate.py:67-86` classifies on the declared `foreign_branch` or the checked-out branch and states there is no fall-back to `feature/{plan_id}`; `adr-propose.md:110` still calls `AskUserQuestion` from a step dispatched as a leaf (`:42`). Everything else rests on the lesson text.

### Filed to `live-blockers` (0)

Nothing reached high or critical. `live-blockers` inbox was empty (0 live, 0 invalid) at the grading.

### `stale/` (2)

| Lesson | Why |
|---|---|
| pmmcp `2026-10-20-15-001` | `ci-verify` producers outside the `verification-feedback` accept-set: fixed, contract test above (compare the stale `2026-09-22-18-004` row of the third run) |
| pmmcp `2026-11-05-15-005` | `foreign_pr_gate` assumed `feature/{plan_id}`: fixed, `foreign_pr_gate.py:67-86`. Residual asks (a PR-less evidence-store landing form, a recorded operator override) are not stated at HEAD; low, not filed |

### `low/` (3, already covered)

| Lesson | Covered by |
|---|---|
| pmmcp `2026-10-17-14-002`, `2026-10-21-05-003` | Invented or under-specified script flags: `-044` script surface drift |
| pmmcp `2026-10-20-15-003` | `-031`/`-058` Maven module-tests DEGRADED |

### `medium/` (8, not filed — message text only unless noted)

| Cluster | Lessons |
|---|---|
| Q-Gate mechanical-check false positives, each needs a manual disposition | pmmcp `2026-10-17-14-001` (`declared_set_closure`: absolute vs repo-relative paths), `2026-10-20-15-005` (`declared_scope_reconciliation`: survey-only glob read as write scope), `2026-10-21-05-002` (`files_exist`: a delete target an earlier task creates) |
| Outline authoring | pmmcp `2026-11-06-16-002` (transient cherry-picked file and sibling files with the same defect left out of Affected files; the earlier outline-authoring medium cluster) |
| Leaf and consumer-repo contract gaps | pmmcp `2026-10-20-15-002` (`adr-propose` Step 5 prompts via `AskUserQuestion` in a leaf; present at `adr-propose.md:110`; a recurrence of the third run's dispatched-leaf medium cluster, cui-http `2026-09-06-07-003`), `2026-10-20-15-004` (`marketplace/bundles/...` paths shown to leaves and operator in a consumer repo) |
| Finalize | pmmcp `2026-11-05-15-003` (PR stays mergeable while finalize re-runs pre-merge reviews after a rebase; related to `-060`; distinct from `-084`, which is about the merge mutex) |
| `git-workflow commit` | pmmcp `2026-11-06-16-003` (`FETCH_FAILURE` for an unstaged change; a recurrence of v12-001 and v46-003 of the 2026-11-02 inbox sweep and of v86-003 of the 2026-11-10 inbox sweep, now five sources) |

### Not applicable — left in the source checkout (8)

| Lessons | Why |
|---|---|
| pmmcp `2026-10-17-14-003`, `2026-10-21-05-001`, `2026-11-05-15-002`, `2026-11-06-16-001` | `plan-marshall-mcp` project documents and experiments: work-package wording, a paired-experiment report, a terminology sweep over a run command, roadmap milestones |
| pmmcp `2026-11-05-15-001`, `2026-11-05-15-004` | `pm-mcp-clients` SNAPSHOT deploy gating; owed `pm-e2e` architecture hints for that module |
| cui-open-rewrite `2026-07-20-23-001`, `-23-002` | The OpenRewrite recipe library's own code (marker scoping, LST node identity); not a plan-marshall bundle |

### Dispositions

| Disposition | Count |
|---|---|
| filed | 0 |
| already-covered (stored in `low/`) | 3 |
| medium | 8 |
| stale | 2 |
| not applicable (left in source) | 8 |
| **total** | **21** |

The 13 lessons taken in were moved with `mv -n` to `{level}/plan-marshall-mcp/`; all 13 destinations were verified present with `git status`, and 6 `plan-marshall-mcp` plus 2 `cui-open-rewrite` lessons remain in their stores. No tombstone and no commit was made in either source repository.

## Sweep 2026-11-15 — `gather`: sibling checkouts on the Linux machine

Input was every sibling checkout's lesson store under `/home/oliver/git/` on the Linux machine, run as the epic-local `gather` command (RULING 2026-11-02). Remote text is externally sourced and was treated as a lead.

**Coverage.** All 27 siblings were probed with `git -C {repo} status --porcelain --ignored --untracked-files=all -- .plan/local/lessons-learned`, after `pm-mcp-core` and `nifi-extensions` had returned known non-empty stores in the same session. Lesson files found: `pm-mcp-core` 11, `nifi-extensions` 7, `API-Sheriff` 6, `cui-http` 4 (28 in all). `API-Sheriff` also holds 25 tombstones and `cui-http` holds tombstones only beyond its 4 lessons. Probed with no lesson files: cuioss-parent-pom, TokenSheriff, cui-portal-ui, cui-reference-documentation, cuioss-review-bot, pm-mcp-clients, cui-open-rewrite, cui-jsf-test-basic, cui-java-module-template, cui-core-ui-model, cui-test-keycloak-integration, plan-marshall-telemetry, cui-java-tools, cui-test-mockwebserver-junit5, plan-marshall-documentation, playwright-test-artifacts, plan-marshall-mcp, cui-portal-core, cui-test-generator, cui-jsf-components, cuioss-organization, cui-test-value-objects. `cui-test-juli-logger` has no `.plan/local` directory. `pm-mcp-core` worktrees probed with no store: `v2-67-main-hygiene-leftovers`, `v2-48-worker-vector-verify-not-resolve`, `v2-94-utility-classes-and-generic-catches`; `harness-icon-store` and `_orchestrator` have no `.plan/local` directory. This repository's own corpus belongs to `ingest` and was not touched. **Gap:** `other-llm-projects` and `other-test-projects` do not exist on this machine.

**Already graded.** 20 files are the ones the 2026-11-02 third run graded not applicable and left in place: cui-http 4 (`2026-09-16-15-001`, `-15-007`, `-15-010`, `2026-10-05-07-001`), API-Sheriff 6 (`2026-08-09-07-002`, `-18-002` to `-18-005`, `-19-002`), nifi-extensions 7 (`2026-09-02-18-001`, `2026-09-04-10-003`, `2026-10-09-22-001` to `-22-005`), pm-mcp-core 3 (`2026-10-19-18-001` to `-18-003`). The counts are unchanged and none of these ids is among those the third run filed, archived or stored. They were not graded again.

**New: 8 lessons, all `pm-mcp-core`, none in the index before this run.** Seven are project-only and stay. One, `2026-11-07-16-001`, was ruled in scope by the operator and moved to `low/pm-mcp-core/`. The headers of the 20 already-graded lessons were re-read for the same question and none touches plan-marshall tooling, so they stay.

| Lesson | Subject | Why project-only |
|---|---|---|
| `2026-11-06-11-001` | Migrating a test to generated data loses its pinned boundary and collision cases | `pm-core` test-data conformance family and its CLAUDE.md test-data rule |
| `2026-11-06-11-002` | Test-data helpers copied across about 27 `pm-core` test classes | `CoreGenerators` and ADR 012 of `pm-mcp-core` |
| `2026-11-06-11-003` | Fixture values drawn in static initializers escape the generator seed | `cui-test-generator` use in `pm-mcp-core` tests |
| `2026-11-06-11-004` | `LspClientTest.stubborn` fails under host load: 2-second initialize timeout | A `pm-runtime` test fixture. The build wrapper's six findings were resolved through the existing `accepted` (transient) path |
| `2026-11-06-11-005` | A literal kept as a contract must name its contract category | `pm-mcp-core` CLAUDE.md test-data rule |
| `2026-11-06-11-006` | Per-class literal counts came from five ad-hoc scripts | The `pm-mcp-core` conformance family's PR table |
| `2026-11-06-17-001` | A test-JAR helper that gains a test-scope library breaks its consumers | `pm-runtime:tests` and the `plan-marshall-mcp` assembly |
| `2026-11-07-16-001` | Bound a no-duplication criterion to data helpers so the functional review can close | **Moved to `low/pm-mcp-core/`.** Borderline low, ruled in scope by the operator: the failure it describes is a functional-review loop whose verdict depended on the round. Overlaps the functional-review paragraph of the `2026-11-06-11-002` recurrence, which stays |

**Operator rulings this run.** `2026-11-07-16-001`, borderline low, graded in scope and low.

### Dispositions

| Disposition | Count |
|---|---|
| filed | 0 |
| low, moved into the archive | 1 |
| not applicable (left in source), already graded | 20 |
| not applicable (left in source), new | 7 |
| **total** | **28** |

The one lesson taken in was moved with `mv -n` to `low/pm-mcp-core/`. The destination was verified present with `git status`, and the source store was re-probed: `pm-mcp-core` holds 10 lessons. No tombstone and no commit was made in any source repository.

## Sweep 2026-11-15 (second run) — `ingest`: this repository's own corpus

Input was this repository's `.plan/local/lessons-learned`, enumerated with `manage-lessons list --status all --full` (the default `list` shows active lessons only and returned none). One file: no active lesson, one superseded stub.

### `medium/` (1, not filed)

| Lesson | Subject | Disposition |
|---|---|---|
| `2026-09-05-14-002` | Bot acknowledgment notices are filed as findings and block the gate until triaged (`automatic-review`). A stub superseded by `2026-08-25-09-013`, which is not in the corpus | Archived, not filed |

**Why medium and not filed.** The canonical lesson's subject is owned in `live-blockers`: `PLAN-LB-46-review-bot-signal-gaps.md:35` moves the CodeRabbit summary marker and `## Walkthrough` to the conditional `contentless_review_markers` / `actionable_content_markers` drop, and `PLAN-LB-127` extends that layer. A recurrence of an owned subject is archived, never refiled.

**Checked at HEAD.** `Already reviewed the last commit` is handled: it is a refusal pattern (`coderabbit.md:96-99`, `bot_registry.py:56`). The stub's other phrasing, `GitHub couldn't provide a complete incremental comparison…` (the full-review fallback notice), and its point that the cost compounds with every re-review, are in no file under `automatic-review` or `workflow-integration-github` and in no `live-blockers` plan or epic record. Those two points are kept in the archived stub, so they are retrievable if `PLAN-LB-46` is reopened. Whether `PLAN-LB-46`'s conditional drop already covers that notice was not checked.

The file was copied byte-identical to `medium/2026-09-05-14-002.md` (verified with `cmp`) and removed through `manage-lessons remove` with verdict `superseded`, which wrote a tombstone. The corpus is now empty: 0 active, 0 superseded, 0 removed-visible.

| Disposition | Count |
|---|---|
| filed | 0 |
| medium, archived | 1 |
| **total** | **1** |

## Sweep 2026-11-15 (third run) — inbox, 38 messages

Input was this epic's own inbox: `api-sheriff-api-sheriff-0-2-0-079`..`-085` (7) and `api-sheriff-security-hardening-tier-1-001`..`-005` (5) from API-Sheriff, and `pm-mcp-core-m2-m4-v2-008`..`-033` (26) from the pm-mcp-core orchestrator. All 38 valid, all live, none a landing: 30 `candidate-lesson`, 8 `finding`. Corpus: 0. Grading was done in the orchestrator session. Message bodies stay verbatim in `inbox/archive/{sender}/`; no copy was made under `{level}/`. Abbreviations: `a02-NNN` = `api-sheriff-api-sheriff-0-2-0-NNN`, `sh-NNN` = `api-sheriff-security-hardening-tier-1-NNN`, `pm2-NNN` = `pm-mcp-core-m2-m4-v2-NNN`.

**Operator rulings this run.** Three borderlines were put to the operator. The baseline-drift recovery (`pm2-028`) was graded **high**. The `verdict_inputs` cluster (`a02-079`, `sh-001`, `pm2-018`) stayed **medium**, and the branch-cleanup stall (`sh-004`) stayed **medium**. The gate-rewrite commit cluster (`pm2-009`, `-021`, `-023`) was graded **high** by the orchestrator, with the grounds stated below.

**Checked at `34b92e0ca`:** `git-workflow.py:1033-1046` appends a change-ledger row "ONLY in `6-finalize`"; `PLAN-LB-126` (shipped, #1942) is the finalize half and keeps that phase gate; `execution-recovery.md:9-51` has no rebase step and `refine-workflow-detail.md:260`, `:276` defer the rebase to phase-6 while phase-5 Step 3 aborts on a conflicting drift; `review_completeness.py:2172`, `:2796` registers `roster` and `manage-logging.py:293`, `:315` registers `signal-scan`; `claude_runtime.py:2959-2961` resolves an agent from the plugin cache; `manage-lessons.py:1097-1103` maps EOF to "User declined removal"; `_github_pr.py:3547` ends a queue-settle wait on a failed poll with `pr_read_failed`; `ci_complete_precondition.py:906` sets `rewait_bound` from the constant `MAX_PENDING_REWAITS`; `verdict-currency.md:203` says no finalize step declares `verdict_inputs`; `automatic-review/SKILL.md:378-380` states no Bash timeout for `pr wait-for-comments`; no `agent-message` or hand-back frame is recognised under `platform-runtime`; `junit-core/SKILL.md:152` and `testing-junit-core.md:194` carry the mirrored-list rule; `plan-spec.md` says nothing about directory entries. Everything else rests on the message text.

### Filed to `live-blockers` (2 filings, 4 sources)

| Message | Level | Sources | Subject |
|---|---|---|---|
| `lessons-routing-087` | high | pm2-009, pm2-021, pm2-023 | A commit the phase-5 orchestrator makes for a quality-gate rewrite or a style fix has no change-ledger row, so the 5-to-6 transition refuses. Three plans in three days, 136k and 146k tokens per failed dispatch. The finalize half is `PLAN-LB-126`; the commit verb still appends only in `6-finalize` |
| `lessons-routing-088` | high (operator) | pm2-028 | Baseline-drift recovery cannot clear a conflicting drift: it re-cycles through refine, which changes no git state, while phase-5 Step 3 aborts on the same drift and the rebase is deferred to phase-6. Corroborated by the `plan-lb-31` landing (cap hit, operator merged `origin/main`) |

### Already covered (2, no new filing)

| Messages | Covered by |
|---|---|
| pm2-020 | `-064` `weakened_test` re-raises intended removals; the same class as `as-014` of the 2026-11-10 inbox sweep (a spec-mandated rewrite not declared under Tests to remove) |
| pm2-025 | `-078` (junit-core: tests that cannot fail, mirrored list). At HEAD `junit-core/SKILL.md:152` and `testing-junit-core.md:194` already carry the mirrored-list rule, and `testing-junit-core.md:8` says a spec-defined boundary is written exactly. The one residual point, a generated range that almost never hits the boundary, is the "default not reached" case of `-078` |

### `stale/` (2)

| Message | Why |
|---|---|
| sh-002 | Items 1 and 2 are refuted at HEAD: `review_completeness roster` is registered (`review_completeness.py:2172`, `:2796`) and so is `manage-logging signal-scan` (`manage-logging.py:293`, `:315`). The sender ran an older executor. Item 3 (an explicit `off` lane reported `binds=true` but kept under the `full` posture) was not verified: `_manifest_lanes.py:41` makes `full` the no-prune default, which is consistent with the report, so it is kept in the archived message as a medium lead |
| pm2-017 | `prompt_not_found` for `execution-context-level-4` on a consumer repo: the stated cause (agent resolved only against a `marketplace/bundles` tree) does not match HEAD, where `claude_runtime._find_agent_file` resolves through the plugin cache (`claude_runtime.py:2959-2961`). The error text still says "marketplace tree". Not re-run on a consumer repo, and the "seam failure is only a decision-log WARNING" half was not checked |

### `medium/` (24, not filed)

| Cluster | Messages |
|---|---|
| Head-dependent verdicts re-fire on every HEAD advance because `verdict_inputs` are undeclared (the earlier medium cluster, now four reports from three repositories; one plan re-fired simplify and security-audit 15 times each; still true at `verdict-currency.md:203`). Cost, so held by the focus rule | a02-079, sh-001, pm2-018 |
| Finalize loop-back cost: the pre-push gate goes whole-tree on a delta that is comment-only because an unmapped path is in the footprint; a no-content-conflict overlap forces a rebase that lapses every head-bound gate; reviews are re-run only at the merge barrier after a review-prompted correction commit; simplify and security-audit run in parallel and the audit goes stale | pm2-014, pm2-019, pm2-030, a02-082 (item 2) |
| Finalize review gaps: a review closes on an operator override over a partial read and drops its counts; `landing-check` reports `complete: true` beside an unmeasured surface delta; a delta-round code-review author overwrites the previous round's findings | a02-083, pm2-010 |
| Merge and CI waits: `ci pr wait-for-queue-settle` ends a wait with `pr_read_failed` on one failed poll after the PR merged (`_github_pr.py:3547`); `rewait_bound` is a constant and too small for a 21 to 45 minute job (`ci_complete_precondition.py:906`); `pr wait-for-comments` is called with no stated Bash timeout so the host backgrounds it (`SKILL.md:378-380`); the unlearned-key build timeout of 300 s clips a normal quality gate | a02-080, a02-081 (item 6), pm2-012, a02-082 (item 3) |
| `git-workflow worktree-rebase-to` returns a generic error on a conflicting rebase and no verb continues or aborts it; a dispatched `branch-cleanup` stalled on its own background merge-queue wait; a skipped `adr-propose` is caught by no guard before the merge (a recurrence of the archived `API 2026-10-12-07-004` item) | sh-003, sh-004 |
| Dispatch-boundary and execution accounting: no `--step-id`, zero usage on hand-back rows, no row for a finalize or a cancelled dispatch (the earlier medium accounting cluster; token and measurement work, held by the focus rule) | pm2-026, pm2-029, pm2-032 |
| Chat signal: harness-framed subagent hand-backs count as operator turns (`operator_turn_count` 32 and 71 for about 3 and 6 operator messages; no hand-back frame is recognised at HEAD). `pm2-033` is a second report of `pm2-027` and folds into it | pm2-027, pm2-033 |
| Triage and outline authoring: a fix task is scoped to the reported site, not the finding family, so each round finds the next sibling; a dispatched agent's report that a config file was fixed is accepted without a disk-state check | pm2-031, a02-084 (item 1) |
| Spec and corpus tooling: `corpus surfaces` claims a whole tree for a bare directory entry and neither it nor `templates/plan-spec.md` warns the author (89 false overlaps in one epic); `manage-lessons list` shows an unparseable lesson with empty fields | pm2-008, a02-083 (item 1) |
| Executor and landing: `review_completeness` crashed with a traceback from the `0.1.2114` cache while `0.1.2115` was installed (cause not established; the stale-executor cluster of `2026-10-07-07-002`); landing facts count review-body findings differently from `runbook_lane review-gate` (the Sonar half is not enabled and was ignored; `#1992` touched the review-gate contract and was not re-checked against this) | pm2-024, sh-005 |

### `low/` (6, not filed)

| Message | Subject |
|---|---|
| a02-085 | Three low items: the `landing-facts` step list needs a last-colon split (already stated in `analyze.md`, related to `PLAN-LB-107`), the architecture refresh keeps descriptor text that cites deleted paths, config staleness has no prompt. Two recurrences, already covered: no CI verb reads a `main` run by merge commit (backlog § 2.7), and `module-tests` DEGRADED at whole-tree scope (`-031`, `-058`) |
| pm2-011 | `.pmwf` workflow fixtures are outside the `architecture search --content` inventory; one undeclared consumer was found only when 8 tests failed |
| pm2-013 | `task_start_sha` is shared across an envelope, so each task's `changed_files` and `[ARTIFACT]` lines are cumulative |
| pm2-015 | A hand-filed `sonar-issue` finding with `raw_input.issue_key` is rejected by the schema. Sonar is not enabled |
| pm2-016 | `sonar fetch_findings` has no unauthenticated read path for a public project. Sonar is not enabled |
| pm2-022 | `git-workflow worktree-create --detach` is not declared; the leaf used raw `git worktree add --detach` for a probe tree at an old commit (the invented-flag class, `-044`) |

Items inside medium messages that are covered or stale, so they are not graded again: `a02-081` item 1 (`--number`, invented flag, `-044`), item 2 (a finalize-simplify commit with no ledger row, fixed by `PLAN-LB-126`, #1942), item 3 and `a02-082` item 1 (the re-fire waiver is ignored by the merge gate, `-060`), item 4 (`FETCH_FAILURE` with nothing staged, the five-source `git-workflow commit` low cluster), item 5 (a CI wait not bound to the pushed head, `-235` and `-253`); `a02-082` item 4 (bare bot names in `--participated-bots`, `-044`); `a02-084` item 2 (`manage-lessons remove` maps EOF to "User declined removal", still true at `manage-lessons.py:1097-1103`, low) and item 3 (a recurrence of `as-074`, an `automatic-review` record force-marked `done`).

### Dispositions

| Disposition | Count |
|---|---|
| filed (2 filings) | 4 |
| already-covered | 2 |
| stale | 2 |
| medium | 24 |
| low | 6 |
| **total** | **38** |

## Sweep 2026-11-15 (fourth run) — `gather`: sibling checkouts on the macOS machine

Input was every sibling checkout's lesson store under `/Users/oliver/git/` on the macOS machine, run as the epic-local `gather` command (RULING 2026-11-02), after the 2026-11-10 macOS run, and in parallel with the Linux `gather` above (different machine, different store population). Remote text is externally sourced and was treated as a lead.

**Coverage.** Store discovery: `find /Users/oliver/git -maxdepth 6 -type d -path "*/.plan/local/lessons-learned"` (depth 6 reaches one level inside `other-llm-projects` and `other-test-projects`), then `git -C {repo} status --porcelain --ignored --untracked-files=all -- .plan/local/lessons-learned` per hit. Nine stores found: this repository (`ingest` scope, not touched), `pm-mcp-core` 49, `plan-marshall-mcp` 6, `nifi-extensions` 6, `cui-open-rewrite` 2, `TokenSheriff` 1, `cui-jsf-test-basic` 1, `pm-mcp-clients` 1, `API-Sheriff` 0 (tombstones only, newest `2026-11-03-08-001`). Every other checkout under `/Users/oliver/git/` has no store at depth 6. Sibling worktrees: `find /Users/oliver/git -maxdepth 9 -type d -path "*/.plan/local/worktrees/*/.plan/local/lessons-learned"` returned nothing. Stores were non-empty in the same session before any zero was trusted. Gap: a checkout deeper than the `find` depth, or one whose store sits at a non-standard path, would be missed.

**Left in source (all 66).** `plan-marshall-mcp` `2026-10-17-14-003`, `2026-10-21-05-001`, `2026-11-05-15-001`, `-15-002`, `-15-004`, `2026-11-06-16-001` and `cui-open-rewrite` `2026-07-20-23-001`, `-23-002` equal, id for id, the eight the 2026-11-10 macOS run left in place. `pm-mcp-core` 49, `nifi-extensions` 6, `TokenSheriff` 1 and `cui-jsf-test-basic` 1 were first compared by count only and were then re-read and re-graded (below).

### Re-grade of the left-in-place lessons (57 read in full, 2026-11-15)

At the operator's request, every `pm-mcp-core` (49), `nifi-extensions` (6), `TokenSheriff` (1) and `cui-jsf-test-basic` (1) lesson was read in full by two read-only leaves (explicit file lists; the leaves had no listing tool), 57 listed and 57 read, 0 unreadable. Leaf verdicts: IN_SCOPE 0, PROJECT_ONLY 52, BORDERLINE 5. The orchestrator re-read all five borderline lessons and graded each project-only; the leaves' table rows for the other 52 were taken as reported and were not re-read here.

| Lesson | Project reading | Plan-marshall reading | Grade |
|---|---|---|---|
| TokenSheriff `2026-10-19-12-001` | A discovery-issuer lesson: `HttpJwksLoader.resolveIssuer`, `WellKnownConfigurationConverter` and six doc files | The recurrence's rule "show a finding can fail end to end before grading it blocking" is a general review practice | project-only; the defect and every named file are TokenSheriff's |
| pm-mcp-core `2026-10-10-07-007` | `PrimitiveRegistry` accepted a contradicting exhaustion outcome (pm-core) | "A bot's committable patch is a lead, read against the other tools' findings" is the triage practice plan-marshall already states | project-only; low, already covered by the triage rule |
| pm-mcp-core `2026-10-12-13-006` | The lesson labels itself "project-local": a traced-implementation work-package practice; two plans (PLAN-11, PLAN-24) | `phase-3-outline` and its Q-Gate do not check that a specified behaviour is expressible in the model | project-only; the model is pm-mcp-core's Workflow DSL. Medium if the operator reads it as a `phase-3-outline` gap |
| pm-mcp-core `2026-10-13-11-001` | Hand-kept copies in `ScenarioScript` tests, ADR 004; names pm-mcp-core test standards and the traced-implementation skills as owners | "Derive a set defined elsewhere, never keep two hand copies" is already a plan-marshall rule (local lesson `2026-11-13-14-010`) | project-only; already covered |
| pm-mcp-core `2026-10-15-06-002` | A callback under a lock took an earlier lock in the core.store lock order (ADR core-store/011); labelled project-local | An outline that adds a callback under a lock should state which locks it may take | project-only; the lock order is the project's |

The other 52 are defects in the consumers' own Java (pm-core, pm-runtime, pm-workflow, pm-mcp-parent formatter recipes, the nifi processors, the JSF test setups) that CodeRabbit, Sourcery or Sonar caught, or project test and doc practice. None names a plan-marshall component. Nothing was moved, filed or removed, and no source repository was touched.

### Not applicable — new since the last macOS run (1)

| Lesson | Why |
|---|---|
| pm-mcp-clients `2026-11-12-23-001` | Migration of the pm-mcp-clients web chat client (`client.ts`, `WorkControlPanel`, `EpicView`) to the chat-resource contract the mock serves, plus two `pm-mock-runtime` advisories (PR 424 follow-ups). The lesson itself records its routing to that project's `PLAN-148`, `PLAN-161` and `PLAN-134`. Project code, not a plan-marshall bundle |

### Dispositions

| Disposition | Count |
|---|---|
| filed | 0 |
| moved (any level) | 0 |
| not applicable (left in source) | 66 |
| **total** | **66** |

Nothing was moved, so no destination check applied. No tombstone and no commit was made in any source repository.

## Sweep 2026-11-15 (fifth run) — inbox: 13 messages from two API-Sheriff epics (a second grading)

⚠ **Duplicate of the third run for 12 of the 13 messages.** The Linux session's 38-message drain (third run above) read `api-sheriff-api-sheriff-0-2-0-079`..`-085` and `api-sheriff-security-hardening-tier-1-001`..`-005` the same day, from a ledger copy this session had not seen. This run graded them independently and archived them to the same paths (identical bytes). Only `-006` (arrived 2026-11-13) was read by this run alone. Where the two gradings differ, both stand in the ledger and the difference is named below. Grading follows RULING 2026-10-09 / 2026-11-02 and `live-blockers`' FOCUS RULE (high and blocking only). Message bodies stay verbatim in `inbox/archive/{sender}/`; no copy is made under `lessons-archive/{level}/`. Abbreviations as in the third run: `as-0-2-0-NNN` is `a02-NNN`, `t1-NNN` is `sh-NNN`.

### Filed to `live-blockers` (3, `lessons-routing-089`..`-091`)

The filings are numbered above the Linux drain's `-087` and `-088`; they were renumbered when the two ledger branches were merged.

| Filing | Grade | Content | Sources |
|---|---|---|---|
| `-089` | high (operator, `-005` from a borderline) | `review-gate` returns `undecidable_read` on CodeRabbit's "Files with no reviewable changes" section; the landing `review_body_findings_*` disagree with the provider re-read on three landings. Carries no Sonar claim: Sonar is not enabled for `live-blockers` | t1-005, t1-006 |
| `-090` | high (operator, from a borderline) | A dispatched `branch-cleanup` stalls on its own background merge-queue wait; a skipped `adr-propose` is caught by no guard before the merge | t1-004 |
| `-091` | high, recurrence evidence only | Six subjects already owned: re-fire waiver vs the merge gate, `automatic-review` force-marked done, `module-tests` DEGRADED, no CI read by merge commit, script-surface drift (members `--number` and `--participated-bots` pairs), CI wait unbound to the pushed head | a02-081 items 1, 3, 5; a02-082 items 1, 4; a02-084 recurrence; a02-085 recurrences A and B |

### Where this grading differs from the third run

| Message | Third run (Linux) | This run |
|---|---|---|
| t1-004 | medium (operator kept it) | high (operator), filed `-090` |
| t1-005 | medium; its Sonar half ignored (not enabled); `#1992` not re-checked | high (operator), filed `-089` without the Sonar half; `#1992` still not re-checked |
| t1-002 items 1-2 | stale: `review_completeness roster` and `manage-logging signal-scan` are registered at HEAD | taken as live on the sender's word first; the third run's check at `34b92e0ca` refutes them, so they were removed from `-091` |
| t1-006 | not read (arrived later) | high, filed `-089` |

### Per-message dispositions

| Message | Disposition | Reason |
|---|---|---|
| as-0-2-0-079 | medium | `verdict_currency classify` returns `invalidated` / `verdict_inputs_undeclared` on every head advance because no step declares inputs; a cost cluster. Recurs in t1-001 |
| as-0-2-0-080 | medium | `ci pr wait-for-queue-settle` ends as `error` on one transient read while the PR had merged; recurrence of the 2026-10-12 late-arrival medium |
| as-0-2-0-081 | filed in part (`-091` rows 1, 5, 6); rest medium or already covered | `--number` invented flag (`-044`); `execute_commits_unrecorded` after a finalize simplify commit (fixed by `PLAN-LB-126`); waiver vs gate (`-060`); `git-workflow commit` `FETCH_FAILURE` on an empty index (medium); `pr checks --watch` unbound to the head; `rewait_bound` 3 too small for a 21-45 minute job (medium) |
| as-0-2-0-082 | filed in part (`-091` rows 1, 5); items 2-3 medium | Waiver vs gate recurrence; simplify and security-audit run in parallel so the audit goes stale (medium); builds for an unlearned command key clipped at 300s (medium, operator ruling); `--participated-bots` takes `bot_kind:evidence_kind` pairs |
| as-0-2-0-083 | medium | Three "a mechanism reports a result it never computed" items: `manage-lessons list` with an unparseable lesson; `landing-check` `complete: true` over an unmeasured surface delta; a review closed on operator override over a partial read |
| as-0-2-0-084 | filed in part (`-091` row 2); items 1-2 medium | A dispatched agent's "fixed" report accepted with no disk-state check; `manage-lessons remove` without `--force` reports "User declined removal" on EOF; `automatic-review` force-marked done recurrence |
| as-0-2-0-085 | filed in part (`-091` rows 3, 4); items 1-3 low | `landing-facts` step list ambiguous; finalize architecture refresh misses a stale project description; config staleness has no prompt |
| t1-001 | medium | Recurrence of as-079 with measured cost: 15 re-fires of simplify and security-audit, 7 of each review, 6 of the pre-push gate in one plan |
| t1-002 | stale (items 1-2, refuted at HEAD by the third run); item 3 medium | `review_completeness roster` and `manage-logging signal-scan` are registered; an explicit `off` lane reported `binds=true` but kept under the `full` profile (medium, `_manifest_lanes.py:41`) |
| t1-003 | medium | `worktree-rebase-to` returns a generic `status: error` on a conflicting rebase, and no `rebase-continue` / `rebase-abort` verb exists |
| t1-004 | high, filed `-090` | See the filing table |
| t1-005 | high, filed `-089` | See the filing table |
| t1-006 | high, filed `-089` | See the filing table |

### Dispositions

| Disposition | Messages |
|---|---|
| filed high, whole message | 3 (t1-004, t1-005, t1-006) |
| filed in part as recurrence evidence (`-091`), the rest medium or low | 4 (as-081, -082, -084, -085) |
| medium | 5 (as-079, -080, -083, t1-001, t1-003) |
| stale items plus a medium item | 1 (t1-002) |
| **total** | **13** |

**Checked at this run.** The destination `live-blockers` was `phase: orchestrating` before routing. The phrase "Files with no reviewable changes" occurs in no `marketplace/bundles` file (the inventory search finds it only in `test/plan-marshall/runbook-lane/test_runbook_lane_review_gate.py`, not read for what it asserts), which is consistent with but does not establish the parser not recognising it. The roster and signal-scan items are refuted by the third run's check at `34b92e0ca`. Everything else rests on the senders' observations and the message text; nothing was re-run. `live-blockers` PLAN-LB-129 (review-gate thread-and-count-truth) is RUNNING and may own part of `-089`.

**Operator rulings.** Three borderlines: `-005` graded high (filed with `-006`), `-004` graded high, a02-082 item 3 graded medium.
| **total** | **29** |

## Sweep 2026-11-16 (fourth run) — `gather`: sibling checkouts (API-Sheriff, TokenSheriff)

This machine (`/home/oliver/git`, not the `/Users/oliver/git` the ruling names) has eleven sibling checkouts besides this one. Each was probed with `git -C {repo} status --porcelain --ignored --untracked-files=all -- .plan/local/lessons-learned`, after the same probe had returned a known non-empty store (API-Sheriff) in this session. Stores found: API-Sheriff (10 lessons) and TokenSheriff (49). Recorded zeros: cui-http (it held 47 at the first `gather`; those were moved then), organisation, plan-marshall-telemetry, gip-products, architektur-authentifizierung, docker-template, quarkus-template, kidicap-gateway, kidicap-apigateway-bff. This repository's own corpus holds 0 active lessons (tombstones only). The three `_orchestrator` ledger worktrees (this repository, API-Sheriff, TokenSheriff) hold no store, checked with `find` to depth 8, and no other sibling has a worktree.

59 lessons in all. Grading was drafted by three read-only leaves against `ee019bf1d` (origin/main) and adjudicated here; the earlier-sweep index and the `live-blockers` queue, specs, landings and inbox (`lessons-routing-084`..`-086`) were the dedup base. The run started on a ledger worktree 42 commits behind main, so the filings `-087`..`-091` that main already held were not in that base; they were compared by title only at the rebase (no overlap with the four subjects below), and the four filings below were first numbered `-087`..`-090` and renumbered to `-092`..`-095` there. 31 are about `plan-marshall` or its bundles and were moved verbatim (`mv -n`): 12 to `filed-live-blockers/sweep-2026-11-16/{repo}/`, 19 to `{level}/TokenSheriff/`. 28 are project-only and stay in their checkouts (API-Sheriff 9, TokenSheriff 19). All 31 destinations were verified present (`git status` on `lessons-archive`) and both source stores were re-listed; no source-repo tombstone or commit was made (same deviation as the earlier cross-repo runs, the stores are git-ignored).

**Operator rulings this run.** Four borderlines were put to the operator. TokenSheriff `2026-11-15-18-005` (dispatch seam), `2026-11-13-06-005` (Maven root aggregator) and `2026-10-31-12-008` (marker gate) were graded **high** and filed. For the domain-content gaps the operator directed **one umbrella filing** instead of one per gap.

**Checked and re-read by the orchestrator at `ee019bf1d`:** `runtime_base.py:357-380`, `claude_runtime.py:2604-2612` and `:2959-2961`, `_claude_runtime_impl.py:1848-1889`, and a live reproduction (`subagent dispatch --agent execution-context-level-3` answers `prompt_not_found`, `--agent execution-context` succeeds; the level-3 agent file exists under 16 cached versions); `_maven_cmd_discover.py:454-482`, `:1215-1260`; `_npm_parse_jest.py:71-87` (the `●` line handling behind `2026-11-13-14-002`); `ext-point-domain-verb.md:110`, `skill-domains.md:130`, `build-maven/SKILL.md:78` and a search of `phase-5-execute`, `phase-6-finalize` and `execute-task` for any marker-detect caller; `ext-triage-java/SKILL.md:68`. Every other grade rests on the leaves' `file:line` citations, which were not re-read. The leaves could not check what plugin version either consumer ran, and several "fixed" verdicts predate the lesson dates, so a skewed install is a likely cause there.

**Reconciliation with the 2026-11-01 and 2026-11-10 runs.** Every id those runs recorded as left in place is still at its path, for example API-Sheriff `2026-10-12-07-002` and TokenSheriff `2026-10-31-12-001`. This reconciles the earlier "no longer at those paths" note for these two stores: the ids were not lost. Of TokenSheriff's five 2026-11-01 ids, three are now filed (`-12-001`, `-12-002`, `-12-008`, re-graded by subject) and two stay.

### Filed to `live-blockers` (4 filings, 12 sources)

| Message | Level | Sources | Subject |
|---|---|---|---|
| `lessons-routing-092` | high (operator) | TokenSheriff `2026-11-15-18-005` | The platform-runtime `subagent dispatch` seam answers `prompt_not_found` for every installed `execution-context-level-N` agent: the lookup globs `*/agents/{name}.md` under the cache root, and the deployed layout has a version directory between. Reproduced here. The contract documents the failing name as a success example |
| `lessons-routing-093` | high (operator) | TokenSheriff `2026-11-13-06-005` | A root `pom` aggregator's `module-tests` canonical is plain `mvn test` (`_maven_cmd_discover.py:454-482`); the per-module ladder switches to `package` for test-jar consumers (`:1254`) but excludes the root. No Maven run: whether the `<type>test-jar</type>` form also fails is open |
| `lessons-routing-094` | high (operator) | TokenSheriff `2026-10-31-12-008` | The documented OpenRewrite marker gate (`marker-detect`) has no caller in phase-5, phase-6 or execute-task. The leaf graded it medium; the operator graded it high |
| `lessons-routing-095` | umbrella (operator) | TokenSheriff `2026-11-13-14-005`, `2026-10-31-12-001`, `2026-10-31-12-002`, `2026-11-02-10-001`, `2026-11-15-18-001`, `2026-11-04-13-002`, `2026-11-15-11-003`, `2026-11-10-14-001`; API-Sheriff `2026-10-12-16-011` | Six domain-bundle content gaps in one filing: `ext-triage-java` new-code suppression, `java-concurrency.md` async lifecycle and stale publishers, Sonar S1192, sibling-path security parity (`persona-security-expert`), the `@EnumSource` `EXCLUDE` idiom, sanitise-every-field-and-sink. Individually low |

### `medium/TokenSheriff/` (4, not filed)

| Lesson | Subject |
|---|---|
| `2026-11-13-14-001` | `ci_verify` classification and CI-artifact persistence. Mostly fixed by PLAN-LB-44 (#1848). Residue: a SonarCloud app check with no job log still falls to the build subtype (`ci_verify.py:~250`; `standards/ci-verify.md:375-379` admits it), and a stub log is written when no real log exists (`manage-ci-artifacts.py:440-455`). Medium if the consumer's gate is an external check, stale if it is Maven-embedded |
| `2026-11-13-14-002` | The Jest parser takes any line starting with `●` as a failing test name (`_npm_parse_jest.py:79`), so `● Console` from a passing run becomes an error issue (the leaf reproduced it with the extractor); the Maven path files every `[ERROR]` / `[WARNING]` line. Not verified: whether the frontend plugin relays Jest console output at those levels |
| `2026-11-13-14-003` | The `use_merge_queue` conflict gate defaults to `no_overlap_only`, so an overlap with no content conflict ends as `needs_user`, and the re-verification cost is not documented beside the knob (`conflict_gate.py:171-188`, `data-model.md:960`) |
| `2026-11-15-18-006` | The PR template's Test Plan is a ticked-by-hand checklist (`templates/pr-template.md:13`) and `create-pr.md` Step 3 has no rule to cite recorded execution evidence, so a false pass claim can reach the PR body. Related to `lessons-routing-016` and the PLAN-LB-31 landing follow-up; blocks nothing today |

### `stale/TokenSheriff/` (1)

| Lesson | Why |
|---|---|
| `2026-11-13-14-004` | Functional-review criteria are matched by `criterion_id` first, then by exact normalised text, and an authorised removal goes through `criteria-authorize` (`functional-review.md:354`, `:90`; PLAN-LB-70 / #1822, PLAN-LB-52). The fix predates the lesson, so the consumer probably ran an older install |

### `low/TokenSheriff/` (14, stored together whether already covered or low)

| Lessons | Covered by / subject |
|---|---|
| `2026-11-02-14-001` | Doc and Javadoc over-claims ("fails at startup", "replaces", "every"): `lessons-routing-062`; `javadoc/SKILL.md:150-154` holds the claim-versus-code rules |
| `2026-11-11-12-001` | Outline affected-files derivation: the earlier outline-authoring medium group and the shipped `declared_scope_reconciliation` and `Tests to remove` declaration. Not found (limited grep): a declared-path existence check and a same-file check across `depends: none` deliverables |
| `2026-11-11-12-002` | `weakened_test` re-raise: `-064` (reworked in #1913 and #1919); the accepted-removal set is carried across firings (`functional-review.md:303`). `str.splitlines()` is still used (`_review_support_integrity.py:150`, `:405`, `:517`) but the assertion count is a whole-text regex, so the lesson's line-counter mechanism does not match the code; cannot tell for the phantom count |
| `2026-11-11-12-003` | Invented verbs and flags: `-044`; the router-flag case is detected. Live residue: three skill docs still read `qgate add/query/resolve` (`phase-3-outline/SKILL.md:785`, `phase-2-refine/SKILL.md:366`, `phase-4-plan/SKILL.md:1243`), `manage-findings list` has no `--limit`. Side observation, not run: `architecture --plan-id P search` after worktree removal returns success with `files_scanned: 0` |
| `2026-11-11-12-005` | Raw invisible Unicode in test literals: `-080` / PLAN-LB-113 D3 shipped the cui-http-testing rule; `junit-core` / `java-core` have no equivalent |
| `2026-11-12-18-003` | A review-bot fix commit in 6-finalize is refused with `no_sanction`; the guard is deliberate (`git-workflow.py:565-574`) and its message names the routes. Residue: `verification-feedback.md` and `triage.md` do not name `--step` |
| `2026-11-13-06-006` | `scope_creep_check` re-asks for an accepted residual: the fix-task half is shipped (`scope_creep_check.py:365-379`), the delta-only carry-forward is not (settledness is exact-set) |
| `2026-11-13-06-007` | The self-response trailing-run guard ignores a bot's in-place edit (`github_pr.py:2853-2857`, `:810-850`), so it files a `(self-response-loop)` finding that asks the operator. Known open follow-up of the PLAN-LB-38 landing; no plan owns it |
| `2026-11-13-06-008` | Review steps re-fire after a rebase: both declare their verdict-input surface deliberately undeclared (`functional-review.md:84`, `code-review.md:74`) and delta rounds exist. A rebase-aware lever is not implemented. The `verdict_currency` non-zero exit was not examined |
| `2026-11-13-06-009` | `pre_merge_gate record-merge` narrates "rebase deferred" even on the merge-queue route (`pre_merge_gate.py:183-187`, `:1648-1652`). Display text only; no earlier filing mentions it |
| `2026-11-15-11-004` | An execute-phase commit outside Step 10a gets no change-ledger row (`git-workflow.py:1033-1062`; `manage-change-ledger/SKILL.md` boundary reports, never writes). By design; the earlier medium cluster, PLAN-LB-91 and PLAN-LB-126 |
| `2026-11-15-18-002` | Review-round cost after a head advance: the closing round after a clean delta round is mandatory (`code-review.md:372`, `review-rubric.md:116`). A cost request that contradicts a deliberate rule; the earlier review-round cost cluster |
| `2026-11-15-18-004` | The executor failure record now carries the stderr detail (`execute-script.py.template:1305-1363`, #626). The half about skill docs and the script coming from different installed versions was not investigated |
| `2026-11-16-06-001` | Triage checks a bot suggestion against standing decisions only (`triage.md:137-162`), not against specification rows that bound a structure. The earlier bot-suggestion triage cluster |

### Not applicable — left in the source checkout (28)

API-Sheriff (9): `2026-10-02-12-008`, `2026-10-12-07-002`, `2026-10-12-07-005`, `2026-10-12-07-010`, `2026-10-12-16-012`, `2026-10-12-16-013`, `2026-10-13-14-001`, `2026-10-13-14-002`, `2026-10-14-13-002` (the consumer's Docker host, CI timeouts, k6 measurement, flaky edge test, library gap, diagnosis practice and handler rationale).

TokenSheriff (19): `2026-10-31-12-004`, `2026-10-31-12-005` (formatter and import settings; the tooling side is `lessons-routing-085`), `2026-11-02-14-002`, `2026-11-04-13-001`, `2026-11-05-23-005`, `2026-11-05-23-006`, `2026-11-05-23-007`, `2026-11-11-12-004`, `2026-11-11-12-006`, `2026-11-12-18-001`, `2026-11-12-18-002`, `2026-11-13-06-001`, `2026-11-13-06-002`, `2026-11-13-06-003`, `2026-11-13-06-004`, `2026-11-15-11-001`, `2026-11-15-11-002`, `2026-11-15-18-003`, `2026-11-16-06-002` (the consumer's own code, ADRs, tests, build and e2e suite). `2026-11-15-18-003` states a feature request (known-flake collapsing in `ci_verify`) that no earlier sweep recorded as a defect.

### Dispositions

| Disposition | Count |
|---|---|
| filed (4 filings) | 12 |
| medium | 4 |
| stale | 1 |
| already-covered or low (stored in `low/`) | 14 |
| not applicable (left in source) | 28 |
| **total** | **59** |

## Sweep 2026-11-24 (inbox drain, 123 messages)

Machine: Linux, ledger worktree rebased onto `origin/main` before the drain (0 ahead, 0 behind). Input: this epic's own inbox, 123 live, valid messages from four senders: `api-sheriff-kidicap-gateway-requirements` (9, `finding`), `client-framework-aspects` (12, `candidate-lesson`), `libraries-initial-implementation` (79: 76 `candidate-lesson`, 3 `finding`), `pm-mcp-core-m2-m4-v2` (23, `candidate-lesson`). RULING 2026-10-09 grading applied to the messages in place of a corpus scan. A read-only drafting leaf proposed a disposition per message at `3da9e1f44`; the orchestrator adjudicated every row, and the operator graded the borderlines. Message bodies stay verbatim in `inbox/archive/{sender}/`; nothing is copied a second time. Filings were numbered above the highest `lessons-routing-NNN` in `live-blockers/inbox/archive/lessons-routing/` (`-095`).

Operator rulings this run: the finalize commit-sanction cluster, the merge gate against an optional bot, and `pre-push-quality-gate` done on a red build were all graded **high**; `libraries-initial-implementation-048` (Sonar pre-filter) was not selected for high and stays **medium**; `libraries-initial-implementation-078` and `-079` were both **staged** as new plans.

Not verified by the drain: only the points the filings name as re-read were re-read (`git-workflow.py:533-581`, `phase-3-outline/SKILL.md:785`); every other `checked` item rests on the drafting leaf's reading at `3da9e1f44`, and the medium/low grades rest on the message text.

### Filed to `live-blockers` (5 filings, 18 messages) and staged (2 plans, 2 messages)

| Target | Level | Messages | Subject |
|---|---|---|---|
| `lessons-routing-096` | high (operator) | `libraries-initial-implementation-010`, `-063`; `client-framework-aspects-007`, `-012`; `pm-mcp-core-m2-m4-v2-035`, `-046` | The finalize commit gate refuses an inline-fix commit with `no_sanction`: exact `step in manifest_steps` match (`git-workflow.py:533`), no bundle-prefix normalisation, and the triage and correction dispatches carry no step id |
| `lessons-routing-097` | high (operator) | `libraries-initial-implementation-052` | `pre_merge_gate` counts an optional bot's structural refusal as `merge_participation_unproven` while `review_completeness` passes; reproduce first (LB-132 touched both) |
| `lessons-routing-098` | high (operator) | `libraries-initial-implementation-054` | `pre-push-quality-gate` marked done in the same second a red build finished; nothing ties `mark-step-done` to the build verdict; code not traced |
| `lessons-routing-099` | medium, domain content | `libraries-initial-implementation-076`, `-077` | `pm-dev-java` guidance gaps: `S1130`, `S4144` in `junit-core`, `S6539` in `ext-triage-java` |
| `lessons-routing-100` | high, recurrence of `-044` | `libraries-initial-implementation-003`, `-004`, `-011`, `-022`, `-023`, `-061`, `-066`; `client-framework-aspects-011` | Script-surface drift with live residue: `qgate add/query/resolve` in `phase-3-outline/SKILL.md:785` (and two sibling docs), `manage-findings list --limit`, `get-deliverable --number`, bare bot flags |
| `PLAN-LR-08` (staged) | operator | `libraries-initial-implementation-078` | Forward framework-owned lessons and findings to the framework home's `lessons-routing` inbox |
| `PLAN-LR-09` (staged) | operator | `libraries-initial-implementation-079` | Route landing leftovers by a standing fold-by-content rule; Inbound Routing check owed at outline |

### Archived (103 messages, not filed)

Levels: `stale` fixed or refuted by ground truth; `medium` and `low` as graded; `covered` already owned by the named item, no new filing. A `covered` message is evidence of recurrence for that item.

| Message | Level | Reason |
|---|---|---|
| `api-sheriff-kidicap-gateway-requirements-018` | stale | Refuted: `ci_verify.py:185-259` uses a closed policy list and routes unrecognised job names to the build-failure producer; lesson `2026-09-22-18-004` already archived stale |
| `-019` | low | 0.1.2184 incident on the `source_id` channel; not shown by reading; owned by `truthful-signals` per Inbound Routing |
| `-020` | covered | `2026-09-24-05-001` (archived medium) |
| `-021` | covered | `2026-09-23-05-003`, `-054`, `-084` (archived low) |
| `-022` | covered | `-089` (landing review counts disagree with the provider) |
| `-023` | covered | `-089`, `pm-mcp-core-m2-m4-v2-007`; two new low leads recorded here: review-body rows with an empty thread id never resolve, and maven module attribution |
| `-024` | covered | `-091` row 4: `ci checks` has no branch/commit run-list verb (help re-read by the leaf) |
| `-025` | low | Doc tweak to `three-layer-analysis.md`: scope the recursive search |
| `-026` | low | Four low leads: grouping, a knob found reverted, verdicts payload size; at-or-below threshold is documented |
| `client-framework-aspects-001` | covered | `-049` (declared-footprint closure; Q-Gate caught it) |
| `-002` | covered | `-049` (ADR citation closure) |
| `-003` | covered | `client-framework-aspects-002` |
| `-004` | low | `manage-adr` parses Status as a single token; condensation broke the listing; unowned format rule |
| `-005` | covered | `-067` (review-body ingest cap), `-062` (doc-claim drift); the rest is project follow-up |
| `-006` | stale | Refuted: `--changed-paths-file` is declared on `manage-change-ledger append` at `main` and in 0.1.2184 (#2012); the rejection was consumer executor skew (`-045`) |
| `-008` | covered | `-062`, `-057`, `-077` (doc-claim accuracy; domain content already filed) |
| `-009` | covered | `-050`, PLAN-LB-132 (a PR-body edit reopens the walkthrough finding) |
| `-010` | medium | Advisory-only findings policy is a cost question; the closing round is mandatory by design (`code-review.md:372`); live-blockers FOCUS RULE |
| `libraries-initial-implementation-001` | covered | `-049` (SPI test-implementer sweep) |
| `-002` | covered | `-049` (old-state wording sweep, five recurrences all caught by the Q-Gate) |
| `-005` | medium | Criteria frozen before the outline's own questions are answered; extra refreeze prompts in three plans |
| `-006` | medium | An owed but uncomposed coverage build has no structured hand-back slot |
| `-007` | covered | Keyless boundary rows (accounting medium cluster; measurement) |
| `-008` | covered | Loop-back re-fire cost (`-047` withdrawn, `verdict_inputs` medium); six levers, one root cause |
| `-009` | covered | Non-converging review rounds; archived triage-scope medium (`pm 165`, `pm-mcp-core-m2-m4-v2-031`) |
| `-012` | stale | Refuted: `--changed-paths-file` exists (#2012). Residual leads: `signal-scan` does not count plain `[ERROR] ... failed` lines; `append` should reject a non-hex `commit_sha` |
| `-013` | covered | `-050`, `-030`, PLAN-LB-101 (quota waits and close-and-reopen churn); account-scoped quota residue noted for `-050` |
| `-014` | covered | `-051` (leaves without Grep use Bash grep) |
| `-015` | covered | Chain-tail commit predicate, archived medium `2026-10-12-029` |
| `-016` | low | `trigger-bot` needs the newest finding SHA; no narrow query exists |
| `-017` | covered | Accounting medium cluster: `rate_window_await` is not in the `manage-metrics` enum (leaf re-read); measurement |
| `-018` | covered | `-040`, review-rubric section 1.19 (outline self-check gaps the Q-Gate catches as designed) |
| `-019` | covered | `pm 317` medium (handshake drift after the plan's own Q-Gate resolution) |
| `-020` | covered | `2026-10-12-007/-019/-063`, `-052` (unmeasured module build pinned to the orchestrator tier) |
| `-021` | low | Disabled build server WARNING spam; archived low four times |
| `-024` | low | Transient Maven Central failure; feature request already recorded project-only in TokenSheriff `2026-11-15-18-003` |
| `-025` | low | Completion count line counts envelope tasks; archived low, recurrence |
| `-026` | covered | Maven runs write no build row; archived medium cluster (`pm 155/187/209/211/241`) |
| `-027` | covered | `libraries-initial-implementation-015` (same chain-tail predicate defect) |
| `-028` | medium | No scripted fails-at-base check; manual restore is risky and leaves scratch files |
| `-029` | medium | Test-identifier diff helper reads only pytest output and silently degrades on Maven |
| `-030` | covered | `libraries-initial-implementation-007` (enum paraphrase on `record-dispatch-boundary`; measurement) |
| `-031` | covered | Hand-typed token delta cannot be corrected; measurement, FOCUS RULE |
| `-032` | covered | `2026-10-23` footprint-amendment medium (`taken_into_account` leaves Affected files unsynced) |
| `-033` | medium | Triage fix task created with empty skills and no verification |
| `-034` | medium | Rejected outline recommendations force a refreeze; same cost as `-005` |
| `-035` | medium | `git-workflow commit` reports an empty or unstaged index as FETCH_FAILURE; no `nothing_staged` token in any script (seventh source: `v12-001`, `v46-003`, `v86-003`, pm-mcp-core `2026-11-06-16-003`, `a02-081`, this and `-073`); history grade medium, operator may lift |
| `-036` | medium | A leaf recorded its own criteria-integrity refreeze authorisation; same root as `-005` |
| `-037` | covered | `module_mapping` low cluster (deliverable spans modules; the validator caught it) |
| `-038` | covered | `libraries-initial-implementation-018` (pointer to an unrecorded question) |
| `-039` | medium | `which-module` returns null for resource-only paths, weakening module mapping; related `pm 261` |
| `-040` | covered | `2026-10-23` footprint-amendment medium (de-scoping a deliverable leaves the outline live) |
| `-041` | low | Non-canonical verification goal in the outline; the Q-Gate caught it; project rule |
| `-042` | low | Negative clauses of a spec section; generic authoring practice; the Q-Gate caught it |
| `-043` | covered | `2026-10-13-198` medium (realized footprint drops rename sources) |
| `-044` | medium | Squash message is the PR body with the CodeRabbit release-notes block (live at `c35f23c12`); four or more sources, unowned |
| `-045` | medium | Each leaf resolves the commit trailer itself; mixed model trailers reach main |
| `-046` | medium | Fix tasks edit read-only modules (public API) without a prompt; two plans |
| `-047` | medium | No `sys.version_info` guard in any script or template (leaf re-read); a 3.10 interpreter yields opaque failures |
| `-048` | medium | `sonar-rules.json:29` lists `java:S1135` as suppressable while the gate counts it (leaf re-read); the operator did not lift it to high |
| `-049` | medium | Refine owner gates should be asked before the outline; same refreeze root as `-005` |
| `-050` | low | `session_ids` not appended on resume |
| `-051` | covered | `-022`, `-032`, `-058` (deep-lane empty assessment store, filed high) |
| `-053` | covered | `-050`, `2026-10-12-016/-084/-115` (summary edits reopen findings) |
| `-055` | low | Symmetric-pair round-trip bound is project design practice; the review bot caught it |
| `-056` | medium | Leaves back-grounded builds; the host moves builds over 180 s; same cause as `pm-mcp-core-m2-m4-v2-054` |
| `-057` | covered | Re-entered phase reported idle; measurement, FOCUS RULE |
| `-058` | covered | `a02-082` item 3 and the build-timeout medium cluster |
| `-059` | covered | `pm 286`, `2026-09-25-06-002` (whole-tree per-task gate cost) |
| `-060` | covered | `pm-mcp-core-m2-m4-v2-027/-033` medium (no hand-back frame recognised in any script, leaf re-read) |
| `-062` | covered | `libraries-initial-implementation-019` (handshake drift) |
| `-064` | stale | Refuted: same `--changed-paths-file` drift as `-012` |
| `-065` | covered | `libraries-initial-implementation-008` (Sonar rule families fixed serially) |
| `-067` | covered | `libraries-initial-implementation-002` (standing cross-document constraint not applied per deliverable) |
| `-068` | covered | `-049` ("every file of kind X" left unenumerated) |
| `-069` | covered | `libraries-initial-implementation-037` (helper and consumers in different modules) |
| `-070` | covered | Base-drift medium, `pm-mcp-core-m2-m4-v2-019` (a late rebase re-fires head-bound reviews) |
| `-071` | covered | `-038` (phase self-transition before the orchestrator Q-Gate) |
| `-072` | low | `pre_merge_gate.py:220-226` assumes the queue route never rebases; archived low TokenSheriff `2026-11-13-06-009` |
| `-073` | medium | Commit verb assumes a staged index after a rewriting gate; unconfirmed; same as `-035` |
| `-074` | low | `compose --envelope-count` defaults to 1; archived low `2026-10-13-200` |
| `-075` | medium | Six-item bundle, item by item: (1) `-089`; (2) `sonar read_open_issues` `head_revision_unavailable` unchanged since #1866, medium; (3) covered by `pm-mcp-core-m2-m4-v2-007` and `-089`; (4) token figures disagree 2.5 to 3.2 times, measurement; (5) `manage-logging decision --store orchestrator` printed nothing on later calls, not verified because running it writes, medium lead; (6) stale consumer architecture inventory, project-only |
| `pm-mcp-core-m2-m4-v2-034` | covered | `-089`. The `<picture>` heading fixtures shipped in 0.1.2184 (#1947, #2019) yet `libraries-initial-implementation-075` reports the same read on 0.1.2184; reproduce against `-089` |
| `-036` | medium | PR body path built by hand; two plan directories under a worktree |
| `-037` | low | Project doc-review `trace.py` assumes the main-checkout layout; not a plan-marshall bundle |
| `-038` | covered | `-051` (leaves without Grep fall back to Bash grep) |
| `-039` | medium | `sonar-roundtrip` ignores the docs-only skip and asks the operator twice |
| `-040` | low | Condensation review is a pm-mcp-core project skill |
| `-041` | covered | Accounting cluster: an API-limit kill leaves no boundary row; measurement |
| `-042` | medium | `pull_request_cut` is recorded but never consumed; the operator was asked twice |
| `-043` | medium | Realized footprint keyed to one PR; a multi-PR plan fails recall |
| `-044` | covered | `2026-10-23` criteria-evidence medium; the `trace.py` half is project |
| `-045` | covered | `verdict_inputs` medium (review verdicts bound to HEAD only; cost) |
| `-047` | covered | `-050`, `v89-005`, `pm 404` (await-off quota refusal loops back) |
| `-048` | low | Same `trace.py` worktree issue as `-037` |
| `-049` | low | pm-mcp-core ADR 026 baselines; project-specific |
| `-050` | medium | Pre-fill review authors from `rule_sources` / reconcile-scope; mechanisable |
| `-051` | covered | `2026-10-23` criteria-evidence medium (criterion needs post-merge evidence) |
| `-052` | covered | Staged-spec claims medium ("owned by" not checked against the named spec) |
| `-053` | covered | `pm-mcp-core-m2-m4-v2-047` (stale-notice recovery gap) |
| `-054` | medium | `per_task` tier ignores the host's 180 s auto-background; five verification hand-backs; new mechanism |
| `-055` | covered | `libraries-initial-implementation-007` (keyless boundary rows) |
| `-056` | covered | `pm-mcp-core-m2-m4-v2-007` medium and `-089` (landing facts left `unknown`) |

### Dispositions

| Disposition | Count |
|---|---|
| filed (5 filings) | 18 |
| staged (`PLAN-LR-08`, `PLAN-LR-09`) | 2 |
| medium | 25 |
| low | 18 |
| stale | 4 |
| covered | 56 |
| **total** | **123** |

## Sweep 2026-11-28 (inbox drain, 24 messages)

Machine: Linux (`/home/oliver/git`). The ledger worktree was level with `origin/main` (0 behind, 0 ahead) before the drain. Input: 24 live, valid `candidate-lesson` messages from the `pm-mcp-core-m2-m4-v2` orchestrator, `-057` to `-080`, none a landing. Graded in the orchestrator session under RULING 2026-10-09, with Sonar items ignored (Sonar is not enabled) and the `live-blockers` FOCUS RULE applied (high and blocking only; token and measurement work out of scope). Ground truth checked at `bb32dd156`. Message bodies stay verbatim in `inbox/archive/pm-mcp-core-m2-m4-v2/`; no second copy was made.

### Filed to `live-blockers` (6 filings, 6 messages)

| Filing | Grade | Sources | Subject |
|---|---|---|---|
| `lessons-routing-101` | high | `pm-mcp-core-m2-m4-v2-057` | ci-verify reports green while the PR is DIRTY and no workflow ran, counting review-bot status contexts as CI; `ci_verify.py` and `ci_complete_precondition.py` carry no merge-state check and no bot exclusion |
| `lessons-routing-102` | high | `-078` | `phase-4-plan/SKILL.md:919` documents `qgate add --type warning`; `warning` is a severity, not one of the 14 `FINDING_TYPES`, so the call exits 2. Reproduced, and filed as evidence for the discarded `lessons-routing-100` |
| `lessons-routing-103` | high (operator) | `-075` | Required-bot quota waits are charged to the fix-and-recheck loop-back budget (granted 1, spent 4) |
| `lessons-routing-104` | high (operator) | `-076` | Findings filed on a PR that close-and-reopen replaced are skipped by the respond pass, so no reply reaches GitHub |
| `lessons-routing-105` | high (operator) | `-074` | Wait verbs at 180 s are auto-backgrounded by the host, which the leaf contract forbids; recurrence of `pm-mcp-core-m2-m4-v2-054` (medium) and of the leaf-stall `-090` |
| `lessons-routing-106` | medium, domain content | `-080` | `pm-documents:ref-asciidoc:asciidoc validate` has no rule for stray tool-call markup in `.adoc` files |

### Archived (18 messages, not filed)

| Message | Level | Reason |
|---|---|---|
| `pm-mcp-core-m2-m4-v2-058` | low | Loop-back re-entries not attributed in metrics and boundary ledgers; measurement, FOCUS RULE |
| `-059` | medium | The `3-outline` phase row stays `in_progress` after an outline re-entry that skips the re-transition; a status-record mismatch, the run continued |
| `-060` | covered | `chat extract-signal` counts subagent hand-backs as operator turns; the hand-back-frame cluster `pm-mcp-core-m2-m4-v2-027` / `-033` (medium), also the 2026-11-24 row `-060` |
| `-061` | medium | An operator override at functional review is not carried to code-review's may-close check; the operator answered twice, the run continued |
| `-062` | medium | `pre-push-quality-gate` re-runs whole-tree builds on an already-verified tree (28 minutes); cost, FOCUS RULE |
| `-063` | medium | A removal deliverable does not enumerate the tests it deletes, so both reviews block until an operator override |
| `-064` | medium | `check-artifact-consistency` counts a multiset of declarations and reports realized files as declared-but-unrealized (recall 80.8%, M6 warning); a false warning in a retrospective check |
| `-065` | covered | The queue-merge squash message carries the PR page body with the CodeRabbit summary; the 2026-11-24 row `-044` (medium, live at `c35f23c12`) |
| `-066` | medium | `resolve-by-rule` was denied by the auto-mode classifier on a no-op call; one occurrence |
| `-067` | covered | Duplicate of `-060` for a second session; the same hand-back-frame cluster |
| `-068` | low | A docs-only criterion phrased as "fails at {sha}" needs the failing check cited; authoring practice, the review resolved it |
| `-069` | low | `automatic-review:review_completeness` script-failure cluster; no content, classification deferred; the 2026-11-24 drain refuted the `review_completeness roster` lead at HEAD |
| `-070` | low | `manage-architecture:architecture` script-failure cluster; no content |
| `-071` | low | `manage-findings:manage-findings` script-failure cluster; no content. `-078` names the one failing `qgate add` call among these |
| `-072` | medium | Post-push review findings arrive one per round and each replays the finalize pipeline (78% of tokens); cost, FOCUS RULE |
| `-073` | low | Dispatch boundaries recorded without measured tokens; measurement, FOCUS RULE, same cause as `-058` |
| `-077` | low | Sonar analysis of a new PR head is not awaited; Sonar is not enabled; `PLAN-LB-167` already shipped the neighbouring read fix |
| `-079` | covered | `sonar-roundtrip` fails closed on a docs-only PR; `pm-mcp-core-m2-m4-v2-039` (medium); Sonar is not enabled |

Operator rulings this run: `-074`, `-075` and `-076` were offered as borderline medium/high and graded **high**. `-078` was graded high by the orchestrator after reproducing the defect in `phase-4-plan/SKILL.md:919` and `constants.py:96-126`. `-057` was graded high because a green ci-verify that counts no workflow is a false pass on the merge signal; `ci_verify.py` carries no `mergeStateStatus` reference. Nothing was re-run: the filed items `-074`, `-075`, `-076` rest on the sender's chat and status evidence.

### Dispositions

| Disposition | Count |
|---|---|
| filed (6 filings) | 6 |
| medium | 7 |
| low | 7 |
| covered | 4 |
| **total** | **24** |

### Late arrivals graded in the same run (26 messages, `-081` to `-106`)

26 further `candidate-lesson` messages from `pm-mcp-core-m2-m4-v2` (plans plan-v2-190 and plan-v2-199, written 2026-11-28T13:01Z) arrived in the shared ledger worktree while this drain ran, and were graded in the same run. One subject is a recurrence of a filing still queued and unconsumed in `live-blockers`, so it was added with `inbox amend` rather than refiled.

| Message | Level | Reason |
|---|---|---|
| `pm-mcp-core-m2-m4-v2-081` to `-085` | covered | Five `weakened_test` findings for deliberately removed behaviour or components, each accepted by the operator; recurrence of `pm-mcp-core-m2-m4-v2-063` (medium: a removal deliverable should declare the tests it deletes) |
| `-086` | medium | The `weakened_test` detector keys on test method names, so a rename plus extension reads as a vanished test (a false-positive class) |
| `-087` to `-092` | medium | Six outline misses of the same shape: removing a record component breaks every positional `new Record(...)` call, and the outline's consumer sweep did not enumerate test-side call sites. The Q-Gate caught each and the outline was fixed (`taken_into_account`); `-092` adds a consumer coupled to two deliverables |
| `-093` | low | `scope_criterion_validator` warns on `doc/Traceability.adoc`, a bookkeeping file that the pm-mcp-core repository's own `CLAUDE.md` requires every plan to update; project-specific |
| `-094` | low | `manage-findings` script-failure cluster; classified by `-102` (one argparse refusal on a `--component` value) |
| `-095` | low | `manage-solution-outline` script-failure cluster; classified by `-102` (one `get-deliverable` argparse refusal). `get-deliverable ... --number` is no longer in any document at `bb32dd156`, so the `lessons-routing-100` drift is not reproduced by this one |
| `-096` | low | `manage-status` script-failure cluster; `transition` exit 1, `script_internal_error`, no stderr; unreproducible |
| `-097` | low | `phase_handshake` script-failure cluster; a detected `main_sha` / `task_state_hash` drift at 3-outline, not a script defect |
| `-098` | covered | Keyless `record-dispatch-boundary` rows; measurement, FOCUS RULE; the 2026-11-24 row `-055` (`libraries-initial-implementation-007`) |
| `-099` | medium | The orchestrator-tier `verify:quality-gate` after a verification hand-back leaves no `record-step` row, so the manifest no longer records which composed verification steps ran; the freshness gate accepted the ledger-verified build and nothing failed |
| `-100` | medium | `architecture search --content` and `find` do not reach `*.pmwf` fixtures or JSON schemas under `src/`, and Grep is denied to dispatched leaves; same family as the earlier leaf search-coverage cluster |
| `-101` | low | Post-resume finalize boundary rows record zero tokens, tool uses and duration where the dispatch was unmeasured; measurement, FOCUS RULE, same cause as `-058` and `-073` |
| `-102` | low | The retrospective's classification of the four deferred script-failure clusters (`-094` to `-097`); no new defect beyond the leads above |
| `-103` | amended into `lessons-routing-103` | Account-scoped CodeRabbit quota: close-and-reopen took PR 639 to 643, 646 and 648 over about five hours, three operator escalations, attempt counter keyed per PR number; recurrence of `pm-mcp-core-m2-m4-v2-075` (high, operator). Added to the queued `live-blockers` message with `inbox amend` (revision 1) |
| `-104` | medium | Maven `-Dtest=A+B+C` selects no test in Surefire; the outline's verification commands ran nothing (run `9ea71659` indeterminate). The comma grammar is already documented at `build-maven/SKILL.md:82`, and no outline or plan document in `phase-3-outline`, `phase-4-plan` or `manage-solution-outline` mentions `-Dtest`, so the gap is a missing lint, not a wrong instruction |
| `-105` | medium | `review_completeness trigger-bot` exited 1 with an uncaught traceback twice (0.1.2184, module level); `cmd_trigger_bot` (`review_completeness.py:2406`) has no top-level exception handler, but the cause was not reproduced and the step recovered |
| `-106` | covered | Same as `-098` for a second plan |

Dispositions of the late arrivals: covered 7, medium 11, low 7, amended into an open filing 1 (total 26). The run therefore consumed 50 messages: 6 filed, 1 amended into a filing, 43 archived (medium 18, low 14, covered 11).

## Sweep 2026-12-06 — `gather`: sibling checkouts on the macOS machine

Machine: macOS (`/Users/oliver/git`). Ledger worktree fetched and replayed onto `origin/main` first (109 behind, 0 ahead). `live-blockers` open, live inbox empty before routing. All 40 sibling directories probed with the ruling's `git status --ignored`; sibling worktrees and the three plain directories globbed and returned no store. This repository's own corpus is `ingest` scope and was not touched.

Active lessons by store: `Audit-Notary` 81 (new store), `pm-mcp-core` 49, `pm-mcp-clients` 7, `plan-marshall-mcp` 6, `nifi-extensions` 6, `cui-open-rewrite` 2, `TokenSheriff` 1, `cui-jsf-test-basic` 1, `API-Sheriff` 0 (tombstones only). 153 active lessons; 79 in scope, 74 project-only. Four read-only leaves drafted the grading; the five filed items' evidence was re-read at `f2c327622`.

### Filed to `live-blockers` (5 filings)

| Filing | Grade | Source | Subject |
|---|---|---|---|
| `lessons-routing-107` | high | `Audit-Notary 2026-12-01-17-007` | Build-error ingest stores one finding per log line, no noise table or grouping (2,434 findings, 508 hand-resolved) |
| `lessons-routing-108` | high | `Audit-Notary 2026-12-03-07-008` | Execution-profile lane cutoff drops a Done-when-required step; no success-criterion check |
| `lessons-routing-109` | high | `Audit-Notary 2026-12-04-13-002` | No rule binds a phase-5 leaf to an operator-approved outline decision |
| `lessons-routing-110` | high | `pm-mcp-clients 2026-11-22-16-005` | A task over a >10k-line file exhausts envelopes twice; no method-batch split at planning |
| `lessons-routing-111` | medium, domain | `Audit-Notary 2026-12-04-07-008` | `pm-dev-frontend:jest-testing` lacks the `toHaveLength` / Sonar S5906 rule |

### Archived as covered/low (33)

Audit-Notary: `2026-11-30-19-003`, `-19-004`, `-19-005`, `-19-006`, `-19-007`, `-19-009`; `2026-12-01-17-006`, `-17-008`; `2026-12-02-16-003`, `-16-004`, `-16-005`, `-16-006`; `2026-12-03-07-001`, `-07-004`, `-07-012`, `-07-013`, `-15-001`, `-15-004`, `-15-005`, `-15-007`, `-15-008`, `-17-003`, `-17-004`; `2026-12-04-07-002`, `-07-009`, `2026-12-05-11-002`, `-11-004`, `-11-005`, `-11-007`, `2026-12-05-22-001`, `-22-002`, `-22-005`. pm-mcp-clients: `2026-11-22-16-003`.

### Archived as medium (41)

Audit-Notary: `2026-11-30-19-001`, `-19-002`, `-19-008`, `-19-010`; `2026-12-01-17-001`..`-17-005`; `2026-12-02-16-001`; `2026-12-03-07-002`, `-07-005`..`-07-007`, `-07-009`, `-07-011`, `-15-006`, `-17-001`, `-17-002`, `-17-005`; `2026-12-04-07-001`, `-07-003`..`-07-007`, `-07-010`; `2026-12-05-11-001`, `-11-003`, `-11-006`; `2026-12-05-22-003`, `-22-004`, `-22-006`..`-22-010`. pm-mcp-clients: `2026-11-21-19-001`, `2026-11-22-16-001`, `-16-002`, `-16-004`.

### Project-only, left in source (74)

`Audit-Notary` 8, `pm-mcp-clients` 1, `pm-mcp-core` 49, `plan-marshall-mcp` 6, `nifi-extensions` 6, `cui-open-rewrite` 2, `TokenSheriff` 1, `cui-jsf-test-basic` 1.

### Relocation and deviation

The five filed lessons were archived to `filed-live-blockers/sweep-2026-12-06/{repo}/` and removed with `manage-lessons remove` run in the remote repo (tombstones written — a deviation from the earlier runs' no-tombstone note). The 74 non-filed in-scope lessons were moved by the operator-run script `.plan/temp/relocate-gather-2026-12-06.py --apply` with `mv -n` semantics (37 medium + 32 low `Audit-Notary`, 4 medium + 1 low `pm-mcp-clients`); `moved: 74`, every other outcome 0, destinations verified and sources gone, with the project-only lessons left in place (`Audit-Notary` 8, `pm-mcp-clients` 1). Report: `.plan/temp/relocate-gather-2026-12-06-report.json`.

Dispositions: filed 5, medium 41, covered/low 33, project-only 74; total 153.

## Sweep 2026-12-06 (second run, `drain`) — inbox, 113 messages

Machine: macOS (`/Users/oliver/git`). Worktree level with `origin/main` (`73d8e814`). Input: `libraries-initial-implementation` 100 (`-080`..`-179`), `client-framework-aspects` 4 (`-013`..`-016`), `pm-mcp-core-m2-m4` 5 (`-408`..`-412`), `api-sheriff-security-hardening-tier-2` 4 (`-001`..`-004`). Three read-only leaves drafted; the orchestrator adjudicated every row.

### Filed (2)

| Filing | Grade | Sources | Subject |
|---|---|---|---|
| `lessons-routing-112` | high | `libraries-initial-implementation-155` | An operator-accepted `unrequested_change` re-blocks each new head; extend the `weakened_test` accepted-set model to it |
| `lessons-routing-113` | medium, domain | `libraries-initial-implementation-088` | `pm-dev-java:java-core` lacks the signed-byte `& 0xFF` rule (Sonar S3034) |

### Archived (111)

- **medium 26**: `libraries-initial-implementation-083`, `-084`, `-087`, `-089`, `-132`, `-133`, `-134`, `-136`, `-137`, `-139`, `-140`, `-144`, `-146`, `-152`, `-153`, `-154`, `-157`, `-158`, `-159`, `-160`, `-164`, `-165`, `-166`, `-175`, `-177`; `api-sheriff-security-hardening-tier-2-003`.
- **low 10**: `libraries-initial-implementation-091`, `-094`, `-106`, `-135`, `-138`, `-162`, `-176`; `client-framework-aspects-013`, `-015`, `-016`.
- **stale 3**: `libraries-initial-implementation-093`, `-111` (refuted: `create-pr.md:68-71` treats a closed/merged PR as a stale association and records Branch A's own number); `-141` (`--changed-paths-file` refuted by #2012).
- **covered 72**: the remainder — 40 from `-080`..`-129`, 23 from `-130`..`-179`, and 9 in the mixed batch (`client-framework-aspects-014`; `pm-mcp-core-m2-m4-408`..`-412`; `api-sheriff-security-hardening-tier-2-001`, `-002`, `-004`). The API-Sheriff null-root item is covered by `PLAN-LB-146`/`-149`/`-158`; `-172` by `PLAN-LB-100`.

Adjudications: `-136` medium (caught; Sonar not enabled); `-172` and the API-Sheriff null-root covered (shipped); `-093`/`-111` stale. Dispositions: filed 2, medium 26, low 10, stale 3, covered 72; total 113. Inbox after the run: 0 live, 0 invalid. Not landed.

## Sweep 2026-12-13 — `gather`: the `Audit-Notary` store, operator-directed

Run as the epic-local `gather` command (RULING 2026-11-02), on the operator's word to extract the plan-marshall lessons of the `Audit-Notary` store into this repository. Probed: **one store only**, `/Users/oliver/git/Audit-Notary/.plan/local/lessons-learned` (59 lesson files, all `status=active`); no other sibling checkout or worktree was probed this run, so the 2026-12-06 probe of the 40 siblings stands for them. The ledger worktree was at `origin/main` (`443800fc1`) with nothing pending, `live-blockers` open, and its live inbox empty before routing. The `Audit-Notary` side had already removed its own `lessons-routing` epic, so this run is the hand-over of the eight lessons that commit named (`2026-12-06-19-001`..`-004`, `-008`..`-011`) and of every other lesson of that store about this tool.

**Scope.** Relevance split: a lesson is in scope when its `component` is `plan-marshall:*`. That is 42 of 59, in 18 components (`phase-6-finalize` 7, `phase-3-outline` 6, `automatic-review` 4, `phase-5-execute` 3, `manage-execution-manifest` 3, the rest one or two each). No domain-bundle component is among them, so RULING 2026-10-09 (a) applies to all 42: only a high or critical defect in the `plan-marshall` bundle is filed. **Project-only, left in the source (17):** `audit-notary-design` 8, `audit-notary-web-mock` 6, `audit-notary-web-app` 1, `audit-notary` 1, `audit-notary-web-e2e` 1.

**Grading.** Three read-only leaves (14 lessons each) read the lesson text and the surface at `443800fc1`, and checked this INDEX and the `live-blockers` inbox, plans and history for the subject. The orchestrator re-read the evidence of the three filed items (see the corrections amended to each message). The other 39 grades rest on the leaves' reading; where a leaf could not run a thing it says `unverified` and the grade carries that. Nothing was run.

### Filed to `live-blockers` (3 filings)

| Filing | Grade | Source (`Audit-Notary`) | Subject |
|---|---|---|---|
| `lessons-routing-114` | high | `2026-12-06-19-010` | `harness bash-timeout-ceiling` returns 600 s while the host backgrounds a result-bearing Bash call at about 180 s; five plans, 6 of 9 execute boundaries hand-backs in one, a 228k-token review dispatch for nothing; `claude_runtime.py:91` |
| `lessons-routing-115` | high, operator's word (borderline medium/high; read, not run) | `2026-12-06-19-009` | The manifest router maps a build command by its verb alone (`manage-execution-manifest.py:1565-1566`), so `verify -Pe2e ...` becomes `verify:module-tests` and leaves the task; no e2e step is composed |
| `lessons-routing-116` | high, operator's word (borderline medium/high) | `2026-12-11-12-001` | `emit-landing` never sources the three review counts (`emit-landing.md:276`, `:299-303`), so `landing-check` reads `complete: false`; the source is `review-gate` (`runbook_lane.py:4909-4911`) |

The filed bodies are in `filed-live-blockers/sweep-2026-12-13/Audit-Notary/`. Each message carries a correction (revision 1) stating which lines the orchestrator re-read; the first draft of `-116` cited a consumer-side recurrence (PLAN-20..23) that the consumer's ledger does not support, and the correction replaces it with the recorded one.

### Archived as medium (12), `medium/Audit-Notary/`

| Lesson | Subject and why not high |
|---|---|
| `2026-12-06-22-001` | `parse_row_scope` cannot read `verify -Ppre-commit`, so the quality-gate row cannot certify a whole-tree change and a plain whole-tree `verify` is paid per push (`_freshness_crosscheck.py:406-420`); acknowledged in `rb-lb-186`, never filed; cheap workaround |
| `2026-12-06-22-006` | A read-only task's result lives only in its hand-back text; `depends_on` carries order, not data; rare shape, easy workaround |
| `2026-12-06-22-007` | The compose-time `unknown` build verdict keeps `pre-push-quality-gate`; cost only |
| `2026-12-06-22-008` | The PR template ships unticked Test Plan boxes and `create-pr.md` has no evidence rule for a tick; no gate depends on it |
| `2026-12-10-06-006` | The sweep rules cover value changes and symbol removal, not a change in the meaning of a shared interaction (cancel, escape, key binding) |
| `2026-12-10-15-007` | The operator-provenance predicate does not strip the harness hand-back frame; a diluted retrospective signal (`_chat_provenance.py:41-53`) |
| `2026-12-11-07-003` | Five frictions; one real defect: `ci_verify._run_log_decision` turns the empty stdout of a successful `manage-logging decision` into `status: error` (`ci_verify.py:822`, `:893-896`) |
| `2026-12-11-07-004` | `create-pr` has no notion of an outline declaring stacked PRs; one oversize PR, no data loss |
| `2026-12-11-13-001` | Nothing stamps `plan_marshall_plan_id` at `running`, so a message to a running plan lands in the epic queue (`_orchestrator_inbox.py:494-504`); the result says `destination: queue` |
| `2026-12-11-17-002` | `review_completeness` has no catch-all; an unexpected state ends in a traceback; fail-closed, root cause not reproduced |
| `2026-12-11-17-004` | A build row whose failure is an invocation error stays in the verdict tie (`manage-status/SKILL.md:473-477`); only a whole-tree run or an override clears it |
| `2026-12-11-18-001` | `corpus dependencies` reads verdict evidence text "depends on" as a malformed declaration and reads the spec as unreadable (`epic_spec_parser.py:1033-1058`); fail-closed, reword the evidence; read, not run |

### Archived as covered (9), under `low/Audit-Notary/`

Subjects already archived, filed, planned or discarded; the new evidence each adds is in the lesson itself.

| Lesson | Covered by |
|---|---|
| `2026-12-06-19-008` | `lessons-routing-051` (filed high, discarded as non-blocking at `live-blockers/history.md:2279`); the leaf notes the lesson adds cost evidence (7 reports, 5 fix tasks, a 7.6M-token plan) that is borderline medium/high |
| `2026-12-06-19-011` | The commit half is fixed (`git-workflow commit --record-change`); the build-row half is by design; `:245`, `:198`, `:1084` here |
| `2026-12-06-22-003` | The invented-verb family discarded as model-composed calls; `history.md:2518`, `:257`, `:1278`, `:1323` here |
| `2026-12-06-22-009` | `PLAN-LB-87` (retired as measurement); the `record-dispatch-boundary` call sites still omit `--step-id` |
| `2026-12-10-06-008` | The same measurement cluster, `PLAN-LB-87` |
| `2026-12-11-07-002` | The deliberate `review_complete_after_handling` rule; `PLAN-LB-142`, `bot-participation-contract.md:38-60` |
| `2026-12-11-17-003` | `:564`, `:565`; the learned timeout and the 1.25 margin exist (`run_config.py:25`) |
| `2026-12-11-17-005` | `lessons-routing-044` (script-surface drift); the residue "qgate add/query/resolve" is at `:1278` |
| `2026-12-11-17-006` | `:205`, `:342`, `:420`; metrics-reporting only |

### Archived as low (18), `low/Audit-Notary/`

`2026-12-06-19-001`, `-19-002`, `-19-003`, `-19-004`; `2026-12-06-22-002`, `-22-004`, `-22-005`; `2026-12-10-06-001`, `-06-002`, `-06-007`; `2026-12-10-15-004`, `-15-005`, `-15-006`, `-15-008`; `2026-12-11-07-001`; `2026-12-11-09-004`; `2026-12-11-19-002`, `-19-003`. Each is friction caught by a gate or reworded by the operator at the time, a process or wording rule, a nice-to-have, or a proposal that contradicts a deliberate rule (`2026-12-10-15-006` against `phase-5-execute/SKILL.md:1120`); `2026-12-10-06-002` is partly refuted (the "Files to survey" field exists; `_qgate_closure.py:153-174`).

### Relocation

All 42 were moved verbatim with `mv -n` from the source store (3 to `filed-live-blockers/sweep-2026-12-13/Audit-Notary/`, 12 to `medium/Audit-Notary/`, 27 to `low/Audit-Notary/`), after the three inbox messages existed. Verified: the 42 destination files are present, none is left in the source, and the source holds the 17 project-only lessons. No tombstone was written and no commit was made in the source repository (its store is git-ignored), as in the earlier `mv -n` runs.

Dispositions: filed 3, medium 12, covered 9, low 18; total 42. Project-only left in source: 17. Inbox after the run: 3 live (the filings), 0 invalid.

## Sweep 2026-12-15 (`drain`) — inbox, 141 messages

Machine: Linux (`/home/oliver/git`). The ledger worktree was rebased onto `origin/main` (`2d80e4111`) first; `main` then moved to `4c796d0b8` by a config-only commit. Input: 141 live, valid messages, none a landing: `client-framework-aspects` 56 (`-017`..`-072`; 48 `candidate-lesson`, 8 `finding`), `libraries-initial-implementation` 20 (`-180`..`-199`), `libraries-iteration-2` 12 (`-001`..`-012`), `ui-extensibility` 52 (`-001`..`-052`), `ui-improvements-orchestrator` 1. Four read-only `execution-context-level-5` leaves drafted the grading at `4c796d0b8`; the orchestrator adjudicated every row and re-read the code evidence of every filed item. Message bodies stay verbatim in `inbox/archive/{sender}/`; no second copy was made.

### Filed to `live-blockers` (9 filings, 11 messages)

| Filing | Grade | Sources | Subject |
|---|---|---|---|
| `lessons-routing-117` | high | `libraries-iteration-2-012` | `_needs_profile_enrichment` compares executables that each end in `--canonical {name}`, so `quality-gate` never receives a parent-pom profile and runs plain `verify` (false-green gate); `_cmd_client_query.py:877-895` |
| `-118` | high (operator) | `client-framework-aspects-017` | `corpus append-deliverable` glues the Done-when clause onto the `**Done when:**` label of a bulleted block and reports success; `orchestrator.py:5868-5877`, `:6127-6139` |
| `-119` | high (operator) | `ui-extensibility-017` | A bot follow-up in a resolved thread is dropped as noise by `fetch_findings` stage 1; `count_stored: 0` reads as a clean head |
| `-120` | high (operator) | `ui-extensibility-033` | `queue_wait: forbidden` routes to `safe-merge` even on a queue-required base; `branch-cleanup.md:405`, `:1741` |
| `-121` | high (operator) | `ui-improvements-orchestrator-001` | The runbook lane probes only `Skills:` lines; global skills named in standing constraints are never checked; `runbook_lane.py:474-481` |
| `-122` | high (operator) | `ui-extensibility-008`, `-037`; `client-framework-aspects-055` | A pending `escalate_ask` checkpoint is reclassified as a no-progress `error`; residue of `-059`; `execution.md:272-284` |
| `-123` | high (operator) | `client-framework-aspects-066` | `review-gate` `thread_concern_remains` false red after a bot edits its original comment in place; `runbook_lane.py:4614-4628` (marker unidentified) |
| `-124` | low, domain | `libraries-iteration-2-010` | `pm-dev-java-cui:cui-logging` has no rule for reusing an existing `LogRecord` at a new call site |
| `-125` | low, domain | `client-framework-aspects-043` | `pm-dev-java` has no rule that javac translates `\uXXXX` in string literals (expected escapes need a doubled backslash); distinct from `-080` |

### Amended into still-queued filings (7 messages)

- **`lessons-routing-114`** (revision 2): `ui-extensibility-012`, `-023`, `-032`, `-047`; `libraries-initial-implementation-196`; `client-framework-aspects-026` — the host backgrounds result-bearing calls at about 180 s. (`client-framework-aspects-040` carries the same side note and is graded under medium for its main subject.)
- **`lessons-routing-116`** (revision 2): `client-framework-aspects-065` — four TokenSheriff landings with the review counts `unknown`; PLAN-11 (#987) arrived complete, cause not established.

**Repair.** The 2026-12-13 amends (revision 1) of `-114`, `-115` and `-116` had replaced each message's whole body with its correction note, so the three queued filings no longer stated their defect. This drain's revision-2 amends restore each body from the filed source lesson (`filed-live-blockers/sweep-2026-12-13/Audit-Notary/`) and the filing rows above, keep the revision-1 correction verbatim, and add the recurrences. The first drafts' exact wording is not recoverable on this machine.

### Operator rulings

Six borderline medium/high items were put to the operator and all six graded **high**: `client-framework-aspects-017`, `-066`; `ui-extensibility-008`, `-017`, `-033`; `ui-improvements-orchestrator-001`. Adjudicated without the operator: the Sourcery monthly free-tier line-quota notice (`ui-extensibility-024`, `client-framework-aspects-028`) is **medium**, not borderline — Sourcery is optional here and both runs filed the notice as a triaged finding (fail-closed), not as credited participation; the pattern gap (`sourcery.md:45-49`) stays live.

### Archived (123 messages, not filed)

| Level | Count | Messages |
|---|---:|---|
| medium | 20 | `client-framework-aspects-018` (`corpus spec-skills` `No module named extension_base`; not reproduced at HEAD, executor skew likely), `-019` (`inbox write --target-plan` refuses `PLAN-NN` row ids), `-020`, `-039`, `-040` (`branch-cleanup` forwards `finished_review_bots` pairs to a bare-form flag; fails closed), `-028` (Sourcery monthly quota), `-032` (a fact settled by a phase-5 escalation not propagated to later tasks), `-050` (no sanctioned auto-merge disarm verb; a push while armed is already refused, `_push_gate.py:43-44`), `-051`, `-056` (no change-ledger remap after a `branch-cleanup` rebase; residue of `-046`), `-062`, `-067` (`land.md:27` vs a bot that reviews ledger PRs), `-069` (`restart-check` names a meta-repo-only remedy); `libraries-initial-implementation-199` (advisory findings open at merge have no destination); `libraries-iteration-2-002` (exit 2 for `WorktreeResolutionError` logged as `argparse_rejection`, `architecture.py:519-526`), `-005`; `ui-extensibility-016`, `-024`, `-035` (`ci_verify` maps a transient `unknown` merge state to unreadable after one read), `-041` (`manage-logging read --type work` drops `--phase` when `--limit` is given, `plan_logging.py:551-569`) |
| low | 18 | `client-framework-aspects-025`, `-034`, `-035`, `-038`, `-048`, `-054`, `-064` (Sonar), `-068` (Sonar), `-070`, `-072` (measurement); `libraries-initial-implementation-180`, `-189`; `ui-extensibility-002`, `-005`, `-014`, `-015`, `-031`, `-045` |
| stale | 3 | `libraries-initial-implementation-193`, `libraries-iteration-2-003` (accept-scope shipped by `PLAN-LB-204`, #2120; `review_support.py:662-674`); `libraries-initial-implementation-197` (account-scoped quota escalates since `PLAN-LB-179`, #2055; `github_re_review.py:1116-1121`) |
| project-only | 3 | `client-framework-aspects-023`, `-036`; `ui-extensibility-020` |
| covered | 79 | `client-framework-aspects-021`, `-022`, `-024`, `-027`, `-029`, `-030`, `-031`, `-033`, `-037`, `-041`, `-042`, `-044`, `-045`, `-046`, `-047`, `-049`, `-052`, `-053`, `-057`, `-058`, `-059`, `-060`, `-061`, `-063`, `-071` (25); `libraries-initial-implementation-181`..`-188`, `-190`, `-191`, `-192`, `-194`, `-195`, `-198` (14); `libraries-iteration-2-001`, `-004`, `-006`, `-007`, `-008`, `-009`, `-011` (7); `ui-extensibility-001`, `-003`, `-004`, `-006`, `-007`, `-009`, `-010`, `-011`, `-013`, `-018`, `-019`, `-021`, `-022`, `-025`, `-026`, `-027`, `-028`, `-029`, `-030`, `-034`, `-036`, `-038`, `-039`, `-040`, `-042`, `-043`, `-044`, `-046`, `-048`, `-049`, `-050`, `-051`, `-052` (33) |

Covered clusters, so a later sweep recognises them: invented verbs and flags (`-044`/`-100` family, discarded as model-composed; `phase-3-outline/SKILL.md:785` still reads `qgate add/query/resolve`, which three messages name as the trigger); `parse_row_scope` cannot read `verify -Ppre-commit` (Audit-Notary `2026-12-06-22-001`, medium; now four reports: `ui-extensibility-003`, `-027`, `-043`, and still live at `_freshness_crosscheck.py:401-420`); `ci_verify` empty-output `decision_log_error` (Audit-Notary `2026-12-11-07-003`; still live at `ci_verify.py:817-824`); build-server wait-log spam (`_build_execute_factory.py:1498` truncates the bound to 0 in the last second); docs-only full verification cost (Audit-Notary `2026-12-06-22-007`); dispatch-boundary and phase-metrics accounting (measurement, FOCUS RULE); `weakened_test` moves and import lines (`-064`); bot summary edits reopening findings (`-050`, `PLAN-LB-132`); `chat extract-signal` hand-back frames.

### Dispositions

| Disposition | Count |
|---|---|
| filed (9 filings) | 11 |
| amended into a queued filing | 7 |
| medium | 20 |
| low | 18 |
| stale | 3 |
| project-only | 3 |
| covered | 79 |
| **total** | **141** |

## Sweep 2026-12-16 (`drain`) — inbox, 15 messages

Machine: Linux (`/home/oliver/git`). The ledger worktree was fast-forwarded onto `origin/main` (`cfbffc478`, 2 behind, 0 ahead) first, with two untracked `live-blockers` landing messages of another session left untouched; `live-blockers` held two queued landings and no undrained `lessons-routing` filing, and its highest filing number was `-125`. Input: 15 live, valid `candidate-lesson` messages, none a landing, all from `client-framework-aspects` (`-073`..`-087`: nine written 2026-12-14 from plan `pending-authorization-store`, PR cuioss/TokenSheriff#995; six written 2026-12-15 from `refresh-disposition-logout-step` (PR #997) and `session-module-core` (PR #998)). Graded in the orchestrator session at `cfbffc478`; no leaf was dispatched. Message bodies stay verbatim in `inbox/archive/client-framework-aspects/`; no second copy was made.

### Filed to `live-blockers` (1 filing, 2 messages)

| Filing | Grade | Sources | Subject |
|---|---|---|---|
| `lessons-routing-126` | high (operator, borderline medium/high) | `client-framework-aspects-075`, `-083` | The post-merge `checks wait --adaptive` waits on every check, including a long JMH benchmark, while the merge mutex is still held: the lock is released only after `switch-and-pull`; `branch-cleanup.md:1961-1976`, `:2118-2120` (read, not run). Observed on two plans, one with the lock held about 18 minutes (consumer's title-token timestamps) |

### Operator ruling

`-075` and `-083` were put as borderline medium/high and graded **high**. The earlier medium grade of TokenSheriff `2026-11-09-16-013` ("cost only; the wait warns and continues") did not name the lock hold, which this filing rests on.

### Archived (13 messages, not filed)

| Level | Count | Messages |
|---|---:|---|
| medium | 2 | `-073` (a formatter commit after the reviews closed moves HEAD, so `pre_merge_gate` refuses `merge_candidate_not_gated` and all three reviews re-run for a two-line test change; the cost family of the 2026-11-24 `pm2-014`/`-019`/`-030` cluster and `-085`; the formatter's constant-in-expected-slot swap is the consumer's own build and stays with the project), `-085` (pending phase-5 `scope_creep_warning` Q-Gate findings are not listed at finalize entry, which queries `--phase 6-finalize` only, `SKILL.md:322`; the first sign is `pre_merge_gate merge` refusing `blocking_findings_present` with the PR already enqueued; the refusal is correct, only its lateness is the cost) |
| low | 1 | `-076` (a review-fix commit added an unrequested ADR bullet; the functional review caught it and cost one loop-back, an advisory-scope practice) |
| covered | 10 | `-074` and `-086` (a bot's in-place summary or walkthrough edit reopens a handled finding: `-050`, `PLAN-LB-132`, `-123`); `-077` and `-082` ("must fail at `<commit>`" criteria with no recorded red run; the criteria-evidence medium cluster, pm 289 and `2026-11-09-16-001`/`-16-004`); `-078` (affected files with no success criterion; the outline gate caught it, `2026-11-09-16-008`..`-16-010`); `-079` and `-080` (invented `qgate query`, `list --severity` and `--findings-file`: `-044`/`-100`); `-081` (`trigger-bot` uncaught traceback, again with no top-level handler; recurrence of `pm2-105`, cause still unreproduced; the truncated-stderr remark adds no defect); `-084` (the squash message is the PR body plus the bot summary and stale trailers: the 2026-11-24 `-044`/`-045`/`-065` rows; the repository default-message change is an operator decision by the message's own account); `-087` (a pair token on the bare-name `--finished-review-bots` flag: `a02-082` item 4 and `client-framework-aspects-040`; the call fails closed) |

### Dispositions

| Disposition | Count |
|---|---|
| filed (1 filing) | 2 |
| medium | 2 |
| low | 1 |
| covered | 10 |
| **total** | **15** |

Checked at `cfbffc478`: `branch-cleanup.md:1961-1976` and `:2118-2120` (the wait precedes the lock release), `phase-6-finalize/SKILL.md:322` (the entry query is `--phase 6-finalize`). Everything else rests on the message text and the earlier indexes. Not landed by this run.

## Sweep 2026-12-22 — inbox drain, 136 messages (`drain` action)

Machine: Linux (`/home/oliver/git`). Checked at `19597266b`, level with `origin/main`. Input: 136 live, valid
`candidate-lesson` messages from `libraries-iteration-2` (`-013`..`-129`, 117), `ui-extensibility`
(`-053`..`-068`, 16) and `client-framework-aspects` (`-088`..`-090`, 3), none a landing. Four read-only
`execution-context-level-5` leaves drafted the grading; the orchestrator adjudicated and re-read the code of
each filed item. No domain-bundle item. Message bodies are verbatim in `inbox/archive/{sender}/`.

### Filed to `live-blockers` (5 filings, 7 messages)

| Filing | Grade | Sources | Subject |
|---|---|---|---|
| `lessons-routing-127` | high (orchestrator) | `libraries-iteration-2-129` item 1 | `review-gate` reads findings under an unknown, uncounted review-body heading as zero and allows the merge |
| `lessons-routing-128` | high (operator) | `-098`, `-126` | `manage-tasks update --status done` bypasses the owed-verification hold and the reversal-verdict gate |
| `lessons-routing-129` | high (operator) | `-114` | A finalize review step can be recorded `done` at a new HEAD without running |
| `lessons-routing-130` | high (operator) | `-035` | The re-fire waiver remedy is refused when reviews were validated at an earlier HEAD (rest of `-060`) |
| `lessons-routing-131` | high (operator) | `-016`, `-043` | The retrospective is dispatched with a notation `resolve-workflow` rejects |

`libraries-iteration-2-129` item 2 (a merged PR answers `required_review_missing`) is medium, not filed.

### Archived (129 messages, not filed)

| Level | Count | Messages |
|---|---:|---|
| stale | 13 | `libraries-iteration-2` `-023`, `-026`, `-028`, `-036`, `-050`, `-052`, `-056`, `-071`, `-100`, `-107`, `-115`; `ui-extensibility-056`, `-064` |
| medium | 13 | `libraries-iteration-2` `-040`, `-041`, `-054`, `-058`, `-077`, `-096`, `-105`, `-108`; `ui-extensibility-058`, `-060`, `-062`, `-067`; `client-framework-aspects-089` |
| low | 11 | `libraries-iteration-2` `-014`, `-031`, `-059`, `-060`, `-061`, `-062`, `-063`, `-084`, `-092`, `-113`; `ui-extensibility-063` |
| covered | 92 | `libraries-iteration-2` (81) `-013`, `-015`, `-017`..`-022`, `-024`, `-025`, `-027`, `-029`, `-030`, `-032`..`-034`, `-037`..`-039`, `-042`, `-044`..`-049`, `-051`, `-053`, `-055`, `-057`, `-064`..`-070`, `-072`..`-076`, `-078`..`-083`, `-085`..`-091`, `-093`..`-095`, `-097`, `-099`, `-101`..`-104`, `-106`, `-109`..`-112`, `-116`..`-125`, `-127`, `-128`; `ui-extensibility` `-053`, `-054`, `-055`, `-057`, `-059`, `-061`, `-065`, `-066`, `-068`; `client-framework-aspects-088`, `-090` |

The `-054` and `-058` medium rows include a gap read in code and not observed: the weakened-test check does not
count mock `verify(...)` as an assertion (`_review_support_integrity.py` `ASSERTION_PATTERNS`); the operator
graded it medium. `ui-extensibility-054` and `-066` (`architecture search --content` reports a clean zero over
file types it never indexed) rest on the earlier `lessons-routing-051`, which `live-blockers` discarded as not
blocking. `libraries-iteration-2-095` and `-112` are recurrence evidence for `lessons-routing-114`.

Only the filed items were re-read in code by the orchestrator; the other grades rest on the leaves' reading.
Not landed by this run.

## Sweep 2026-12-25 — inbox drain, 48 messages (`drain` action)

Machine: macOS (`/Users/oliver/git`). Checked at `01f18ff13`; the ledger worktree was fast-forwarded onto
`origin/main` first (3 behind, 0 ahead). Input: 48 live, valid `candidate-lesson` messages from
`ui-extensibility` (`-069`..`-113`, 45), `configurable-content-implementation` (`-001`, `-002`) and
`ui-improvements-orchestrator` (`-002`), none a landing. Graded in the orchestrator session, no leaf dispatched.
Message bodies are verbatim in `inbox/archive/{sender}/`.

### Filed to `live-blockers` (4 filings, 6 messages)

| Filing | Grade | Sources | Subject |
|---|---|---|---|
| `lessons-routing-132` | high (operator) | `configurable-content-implementation-001` | `review-gate` reads a concern phrase the reviewer only quotes as an open concern |
| `lessons-routing-133` | high (operator) | `ui-extensibility-112` | An owed build with planned test failures deadlocks the task chain; the planned-failure exception covers the leaf only |
| `lessons-routing-134` | high (operator) | `ui-extensibility-079`, `-094`, `-100` | The build-verdict tie cannot read a `verify -Ppre-commit` gate row |
| `lessons-routing-135` | low, domain | `ui-extensibility-088` | `pm-documents:ref-asciidoc` `asciidoc validate` has no baseline mode |

`-134` lifts a subject that earlier sweeps graded medium (Audit-Notary `2026-12-06-22-001`, `ui-extensibility-003`,
`-027`, `-043`).

### Amended into still-queued filings (5 messages, each now revision 1 with the full body)

| Filing | Sources | Added |
|---|---|---|
| `lessons-routing-127` | `ui-extensibility-069`, `ui-improvements-orchestrator-002` | The `actionable-findings-layout:v1` markup, three parser gaps, five more pull requests |
| `lessons-routing-128` | `ui-extensibility-086` | The owed hold is also lost because `execute-task` closes the last step before the tier is resolved |
| `lessons-routing-131` | `ui-extensibility-097`, `-101` | The same `workflow_not_found` for the bare `plan-marshall:automatic-review` |

### Archived (37 messages, not filed)

| Level | Count | Messages |
|---|---:|---|
| medium | 2 | `ui-extensibility-076`, `-104` (`build-npm` has no `resolve-test-scope` verb, so every npm task pays one rejected call and falls back to a module-wide hand-back; the fallback works) |
| low | 1 | `ui-extensibility-093` (the `automatic-review` record does not say that the final head went unreviewed, or why; the outcome was within policy) |
| covered | 34 | See the clusters below |

Covered clusters (`ui-extensibility` unless named):

- Project skills under `.claude/skills/` are not probed: `configurable-content-implementation-002`; `pm-mcp-core-m2-m4-262` (medium), related `lessons-routing-121`. Still true at `spec_skills.py:174-226`.
- Scope-creep check asks again about accepted residuals and fix-task files: `-070`, `-081`, `-110`; TokenSheriff `2026-11-13-06-006`, `libraries-iteration-2-122`.
- Pair token on the bare-name `--finished-review-bots` flag: `-071`, `-083`; `client-framework-aspects-087`.
- `architecture --plan-id P search`: `-072`, `-105`; `libraries-iteration-2-002` (medium). The form parses at `01f18ff13`: a run with an unresolvable plan answered `worktree_resolution_failed` with exit 2, the exit code logged as `argparse_rejection`. That this was the cause in the two plans is likely, not shown.
- Invented verbs and flags: `-073`, `-077`, `-084`, `-091`, `-092`, `-099`, `-106`, `-107`, `-108`; `-044` and `-100`. `phase-3-outline/SKILL.md:785` still reads `qgate add/query/resolve`.
- A commit without its change-ledger row: `-074`, `-109`; `-087`, `PLAN-LB-126`, `libraries-iteration-2-104`. The two different shas in `-109` are unexplained.
- Build-server wait lines flood the work log: `-075`, `-103`; the medium wait-log cluster.
- Retrospective footprint of a stacked delivery: `-078`; `2026-10-13-14-002`, `pm-mcp-core-m2-m4-v2-043`.
- File count against the per-PR review limit at outline: `-080`; `-050`, Audit-Notary `2026-12-11-07-004`.
- The outline keeps "open question" wording after the operator answered: `-082`, `-098`; `2026-09-22-18-001`.
- Dispatch-boundary rows without key or tokens: `-085`, `-113`; the measurement cluster, FOCUS RULE.
- A leaf leaves a build wait running in the background: `-087`; `lessons-routing-114`, `libraries-iteration-2-095`.
- Outline scope taken from named pages, not from a search for the restated statement: `-089`, `-090`; `-049`.
- Learned build timeout too short under load: `-095`; the build-timeout medium cluster.
- A docs-only loop-back repeats the whole gate cycle: `-096`; the re-fire cost cluster, FOCUS RULE.
- `sonar-roundtrip` fails closed on a docs-only PR: `-102`; `pm-mcp-core-m2-m4-v2-039`. Sonar is not enabled.
- `architecture search --content` returns no line numbers to leaves without Grep: `-111`; `libraries-iteration-2-084`, `-051`.

### Dispositions

| Disposition | Count |
|---|---|
| filed (4 filings) | 6 |
| amended into a queued filing | 5 |
| medium | 2 |
| low | 1 |
| covered | 34 |
| **total** | **48** |

The filed and amended items were re-read in code at `01f18ff13`; `review-gate` and the build-verdict tie were not
run. The other grades rest on the message text and the earlier indexes. Not landed by this run.
