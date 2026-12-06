# Landing Analysis: PLAN-LB-197 — verify-links reads image targets and names what it did not examine

epic: live-blockers
workstream: WS-06
pr: #2104 (https://github.com/cuioss/plan-marshall/pull/2104)

> Landing record for one shipped plan. Written by the `analyze` verb after verifying claims
> against ground truth (the merged diff, the merged files at `993c33569`, PR state through the CI
> abstraction, the lane's progress file). The landing message is a lead, never a fact.

The runbook lane (OpenCode, `deepseek-v4.1-flash/high`, lane `rb-lb-197-verify-links-unexamined-inputs`) reported all five deliverables met. PR #2104 merged into `main` as `993c3356948c9353e706f426758a0af66f6d294b` (squash; first parent `d1b8c306f`, the ledger land #2103). The landing message is `complete: false` on `total_tokens=unknown` alone, which is no defect (ruling 2026-10-23 item 4).

## Deliverable Fidelity vs Spec

The merge touches seven files; six are declared. Surface delta against the spec's declaration: **added, never declared** — `marketplace/bundles/pm-documents/skills/ref-asciidoc/scripts/_image_macros.py` (new; explained by deliverable 1 and the "shared, not copied" constraint, so the shared grammar needed a home); **declared, untouched** — `_cmd_classify_links.py` (a HYPOTHESIS entry; the spec's own claim that it needs no change held) and `test/pm-documents/ref-asciidoc/fixtures/link-verify/` (the tests build their fixtures under `tmp_path`).

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| 1. Extractor reads block and inline image macros under the comment, block and mask rules | shipped-as-specified | `_cmd_verify_links.py:440-457` (loop), `:104`/`:112` (mask set), `_image_macros.py:17`; tests at `test_asciidoc.py:1346`, `:1381`, `:1414` (lead, not re-read) |
| 2. Image targets classed and checked (`broken`, `unreadable`, `unchecked_link_classes`; `total_links`, `valid_links` only when opened) | shipped-as-specified | `_cmd_verify_links.py:531-533`, `:617-639` (re-read), `:752-775` (lead); the lane opens a relative image target rather than only stat-ing it, which the spec's "reported `unreadable` when it cannot be read" asks for |
| 3. Directory mode reports every population it did not examine beside `files_processed` | shipped-modified | `_cmd_verify_links.py:909-923` (re-read) and `:962` (re-read): two classes only, `markdown` and `target-path`. The Objective's "every population" is wider than the two classes the deliverable names (L1-3) |
| 4. SKILL.md, link-verification workflow and guidebook state the behaviour | shipped-as-specified, overstated in two lines | `SKILL.md:219-228` (re-read), `repository-documentation-guidebook.md:195-196` (re-read); see L3-4 |
| 5. Tests for the listed cases | shipped-as-specified | 22 new test functions at `test_asciidoc.py:1346-1627` (the leaf's count, equal to the PR body's); the Done-when 5 test is vacuous (L2-1) |

The Done-whens 1 to 4 are met as written. Done-when 5 is met only in the sense that its test passes: its premise "holds at `8852e16b5`" is wrong (L1-2).

## Three-Layer Analysis

The landing was read on three layers — the spec, the deliverable trace, and the merged code — by one read-only leaf, and the orchestrator re-read the points recorded as re-read below. The reading is **by reading, no build, no test run, no write**: what only a run could show is tagged `not shown by reading`.

- **Dispatch:** one read-only leaf (`execution-context-level-5`, resolved from `orchestrator.analyze`) — reason: every full ship is read by its own leaf with no size qualifier; reading merged code is the depth the dispatch rule exists for.
- **Verdict:** layer 1 findings (three minors, one of them a refuted spec hypothesis); layer 2 findings (one minor, plus report-fidelity notes); layer 3 findings (five minors, no blocker or major).
- **Re-read by the orchestrator at `993c33569`:** `_image_macros.py:1-17`; `_cmd_verify_links.py:333-365`, `:436-535`, `:600-640`, `:905-965`; `_cmd_classify_links.py:1-24`; `test_asciidoc.py:1480-1505`; `SKILL.md:218-228`; `repository-documentation-guidebook.md:190-197`; and, at the plan base `8852e16b5`, `_cmd_stats.py` (whole file) and a content search for `unexamined_files` over the skill's scripts (no match). Every other `checked` point of the leaf is recorded below as a lead, not as a re-read finding.

### Layer 1 — Specified

| Finding | Claim | Verdict | Polarity | Evidence (file:line) |
|---------|-------|---------|----------|----------------------|
| L1-1 | HYPOTHESIS "`_cmd_stats.py` already carries a shareable image grammar" is false: at base it counts `image::` with a bare `re.findall(r'image::', content)` and holds no target grammar; the grammar was created in `_image_macros.py` | checked (re-read) | refutes | `_cmd_stats.py` at `8852e16b5` line 53; `_image_macros.py:17` |
| L1-2 | Done-when 5 says "holds at `8852e16b5`", but the `unexamined_files` field does not exist at base, so an empty list holds there only if a missing field counts as empty, which the spec's own ADR-019 constraint ("a zero is a measured zero") forbids | checked (re-read) | refutes | no `unexamined_files` in the skill's scripts at `8852e16b5`; `_cmd_verify_links.py:962` |
| L1-3 | The Objective's "report every population it skipped" is wider than Deliverable 3's two classes; `.asciidoc`, `.asc` and `.markdown` files, and subdirectory `.adoc` files in non-recursive mode, stay unnamed | checked (re-read) | confirms | `_cmd_verify_links.py:909-923` |
| — | HYPOTHESIS `:imagesdir:` rebases a relative image target, else it resolves from the document directory | checked (re-read) | confirms | `_cmd_verify_links.py:354-360`, `:446-447` |
| — | HYPOTHESIS `classify-links` needs no change for a broken image issue | checked (re-read) | confirms | `_cmd_classify_links.py:11-24`; file untouched in the merge |
| — | HYPOTHESIS the reporter's six-link probe reproduces at HEAD | not_shown_by_reading | none | only a run shows this; the lane reports the image part reproduced at base and the full probe not re-run |
| — | The four OBSERVED premises about the base extractor and directory scan | checked by the leaf (lead, base side not re-read) | confirms | leaf: `_cmd_verify_links.py:440`, `:893`, `:909` |

Persisted onto the spec (`corpus set-verdict`, producer `live-blockers/analyze`, checked at `993c33569`): claim 5 `corroborated`, claim 6 `contradicted` (not re-scoped: the lane absorbed the refutation in the implementation, not in the spec text), claim 7 `corroborated`, claim 8 `unverifiable`. The plan is shipped, so no spec correction is owed.

**Layer 1 verdict:** findings — 3 (all minor)

### Layer 2 — Implemented

| Deliverable | Code trace | Test that can fail | Unexplained file / unborne claim | Verdict |
|-------------|------------|--------------------|---------------------------------|---------|
| 1 | `_cmd_verify_links.py:440-457` | `test_asciidoc.py:1346`, `:1381`, `:1414` (the leaf reads them failing at base; lead) | none | checked by the leaf |
| 2 | `_cmd_verify_links.py:531-533`, `:617-639`, `:752-775` | missing / present / external / attribute / absolute / directory / FIFO targets (leaf; lead) | none | checked by the leaf |
| 3 | `_cmd_verify_links.py:862-875` (lead), `:909-923`, `:962` | `test_asciidoc.py:1454` (leaf: fails at base with a `KeyError`; lead) | the target rule now reads scan-relative parts (`:915`, re-read), so a `target` ANCESTOR of `--directory` no longer drops every file; no deliverable names it (guarded by the test at `:1604`, lead) | checked |
| 4 | `SKILL.md:219-228`, guidebook `:195-196` | n/a | `SKILL.md:271` gains `--recursive` on the documented Step 4 directory command (leaf; lead): it widens that workflow's scan to subdirectories | checked |
| 5 | `test_asciidoc.py:1346-1627` | the Done-when 5 test passes at base and passes with the field omitted (L2-1); two guard tests (delimited block `:1423`, comment `:1432`) pass at base because the base reads no image at all (leaf; lead) | `_cmd_stats.py:55` changes behaviour: an escaped `image::`, or a bare `image::` with no `[..]`, is no longer counted (leaf; lead; pinned by `:1541`) | checked |

| Finding | Claim | Evidence (file:line) |
|---------|-------|----------------------|
| L2-1 | The test for Done-when 5 asserts `result['data'].get('unexamined_files', []) == []`, so it passes at base and passes if the field is omitted; only the test at `:1614` (target-ancestor fixture) asserts presence. It follows from L1-2 | `test_asciidoc.py:1496` (re-read) |

Report-fidelity notes (cosmetic, the PR was squash-merged): the landing table attributes all five deliverables to `40e0fff49`, while the lane's progress file records D4 at `746dbf3cd` and D5 at `cb7c5c24e`; the landing gives the full-`verify` count at `1fd5b0591` as 35102, the progress file as 35098. The landing's single guard refusal (`R2`, a `cp` replaced with the Edit tool) was not re-verified against `.plan/temp/guard.log` and stays a lead.

**Layer 2 verdict:** findings — 1 (minor), plus the notes above

### Layer 3 — Correct

No blocker or major. All defects are minor, none fails open on a normal input; each is given with its line, the triggering input and the effect.

| Defect | File:line | Triggering input | Effect | Severity |
|--------|-----------|------------------|--------|----------|
| L3-1 | `_image_macros.py:17` (re-read) | `image::my diagram.svg[]` (a target with a space, which Asciidoctor accepts) | the target grammar `[^\s\[]+` rejects whitespace, so the macro matches nowhere: it is not counted, not classed, and `broken_links` stays `0` even when the file is absent. This is the failure class the plan exists to close (ADR-019: unexamined but unnamed), surviving for one target shape | minor |
| L3-2 | `_cmd_verify_links.py:446` against `:452` and `:532` (re-read) | `image::#x.svg[]` under a document-level `:imagesdir:` | the rebase is gated on `_link_macro_class`, which classes a leading `#` as `internal-anchor`, but verification uses `_image_macro_class`, which classes it `relative-file`; the target is not rebased and resolves from the document directory, a false `broken`, contradicting the docstring at `:489-497` | minor |
| L3-3 | `_cmd_verify_links.py:511-520` (re-read) | `chart.svg#overview`; `a#b.svg` | a fragment is cut off and the image counted valid with the fragment named nowhere; the docstring says a filename merely containing `#` or `?` is "still resolved whole", true only for a LEADING one, so `a#b.svg` is cut to `a` and resolved wrongly | minor |
| L3-4 | `repository-documentation-guidebook.md:196`, `SKILL.md:226` (re-read) | the documented run `verify-links --directory doc --recursive` | the guidebook says directory mode names README.md, `marketplace/bundles/**/*.md` and `.github/**/*.md` in `unexamined_files`, but the run scans `doc`, so those surfaces are outside the scan and never named; `SKILL.md:226` says the result "names every population its scan did not examine", but only two classes exist (L1-3) | minor |
| L3-5 | `_cmd_classify_links.py:14` (re-read) | a genuinely broken image with a `#`, or one under `target/` | `categorize_broken_link` keys on the link string, so a `#` or a `target/` fragment downgrades it to `likely-false-positive` | minor |
| L3-6 | `_cmd_verify_links.py:628` (re-read) | `image::../../../dev/X[]` | the target is opened before its type is checked, although the stat at `:609` already had the mode; checking `S_ISREG` on the stat result first avoids an open-time side effect on a device node | info |
| L3-7 | `_cmd_verify_links.py:628` (re-read) | a run on Windows | `os.O_NONBLOCK` is POSIX-only, so an `AttributeError` escapes the `except OSError` and aborts the whole run; the test's `os.mkfifo` is POSIX-only with no skip marker (leaf; lead) | info |

Leads from the leaf, not re-read (each `info`, none fails open): the stat-then-open TOCTOU is closed for the type check (`os.fstat` on the descriptor, descriptor always closed, `:631-638`); an absolute `:imagesdir:` turns every relative image into a named `absolute-path` unchecked row, and a `..` target escapes the scanned root with a 1-byte read, as `link:` already allows; an `:imagesdir:` set outside the file is not seen (a false `broken`, fails closed); `no_files` has two shapes (file mode carries no `unexamined_files`, directory mode carries it at the top level where success nests it under `data`, `:925-931` read); the `valid_links` arithmetic is consistent (a masked image is excluded, an unreadable one subtracted once, `:951-956` read); the block form has no line anchor, so a mid-line `image::x.svg[]` in prose is treated as live; adding `IMAGE_MACRO_RE` to the masked set changes which masked reference wins an overlap (`image:a.png[link:b.adoc[y]]` now reports the image), a marginal touch on the "no change to link reporting" constraint; no concurrency surface.

**Layer 3 not shown by reading:** whether the new tests pass at merge, including whether the test loader puts `scripts/` on `sys.path` for `from _image_macros import` (`_cmd_stats.py:9`); the merge-group run and the lane's own `verify` runs say they do, which this reading cannot show.

**Layer 3 verdict:** findings — 7 (five minors, two infos)

### Conformance to the Project's Own Rules

| Rule source | Rule | Verdict | Evidence |
|-------------|------|---------|----------|
| CLAUDE.md § Documentation Standards | No version history; no timestamps; current state only | conforms | the changed lines in `SKILL.md`, `link-verification.md` and the guidebook carry none (leaf; guidebook and `SKILL.md` lines re-read) |
| CLAUDE.md § Documentation Standards | No duplication | deviates | the unchecked image classes and `unexamined_files` are restated in `SKILL.md`, `link-verification.md` and the guidebook rather than cross-referenced; Deliverable 4 mandates the three statements |
| Done-when authoring | Each Done-when states base behaviour correctly | deviates | Done-when 5 "holds at `8852e16b5`" (L1-2) |
| Done-when authoring | Each Done-when is observable from output | deviates | Done-when 3's "never opened" cannot be observed from the result, only by reading (`_cmd_verify_links.py:752-755`; leaf, lead) |
| ADR-019 (spec constraint) | A target the checker could not resolve or read is `unreadable`; a skipped population is named with its count; a zero is a measured zero | deviates in part | `unreadable` conforms (`:617-639`, re-read); skipped populations unnamed at L3-1, L3-3 and L1-3; the zero is measured on success (`:962`, re-read) |
| Spec constraints | Plain file read, no new dependency, no second parser, grammar shared not copied, no change to anchor/xref/link reading, new field beside the old | conforms | stdlib only; `_image_macros.py:17` imported by both commands (`_cmd_stats.py:9`, `_cmd_verify_links.py:14`); `unexamined_files` beside `files_processed` (`:962`, re-read) |
| `plan-marshall:ref-code-quality` | SRP / complexity / duplication | deviates | `verify_links` spans about 187 lines (`:642-828`) and the image branch (`:756-775`) is a third copy of the resolve/stat/broken/unreadable ladder (leaf; lead, not re-read) |
| `pm-dev-python:python-core` | narrow `except`, no silent except, resource management | conforms | `_cmd_verify_links.py:629`, `:635` catch `OSError` and surface the reason; `try`/`finally` closes the descriptor (`:631-638`, re-read); gap: L3-7 |

## Minors kept here (no deliverable)

The default plan-profile keeps minors and infos in the landing record, not separately chased (`standards/plan-profiles/default.md`, Handling leftovers).

| Finding | Severity | File:line |
|---------|----------|-----------|
| L1-1 | minor | `_cmd_stats.py:55`; `_image_macros.py:17` |
| L1-2 | minor | `_cmd_verify_links.py:962` |
| L1-3 | minor | `_cmd_verify_links.py:909-923` |
| L2-1 | minor | `test_asciidoc.py:1496` |
| L3-1 | minor | `_image_macros.py:17` |
| L3-2 | minor | `_cmd_verify_links.py:446` |
| L3-3 | minor | `_cmd_verify_links.py:518` |
| L3-4 | minor | `repository-documentation-guidebook.md:196`, `SKILL.md:226` |
| L3-5 | minor | `_cmd_classify_links.py:14` |
| L3-6, L3-7 | info | `_cmd_verify_links.py:628` |

## Metrics and Anomalies

- Tokens: `unknown` — the harness measured none; recorded as an unobserved fact, never a zero.
- Duration: about 3 h 41 min from the lane's session start (`2026-12-05T11:14:18+01:00`, the progress file) to the merge commit (`13:55:53Z`); the landing message was filed at `14:27:08Z`.
- Anomalies: two `verify` failures for non-plan reasons (mypy on the test helper, fixed; and the target-tree generation race in `test_target_tree_foundational_skill_freshness.py`, an untouched module, already a Watch); 16 routed builds, all `daemon_longpoll`, no fallback; the self-review ran three rounds and closed clear; 14 unresolved review threads at the gate, two fixed and twelve dispositioned with a stated reason.

## Routing and Merge Behavior

- Review: coderabbit (required) reviewed `527caa7ce` and its findings were handled; sourcery (optional) reviewed the same head. The numbers re-read at the merged PR with `runbook_lane review-gate --pr-number 2104` at `2026-12-05T14:47:06Z`: `unresolved_review_threads` 0 and `review_body_findings_total` 0, both as stated, `merge_allowed: true`, `reason: all_handled`. `review_body_findings_handled` (0) is not re-verified: the lane's progress file carries no `finding:` lines to count.
- CI/merge: PR state `merged`, merge commit `993c33569`, base `main`, head branch `fix/lb-197-verify-links-unexamined-inputs`; the first parent is the ledger land #2103, so the merge rebased cleanly onto the ledger and no collision with PLAN-LB-198 or 199 (disjoint surfaces) is observed.
- Sonar: `sonar_open_new_issues=n/a` as claimed; the lane's progress file records `sonar: not_configured` and no read taken. Nothing was measured here.

## Reconciliation Actions

- [x] row `status` → `shipped` — `orchestrator queue --transition PLAN-LB-197 --status shipped`
- [x] row `pr` stamped — `2104`
- [x] row `landing` stamped — `landings/PLAN-LB-197.md`
- [x] row `plan_marshall_plan_id` stamped — `rb-lb-197-verify-links-unexamined-inputs` (the matched sender)
- [x] four layer-1 verdicts persisted on the spec's claims 5, 6, 7 and 8
- [x] epic.md narrative reconciled against the queue rows (queue annotations, decision entry)
- [x] `complete: false` on `total_tokens` alone: no defect (ruling 2026-10-23 item 4)
- [x] resume anchor updated in `resume_anchor.md`
- [x] `queue-view.md` regenerated; the plan's row and spec archived after its message was consumed

## Follow-Ups

Routing applied: the epic's plan-profile is `default` (`standards/plan-profiles/default.md`, Handling leftovers). No layer-3 defect is a major, so none is reported as a fix-plan candidate; the layer-3 findings were nonetheless reported to the operator in the turn that recorded them. Nothing is staged.

- L3-1 and L1-3 are the same class the plan was written to close (an input the checker skips with nothing in the result saying so). A single fix plan on `_image_macros.py`, `_cmd_verify_links.py` and the two documents would cover L3-1, L3-2, L3-3, L3-4 and L1-3 (one surface). It becomes a spec only on the operator's word; the epic's focus rule (high and blocking only) keeps it a minor until then.
- L1-2 and L2-1 (a Done-when whose base premise is wrong and the test it induced) need no further action: the plan is shipped and its spec archived. The authoring lesson, a "holds at base" clause over a field the plan itself adds, is recorded here and in the Decisions entry.
