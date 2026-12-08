# Landing Analysis: PLAN-LB-200 — Bound the build-findings ingest and add a bulk resolve

epic: live-blockers
workstream: WS-02
pr: #2113 (merge commit 2b92cae50a00196bc43aaa55aa5b6285a114f31c, merge queue, base main)

> Landing record for one shipped plan. Runbook lane, sender `rb-lb-200-build-findings-flood-bound`, inbox message `-002`
> (message `-001` was drained earlier as an observation: the lane had stopped at the merge gate with the PR open, so it was
> not a ship). The landing narrative was treated as a lead and corroborated against git, the CI abstraction, the lane's
> progress file and the merged code.

## Deliverable Fidelity vs Spec

PR state read through the CI abstraction: `pr_state: merged`, merge commit `2b92cae50`, no queue entry, newest merge-group
run `48032527836` completed with `success`. `git merge-base --is-ancestor` confirms the merge commit is on `main`; the
committer date is 2026-12-08T09:44:21Z and the message was filed at 10:25:38Z, so there is no clock skew. `git show --stat`
reads 28 files, +2600/-185, which is the landing's figure. Review numbers re-read from the provider with
`runbook_lane review-gate --pr-number 2113 --required-reviewer coderabbit --disposition "coderabbit additional additional-1 — f2c63dd1b"`
(the disposition is the progress file's `finding:` line, `progress.md:77`): 0 unresolved threads, review-body findings 1
total and 1 handled, refusal `thread_concern_remains` on the RESOLVED thread `PRRT_kwDOQ3xasM7AexUQ` — equal to the
landing's claims, so there is no difference to classify. The gate still refuses after the merge, as it did before it; the
operator's recorded choice (progress file lines 79-82) was to dismiss that thread and merge. The first read without the
disposition input answered `body_findings_undisposed`, which is the input being absent, not a second fact.

| Deliverable (spec) | Verdict | Evidence |
|--------------------|---------|----------|
| D1 bounding stage: collapse, per-producer-and-command cap, one summary, no false producer mismatch, visible fields and edges | shipped-modified | Collapse `_build_shared.py:373-391` (first-seen order, highest severity wins); cap `:602-603` (`grouped[:CAP]` stored, `grouped[CAP:]` suppressed; exactly CAP groups files no summary, CAP+1 files CAP records plus one summary); summary `:454-543` (`occurrence_count=1`, `suppressed_count`, `suppressed_types`, `dedup_key`, `BUILD_FINDINGS_CAP_RULE`); mismatch accounting `:614-646` (a group counts only on `PLAN_PERSIST_OK`, the suppressed issues only when the summary persisted). Beyond the spec: a fold-in across runs keyed by `dedup_key` (`_findings_core.py:599-606`), locked and atomic store writes, a routed single-writer leg |
| D2 bulk-resolve verb on `manage-findings` | shipped-modified | `bulk_resolve_findings` (`_findings_core.py:1521-1615`) with its CLI handler in `manage-findings.py`: both selector halves mandatory (`:1552`), exact unstripped matching (`:1588-1589`), `redundant_resolution` refused (`:1567`), the result states `matched_count`, `pending_count`, `empty_reason` (`:1596-1612`). Beyond the spec: `corrupt_files`, `rejected_count`, a partial-write behaviour. The narrative names `resolve_findings_by_type` as the new verb; that is the pre-existing typed bulk resolve (L2-1) |
| D3 tests and documentation | shipped-as-specified | `test_build_findings_bound.py` (919 lines) and `test_findings_store_bulk_resolve.py` (443 lines), the `manage-findings/SKILL.md` invocation entry, the cap documented at `build-pyproject/SKILL.md:57-63` and cross-referenced from the maven, gradle and npm wrappers, a canonical-form row in `argument-naming.md`. The two spec HYPOTHESES on test placement did not hold: the new tests are new files (L1-3) |

## Three-Layer Analysis

The landing was read on three layers by one read-only leaf (`execution-context-level-5`, resolved on the
`orchestrator.analyze` surface), and the orchestrator re-read the `checked` points listed below at their `file:line`
before writing them here. The reading is **by reading, no build, no test run, no write**.

- **Dispatch:** one read-only leaf per landing — reason: the change is 28 files and about 2,600 lines across a shared build
  module, the findings store, a shared JSONL primitive and the routed (daemon) leg, and judging the fold, lock and
  accounting invariants together is the depth the dispatch rule exists for; one landing's read must not share context with
  another's.
- **Re-read by the orchestrator:** `_build_shared.py:361-391`, `:454-543`, `:595-648`, `:750-785`;
  `_findings_core.py:590-659`, `:676-708`, `:1540-1688`; `jsonl_store.py:25-124`; `_build_parse.py:428-477`;
  `build-pyproject/SKILL.md:55-64`; `test_build_findings_bound.py:715-722`. No cited file changed between the merge
  commit and `main` (`git diff --stat` over the cited paths is empty). Points not re-read are marked below.
- **Verdict:** layer 1 findings (2 minor); layer 2 findings (5 minor); layer 3 findings (9 minor) — no layer-3 major or
  blocker.

### Layer 1 — Specified

| Finding | Claim | Verdict | Polarity | Evidence (file:line) |
|---------|-------|---------|----------|----------------------|
| L1-1 | The OBSERVED premise holds at the base: the wrapper stored the full `issues` list before partition and filter, with only a producer-mismatch check after the store (`_build_shared.py:1081-1102` at the parent) | checked | confirms | read at the parent by the leaf; the parent blob is not re-readable through the file tools, so not re-read |
| L1-2 (minor) | The OBSERVED premise "no grouping or deduplication stage exists between parse and store" holds only half. The parsers already dedup at parse time (`add_issue_deduped` / `make_dedup_key`, key `category:file:line:message[:100]`), and the store already folded by title plus file (`add_finding(deduplicate=True)`, whose title-and-file matcher survives at `_findings_core.py:604`). The flood therefore came from DISTINCT titles and the cap is the bound that helps; and a parser that dedups at parse time hands over one copy, so `occurrence_count` under-reports repetition | checked | refutes | `_build_parse.py:428-477` and `_findings_core.py:601-604` re-read; the parent's call site and which parsers call `add_issue_deduped` not re-read |
| L1-3 (info) | Two HYPOTHESES held (placement of the store bound and of the verb), one did not (the new tests are in two new files; `test_findings_store_resolve_findings_by_type.py` was not touched, `test_build_findings_store.py` changed only for the 4-tuple) | checked | refutes | leaf; not re-read |
| L1-4 (minor) | The spec's "reversible in one call" conflicts with its own selector rule: producer AND category are both mandatory and matched exactly, so a noisy run spread over K categories plus its cap summary (its own category) takes K+1 calls, and a build issue filed without a category (`rule` None) can never be selected | checked | refutes | `_findings_core.py:1552`, `:1588-1589` and `build-pyproject/SKILL.md:62` re-read (the doc admits the K+1 count); the `rule` None storage not re-read |
| L1-5 (info) | The verify-first clause settles as the lane reports: the store had the cross-call `reobserved_count` and no within-run occurrence field and no producer-and-category index; the new fields extend the record and the bulk resolve scans the store | checked | confirms | `_findings_core.py:624-648` re-read (`reobserved_count` fold) |

L1-2 and L1-3 settle HYPOTHESES and a premise the spec marked verify-at-outline; the plan is shipped, so no
`corpus set-verdict` call was made — the spec leaves the live corpus with this reconciliation.

**Layer 1 verdict:** findings — 2 minor (L1-2, L1-4), 2 info

### Layer 2 — Implemented

| Deliverable | Code trace | Test that can fail | Unexplained file / unborne claim | Verdict |
|-------------|------------|--------------------|---------------------------------|---------|
| D1 | `_build_shared.py:373-391`, `:454-543`, `:595-648` | `test_build_findings_bound.py` — empty, single (`:117`), duplicate (`:52`), exactly-at-cap (`:137`), over-cap (`:152`), no false mismatch (`:891`, `:901`) and a matched negative where a real fault still reports (`:910`); the lint-versus-test tie branch has no test (L2-4) (leaf, not re-read) | `jsonl_store.py` (+95, a lock on every append and rewrite and a new `mutate_jsonl`) is a primitive shared by every JSONL store; the accumulation refinement explains it but it widens the blast radius beyond `manage-findings` (L2-2). `_build_format.py` lost its public constant `STRUCTURED_FIELDS` (L2-3) | checked |
| D2 | `_findings_core.py:1521-1615`, `:1637-1688` | `test_findings_store_bulk_resolve.py` — selection, population and `empty_reason`, refusals (empty, blank, padded, redundant, invalid type) and the CLI path (leaf, not re-read) | the narrative names the wrong function (L2-1) | checked |
| D3 | `build-pyproject/SKILL.md:57-63`, the `manage-findings` SKILL.md entry | n/a (documentation) | `jsonl-format.md`, `findings-pipeline.md`, `argument-naming.md` are explained by D2 and D3; `_build_server_protocol.py`, `_build_execute_factory.py`, `_build_format.py` and `test_routed_errors_carry.py` by the standing constraint "visible in the returned TOON" plus the routed single writer | checked |

- **L2-1 (minor):** the narrative's "D2 bulk resolve: `resolve_findings_by_type`" is not borne out — that function is the
  pre-existing typed bulk resolve and only gained `exclude_rule` and corrupt-file tolerance; the new verb is
  `bulk_resolve_findings` (`_findings_core.py:1521`). Leaf; the verb's function re-read at `:1540-1615`.
- **L2-2 (minor):** the shared-primitive change in `jsonl_store.py` is outside the declared surface; it is explained by the
  refinement, not by a deliverable. Re-read: `_file_lock` (`:59-76`), `append_jsonl` and `update_jsonl` take it.
- **L2-3 (minor):** `_build_format.py` deleted the public `STRUCTURED_FIELDS` and replaced its test; whether any other
  module imports it was not searched. Leaf; not re-read.
- **L2-4 (minor):** `test_build_findings_bound.py:339` documents "a lint/test tie picks the first" but builds only a
  build-error versus lint tie, so the lint-versus-test branch of the tie rule (`_build_shared.py:492-494`) cannot turn a
  test red. The rule itself is implemented as documented (re-read `:489-494`). Test not re-read.
- **L2-5 (minor):** the standing constraint "the tests read the cap value rather than repeating it" is partly broken: routed
  fixtures hard-code `'cap': 50` (`test_build_findings_bound.py:719` re-read; `:843` and `test_routed_errors_carry.py` not
  re-read).
- Info: the narrative says two pre-existing mocks returned the old 3-tuple; the diff updates three mock sites, and the mocks
  went stale because this change altered the return shape, not because they were defective before it. Leaf; not re-read.
- Not shown by reading: that the new and changed tests pass, that `quality-gate` passes, that the generated executor exposes
  `bulk-resolve`, and the lane's red-then-green evidence.

**Layer 2 verdict:** findings — 5 minor (L2-1..5); not shown by reading — 4

### Layer 3 — Correct

| Defect | File:line | Triggering input | Effect | Severity |
|--------|-----------|------------------|--------|----------|
| L3-1 | `build-pyproject/SKILL.md:60`, `_build_shared.py:474-477` | the same suppressed set with a different occurrence total | SKILL.md says the summary's identity is "(producer, command, suppressed count)" and the docstring says the title drives the fold; the code folds on the sorted SET of suppressed dedup keys (`:496-503`, `dedup_key` wins over `title` at `_findings_core.py:602-603`). The documentation promises a new summary where the code folds into one. The collapse and cap contract is also restated in four documents that already disagree | minor |
| L3-2 | `_build_shared.py:500-503`, `:507`, `:536` | `verify` and `module-tests` runs of one producer that suppress the same set | the identity holds type, tool, signature, file and line, not the command, so one record results, which `refresh_on_fold` retitles with whichever command ran last — the spec's per-producer-and-command bound does not hold for the summary record | minor |
| L3-3 | `_findings_core.py:599`, `:606` | run 1 suppresses {build-error x2, lint x1}; run 2 suppresses the same groups with lint x3 | the summary's type is the largest component by occurrences, and the fold reads only that type's file, so run 2 looks in `lint-issue.jsonl`, misses the `build-error.jsonl` record with the same `dedup_key`, and appends a second summary for one unchanged overflow; the old one stays pending | minor |
| L3-4 | `_findings_core.py:606`, `:624-651` | two concurrent failing builds of one plan re-detect a fixed or kept record | the "locked read-modify-write" fix covers `occurrence_count` only (`:680-707`); the fold reads unlocked, derives `reobserved_count` and `history` from that snapshot and writes with `update_jsonl`, whose return value is ignored — lost increments and a duplicated or lost history entry, and a missing record still reports `kept` or `reopened` | minor |
| L3-5 | `_findings_core.py:804`, `:873` | two concurrent builds file the same new issue (the docstring at `:680-682` says builds do overlap) | the fold-miss and `append_jsonl` take separate locks, so two pending records share one `dedup_key` and the occurrence counts split across them. Leaf; not re-read | minor |
| L3-6 | `_findings_core.py:1584-1592`, `:1679` | another writer resolves or reopens a matched record between the scan and the write | "pending" is chosen from an unlocked scan and `update_jsonl` writes the resolution with no re-check of `resolution == from_resolution` under the lock, so that disposition is overwritten, against the contract "resolves only findings still pending". Re-read | minor |
| L3-7 | `_findings_core.py:1584`, `:1598`, `:1631-1633` | the matching records sit in a file `_scan_finding_records` skips as unreadable | `status: success`, `matched_count: 0`, `empty_reason: none_matched` — the "nothing matched" answer the spec requires a zero to settle; `corrupt_files` is reported beside it, but the reason field itself fails open. Re-read | minor |
| L3-8 | `_findings_core.py:693-695` | a corrupt sibling file (for example `bug.jsonl`) ahead of `build-error.jsonl` | `_accumulate_occurrence_count` calls `read_jsonl` on every finding file outside any `try`, so a `ValueError` leaves `add_finding`, the group is counted as a store failure and a producer mismatch is filed — the failure mode `_scan_finding_records` was added to avoid. Re-read | minor |
| L3-9 | `_build_shared.py:760`, `:779` | a clear that meets a corrupt file or a rejected write | the reconciler ignores the new `corrupt_files` and `rejected_count` of `resolve_findings_by_type`, so a partial clear is silent; `_resolve_eligible_cap_summaries` reads `query_findings(plan_id)['findings']`, which raises on a corrupt file and `KeyError`s on an unresolved-store error dict, leaving cap summaries pending with only a stderr warning. Re-read | minor |

Info and leads, not re-read unless stated: `bulk-resolve` returns `status: success` with `empty_reason: resolve_failed` when
every write was rejected (`:1602-1603`, re-read; visible, but the whole operation failed while reporting success); `import fcntl`
is unconditional at module level (`jsonl_store.py:30`, re-read), so a platform without it fails every importer; the lock is
released on every path (`:72-76`, re-read), is never deleted, has no timeout, and a future mutator that nests
`update_jsonl` on one path would self-deadlock (no current caller nests); a JSON line that is not an object makes
`record.get` raise `AttributeError` past `_scan_finding_records` (`:1631`, re-read the catch of `(OSError, ValueError)`);
the cap summary's `occurrence_count` counts runs, not detections, which overloads the field's documented meaning
(`:531` re-read); one locked full-file rewrite per selected record makes a bulk resolve over a store of about 2,400 records
quadratic (timing not shown).

**Layer 3 not shown by reading:** the single-writer gate at `_build_shared.py:1405` keys on whether display rows are present,
not on the fact that the run was routed, so a routed child that took its parse-exception path (which emits no errors table)
could leave the parent to store from its own parse of the daemon job log as a second writer (whether that parse yields
issues was not read); whether `file_ops.atomic_write_bytes` really preserves permission bits and replaces atomically (the
docstring at `jsonl_store.py:100-111` says so; the function body was not read); the bulk-resolve cost; whether
`quality-gate` and the tests pass.

**Layer 3 verdict:** findings — 9 minor (L3-1..9); not shown by reading — 4

### Conformance to the Project's Own Rules

| Rule source | Rule | Verdict | Evidence |
|-------------|------|---------|----------|
| CLAUDE.md | No version history, no timestamps, current state only | conforms | the new SKILL.md, standards and docstrings describe current behaviour (leaf) |
| CLAUDE.md | No duplication, cross-reference instead | deviates | the collapse, cap and summary contract is restated in `build-pyproject/SKILL.md:57-63`, `findings-pipeline.md`, `error-handling.md:436` and two `_build_shared` docstrings, and the copies disagree on the summary identity (L3-1) |
| CLAUDE.md | Markdown for SKILL and standards, AsciiDoc only under `doc/` | conforms | every touched document is `.md` under `marketplace/bundles` (leaf) |
| plugin-script-architecture | SPDX header on new files | conforms | the four new test and helper files start with the SPDX line (leaf) |
| plugin-script-architecture | `allow_abbrev=False` | conforms | the `bulk-resolve` subparser sets it (leaf) |
| exit-code convention | Operation failure is `status: error` at exit 0 | conforms | `empty_selector` and `redundant_resolution` return as `status: error` (re-read `:1552-1575`); a test asserts exit 0 (leaf) |
| python-core | Specific exception handling | deviates | `_build_shared.py:622` and `:641` catch `Exception` without re-raising (re-read) — a deliberate store-fault record, but python-core prohibits it; `_findings_core.py:693-695` has no handling at all (L3-8) |
| plugin-script-architecture | Typed signatures | deviates | `jsonl_store.py:60` `_file_lock(path: Path)` has no return annotation (re-read) |
| plugin-script-architecture | No cross-module private reach in production | conforms | production code imports public names (leaf) |
| argument-naming | Flag naming and the canonical-forms row | conforms | `--producer`, `--category`, `--type` are filter dimensions, and the row was added (leaf) |
| spec | Cap and collapse rule stated once; tests read the constant | deviates | `BUILD_FINDINGS_STORE_CAP` is declared once, but the routed fixtures hard-code `'cap': 50` (L2-5) |
| spec | A bound is visible in the TOON and in the stored summary | conforms | `_publish_findings_bound` adds the `findings_bound` block on both emit paths; the summary carries `suppressed_count` and `suppressed_types` (leaf; the summary side re-read at `:523-543`) |
| spec | Every existing verb and store field stays readable | not_shown_by_reading | no run |
| ref-code-quality | SRP, CQS and complexity thresholds | not_shown_by_reading | `add_finding` now takes about 21 parameters including a free-form `refresh_on_fold` dict; the thresholds were not measured |
| CLAUDE.md | Tests and quality-gate green | not_shown_by_reading | no run; the landing reports full `verify` green on the merge head (35,272) and CI `verify` green on `8898d224f` |

## Minors kept here (no deliverable)

Under the default plan profile no minor or info finding becomes a deliverable on its own; they stay in this record.

| Finding | Severity | File:line |
|---------|----------|-----------|
| L1-2, L1-4 | minor | `_build_parse.py:428`, `_findings_core.py:1552` |
| L2-1 to L2-5 | minor | `_findings_core.py:1466`, `jsonl_store.py:60`, `_build_format.py:58`, `test_build_findings_bound.py:339`, `:719` |
| L3-1 to L3-9 | minor | `_build_shared.py:474`, `:500`, `:760`; `_findings_core.py:599`, `:624`, `:693`, `:804`, `:1584`, `:1679` |

## Metrics and Anomalies

- Tokens: `unknown` — the harness measured none (a plan-less run records no metrics); recorded as an unobserved fact. The
  drain-completeness check reads `unknown` as a missing key, so the landing is `complete: false` on `total_tokens` alone,
  which is no defect (ruling 2026-10-23 item 4); no Open Defect is recorded for it.
- Duration: not supplied.
- Model: `deepseek-v4.1-flash/high` on harness `opencode`, effort `high`, executor `0.1.2247`, plugin `0.1`.
- Anomalies: the lane's merged head `8898d224f` is a merge of `origin/main` (8 commits, production code among them) into the
  branch AFTER the last CodeRabbit review of `c02547fca`, so the merged tree is not the tree the required reviewer read; the
  operator knowingly chose to dismiss the stale thread and merge at that head (progress file lines 79-82), and the review-gate
  refusal that remains is the thread, not an unhandled finding. The build server preflight read `down (unreachable)` at
  setup, every build before the daemon came up ran `in_process_fallback`, and every later one `daemon_longpoll`; no killed
  job and no `directory_busy`. The lane's guard log carries three refusals (`R1` heredoc, `R5` mistyped `execute-call`, `R2`
  `cp`), each retried in the correct form, and the lane reports two read-class shell file operations on build logs (`tail`,
  `grep`) as its own violations. The first landing message (`-001`) was consumed before the merge and could not be amended,
  so the merged landing was filed as `-002`. The leaf ran one `git grep` through Bash, which it reports; nothing was written.

## Routing and Merge Behavior

- Review: coderabbit (required) reviewed `216209945`, `222ae0e23`, `f2c63dd1b`, `497f27e22` and `c02547fca` — 24 inline threads
  and 4 review bodies across the rounds, every finding fixed with the fixing commit named and every thread resolved; a
  re-trigger was refused as "already reviewed the last commit" and the account was rate-limited at the merge head.
  sourcery (optional) refused on its monthly quota. Review numbers re-read from the provider: 0 / 1 of 1 / `thread_concern_remains`.
- CI/merge: the merge queue dequeued the PR twice before the third attempt merged; both failures were a 300 s pytest timeout in
  `test/plan-marshall/tools-script-executor/test_executor_recovery.py::test_the_printed_command_recovers_the_executor`, a file
  this change does not touch (the lane reports its setup alone takes about 186 s on that runner). Merge-group run
  `48032527836` is the third attempt, read as `success`; the two failed runs were not read.
- Cleanup: worktree removed, local branch deleted, remote branch removed by the queue, main checkout fast-forwarded on retry;
  `cleanup_owed=false`, so no Watch is owed for cleanup.
- Sonar: `n/a` — Sonar is not enabled for this project.
- Collisions: none observed. The files outside the declared surface (`_build_execute_factory.py`, `_build_format.py`,
  `_build_server_protocol.py`, `jsonl_store.py`, `jsonl-format.md`, `findings-pipeline.md`, `argument-naming.md`,
  `error-handling.md`, the four `build-*` SKILL.md files and ten test files beyond the declared two) are in no other live or staged spec's declared
  surface; PLAN-LB-205 (running) declares only `manage-build-server` and `reconcile_daemon.py`. Authoring lesson: a bound on
  the shared store path reaches the routed (daemon) leg and the shared JSONL primitive, so the spec's Expected Surface of
  seven files (five of them HYPOTHESIS) understated a 28-file footprint; a spec that bounds a shared path should declare
  its routed leg and its storage primitive.

## Reconciliation Actions

- [x] row `status` → `shipped` — `orchestrator queue --transition PLAN-LB-200 --status shipped`
- [x] row `pr` stamped — `#2113`
- [x] row `landing` stamped — `landings/PLAN-LB-200.md`
- [x] row `plan_marshall_plan_id` stamped — `lb-200-build-findings-flood-bound`
- [x] epic.md narrative reconciled (landing decision entry; the "PR #2113 open" Watch retired; one Watch for the merge-queue flake; the layer-3 minors stay here)
- [x] resume anchor updated in `resume_anchor.md`
- [x] `queue-view.md` regenerated

## Follow-Ups

Routing applied: the epic's plan profile is `default` (`standards/plan-profiles/default.md`). A layer-3 defect is reported to
the operator at once and is never staged without the operator's word; there is none here, and the minors stay in this record.

- **No layer-3 major.** The nine layer-3 minors cluster in two places and would make one small fix plan if the operator wants
  one: the fold of the cap summary (L3-1 to L3-5, in `_build_shared.py` and `_findings_core.py`) and the bulk resolve's
  scan and write (L3-6 to L3-9). None is a live blocker, and the epic's focus is high and blocking only.
- **The merge-queue timeout is a lead, not a verified fact.** The lane's residue names a 300 s timeout in an untouched test
  that dequeued this PR twice; the two failed merge-group runs were not read here, so it is recorded as a Watch.
- `/apply-changes` is owed for this plan's bundle changes (`script-shared`, `manage-findings`, `tools-file-ops`,
  `build-pyproject`, `build-maven`, `build-gradle`, `build-npm`, `ref-code-quality`, `ref-workflow-architecture`).
