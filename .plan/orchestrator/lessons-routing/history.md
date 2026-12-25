# Lessons Routing — settled narrative moved verbatim out of `epic.md` (append-only)

## 2026-10-12 — third `ingest` run (inbox, 143 messages)

Corpus at start: 0. The input was this epic's own inbox: 133 messages from the `pm-mcp-core-m2-m4`
orchestrator (123 `candidate-lesson`, 10 `finding` from PLAN-41, its first plan under Antigravity), all
about the `plan-marshall` bundle except two domain-bundle subjects. The ingest grading of RULING
2026-10-09 was applied to the messages in place of a corpus scan; each message was archived through
`inbox archive` after its filing or archive copy existed. Per-message dispositions and clusters:
`lessons-archive/INDEX.md` § Sweep 2026-10-12. Decision log: the 20 lines of 2026-10-12T13:53–13:54Z.

Operator rulings this run: **Antigravity findings are the highest priority** (graded critical — they
prevent Antigravity from working); cross-repo deliverables, the assessment-coverage Q-Gate and the 4-plan
Q-Gate hash skip were put to the operator as borderline and graded **high**.

| Disposition | Messages | Where |
|---|---|---|
| critical / high, filed to `live-blockers` | 58 in 13 filings (`lessons-routing-011`..`-023`) | `live-blockers/inbox/`; bodies in `lessons-archive/filed-live-blockers/` |
| domain content, filed to `live-blockers` | 7 in 2 filings (`-024` medium `pm-dev-java`, `-025` low `pm-dev-java-cui`) | same |
| stale, archived | 6 (scope-creep fixed by #1745, Maven test count by #1750) | `lessons-archive/stale/` |
| medium, archived | 39 | `lessons-archive/medium/` |
| low, archived | 23 | `lessons-archive/low/` |
| late arrivals `-134`..`-143` (PLAN-11), archived | 10: 1 stale, 6 medium, 3 low | same directories |

Checked at `fc0090a24`: still present — ci-verify producers outside the verification-feedback
accept-set, `deliverable: 0` rejected by `commit-add`, execution-context Step 4 mapping only
`marketplace/bundles/`, no goal guard in `maven run`, `foreign_pr_gate.py` assuming `feature/{plan_id}`,
ungated Quarkus/Weld skills in `pm-dev-java`, no single-use/loopback rule in `cui-http-testing`. The
Antigravity findings rest on the sender's verification against the archived PLAN-41.

## 2026-10-13 — fourth `ingest` run (inbox, 46 messages)

Corpus at start: 0. The input was this epic's inbox: 46 messages from the `pm-mcp-core-m2-m4`
orchestrator (`-144`..`-189`; 36 `candidate-lesson`, 10 `finding`) from PLAN-44 under opencode and
PLAN-13 / PLAN-18 under Claude Code. Ingest grading of RULING 2026-10-09 applied to the messages;
each was archived through `inbox archive` after its archive copy existed. Per-message dispositions:
`lessons-archive/INDEX.md` § Sweep 2026-10-13.

Operator rulings this run: `-171` (CodeRabbit summary-only concerns never filed) **high**; the opencode
PLAN-44 cluster **critical/high**, as the `lessons-routing-015` recurrence on a second non-Claude harness.

| Disposition | Messages | Where |
|---|---|---|
| critical/high, filed to `live-blockers` | 6 in `lessons-routing-026` | `live-blockers/inbox/`; bodies in `lessons-archive/filed-live-blockers/` |
| high, filed | 1 in `-027` | same |
| recurrence evidence for `-013`, `-018`..`-024`, filed | 13 in `-028` | same |
| medium, archived | 16 | `lessons-archive/medium/` |
| low, archived | 10 | `lessons-archive/low/` |
| stale | 0 | — |

Checked at `0c87ca07b`: the CodeRabbit summary comment is a whole-comment `ignore_patterns` drop
(`automatic-review/standards/coderabbit.md` lines 59–61). `-149`..`-152` failed envelope validation
(`filename_sender_mismatch` — plan messages relayed by file copy under the orchestrator's sender name);
graded on content and archived.

## 2026-10-13 — fifth `ingest` run (inbox, 13 messages)

Corpus at start: 0. Input: 13 messages (`pm-mcp-core-m2-m4-190`..`-202`) from pm-mcp-core PLAN-54
(`static-verifier-rule-gaps-completion`, #48, Claude Code), arrived after the fourth run landed (#1762).
Per-message dispositions: `lessons-archive/INDEX.md` § Sweep 2026-10-13 (second run).

| Disposition | Messages | Where |
|---|---|---|
| high recurrence of `-022`, filed | 1 (191) | added to the undrained `live-blockers` message `lessons-routing-028` by `inbox amend` (revision 1) — no new filing |
| medium, archived | 8 | `lessons-archive/medium/` |
| low, archived | 4 | `lessons-archive/low/` |
| stale | 0 | — |

No borderline grade, no operator ruling needed.

## 2026-10-15 — sixth `ingest` run (inbox, 97 messages)

Corpus at start: 0. Input: 84 messages (`pm-mcp-core-m2-m4-203`..`-286`) from pm-mcp-core plans, plus 13 late arrivals from `api-sheriff-kidicap-gateway-requirements` (API-Sheriff plan `32-early-answer-it-timeouts`, PR cuioss/API-Sheriff#466) that landed mid-run and were graded in the same run. Per-message dispositions: `lessons-archive/INDEX.md` § Sweep 2026-10-15.

Operator rulings this run: all five `pm-mcp-core` borderlines graded **high** (224, 232 framework-skill over-attachment; 247 verification scope plus `.md` false-pass; 252 module ADR collisions; 267 pre-push DEGRADED on Maven); late-arrival 006 graded **medium**.

| Disposition | Messages | Where |
|---|---|---|
| high, filed to `live-blockers` | 40 in 15 filings (`lessons-routing-029`..`-043`) | `live-blockers/inbox/`; bodies in `lessons-archive/filed-live-blockers/` |
| medium, archived | 45 | `lessons-archive/medium/` |
| low, archived | 12 | `lessons-archive/low/` |
| stale | 0 | — |

Recurrences carried: deep-lane no-assessments (`-022`, filing `-032`), Q-Gate hash skip (`-023`, `-033`), fix-task deliverable 0 (`-020`, `-034`), sibling-repo lifecycle (`-018`, `-029`), ci-verify triage (`-019`, `-043` evidence only).

## 2026-11-01 — eighth `ingest` run (cross-repo: API-Sheriff and TokenSheriff)

Corpus at start: 0 in this repo. The operator asked for every sibling checkout's lessons to be
analysed and, where relevant to plan-marshall, moved into this epic's archive, de-duplicated and
incorporated. Two sibling checkouts hold a lessons store: `API-Sheriff` (43 lessons) and
`TokenSheriff` (18). RULING 2026-10-09 grading applied to remote text, which is externally-sourced
and was treated as a lead. Per-lesson dispositions and clusters: `lessons-archive/INDEX.md` § Sweep
2026-11-01.

| Disposition | Lessons | Where |
|---|---|---|
| high / medium, filed to `live-blockers` | 19 in 6 messages, `lessons-routing-058`..`-063` | `live-blockers/inbox/`; bodies in `lessons-archive/filed-live-blockers/sweep-2026-11-01/` |
| medium, archived | 11 | `lessons-archive/medium/{repo}/` |
| low, archived (8 of them already-covered) | 15 | `lessons-archive/low/{repo}/` |
| stale, archived | 1 | `lessons-archive/stale/API-Sheriff/` |
| not applicable, left in the source checkout | 15 | `API-Sheriff` 10, `TokenSheriff` 5 |

Operator rulings this run: three borderlines graded **high** against a medium default — the
no-progress rule that records a prescribed phase-5 yield as `error` (`-059`), the pre-merge head
binding (`-060`), and the Surefire `Skipped` parser false positive (`-061`). All three sit against
`live-blockers`' FOCUS RULE (high and blocking only); the grade is the operator's and each message
says so. `-060` asks for a residual check only, because the plugin version the consumer ran is
unknown and PLAN-LB-55 and PLAN-LB-101 shipped. `-062` and `-063` are domain content (`pm-documents`,
`pm-dev-java`) filed at medium/low under RULING 2026-10-09 and may be discarded under the same focus rule.

Checked at this run: the destination epic's phase (`orchestrating`) before routing; that
`SecureRandom` appears only in `persona-security-expert`'s crypto standard and that no Java standard
names U+2028; and that the addressee mailbox answers the stale merge-hold lesson. Nothing else was
re-verified in code: filed items rest on the lesson text.

**Deviation from the cross-repo doc.** `workflow/lessons-handling.md` Step 5 removes integrated remote
files with `git -C {remote_repo} rm` plus a commit. The remote stores sit under the git-ignored
`.plan/local/`, so `git rm` cannot apply to them; the 46 integrated files are removed with plain `rm`
after the archive copy and the inbox messages exist (RULING 2026-09-21 authorizes file operations for
this cleanup). The remote stores' own tombstones are not written for them. No commit was made in
either remote repository.

Duplicates against earlier sweeps were found rather than filed twice: eight lessons were archived as
already-covered, and two filings are recurrences of subjects already owned in `live-blockers` (`-058`,
three of its four items; `-060`). The rest are new: `-059`, `-061`, the fourth item of `-058`, and the
two domain-content filings.

## 2026-11-02 — ninth `ingest` run (inbox, 116 messages)

Corpus at start: 0. Inbox at start: 116 live, valid messages, none a landing. 78 came from the API-Sheriff epic `api-sheriff-0-2-0`, and 13 more were API-Sheriff observations relayed under this epic's own sender id (`lessons-routing-001`..`-013`). The other 25 came from three `plan-v02-*` plans and from `pm-mcp-core-corpus-group-contamination`. Grading was drafted by one read-only level-5 leaf and adjudicated here. Per-message dispositions: `lessons-archive/INDEX.md` § Sweep 2026-11-02.

| Disposition | Messages | Where |
|---|---|---|
| high, filed to `live-blockers` | 15 in 5 filings (`lessons-routing-064`..`-068`) | `live-blockers/inbox/` |
| already-covered (incl. 3 added to the amended `-060`) | 39 | archived; no new filing |
| medium, archived | 50 | `inbox/archive/{sender}/` |
| low, archived | 12 | same |
| stale | 0 | — |

Operator rulings: all four borderlines were graded **high** — review-ingest fidelity (`-067`) and the freshness false pass (`-068`). The undrained `live-blockers` message `lessons-routing-060` was amended (revision 1) with the waiver-refused-at-merge recurrence rather than refiled.

Checked at `c431a8193`: the criteria bullet regex (`_criteria_snapshot.py:72`); `--no-renames` and the pre-image read at the base tip (`_review_support_integrity.py:75`, `:81-84`); the `inline` participation evidence needs no marker (`coderabbit.md:50`); and `refire_waiver` is absent from every `pre_merge_gate` source. Medium and low grades rest on the message text. As in the 2026-10-23 run, message bodies stay verbatim in `inbox/archive/`, and no copy was made under `lessons-archive/{level}/`.

## 2026-11-10 — twelfth `ingest` run (corpus)

Corpus at start: 29 active lessons (`2026-09-22-06-001` to `2026-10-02-13-007`), all about the `plan-marshall` bundle, none seen by an earlier sweep. Per-lesson dispositions: `lessons-archive/INDEX.md` § Sweep 2026-11-10 (third run).

| Disposition | Lessons | Where |
|---|---|---|
| high (operator), filed to `live-blockers` | 1 in `lessons-routing-086` (a build-server submit with no plan selector builds the main checkout and reports success) | `live-blockers/inbox/`; body in `lessons-archive/filed-live-blockers/` |
| stale, archived | 16 (fixed or retired at HEAD: #1559, #1685, #1718, #1750, #1758, #1866, #1941, PLAN-LB-42/44/54) | `lessons-archive/stale/` |
| medium, archived | 4 (daemon timeout tuning, baseline-reconcile probe, the `post_responses` cluster of two) | `lessons-archive/medium/` |
| already-covered, archived | 4 | `lessons-archive/low/` |
| low, archived | 4 | `lessons-archive/low/` |

All 29 were removed through `manage-lessons remove` after their archive copy existed (verdict `superseded` for the filed one, `redundant` for the four already covered, `obsolete` for the rest). Corpus after the run: 0 active. Operator rulings: the raw build-server submit was graded **high** from a borderline; the `post_responses` cluster and the baseline-reconcile probe were graded **medium**. Checked and re-read at `e7033b83a`: `github_pr.py:3648`, `build_server.py:436-452` and `:498-520`. The other grades rest on two read-only leaves' citations. `2026-09-24-05-001` collides with an archived lesson of the same id (a different lesson) and is stored as `medium/2026-09-24-05-001-post-responses.md`. `lessons-routing-054`, which three of the lessons relate to, was already drained in `live-blockers`, so the merge-lock recurrence was recorded here rather than amended.

## 2026-11-15 — inbox drain (38 messages, the `drain` action)

Drained this epic's own inbox: 7 messages from `api-sheriff-api-sheriff-0-2-0`, 5 from `api-sheriff-security-hardening-tier-1` and 26 from `pm-mcp-core-m2-m4-v2`. All 38 valid, live, none a landing (30 `candidate-lesson`, 8 `finding`). Graded under RULING 2026-10-09 in the orchestrator session, with ground-truth checks at `34b92e0ca`. Per-message record: `lessons-archive/INDEX.md` § Sweep 2026-11-15 (third run).

| Disposition | Messages | Where |
|---|---|---|
| filed to `live-blockers` | 4 | `lessons-routing-087` (high; pm2-009, -021, -023) and `lessons-routing-088` (high, operator; pm2-028) |
| already-covered | 2 | `-064`, `-078` |
| stale | 2 | refuted or outdated at HEAD |
| medium | 24 | message text stays in `inbox/archive/{sender}/` |
| low | 6 | the same |

Operator rulings: the baseline-drift recovery graded **high**; the `verdict_inputs` cluster and the branch-cleanup stall kept **medium**. The gate-rewrite commit cluster was graded high by the orchestrator: a false block of a normal phase-5 hand-back on three plans, the same shape `PLAN-LB-126` ruled blocking for the finalize half. Items that name Sonar were ignored (Sonar is not enabled). The three `live-blockers` filings of the 2026-11-10 drain (`-084` to `-086`) are archived there, so that follow-up is closed.

## 2026-11-15 — sixteenth `ingest` run (`gather`, cross-repo: macOS sibling checkouts)

Run as the epic-local `gather` command (RULING 2026-11-02) on the macOS machine, in parallel with the Linux session's runs above, which hold a different store population. Stores found: pm-mcp-core (49), plan-marshall-mcp (6), nifi-extensions (6), cui-open-rewrite (2), TokenSheriff (1), cui-jsf-test-basic (1) and pm-mcp-clients (1, new since the 2026-11-10 macOS run); API-Sheriff holds tombstones only. 66 lesson files in all. Nothing is in scope: the 65 already in the stores at the last macOS run are left-in-place project-only lessons, and the one new lesson is about the pm-mcp-clients web client and mock runtime. Nothing was filed, moved or removed. Per-lesson dispositions and the probe list: `lessons-archive/INDEX.md` § Sweep 2026-11-15 (fourth run).

| Disposition | Lessons | Where |
|---|---|---|
| filed to `live-blockers` | 0 | — |
| moved to the archive | 0 | — |
| not applicable, left in source | 66 | pm-mcp-core 49, plan-marshall-mcp 6, nifi-extensions 6, cui-open-rewrite 2, TokenSheriff 1, cui-jsf-test-basic 1, pm-mcp-clients 1 |

Ids were compared for `plan-marshall-mcp` (6) and `cui-open-rewrite` (2): they equal the ids the 2026-11-10 macOS run left in place. The other 57 (`pm-mcp-core` 49, `nifi-extensions` 6, `TokenSheriff` 1, `cui-jsf-test-basic` 1) were first compared by count only and then, at the operator's request the same day, **re-read in full and re-graded** (two read-only leaves given explicit file lists, because no listing tool was available to them): 52 are project-only, 5 were borderline and were re-read here and graded project-only; none is in scope. Per-lesson reasons: `lessons-archive/INDEX.md` § Sweep 2026-11-15 (fourth run), "Re-grade of the left-in-place lessons". Store discovery used `find` (the Glob tool was unavailable) and the ruling's `git status --ignored` for counts. The 2026-11-10 macOS coverage gap is closed: a depth-6 `find` over `/Users/oliver/git` reaches one level inside `other-llm-projects` and `other-test-projects` and returned no store beyond the seven repositories above, and a depth-9 `find` found no store in a sibling worktree. This repository's own corpus is `ingest` scope and was not touched by this run.

## 2026-11-16 — third `gather` run (cross-repo: API-Sheriff and TokenSheriff)

At the operator's request. This machine (`/home/oliver/git`) has eleven sibling checkouts; two hold a lessons store: `API-Sheriff` (10) and `TokenSheriff` (49). The other nine, `cui-http` among them, are recorded zeros, as is this repository's own corpus (tombstones only). The three `_orchestrator` worktrees hold no store. The probe was the ruling's `git status --ignored`, run after it had returned a known non-empty store. Three read-only leaves graded the 59 lessons against `ee019bf1d`; the orchestrator re-read the evidence of every filed item. Per-lesson dispositions: `lessons-archive/INDEX.md` § Sweep 2026-11-16 (fourth run).

| Disposition | Lessons | Where |
|---|---|---|
| high (operator), filed to `live-blockers` | 3 in `lessons-routing-092` (the dispatch seam cannot find an installed `execution-context-level-N` agent; reproduced), `-093` (a root aggregator's `module-tests` is plain `mvn test` and cannot resolve a sibling test-jar) and `-094` (the documented marker gate has no caller) | `live-blockers/inbox/`; copies in `lessons-archive/filed-live-blockers/sweep-2026-11-16/{repo}/` |
| domain content, filed as one umbrella (operator) | 9 in `lessons-routing-095` (`ext-triage-java`, `java-concurrency.md`, Sonar S1192, sibling-path security parity, `@EnumSource`, sanitise-every-sink) | same |
| medium | 4 | `lessons-archive/medium/TokenSheriff/` |
| stale | 1 | `lessons-archive/stale/TokenSheriff/` |
| already-covered or low | 14 | `lessons-archive/low/TokenSheriff/` |
| not applicable, left in source | 28 (API-Sheriff 9, TokenSheriff 19) | — |

Operator rulings: the three borderlines above were graded **high** (the marker gate from a leaf grade of medium; the Maven one without a Maven run, which the filing states), and every domain-content gap was to go into **one** filing. The `live-blockers` FOCUS RULE (high and blocking only) may still discard individual items of `-095`. The destination epic was open (`phase: orchestrating`) before routing. The run began on a ledger worktree 42 commits behind main, against the Multi-Machine Operation ruling (fetch main and replay first): the filings were first numbered `-087`..`-090`, colliding with the `-087`..`-091` already on main, and were renumbered to `-092`..`-095` at the rebase; main's `-087`..`-091` were compared with them by title only, and the "no undrained filing to amend" check was made against the stale inbox.

Lessons were moved with `mv -n`; all 31 destinations and the 28 remaining sources were verified, and no source-repo commit was made. ⚠ Not run: Maven, for `-093`. The consumers' installed plugin versions are unknown, and several "fixed" verdicts predate the lessons. This run also reconciles the 2026-11-02 and 2026-11-10 "unreconciled" notes for these two stores: every id the 2026-11-01 run recorded as left in place is still at its path, so they were not lost.

## 2026-12-06 — eighteenth `ingest` run (`gather`, cross-repo: macOS sibling checkouts)

Run as the epic-local `gather` command (RULING 2026-11-02) on the macOS machine, parent `/Users/oliver/git`. The ledger worktree was fetched and replayed onto `origin/main` first (it was 109 commits behind; 0 ahead), per Multi-Machine Operation rule 3; `live-blockers` was open (`phase: orchestrating`) with an empty live inbox and an empty queue before routing.

**Probe.** All 40 sibling directories under `/Users/oliver/git` were probed with `git status --porcelain --ignored --untracked-files=all -- .plan/local/lessons-learned`, after `pm-mcp-core` had answered with a known non-empty store. Sibling worktrees (`*/.plan/local/worktrees/**/.plan/local/lessons-learned`) and the three plain directories (`doc`, `other-llm-projects`, `other-test-projects`, `worktrees`) were globbed for stores and returned none. This repository's own corpus is `ingest` scope and was not touched.

| Store | Active lessons | In scope | Project-only |
|---|---:|---:|---:|
| `Audit-Notary` (new store) | 81 | 73 | 8 |
| `pm-mcp-core` | 49 | 0 | 49 |
| `pm-mcp-clients` | 7 | 6 | 1 |
| `plan-marshall-mcp` | 6 | 0 | 6 |
| `nifi-extensions` | 6 | 0 | 6 |
| `cui-open-rewrite` | 2 | 0 | 2 |
| `TokenSheriff` | 1 | 0 | 1 |
| `cui-jsf-test-basic` | 1 | 0 | 1 |
| `API-Sheriff` | 0 (tombstones only) | 0 | 0 |

Zero stores, all recorded zeros after the known-non-empty baseline: `coderabbit`, `cui-core-ui-model`, `cui-http`, `cui-java-module-template`, `cui-jsf-components`, `cui-portal-core-check`, `cui-portal-core`, `cui-reference-documentation`, `cui-test-generator`, `cui-test-keycloak-integration`, `cui-test-mockwebserver-junit5`, `cui-test-value-objects`, `cuioss-organization`, `cuioss-review-bot`, `cuioss.github.io`, `git-document-repository`, `plan-marshall-business`, `plan-marshall-documentation`, `plan-marshall-telemetry-question-loop-follow-up`, `plan-marshall-telemetry`, `playwright-test-artifacts`, `pm-mcp-parent`. Repositories with no `.plan/local` directory: `cui-java-tools`, `cui-llm-rules`, `cui-portal-ui`, `cui-test-juli-logger`, `cuioss-parent-pom`. Non-repositories: `doc`, `other-llm-projects`, `other-test-projects`, `worktrees`.

**Totals:** 153 active lessons scanned; **79 in scope**, **74 project-only** left in their source stores.

Grading was drafted by four read-only leaves (three on `Audit-Notary` by date batch, one on `pm-mcp-clients`) and adjudicated here; the five filed items' evidence was re-read at `f2c327622`, the rest rests on the leaves' reading of the lesson text. Dedup is against `lessons-archive/INDEX.md`; the `live-blockers` inbox was empty, so nothing was amended.

#### Filed to `live-blockers` (5 filings)

| Filing | Grade | Source | Subject |
|---|---|---|---|
| `lessons-routing-107` | high | `Audit-Notary 2026-12-01-17-007` | Build-error ingest stores one finding per log line, no noise table or grouping (2,434 findings, 508 hand-resolved); `_build_shared.py:1081-1093` |
| `lessons-routing-108` | high | `Audit-Notary 2026-12-03-07-008` | Execution-profile lane cutoff drops a Done-when-required step; `manage-execution-manifest.py:2908-2930` consults no success criterion |
| `lessons-routing-109` | high | `Audit-Notary 2026-12-04-13-002` | No rule binds a phase-5 leaf to an operator-approved outline decision; the leaf reverted UA-002 |
| `lessons-routing-110` | high | `pm-mcp-clients 2026-11-22-16-005` | A task over a >10k-line file exhausts envelopes twice; `phase-4-plan` has no method-batch split |
| `lessons-routing-111` | medium, domain | `Audit-Notary 2026-12-04-07-008` | `pm-dev-frontend:jest-testing` lacks the `toHaveLength` / Sonar S5906 rule |

Filed bodies are in `lessons-archive/filed-live-blockers/sweep-2026-12-06/{Audit-Notary,pm-mcp-clients}/`, and the five source lessons were removed from their stores after those copies existed.

#### Archived as covered/low (33)

Recurrences of a subject already archived or filed, or a measurement/cost subject the focus rule keeps out. Audit-Notary: `2026-11-30-19-003`, `-19-004`, `-19-005`, `-19-006`, `-19-007`, `-19-009`; `2026-12-01-17-006`, `-17-008`; `2026-12-02-16-003`, `-16-004`, `-16-005`, `-16-006`; `2026-12-03-07-001`, `-07-004`, `-07-012` (header-less), `-07-013`, `-15-001`, `-15-004`, `-15-005`, `-15-007`, `-15-008`, `-17-003`, `-17-004`; `2026-12-04-07-002`, `-07-009` (header-less), `2026-12-05-11-002`, `-11-004`, `-11-005`, `-11-007`, `2026-12-05-22-001`, `-22-002`, `-22-005`. pm-mcp-clients: `2026-11-22-16-003`.

#### Archived as medium (41)

Audit-Notary: `2026-11-30-19-001`, `-19-002`, `-19-008`, `-19-010`; `2026-12-01-17-001`..`-17-005`; `2026-12-02-16-001`; `2026-12-03-07-002`, `-07-005`..`-07-007`, `-07-009`, `-07-011`, `-15-006`, `-17-001`, `-17-002`, `-17-005`; `2026-12-04-07-001`, `-07-003`..`-07-007`, `-07-010`; `2026-12-05-11-001`, `-11-003`, `-11-006`; `2026-12-05-22-003`, `-22-004`, `-22-006`..`-22-010`. pm-mcp-clients: `2026-11-21-19-001`, `2026-11-22-16-001`, `-16-002`, `-16-004`.

#### Project-only, left in source (74)

`Audit-Notary` 8 (`2026-12-02-16-002`, `2026-12-03-07-003`, `-07-010`, `-15-002`, `-15-003`, `2026-12-04-13-001`, `2026-12-05-22-011`, `-22-012`); `pm-mcp-clients` 1 (`2026-11-12-23-001`); `pm-mcp-core` 49, `plan-marshall-mcp` 6, `nifi-extensions` 6, `cui-open-rewrite` 2, `TokenSheriff` 1, `cui-jsf-test-basic` 1 (the last six re-verified unchanged against the 2026-11-15 macOS run).

#### Relocation completed (operator-run script)

The harness guard refuses shell `mv`/`cp` (R2) and a remote executor (R5), so the relocation ran as an operator-invoked script, `.plan/temp/relocate-gather-2026-12-06.py`, after a dry run that reported all 74 as `would_move`. `--apply` moved all 74 with `mv -n` semantics: 37 `medium` + 32 `low` in `Audit-Notary`, 4 `medium` + 1 `low` in `pm-mcp-clients`; `moved: 74` and every other outcome `0`. Verified on disk: the four archive directories hold the 74 files, `Audit-Notary` keeps its 8 project-only lessons, and `pm-mcp-clients` keeps its 1. The five filed sources remain removed, with tombstones as noted above. Report: `.plan/temp/relocate-gather-2026-12-06-report.json`.

Not landed by this run.

## 2026-12-06 — inbox drain (113 messages, the `drain` action)

Machine: macOS (`/Users/oliver/git`). The ledger worktree was level with `origin/main` (`73d8e814`) first. Input: 113 live, valid, unconsumed messages, none a landing — `libraries-initial-implementation` 100 (`-080`..`-179`), `client-framework-aspects` 4 (`-013`..`-016`), `pm-mcp-core-m2-m4` 5 (`-408`..`-412`), `api-sheriff-security-hardening-tier-2` 4 (`-001`..`-004`). Three read-only leaves drafted the grading; the orchestrator adjudicated every row, re-reading each filing candidate against HEAD and against the `live-blockers` shipped/landing record. Per-message record: `lessons-archive/INDEX.md` § Sweep 2026-12-06 (second run).

| Disposition | Messages | Where |
|---|---|---|
| high, filed to `live-blockers` | 1 in `lessons-routing-112` (`libraries-initial-implementation-155`: an operator-accepted `unrequested_change` re-blocks every new head; the `weakened_test` accepted-set model was never extended) | `live-blockers/inbox/` |
| domain content, filed | 1 in `lessons-routing-113` (`libraries-initial-implementation-088`: `pm-dev-java:java-core` lacks the signed-byte `& 0xFF` rule, Sonar S3034) | same |
| medium, archived | 26 | `inbox/archive/{sender}/` |
| low, archived | 10 | same |
| stale, archived | 3 (`libraries-initial-implementation-093`/`-111` refuted by `create-pr.md:68-71`; `-141` by #2012) | same |
| already-covered, archived | 72 | same |

Adjudications: `libraries-initial-implementation-136` kept **medium** (the orchestrator caught the unapproved suppression, and Sonar is not enabled); `-172` and the API-Sheriff null-root item archived **covered** because `PLAN-LB-100` and `PLAN-LB-146/149/158` shipped those fixes; `-093` archived **stale** because `create-pr.md` already treats a closed/merged PR from `pr view` as a stale association and records the create call's own number. No operator ruling was needed. Ground truth re-read at `73d8e814`; the remaining grades rest on the message text and the INDEX. All 113 were archived through `inbox archive` after their filing or disposition; inbox after the run: 0 live, 0 invalid. Not landed by this run.

## 2026-12-16 — inbox drain (15 messages, the `drain` action)

Machine: Linux (`/home/oliver/git`). The ledger worktree was fast-forwarded onto `origin/main` (`cfbffc478`) first (2 behind, 0 ahead; two untracked `live-blockers` landing messages of another session left alone), per Multi-Machine Operation rules 3 and 4; `live-blockers` was open (`phase: orchestrating`), held no undrained `lessons-routing` filing, and its highest filing was `-125`, so the next number was `-126`. Input: 15 live, valid `candidate-lesson` messages from `client-framework-aspects` (`-073`..`-087`, from TokenSheriff PRs #995, #997 and #998), none a landing. Graded in the orchestrator session under RULING 2026-10-09, with no leaf dispatched. Per-message record: `lessons-archive/INDEX.md` § Sweep 2026-12-16.

| Disposition | Messages | Where |
|---|---|---|
| high (operator), filed to `live-blockers` | 2 in `lessons-routing-126` (`-075`, `-083`: the post-merge CI wait runs over every check while the merge mutex is still held) | `live-blockers/inbox/` |
| medium, archived | 2 (`-073`, `-085`) | `inbox/archive/client-framework-aspects/` |
| low, archived | 1 (`-076`) | the same |
| already covered, archived | 10 | the same |

Operator ruling: `-075` and `-083` were put as borderline medium/high and graded **high**. Checked at `cfbffc478`: `branch-cleanup.md:1961-1976` (the wait is `checks wait --adaptive` over all checks) and `:2118-2120` (the lock is released only after `switch-and-pull`), and `phase-6-finalize/SKILL.md:322` (the finalize entry reads `--phase 6-finalize` only). The other grades rest on the message text and the earlier indexes. Not landed by this run.

## 2026-12-13 — nineteenth `ingest` run (`gather`, one store: `Audit-Notary`, operator-directed)

Run as the epic-local `gather` command (RULING 2026-11-02) on the operator's word to hand the plan-marshall lessons of the `Audit-Notary` store over to this repository; that repository had just removed its own `lessons-routing` epic and recorded the eight lessons `2026-12-06-19-001`..`-004` and `-008`..`-011` as owed. The ledger worktree was at `origin/main` (`443800fc1`), nothing pending, `live-blockers` open with an empty live inbox. **Probed: the `Audit-Notary` store only** (59 lesson files); no sibling checkout or worktree was probed, so the 2026-12-06 probe of the 40 siblings stands. The full record, with every lesson and its grade, is in `lessons-archive/INDEX.md`, section "Sweep 2026-12-13".

| Store | Active lessons | In scope | Project-only |
|---|---:|---:|---:|
| `Audit-Notary` | 59 | 42 (`plan-marshall:*`, 18 components) | 17 |

No in-scope lesson is about a domain bundle, so RULING 2026-10-09 (a) applied to all 42: only a high or critical `plan-marshall` defect is filed. Three read-only leaves graded 14 each at `443800fc1`; the orchestrator re-read the evidence of the three filed items and amended each message with what it read and one wrong figure it corrected. The other 39 grades rest on the leaves' reading, and nothing was run.

**Filed to `live-blockers` (3):** `lessons-routing-114` (high; the Bash-timeout ceiling reads 600 s while the host backgrounds at about 180 s, five plans), `-115` (high on the operator's word, read not run; the manifest router maps a build command by its verb alone, so `verify -Pe2e` becomes `verify:module-tests`), `-116` (high on the operator's word; `emit-landing` never sources the three review counts). Two of the three are borderline medium/high, and the operator decided them as high, per the borderline rule of the ruling.

**Archived:** medium 12, covered 9 (under `low/`), low 18; moved verbatim with `mv -n`, all 42 verified present, no tombstone and no commit in the source. **Left in the source (17):** `audit-notary-design` 8, `audit-notary-web-mock` 6, `audit-notary-web-app` 1, `audit-notary` 1, `audit-notary-web-e2e` 1.

Open evidence the filings rest on and a reader should know: `-115` is a code reading (the router lines `manage-execution-manifest.py:1565-1566` and `:1637-1641`) with no compose run; `-114`'s 180 s is the consumer's report and cannot be checked from this repository.

Landed on the operator's request through the `land` verb.

## Watch — six PLAN-09 (#1652) lesson carry-over rows

- **Six PLAN-09 (#1652) lesson carry-over rows await `ingest` grading** (from `orchestrator-refactor-001`,
  2026-10-09). They are not in the lessons corpus, so the next `ingest` run grades them alongside it
  under RULING 2026-10-09: truncated-payload budget gate; keyless dispatch-boundary records; coverage-gap
  verdict instead of a spent loop-back; outline excluded-vs-declared path reconciliation; merge-commit
  fact from the PR merge record; dedicated refusal for a reserved never-removed resource. Full rows and
  fixtures: `inbox/archive/orchestrator-refactor/orchestrator-refactor-001.md`; source file at the
  archived `orchestrator-refactor` epic, `findings/2026-09-28-plan-09-lesson-carry-over.md`. The sender
  flags possible overlap with lessons `2026-09-23-05-001`/`-002`/`-007` — dedupe at ingest. Retire this
  watch once all six are filed to `live-blockers` or archived.
  **Retired 2026-10-09:** all six graded by the first `ingest` run — row 3 filed in
  `lessons-routing-001`, the other five recorded in `lessons-archive/INDEX.md`. The three lessons the
  sender named for dedup were no longer in the corpus.
