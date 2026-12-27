# History: Live Blockers — the full narrative of `epic.md` as of 2026-11-29, verbatim; `epic.md` now carries only what is live and cites this file as `history.md:START-END`; closed entries are only here, still-open ones are digested in `epic.md`; an append here goes below the last line, so no cited line number moves

slug: live-blockers

> Hand-written narrative for one epic under `.plan/orchestrator/live-blockers/`. The layout and
> authority contract live in the central standard — see
> `persona-plan-orchestrator/standards/orchestration-model.md`. The ledger JSON files
> (`status.json`, the `queue/{PLAN-ID}.json` rows) and `resume_anchor.md` are the machine
> authority; any statement here that conflicts with them is stale prose.
>
> START HERE and the Ordered Queue are not in this file. They live in the generated,
> git-tracked `queue-view.md` next to it (see the Persist / Stop-Resume Contract in that
> standard). `queue-view.md` is never hand-edited. A merge conflict in it is never merged by
> hand: merge the source files, run
> `python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator regenerate-view --slug live-blockers`
> on the merged tree, and `git add` the result.

## Vision

plan-marshall's workflow machinery is being rewritten as plan-marshall-mcp, and until that ships
plan-marshall stays in daily production use. This epic holds the work that cannot wait for the
rewrite: defects that make a normal plan run fail, mislead or need an operator override today,
and high-priority work on things the rewrite does not replace — harness sync, organisation CI,
the review bots and their rollout. It is too large for one plan because the 21 fixes sit on
different surfaces and most are independently shippable. The epic is done when a plan can run
from init to merge in this repository and in a consumer repository without a manual override,
and the review gate can be trusted to mean what it says.

The epic was cut on 2026-10-07 from a sweep of the nine epics active at the time and the lessons
store. Eight of those epics were closed and archived in the same act; `lessons-routing` stays
active. Design input for the rewrite is not carried here: it lives in plan-marshall-mcp's
requirements, specification and implementation-watch documents.

## Queue annotations

The queue was regrouped on 2026-10-08 (see Decisions); PLAN-LB-01 to PLAN-LB-13 and PLAN-LB-15
to PLAN-LB-21 are `superseded` and their spec files stay as the record of the first cut. The
live rows and their state are in `queue-view.md`; this zone keeps only notes the view cannot
derive, for rows still live.

> ↪ Relocated to `settled.md` § "Queue annotations for shipped, superseded and drained work" — their plans shipped or were superseded and their drains were consumed; moved on 2026-10-14 by operator override of the annotation-zone rule.

- **Where each earlier plan went.**
  - PLAN-LB-22 finalize-loop-control — PLAN-LB-10, PLAN-LB-02, PLAN-LB-05 D5.
  - PLAN-LB-23 verify-builds — PLAN-LB-12, PLAN-LB-01.
  - PLAN-LB-24 review-step — PLAN-LB-05 D3, PLAN-LB-18, PLAN-LB-19.
  - PLAN-LB-25 phase-and-merge-gates — PLAN-LB-09, PLAN-LB-05 D1 and D2, PLAN-LB-04.
  - PLAN-LB-26 execute-loop-triage — PLAN-LB-06, PLAN-LB-05 D4, PLAN-LB-08.
  - PLAN-LB-27 plan-footprint — PLAN-LB-07, PLAN-LB-11.
  - PLAN-LB-28 java-consumer-repos — PLAN-LB-13, PLAN-LB-03 (labelled a weak merge in its header).
  - PLAN-LB-29 harness-sync — PLAN-LB-15, PLAN-LB-17.
  - PLAN-LB-30 org-ci-release — PLAN-LB-16, PLAN-LB-20 D1 to D3.
  - PLAN-LB-31 in-house-reviewer — PLAN-LB-21, PLAN-LB-20 D4 and D5.
  - PLAN-LB-14 launch-gate-scope — unchanged.

- **PLAN-LB-150** (shipped, PR #1986, 2026-11-14, runbook lane, `deepseek-v4.1-flash/high`, WS-04) — see `landings/PLAN-LB-150.md`. Merge commit
  `aaa06bf44`, a squash commit with one parent `ec155e334` (the #1990 ledger land, read with git); ten files counted from git. One three-layer
  leaf read it with the lane's claims passed one by one; the orchestrator re-read the Claude skill and its frontmatter, the sibling skill's
  frontmatter, the README checklist line, the two mirrors' heads, the three gate sentences and the control block of the parity test; the
  `review-gate` re-run agrees with the landing's thread and finding totals (0 and 11; handled not re-verified). The message is `complete: false`
  on `total_tokens` alone (out of scope). The lane counts three of four deliverables done; D4 is documents with no test, and its Done-when ("fails
  at the base") was written by this orchestrator and cannot be evidenced, so the lane's grade is accurate and the PR body's `met` overstates.
  **No blocker; one possible major, not shown by reading:** the skill has no field that stops a harness from invoking it on its own, `Skill(apply-changes)`
  is pre-allowed, and it writes the plugin registry on the consent of the operator's own invocation (the sibling `sync-harnesses` has the same
  frontmatter but writes no registry); goes to the operator as a question. The minors are in a Watch. No executor regeneration and no harness
  sync is owed for this plan (no `marketplace/bundles/` file); it created the `/apply-changes` command, whose first real run is the operator's.
- **PLAN-LB-151** (shipped, PR #1987, 2026-11-15, runbook lane, `deepseek-v4.1-flash/high`, WS-03) — see `landings/PLAN-LB-151.md`. Merge commit
  `2f0630bc0`, a squash commit with one parent `aaa06bf44`; twenty files counted from git. One three-layer leaf read it with the lane's
  claims passed one by one; the orchestrator read the whole `handle-open.md`, the `get`/`set` knob code and the diff hunks of the config
  defaults, and re-read the null-block guard, the stale "unreachable" comment, the leaf-dispatch bullet, the two overclaimed pins and the one
  dated example. The `review-gate` re-run agrees with the thread and finding totals (0 and 10). The message is `complete: false` on
  `total_tokens` alone. All four deliverables are shipped; one file sits outside the declared surface (`test_cleanup_contract.py`,
  disclosed and required). **No blocker; one major judgement (the verb document is also the analysis leaf's document, so a leaf that
  follows it is handed write steps and the wrong return shape), reported to the operator, nothing staged.** Three spec defects of this
  orchestrator's own authoring (a "holds at base" that needs the count word, a list entry that "fails at base", a "fresh seed" that is
  set). A harness sync is owed (this machine's cache, 0.1.2123, has no `handle-open`); no executor regeneration; existing projects gain
  the knob through the steward's `upgrade`.
- **PLAN-LB-152** (shipped #1992, 2026-11-15, runbook lane, `deepseek-v4.1-flash/high`, WS-05) — see `landings/PLAN-LB-152.md`. Merge commit
  `637b5048d`, seven files, three of four deliverables fully met (D3's default-cwd module clause cannot fail; the lane graded it so). The
  cleanup of PR #1988 (merge `2bf7cd83d`), staged 2026-11-14 on the operator's word: four deliverables (the contract and the unreachable `coverage_unavailable` branch and dead required-reviewer
  guard, a classified flatten and a pinned import placement, tests that do not depend on the machine or leak the default cwd, and the
  history wording). **Not in it: the HIGH CAUTION-shape parser defect**, which stays an Open Defect; a plan for it overlaps this one on
  `runbook_lane.py` and is sequenced after it. Surface declarative, nine paths, no overlap with the two in-flight lanes.
- **PLAN-LB-136** (shipped #1984, 2026-11-14, runbook lane, `deepseek-v4.1-flash/high`, WS-04) — see `landings/PLAN-LB-136.md`. Merge commit
  `ff6de5f06`, a squash commit with one parent `21c9a205d` (the PLAN-LB-148 landing, read with git). One three-layer leaf read it with the
  lane's claims passed one by one; the orchestrator re-read the shared bridge module (`standing_rules_bridge.py:100-330`), the per-task gate
  append and its two call sites, the spec's Expected Surface, the merge's file list, the live review body of #1984, the `review-gate` verdict
  (with the lane's seven dispositions) and the lane's progress file. The message is `complete: false` on `total_tokens` alone (out of scope,
  no defect). All three deliverables are shipped; the declared surface was missed by eight files (the lane reported two), one of them an
  edit to the OpenCode target rules the spec lists as not edited. **No blocker and no major; reported to the operator, nothing staged.**
  Layer 3 minors are in Watches (the symlinked-bridge containment check, the bridge-mode fallback, the append running after the routing
  pass). A harness sync is owed; no verb or flag was added, so no executor regeneration is owed.
- **PLAN-LB-148** (shipped #1983, 2026-11-14, runbook lane, `deepseek-v4.1-flash/high`, WS-05) — see `landings/PLAN-LB-148.md`. Merge commit
  `21c9a205d`, a squash commit with one parent `3f8d54323` (the #1985 `uv.lock` refresh, read with git). One three-layer leaf read it with
  the lane's claims passed one by one; the orchestrator re-read the lane's raw read and its fail-closed arms, the gate's two reads and the
  review-body parser, `review_coverage_names_commit`, the two history-wording sites, the merge's file list and the live review body of
  #1983. The lane's build logs, mutation runs and the test bodies were not re-read; the `review-gate` re-run agrees with the landing's
  three numbers, but see the parser defect below, because those numbers are the parser's. The message is `complete: false` on
  `total_tokens` alone (out of scope, no defect). All five deliverables are shipped; the declared surface was missed by two test files
  (`test_comments_stage_filters.py`, `test_github_pr_refusals.py`, both D2) and the lane's "stayed inside the surface" claim is not borne
  out. No verb or flag was added, so no executor regeneration is owed; a harness sync is. **No blocker; two majors, reported to the
  operator and not staged:** the gate decides on two snapshots taken at different moments, and the review-body parser reads zero findings
  from a CodeRabbit CAUTION-shape outside-diff block (both in Open Defects). Closed: a quoted marker is no longer a review in any of the
  six shapes, a refusal needs a marker that names a commit, the refusal match folds case at every site, the label fixture is the captured
  block. The `uv.lock` residue the lane reported is resolved by #1985.

- **PLAN-LB-132** (shipped #1952, 2026-11-10, runbook lane, `deepseek-v4.1-flash/high`) — see `landings/PLAN-LB-132.md`. Merge commit
  `3ed0888ea`, a squash commit with one parent `64907fa3b` (the #1955 ledger land, read with git before the leaf prompt named it). One
  three-layer leaf read it with the lane's seven claims passed one by one; the orchestrator re-read the edit-credit arm, the
  scope-ambiguous refusal, the PR-scope partition, the `manage-findings` verb list and the `foreign_stored_findings` consumers. The
  lane's review history, build logs and mutation runs were not re-read; the `review-gate` re-run agrees with the counted thread and
  finding numbers. The message is `complete: false` on `total_tokens` alone (out of scope). A harness sync is owed for the
  `automatic-review`, `runbook-lane`, `phase-6-finalize` and `workflow-integration-github` edits; no verb was added, and `trigger-bot`
  and `check` gained `--pr-number` (the leaf read both flags), so the operator's executor regeneration is owed again (the lane says it
  regenerated its own worktree executor; not re-read). **No blocker and no major.** Closed: a size refusal seen only in `refused_causes` escalates; stored findings read for the
  current pull request only; an edit naming no commit credits nothing; an optional bot never asks. Open: the declined inline-2 is not
  sound (no verb stamps or removes a findings row), the surface drift is partly undisclosed, and the minors are Watches.

- **PLAN-LB-139** (shipped, PR #1962, 2026-11-11, runbook lane, `deepseek-v4.1-flash/high`) — see `landings/PLAN-LB-139.md`. Merge commit
  `152c91353`, a squash commit with one parent `280e6c404` (read with git before the leaf prompt named it). One three-layer leaf read it with
  the lane's claims passed one by one; the orchestrator re-read the whole scanner at the merge and at its parent and the new tests. Two
  files changed, no document was edited. The `review-gate` re-run agrees with the counted thread and finding numbers and the four
  `finding:` lines agree with the handled count. The message is `complete: false` on `total_tokens` alone (out of scope). **No blocker and
  no major.** Closed: the lead-in is the preceding paragraph only and both quoted-placeholder patterns read the `=` form. Open, all
  minor or info and one surface (the review-contract scanner and its two documents; a fix plan only on the operator's word, then one plan
  and not one per defect): a block that sits directly on its paragraph hands the next blank-separated block the citation two paragraphs
  above (`_review_contract_scanners.py:70-71`, and its docstring is wrong for that shape); the fence grammar accepts three backticks only,
  which the new paragraph logic now makes matter for lead-ins; a setext heading and a list paragraph are not bounded; two inline templates
  in `functional-review.md` (lines 90 and 559) are invisible to the scanner; one new test cannot fail at base. The expected overlap with
  PLAN-LB-144 on `functional-review.md` did not occur (the plan edited no document).

- **PLAN-LB-137** (shipped, PR #1963 merged as `a309ce080` and its operator-directed follow-up PR #1969 merged as `862d6205`, 2026-11-12,
  runbook lane, WS-04) — see `landings/PLAN-LB-137.md`. The row was held at `running` on 2026-11-11 because the operator said the plan was
  still running while #1963 read merged; the lane was in fact working on the follow-up, and on 2026-11-12 it amended its message, the
  follow-up read `merged` through the CI abstraction and no `lb-137` worktree was left (`git worktree list`), so the row is shipped and
  the message archived. The squash parents are `152c91353` and `7ac64124b`; one three-layer leaf read each merge, and the orchestrator
  re-read the preflight guard, the recipe text, the `--detach` argument handling, the parity arm and the whole follow-up diff. Handled
  findings of #1963 are re-verified for 21 of 26 (the last five are recorded only as an aggregate line, not re-verified, not a
  difference); the follow-up's three are not re-verified (no per-finding lines) while the provider total agrees. The message is
  `complete: false` on `total_tokens` alone. **No blocker and no major.** Closed by the follow-up: the preflight no longer reads
  `unversioned` as a readable version (tested on both pair sides); the recipe's copy step returns the tree to its tracked state before the
  cleanliness check and the absent-executor rule covers a fresh create (text only, no test pins either). Open, minor or info, one surface
  (the lane recipe, the executor sentinel and `worktree-create --detach`): the new owner marker cannot serialise anything (sender id and
  tree name are both derived from the plan id), the recipe tells the lane to delete a file with file tools that cannot delete, its step
  order and one sentence contradict themselves, the empty-stamp arm of the parity signal names the old cause, comment wording that
  describes a change at `orchestrator.py:6185,6196`, the sentinel declared five times with no drift test, the `detach_takes_no_branch`
  refusal with no test, and the preflight readable test is a deny-list. PLAN-LB-146 is running under the recipe, so its text defects are
  live there. The landing message says surface drift none, and twelve files sit outside the declared surface of the first PR (all
  explained; the executor template changed by a comment only). The recipe's `--detach` is refused by a stale executor, so executor
  regeneration is owed in every project, and the landing message does not say so.

- **PLAN-LB-144** (shipped, PR #1965, 2026-11-12, runbook lane, `deepseek-v4.1-flash/high`) — see `landings/PLAN-LB-144.md`. Merge commit
  `242617bcf`, a squash commit with one parent `a309ce080` (read with git before the leaf prompt named it). One three-layer leaf read it with
  the lane's claims passed one by one; the orchestrator re-read the freshness-gate rule, the criteria-gate rule and its validator, the stamp
  verb and its store write, the participation refusal, the pending-only filter and the executor template. The `review-gate` re-run agrees
  with the counted thread and finding numbers and the four `finding:` lines agree with the handled count. The message is `complete: false` on
  `total_tokens` alone (out of scope). The spec's open question whether PR #1959 left the participation-scope functions untouched is settled
  by the leaf (it did). **No blocker; one major, at layer 1, and it is a decision and not a bug in the code:** D4 reads a lone Gradle
  `:module:task` row as an empty scope, so a one-subproject run passes a whole-tree freshness gate with the inability recorded, while the
  same subproject named by two tasks is a narrow row that is refused (`_freshness_crosscheck.py:874-885`); it contradicts the spec's own
  fail-closed constraint, and it is the pre-LB-130 reading the PR records. Needs the operator's word (keep, or read a lone task as a scoped
  row of its subproject). Closed: a `superseded_by` must name a real closing successor (not itself, no cycle, not an unmet or superseded
  one) and the natural spellings read; a resolved legacy findings row no longer refuses the merge; `manage-findings stamp-pr` exists and
  the refusal names it; the review-completeness documents agree with the code; the Gradle submodule row is read. Open, minor or info, one
  residue on four surfaces (a fix plan only on the operator's word, then one plan for all of it): the freshness gate edge cases, the
  criteria gate (underscore markers documented as accepted and refused; a cycle message that names the wrong deliverable), the stamp verb
  and its store (a non-atomic whole-file rewrite shared with `resolve`; an unanchored recogniser and a third copy of it; a legacy row with
  a missing resolution dropped silently; a remedy that quotes literal placeholders and offers a removal no verb performs), and documents
  that contradict each other. The retired-with-no-successor decision stays open and the shipped default leaves such a deliverable with no
  verdict that both validates and closes it. Surface drift: `branch-cleanup.md` is outside the declared surface beside the roster test the
  lane names. The lane's statement that no executor regeneration is owed is half right: a stale executor dispatches `stamp-pr` but runs
  `manage-findings` with no pre-spawn validation, so regeneration is owed in every project. A harness sync is owed.

- **PLAN-LB-140** (shipped, PR #1968, 2026-11-12, runbook lane, `deepseek-v4.1-flash/high`) — see `landings/PLAN-LB-140.md`. Merge commit
  `4ee75be3e`, a squash commit with one parent `242617bcf`. The row went from `staged` straight to shipped, because the lane ran and merged
  before a started transition was recorded (emit is not running). One three-layer leaf read it with the lane's claims passed one by one; the
  orchestrator re-read the OpenCode dispatch arm, the orchestrator dispatch branch, the dispatch applier, the build-delegation templates and
  the developer document, and ran a read-only search that settles the leaf documents as no longer calling the seam. The `review-gate` re-run
  agrees with the counted thread and finding numbers and the progress file's seven CodeRabbit lines agree with the handled count. The message
  is `complete: false` on `total_tokens` alone. **No blocker and no major.** Closed: the Antigravity emitter rewrites a dispatch block in
  every Markdown file of a skill into an `invoke_subagent` instruction naming the resolved agent; the seam is called once per envelope by
  the orchestrator with the resolved target and `spawning_tool_available`, and the inline arm writes one boundary row. Open, minor or info,
  one surface (the dispatch seam and the sub-file transform; a fix plan only on the operator's word, then one plan): the legacy
  `task_tool_available` flag fails open on a malformed value beside the new flag that fails closed; an inline envelope records zero tokens
  where the contract says unknown, so the stall check can never fire for it; the applier is fence-blind, so a quoted dispatch example in a
  sub-file is rewritten; the generated build-delegation templates now tell a leaf to dispatch agents of a `pm-dev-builder` bundle that does
  not exist; `phase-5-execute/SKILL.md:588` still tells the leaf to delegate by `Task:`; two documents state a narrower transform scope
  than the code. The `execute-task` half of the first Done-when could not fail at base (the lane says so). Six files sit outside the
  declared surface; `phase-6-finalize/SKILL.md` is the one no deliverable explains. A harness sync is owed; no executor regeneration.
  PLAN-LB-136 no longer needs the order on `antigravity_runtime.py` and no longer overlaps PLAN-LB-140; its outline re-reads that file at `4ee75be3e`.

- **PLAN-LB-143** (shipped, PR #1964, 2026-11-12, runbook lane, `deepseek-v4.1-flash/high`) — see `landings/PLAN-LB-143.md`. Merge commit
  `7ac64124b`, a squash commit with one parent `4ee75be3e` (read with git before the leaf prompt named it). One three-layer leaf read it with
  the lane's claims passed one by one; the orchestrator re-read the emitter's deny rows, the satisfied branch of the rule upsert, the
  `web-apply` map branch, the atomic write, the contract rows, the Claude loader, the adoc table and the review-gate parser. The lane counts
  three of five deliverables done and says D4 and D5 are not met as written; the reading agrees (the adoc has no error-code table, and the
  unparsable-file cases pass at base). The message is `complete: false` on `total_tokens` and on three review facts the lane reports unknown
  because `review-gate` answers `undecidable_read` on a CodeRabbit block it does not list (a new Open Defect); the progress file carries 15
  dispositions, 13 CodeRabbit findings fixed, one declined with a reason and one GitHub Advanced Security thread fixed. **No blocker and no
  major after re-grading** (the leaf graded four findings major; each is a misstatement, a documentation defect, a spec contradiction or an
  unverified lead). Closed: the emitted agent expresses its tool restriction as deny rows and the reader blocks lost their shell allows; an
  already-satisfied request is a success; a scalar `bash` is preserved by the six writers; an unusable settings file is refused and creates
  nothing. Open, one surface (the OpenCode emitter, the writers and their contract; a fix plan only on the operator's word, then one plan):
  the reader's restriction is not evidenced on an install until a sync and a read-only GET are taken, and the deny set is a closed blocklist
  over the mapping; `web-apply` turns a `*` deny into `allow` on a map (the spec orders it against its own settled design); a symlinked settings
  file is replaced by the atomic write; a fully shadowed row still counts as a crossing hazard; the cross-target contract states OpenCode-only
  codes and is wrong for Claude and Antigravity; the lane's account of which agent gets which denies is wrong while the code is right. A
  harness sync is owed for the OpenCode target; no executor regeneration. The three Open Defects staged as its deliverables are retired to
  `settled.md`.

- **PLAN-LB-149** (shipped, PR #1977, 2026-11-13, runbook lane, `deepseek-v4.1-flash/high`) — see `landings/PLAN-LB-149.md`. Merge commit
  `f3c926738`, a squash commit with one parent `d1d3ed2b2` (read with git before the leaf prompt named it); 21 changed paths counted from git,
  the same number as the 21 the spec declares with 4 added and 4 missing (the `_criteria_snapshot.py` regex and three tests were added; the
  two rubric documents and two conditional entries were not touched). One three-layer leaf read it with ten lane claims; the orchestrator
  re-read the Gradle scope derivation and the recorder's plan-id lines and says which points it did not re-read. The lane counts five of five
  deliverables done; the reading agrees. The message is `complete: false` on `total_tokens` alone (out of scope). Review numbers agree with
  the provider (0 threads, 8 findings, 8 of 8 handled from the progress file; seven fixed, one declined with a sound reason). **No blocker
  and no major.** Closed: PLAN-LB-146 F1 (a writer that recorded nothing omits the tree keys, so the CLI and a pre-change executor are read as
  before) and F2 in the source (the recorder hashes the tree the build ran in, not the plan named by `--audit-plan-id`; stale executors keep
  the old route until regeneration); the pre-build hash is bounded and a failed git call is no hash; a lone `:module:task` Gradle row is a
  scoped row (operator decision 1). Open, minor and off-canonical, so no plan: a row of only root tasks (`:build :test`) now reads
  unreadable where it read narrow, so a module-scoped change can pass (new); the recorder takes the first `--plan-id` where the wrapper takes
  the last, and `--project-dir .` is hashed as the working directory (leftovers of F2's class); wrong cause named for a failed hash; four test
  gaps; four document drifts and new change-history wording. Executor regeneration stays owed, now for F2 in the 877 template and the PLAN-LB-137
  to PLAN-LB-146 verbs and flags, not as a halt of the push gate.

- **PLAN-LB-149** (staged 2026-11-13 on the operator's word, runbook lane, WS-02) — plan D of the per-surface fix plans,
  `plans/PLAN-LB-149-build-row-writers-and-freshness-truth.md`. Five deliverables on one surface (the build-row writers, the freshness gate and
  their documents): D1 a writer that recorded nothing about the tree omits the two tree keys, and only a writer that tried and failed writes an
  explicit null (closes PLAN-LB-146 F1: the gate refuses a present null for good, and the CLI and a not-yet-regenerated executor write one; the
  trade-off, recorded: their rows read as the pre-change reading until the executor is regenerated, so regeneration no longer halts the push
  gate); D2 the recorder hashes the tree the wrapper built, not the tree of the plan named by `--audit-plan-id` (F2, fail-open, traced by the
  orchestrator at the plan-id line and by the leaf through the wrapper); D3 the pre-build tree hash gets a timeout and a failed git call is no
  hash (the grounding found that today a failed call hashes as the clean tree); D4 a lone `:module:task` Gradle row is a scoped row, the
  operator's decision 1, plus the empty-derivation `: :` case that reads whole-tree; D5 documents and pins (a vacuous sweep test, retired strings
  the old documents never held, two documents contradicting each other, change-history wording). The operator's decision 2 is NOT in it (see the
  Decisions entry). The surface comparison is determinate with no overlap with PLAN-LB-136 or PLAN-LB-148; `corpus spec-skills` reports
  `emit_allowed` true, `corpus verdicts` blocking 0, and `corpus lint-done-whens` reports nothing for it. The template changes, so an executor
  regeneration is owed after it.

- **PLAN-LB-146** (shipped, PR #1971, 2026-11-13, runbook lane, `deepseek-v4.1-flash/high`) — see `landings/PLAN-LB-146.md`. Merge commit
  `877a05ac7`, a squash commit with one parent `e81ddd6b1` (read with git before the leaf prompt named it); 20 changed paths counted from git,
  12 more and 4 fewer than the 12 the spec declares (the new test modules and the ledger files; two hypothesis entries untouched). One
  three-layer leaf read it with ten lane claims; the orchestrator re-read the ledger writer, the gate's verdict function and the plan-id lines
  of the template, and says which points it did not re-read. The lane counts four of four deliverables done; the reading agrees for D2 and
  D3. The message is `complete: false` on `total_tokens` alone (out of scope). The gate reads 0 unresolved threads and 9 findings; the
  lane's 9 of 9 handled is not in its progress file (no per-finding line), the PR threads carry it. **No blocker; two majors in the freshness
  path.** Closed: a build row names the root it hashed and both hashes, a rewriting build is named, a submit and its wait name the tree,
  and a plan-less submit is work-logged. Open, one surface (the freshness gate, the ledger writers and their documents, now plan D, which
  is unblocked): (F1) the gate reads a row as legacy by key presence but `build_record` always writes both new keys as null, so an executor
  not yet regenerated and the `manage-change-ledger append --kind build` CLI write rows the gate refuses for good, and the refusal says
  re-dispatch; (F2) a build run with `--audit-plan-id X` records X's worktree hash twice for a tree it did not build and reads fresh; the
  dispatch capture runs untimed git before the build; a vacuous document sweep test; two documents contradict each other on null; old-behaviour
  wording. The scope extension (the `files with no reviewable changes` label in `runbook_lane.py`) makes PLAN-LB-148 deliverable 3
  redundant. The `-base` worktree of the lane remains (four untracked copied test files; owed cleanup, not forced). Executor regeneration is
  owed and, because of F1, is now a prerequisite rather than housekeeping.

- **PLAN-LB-148** (staged 2026-11-12 on the operator's word, runbook lane, WS-05) — plan A of the per-surface fix plans, `plans/PLAN-LB-148-required-review-check-truth.md`.
  Five deliverables on one surface (the lane's required-review check, the one finished-review predicate, the review-gate parser and their
  documents): D1 the lane reads the RAW comment bodies in-process and stops reconstructing fences and comment boundaries from the flattened
  display read (the grounding read showed that no reconstruction can match the raw marker reader in both directions, so the PLAN-LB-147
  residue is closed by changing the input and not by patching the stripper; constructions A, B and C were traced by the orchestrator); D2 the
  predicate refuses a registered refusal phrase in another letter case and a refusal whose finished marker names no commit, as the old
  chokepoint and lane did; D3 the title "Files with no reviewable changes" joins the closed allow-list from a capture of PR #1964; D4 the
  shape table gains the uncovered rows and its lane column runs through the real read seam; D5 the prose, the two false docstrings and the
  old-behaviour wording, plus the one sentence on the merge mutex that decision 3 asked for. The surface comparison is determinate with no
  blocking candidate and no overlap with PLAN-LB-146 or PLAN-LB-136; `corpus spec-skills` reports `emit_allowed` true and
  `corpus lint-done-whens` reports nothing for it. It depends on PLAN-LB-147 and PLAN-LB-142, both shipped.

- **PLAN-LB-147** (shipped, PR #1973, 2026-11-12, runbook lane, `deepseek-v4.1-flash/high`) — see `landings/PLAN-LB-147.md`. Merge commit
  `c9dcfd290`, a squash commit with one parent `57f8e70ba` (read with git before the leaf prompt named it); 17 changed paths counted from git,
  5 more than the 12 concrete paths the spec declares (all five are tests: the three participation-site population tests the lane had to
  reseed when it stopped importing `_is_participation_evidence`, the per-site evidence test and the new shape-table module). One three-layer
  leaf read it with the lane's eleven claims passed one by one; the orchestrator re-read the predicate, the lane's use of it, the fence
  stripper, the parent's refusal function and the progress file, hand-traced two of the three fence constructions, and says which points it did
  not re-read. The lane counts four of four deliverables done; the reading agrees for D1 to D3 and finds D4 partly shipped. The message is
  `complete: false` on `total_tokens` alone (out of scope). The review numbers agree with the provider (0 threads, 3 findings, 3 of 3 handled
  from the progress file, all three threads resolved; CodeRabbit withdrew the one finding the lane declined). **No blocker; one major with a
  narrow trigger.** Closed: one predicate (`_github_pr.is_finished_review`) now answers the producer, the post chokepoint and the lane's
  `--required-reviewer` check; an empty-commit formal review is no longer "on record" at the chokepoint (the stranded-PR loop of the PLAN-LB-142
  layer-3 defect is closed at the predicate); the three sites are pinned by a shape table; the named prose and comments state current
  behaviour. Open, one surface (the finished-review predicate, the lane's review-gate check, the fence stripper and their documents; a fix plan
  only on the operator's word, then one plan, or inside the consolidated plan of decision 4): a finished marker quoted in a code fence still
  counts in three constructions (an inner fence line with an info string, an inline span before a real fence, an indented fence), so the lane's
  "never credit a quote" docstrings are false (the one major; `_github_pr.py:669-717`, the better fix is to read comment boundaries from the
  unflattened body); the lane feeds the predicate a fence-stripped body, so it is not one reader at its input; the registry refusal match lost
  its case-insensitivity and a refusal with a commit-less finished marker now passes; the shape table covers none of those shapes and drives the
  lane unflattened; old-behaviour wording remains in the edited files; head currency is asked of the merge-candidate read only, not on the lane's
  review-gate path. The enumerative refusal arm is off at the shipped threshold, so dropping it loosened nothing today. A harness sync is owed;
  no executor regeneration.

- **PLAN-LB-135** (shipped, PR #1972, 2026-11-12, runbook lane, `deepseek-v4.1-flash/high`) — see `landings/PLAN-LB-135.md`. Merge commit
  `57f8e70ba`, a squash commit with one parent `afaeb0d2f` (read with git before the leaf prompt named it); 12 changed paths counted from git,
  5 more than the 7 written entries the spec declares (all five are named by the lane: the bundle README, `_config_core.py`,
  `configure_harness.py`, `test_harness_config.py`, `test_opencode_permission_docs.py`). One three-layer leaf read it with the lane's ten
  claims passed one by one; the orchestrator re-read the bridge writer, the drift status, setup's verdict lines and the steward's reconcile and
  dispatch, and says which points it did not re-read. The lane counts four of four deliverables done; the reading agrees. The message is
  `complete: false` on `total_tokens` alone (out of scope). The review numbers agree with the provider for threads (0 unresolved) and
  findings (10), but the lane's "10 of 10 handled" is not carried by its own progress file, which holds four CodeRabbit dispositions (the gate
  given those four answers `handled: 4`); the PR threads corroborate it, all ten resolved with a CodeRabbit reply, and the lane's "19
  threads, 14 replied" does not match the provider's 26 threads. **No blocker; one major with a narrow trigger.** Closed: setup survives a
  non-UTF-8 baseline or bridge and keeps the bridge for an unreadable baseline; setup reports the drift it healed from the writer's own
  observation (`bridge_body_replaced`, a deleted baseline over a rule-carrying bridge); the writer stages and replaces atomically and never
  writes through a symlink; the OpenCode target rules, the bundle README and the matrix in `opencode.adoc` no longer name the OpenCode 1
  tools; the widened guard would have been red on the parent and the precedence test is literal. Open, one surface (the OpenCode bridge
  writer, the steward's bridge verdict and the OpenCode documents; a fix plan only on the operator's word, then one plan, or inside the
  consolidated plan of decision 4): the writer turns any `OSError` into "nothing written" (`opencode_runtime.py:243-244`), so an unwritable
  rules directory reads as a clean setup for a hand-edited body and the steward, which ignores setup's `bridge_written` and `bridge_drift`
  and judges by the marker alone (`configure_harness.py:134-144`), certifies the stale bridge `current` (the one major); the re-emit advice
  for an unreadable baseline cannot converge; the replaced bridge is always mode 0644; a symlinked bridge is kept for an unreadable baseline;
  the failure path has no test; `opencode-rules.md` and `opencode.adoc` overstate what re-setup heals and `opencode.adoc:164-169` still
  labels guard rules "(bash)". **The Antigravity copy of every defect this plan fixed is not in PLAN-LB-136's spec** (it catches only
  `OSError`, reads the drift status after the heal, and its drift is mtime-based); PLAN-LB-136's outline should read the landing and settle
  the swallowed write failure once for both runtimes. A harness sync is owed (the sync of 2026-11-12 predates this merge); no executor
  regeneration.

- **PLAN-LB-145** (shipped, PR #1970, 2026-11-12, runbook lane, `deepseek-v4.1-flash/high`) — see `landings/PLAN-LB-145.md`. Merge commit
  `19e909473`, a squash commit with one parent `862d62052` (read with git before the leaf prompt named it); 14 changed paths counted from git.
  One three-layer leaf read it with the lane's claims passed one by one; the orchestrator re-read the gate, the retention predicate, the
  liveness probe and its consumers, the lock verbs the spec's hypothesis names, the changed documents and the doc-contract control, and says
  which points it did not re-read. The lane counts three of three deliverables done; the reading agrees. The message is `complete: false` on
  `total_tokens` alone (out of scope). The review numbers agree with the provider (0 threads, 3 findings, 3 of 3 handled from the progress
  file). **No blocker and no major.** Closed: `pre_merge_gate merge` refuses a plan that does not provably hold the merge mutex (three
  refusals under `merge_lock_not_held`, asked after the invocation refusal and before any other read); `queue-list` names the retention
  beside the liveness and a `not_fifo_front` reply names the entry in front, its retention and the `dequeue` command. Open, one surface (the
  merge-lock verbs, the gate and their documents; a fix plan only on the operator's word, then one plan, or inside the consolidated plan of
  decision 4): the liveness probe now raises on a non-ENOENT stat fault in the acquire path and in the machine-global build queue
  (`merge_lock.py:1694,1716`, `build_queue.py:855`) where it used to read the path as absent, with no test; `branch-cleanup.md` contradicts
  itself on an `unreadable` holder, calls a `git_marker` entry something that will not leave while the question still says nothing has gone
  wrong, and carries change-history wording that CLAUDE.md forbids; the old abandoned-waiter hazard (a `plan_dir` entry) is no longer stated
  as wedging; the holder words `none` and `unreadable` collide with valid plan ids. The lane's mechanism for the retained-entry hypothesis
  is wrong (`budget-reclaim` and `release --require-stale` act on `merge.lock`'s holder only; `dequeue` is the only exit, which is what
  the plan ships), and its "recorded in the PR body" for the plan-id proof is not borne out. The runbook lane's own direct enqueue stays
  outside the mutex proof by the spec's default: decision 3 stays open for a later plan. A harness sync is owed for the merge; the executor
  regeneration already owed covers the three changed scripts (the lane's "not owed" was not re-checked against the template).

- **PLAN-LB-143, the staging note** (kept until the entry above is relocated; the plan has shipped) — the OpenCode
  target expresses an agent's tool restriction, and the permission writers stop dropping, ignoring and refusing what they should keep.
  Five deliverables on one surface, from the PLAN-LB-134 landing: the emitter writes deny rows (never grants) for each action an agent's
  source does not grant, because the base policy is allow-all (observed twice: the leaf and the orchestrator ran `opencode api GET
  /api/agent/execution-context-reader` at `v2.2.7`, which returns `{*,*,allow}` first and denies only `browser` and `skill:browser`, so
  the reader's "read-only by construction" containment does not exist on OpenCode); an already-satisfied request is a success and a
  partially overlapping glob is a conflict; the OpenCode 1 map writers keep a scalar `bash` deny or ask, match the effect on removal
  and keep a `webfetch` pattern map; the contract, the adoc and the error codes agree with the code; the tests pin what was only argued.
  Grounded by a read-only leaf against `9771c0f9e`; the orchestrator re-read the emitter diff, the upsert, the scalar, removal and
  `web-apply` branches and re-ran the two OpenCode queries. `corpus spec-skills` emit-allowed, the Done-when lint flags nothing, the
  declared surface is determinate and shares no file with anything in flight. **Sequence before PLAN-LB-135, 136 and 140** (it shares
  `opencode_runtime.py`, `opencode.adoc` and `test_opencode_runtime.py` with 135 and corrects the matrix wording 135 D3 rewrites).

- **PLAN-LB-144** (staged, hold released 2026-11-11 when PLAN-LB-142 shipped, runbook lane, WS-03; staged on the same word) — a closing state must be real, a refusal must name a
  remedy that exists, and the freshness gate reads a Gradle submodule row. Four deliverables from the PLAN-LB-130, 132 and 133
  landings: `superseded_by` rejects the deliverable's own number, a cycle and an unmet successor and accepts the natural spellings with
  an error that says why (two existing fixtures that pin the self-citation move); a resolved legacy findings row stops refusing the
  merge and the refusal names a `manage-findings` verb that exists (it has never had one), `foreign_stored_findings` is consumed, and
  `trigger-bot --pr-number` gets an end-to-end test; the review-completeness prose and `unproven_bots` are corrected; a `:`-prefixed
  Gradle task row is readable again so a root row beside a submodule row no longer refuses the whole tree. Grounded by a read-only leaf
  against `9771c0f9e`; the orchestrator re-read the `superseded_by` rule. **Was held until PLAN-LB-142 shipped (released):** the cross-check reported 12
  shared files with it (the automatic-review and finalize-gate surfaces; 4 of the 12 come from PLAN-LB-142's own directory claim on
  `test/plan-marshall/phase-6-finalize/`), and PLAN-LB-142's hunks sit beside the participation-scope code, so the spec names
  functions and not lines. The `lessons-routing` finding 085 (freshness gate and a rewriting quality gate) is a lead and is not in it.

- **PLAN-LB-138** (shipped #1957, 2026-11-10, runbook lane, `deepseek-v4.1-flash/high`) — see `landings/PLAN-LB-138.md`. Merge commit
  `27f4e4b96`, a squash commit with one parent `eacede16c` (the #1958 ledger land). One three-layer leaf read it with the lane's
  claims passed one by one and ran four read-only orchestrator verbs against the live store; the orchestrator re-read the `next`
  workflow's declaration gate, the lane's call sites of the lifted reader and the unreadable-spec handler. Not re-read: the fence
  regex, the parser and lint code, the test bodies and every build log. `complete: false` on `total_tokens` alone (out of scope). A
  harness sync is owed; no executor change from it beyond the new `corpus` verbs. **No blocker and no major.** The anchor's check is
  answered: the declaration reader lifted out of `runbook_lane.py` is the single reader (the two names that remain delegate and have
  no non-test caller), and a spec with no `Skills:` line is NOT refused, so PLAN-LB-135 to 142 still emit. Minors and watches: the
  lint's only live finding is a false positive; `Persona:` takes one token and `Skills:` splits on commas, so annotate nothing and
  write one persona per line; the lift made an unreadable spec fail closed in the lane and the report does not say so; five paths
  outside the Expected Surface and six untouched, never disclosed.

- **PLAN-LB-134** (shipped #1954, 2026-11-11, runbook lane, `deepseek-v4.1-flash/high`) — see `landings/PLAN-LB-134.md`. Merge commit
  `b09bf3197`, a squash commit with one parent `27f4e4b96` (the PLAN-LB-138 squash). Two messages: the mid-flight read of 2026-11-10
  was archived, which stopped the lane from amending it, so the merged state came as a second message. One three-layer leaf read it
  with an explicit hunt on the emitter claim; the orchestrator re-read the emitter diff, the rule upsert and its shadow refusal, the
  map-removal branch, the scalar handling in `configure` and the `web-apply` map branch. Not re-read: the writer call sites by line,
  the deny reader, the OpenCode 2 base-policy fact, build logs and the mutation runs. **No blocker; three majors reported to the
  operator and NOT staged** (Open Defects): the emitter now expresses no tool restriction at all, the shadow refusal aborts
  `protect-path`, and a scalar `bash` or `permission` value is replaced by an empty map in six writers (the lane's own residue). The
  lane's D4 evidence names tests that no longer exist at the merge, its mutation run predates the final code, and it understates its
  surface drift (four paths against one). PLAN-LB-135 is admissible; its spec should be re-read against the shadow refusal and the
  emitter change first.

- **PLAN-LB-133** (shipped #1953, 2026-11-11, runbook lane, `deepseek-v4.1-flash/high`) — see `landings/PLAN-LB-133.md`. Merge commit
  `4959c5530`, a squash commit with one parent `b09bf3197` (the PLAN-LB-134 squash). One three-layer leaf read it with the lane's
  claims passed one by one; the orchestrator re-read the `superseded_by` rule and the control test the lane calls unchanged. Not
  re-read: the lifecycle persistence, the documents and every build log. `complete: false` on `total_tokens` alone (out of scope). A
  harness sync is owed. **No blocker; one major reported to the operator and NOT staged** (Open Defects): the new `superseded_by`
  rule accepts a deliverable's own number and a cycle, so a one-token verdict closes criteria with no evidence. Not a regression (the
  base closed on any free text). The lane's report undercounts its surface drift and edits one control fixture to a self-citation
  without saying so. PLAN-LB-139 (shares `functional-review.md`) is admissible. The lane spent nine CodeRabbit triggers and seven
  quota refusals to get one review of its merge head, which is the cost PLAN-LB-142 removes.

- **PLAN-LB-142** (shipped #1959, 2026-11-11, runbook lane, `deepseek-v4.1-flash/high`) — see `landings/PLAN-LB-142.md`. Merge commit
  `280e6c404`, a squash commit (read with `ci pr view`: `state: merged`). Two messages: the mid-flight one of 2026-11-11 (PR open, parked on
  CodeRabbit's quota) and the merged one; both drained against one report, the first is stale. One three-layer leaf read it with the
  lane's four deliverables passed one by one; the orchestrator re-read the chokepoint, the producer's finished-review test, the done arm of
  `resolve_recovery_action`, the done arm and its comment in `classify_bot`, the provider's review numbers and the run's progress file.
  Not re-read: `runbook_lane.py` 2669-2718 and 2832-2846, `pre_merge_gate.py` 956-1023, the SKILL prose and the loop-back and refusal that
  follow L3-1. Both messages are `complete: false` on `total_tokens` alone (out of scope, no defect). `review-gate` agrees on threads (0) and
  findings (17); the 17 dispositions were read from the progress file (15 fixed, 2 answered with a reason). The plan was its own first test:
  it merged on a review of an earlier head with every finding handled. A harness sync is owed for the `automatic-review`,
  `runbook-lane`, `phase-6-finalize` and `workflow-integration-github` edits; `review-gate` gained `--required-reviewer` and `trigger-bot`,
  `check` and `recovery-action` gained flags, so the operator's executor regeneration is owed again. **No blocker; one major reported to
  the operator; staged as PLAN-LB-147 on the operator's word of 2026-11-11** (Open Defects).
  - **Open Defect (layer 3 major, L3-1, re-read):** the post chokepoint counts any non-refusal `review_body` as a qualifying review, with no
    `commit_id` test (`github_re_review.py:1941`), while the producer admits it to `finished_review_bots` only with a commit or a marker that
    names one (`github_pr.py:2219`). A null-commit CodeRabbit review on a moved head is then `participated_stale`, listed by `trigger-bot`,
    and every re-review post is refused as `review_on_record_done`; the leaf reads the step-done guard and the pre-merge gate as stranding the
    pull request until an operator authorizes (not re-read). Carried with the minors below and staged with them as PLAN-LB-147.
  - **Open Defect (layer 2/3 minors, one cluster on `github_re_review.py`, `github_pr.py`, `runbook_lane.py`):** the undecidable done arm is
    in the code (re-read) and not in the docstring or the SKILL prose (leaf); the qualifying-review predicate has three readers that
    disagree (two re-read); the comment at `review_completeness.py:1027-1029` states the opposite of the code (re-read); a marker naming a
    commit outside the pull request satisfies the lane's check; the lane's flattened-body re-split reads a fenced quote as a claim; two
    comments are false; the scoped-join control lost its CodeRabbit subject.
  - **Watch (spec premise):** the spec says close-and-reopen changes the pull request number and so resets done; the leaf reads the
    mechanism as keeping the number, and the two cases never meet (not re-read). **Watch (not shown by reading):** whether an open thread
    with no pending finding blocks a phase-6 merge. **Watch (documentation standard):** comparative wording ("exactly as before",
    "today's behaviour") in four places (leaf, not re-read).
  - **Queue annotation, PLAN-LB-144:** its hold on this plan is released, because PLAN-LB-142 has shipped. Whether the merge left
    `_scope_findings`, `_read_pr_comment_findings` and the `participation_scope_ambiguous` remedy untouched, as the spec assumed, was NOT
    re-read here; the spec already says to name functions and not lines, and its outline re-grounds them against `280e6c404`.

- **PLAN-LB-147** (staged 2026-11-11 on the operator's word "do propose and emit", runbook lane, WS-05, four deliverables) — the fix plan for
  the PLAN-LB-142 landing analysis, one plan for one surface. A qualifying review has one reader: D1 the post chokepoint and the lane's
  `--required-reviewer` check use the producer's finished-review predicate (the layer-3 major: a formal review with an empty commit is "on
  record" at the chokepoint and stale at the producer), D2 a shape-table test pins the three sites to one verdict and the one test that
  pinned the disagreement moves, D3 the docstring, SKILL prose and comments say what the code does (the undecidable arm, the comment that
  states the opposite, comparative wording), D4 the lane's flattened-body re-split is fence-aware. Grounded by the PLAN-LB-142 three-layer
  leaf against `280e6c404`; the orchestrator re-read the chokepoint, the producer test, the done arms and the contradicting comment; the
  lane's check, the loop-back and refusal that follow the major, and the prose sites are leaf reads, labelled HYPOTHESIS in the spec, and
  its verify-first clause reproduces the loop before D1 is scoped. Declarative, 12 entries, determinate, zero gate overlap (nothing is in
  flight); it shares three files with the staged PLAN-LB-144 (`review_completeness.py`, `github_pr.py` and
  `test_trigger_b_stale_set_from_participation.py`), so it sequences after it or is put to an overlap prompt. Not carried: the
  close-and-reopen spec premise and the phase-6 thread question (Watches), and a provider read for marker commit membership (default:
  disclose in the document).

- **`lessons-routing` findings 084, 085 and 086** (drained 2026-11-11, graded high by the operator in the 2026-11-10 drain of that epic's
  inbox; all three checked there at `e7033b83a`) — corroborated against `main` at `280e6c404` by one read-only leaf; the orchestrator
  re-read the merge dispatch, the liveness mapping, the live-worktree predicate, the executor's row recording, the gate's root resolution
  and the submit verb. The leaf's reads of `manage-locks` beyond those lines, the daemon verifier, the wait reply, `git-workflow
  locate-plan-checkout`, `integrate_into_main.py` and `github_re_review.py` were NOT re-read. No commit touched `manage-locks`,
  `manage-tasks`, the executor template, `build-server-client` or `manage-build-server` since `e7033b83a`; three commits touched the merge
  path (`pre_merge_gate.py`, `branch-cleanup.md`, `runbook_lane.py`) and none adds a mutex check. No staged spec declared any of these
  surfaces (`corpus surfaces`: every earlier claimant of `merge_lock.py`, `_locks_core.py` and `_cmd_pre_commit_verify_freshness.py`
  is shipped).
  - **084 → staged as PLAN-LB-145** (WS-01, runbook lane, three deliverables): `pre_merge_gate merge` asks the lock module for the holder
    and refuses unless it is this plan (corroborated, re-read); `queue-list` and the admission prune disagree about a waiter whose worktree
    keeps git plumbing (corroborated in code, re-read the two predicates), so the waiter is told which entry holds it, why, and the exit.
    **The report's own case is partly refuted:** an entry with no live marker is pruned and the next waiter is promoted in the same
    attempt (leaf read, not re-read), so the sender's 240 s block needed a live marker the report does not state. Ownership keyed on the plan
    id alone (finding 054) is corroborated and stays adjacent, not in the plan. Overlap prompt due at emit: PLAN-LB-144 on
    `pre_merge_gate.py` and `test_pre_merge_gate.py` (two files, different functions); sequence after it.
  - **085 → staged as PLAN-LB-146 D1, D2** (WS-02, runbook lane, four deliverables): the finding's mechanism is **only partly confirmed**
    (an idempotent re-run on the clean committed tree clears it; "cannot clear" holds only for a non-idempotent rewrite), and a stronger
    one was found: the executor hashes `os.getcwd()` at completion (re-read) while the gate hashes the plan's worktree root (re-read), so a
    build dispatched from another directory records the wrong tree and the same dispatch never clears the gate; the same end-state capture
    can fold an edit made during a long build into a success row (leaf, not re-read). Not folded into PLAN-LB-144 D4 (that is the
    Gradle submodule row in `_freshness_crosscheck.py`; this is the recorded hash). PLAN-LB-144's adjacency note on 085 is answered.
  - **086 → staged as PLAN-LB-146 D3:** a raw plan-less submit is accepted and its reply names no tree (re-read: the reply carries five
    fields, none of them a path); nothing refuses it and the daemon does not consult the plan id for admission (leaf, not re-read). The plan
    does **not** refuse a plan-less submit of the main checkout — that is a legitimate build (this drain's own `generate-*` calls ran it)
    — it makes the submit and wait name the tree, and records the plan-less submission in the work log.
  - **Watch (owed, operator-run):** the executor template changes in PLAN-LB-146, so an executor regeneration will be owed in every
    project when it ships; the same applies to a new flag on the lock verbs if PLAN-LB-145 adds one.
  - **Watch (unverified):** the leaf's reading of the runbook lane's direct enqueue (`runbook-lane/SKILL.md` ~L915-920, no mutex and no
    `pre_merge_gate`) is a lead; PLAN-LB-145's outline decides whether it is in scope, the default being that it is not.
  - **Queue annotation, PLAN-LB-144 (cross-check run on the two new specs):** both are declarative and determinate, with zero gate
    overlap against in-flight work (nothing is in flight) and no overlap prompt from that read. Against the other STAGED specs: PLAN-LB-146
    edits a different module of `manage-tasks` than PLAN-LB-144 D4 (`_cmd_pre_commit_verify_freshness.py`, not `_freshness_crosscheck.py`)
    but shares two files with it, `manage-tasks/SKILL.md` and `test/plan-marshall/manage-tasks/_pre_commit_verify_freshness_fixtures.py`
    (both HYPOTHESIS entries of PLAN-LB-144); PLAN-LB-145 shares two files with it, `pre_merge_gate.py` and `test_pre_merge_gate.py`. So an
    overlap prompt is due at emit for each pair, and both new plans sequence after PLAN-LB-144. Every other overlap row names a shipped
    spec. PLAN-LB-143 does not appear in either row set.

- **PLAN-LB-134** (running, PR #1954 open, runbook lane, `deepseek-v4.1-flash/high`) — a mid-flight report, not a landing: the plan
  stopped before the merge because CodeRabbit, a required reviewer, refused on its own quota and no review exists on the head
  `03a35cf11` (confirmed: the remote branch tip is that sha, `ci pr reviews` returns none, every check is green, `review-gate`
  returns 0 threads and 0 findings). The lane's next permitted trigger is not before 19:50Z on 2026-11-10 and its plan stays parked
  on that wait; the branch and worktree stay in place for the session that resumes it. The row stays `running` and holds its slot
  until the PR merges; the message was read as an observation and no landing report was written. Its four deliverables read met
  against the lane's own table (mutation-after evidence named per clause; not re-run here). The lane records residue for a later
  plan: the `permission.bash` scalar replaced by an empty map in six writers, `--dry-run` blind to a conflict, and the contract text
  against the loader (non-object root, `save_error` against `io_error`). One test file outside the Expected Surface
  (`test/marketplace/targets/opencode/test_opencode2_shape.py`) is named by the lane itself, with its reason. PLAN-LB-135, 136 and 140
  stay held behind it. The full landing analysis runs when the plan files its merge message.

- **PLAN-LB-131** (shipped #1948, 2026-11-10, runbook lane, `deepseek-v4.1-flash/high`) — see `landings/PLAN-LB-131.md`. Merge commit
  `652d977cf`, a squash commit with one parent `d1e4b5128` (the #1947 merge, read with git before the leaf prompt named it). One
  three-layer leaf read it with the lane's nine claims passed one by one; the orchestrator re-read the default-branch reader, the
  branch resolution, the tip-resolution order and the merged-PR classification, and the changed path list. The lane's review history,
  CI and merge-queue claims were not re-read; the `review-gate` re-run agrees with the landing's counted numbers. The message is
  `complete: false` on `total_tokens` alone (out of scope, no defect). No verb or flag was added, so no executor regeneration is owed;
  a harness sync is. **No blocker and no major.** The PLAN-LB-126 major is closed: the default branch is never a change's branch, a
  declaration wins over a checkout on it, and a merged branch whose refs are gone is read from its merged PR.
  - **Layer 2 (minor):** the lane's "no surface drift" claim is false for four files (the deliverable template, two contract documents
    of the CI skill and the new doc test); each is forced by a deliverable, and the spec's own surface omitted the contract documents.
    Self-review ended `budget-exhausted` with five LOW items recorded as residue by the operator's choice.
  - **Layer 3 (minors, Watch below, not staged):** the name-only merged read trusts a declaration; local-first tip order; a declaration
    equal to the default branch blocks for good with a misleading message; a stale `origin/HEAD` after a remote rename; weak guard
    tests; two wording defects.
  - **Unblocks:** PLAN-LB-133 (`_cmd_lifecycle.py`).
- **PLAN-LB-141** (shipped #1951, 2026-11-10, runbook lane, `deepseek-v4.1-flash/high`) — see `landings/PLAN-LB-141.md`. Merge commit
  `e7033b83a`, a squash commit with one parent `549e35374` (the #1949 merge, read with git before the leaf prompt named it). One
  three-layer leaf read it with the lane's claims passed one by one; the orchestrator re-read the shared registry, the unconfigure hook,
  the sweep's recognisers and the relocation predicate. The lane's review history, CI and merge-queue claims and its run-private
  measurement were not re-read; the `review-gate` re-run on the merged head agrees with the landing (no finding, merge allowed). The
  message is `complete: false` on `total_tokens` alone (out of scope, no defect). No verb or flag was added, so no executor
  regeneration is owed, and no bundle file changed, so no harness sync is owed. **No blocker and no major.** Every deliverable is met:
  the relocation predicate is byte-identical, no call site was edited, the stub directory is created lazily and torn down, and the
  sweep names its sites and asserts its population.
  - **Layer 1 (minor):** D3's letter covers only `mkdtemp` while the standing constraint forbids any import-time creation; the spec's
    "no accumulation on re-run" is not met literally (one `tmp*.md` file per run from a `mkstemp` helper, no directory).
  - **Layer 3 (minors, Watch below, not staged):** the sweep credits a lifecycle method by name, any `finally` by name, and a removal
    after a `yield`, and does not see an aliased `mkdtemp` or a module-level `create`; the registry keeps its `atexit` handler after a
    release and ignores removal errors; the guard documents and code comments overstate or carry history.
  - **Not shown by reading:** that the unconfigure hook runs in every worker under `-n auto` (the lane's own probe), and the
    run-private measurement. A live count of `guard-node-*` after the next suite run is the cheap confirmation.
  - **Watch (CLOSED 2026-11-20 by the operator, see the Watch "DONE — closed by the operator's word"):** the `systemd-tmpfiles` janitor for killed runs and the optional `nr_inodes` raise; no longer owed.
- **PLAN-LB-130** (shipped #1949, 2026-11-10, runbook lane, `deepseek-v4.1-flash/high`) — see `landings/PLAN-LB-130.md`. Merge commit
  `549e35374`, a squash commit with one parent `652d977cf` (the foreign-gate merge #1948, read with git before the leaf prompt named it). One
  three-layer leaf read it with the lane's claims passed one by one; the orchestrator re-read the notation branches of
  `parse_row_scope`, the whole-tree refusal, the Gradle discoverer's task prefixing, the Surefire executed-count reader and the guard's
  summary path. The lane's review history, CI and merge-queue claims were not re-read; the `review-gate` re-run agrees with the
  landing's two counted numbers. The message is `complete: false` on `total_tokens` alone (out of scope, no defect). No verb or flag
  was added, so no executor regeneration is owed; a harness sync is, because bundle files changed. **One major (Gradle carve-out),
  reported to the operator, NOT staged** (Open Defects below). The npm, Maven and Gradle single-root rows read as the spec asks, the
  remedy hint fires only for a flag-broken row, and a skipped test no longer credits a run.
  - **Layer 2/3 major (re-read):** a `:`-prefixed payload token on a Maven or Gradle row returns unreadable
    (`_freshness_crosscheck.py:849-850`), and the Gradle discoverer prefixes every submodule task that way. A whole-tree change with a
    root row and any submodule row at the sha is refused and no re-run can clear it. The spec said the opposite on both counts.
  - **Minors (Watch below):** the unknown-notation rule loosens the gate for a narrow change; the npm exemption pins a row no
    discoverer emits; a documentation sentence and a code comment now contradict the code; a wrong cause token for the new unreadable
    rows (unverified lead).
- **PLAN-LB-129** (shipped #1947, 2026-11-09, runbook lane, `deepseek-v4.1-flash/high`) — see `landings/PLAN-LB-129.md`. Merge commit
  `d1e4b5128`, a squash commit with one parent `be02c096b` (the ledger land #1950, read with git before the leaf prompt named it). One three-layer leaf read it with the lane's claims passed one by one; the orchestrator re-read the thread
  rule, the count and placeholder readers, the refusal arm and the label list. The lane's review history, CI and merge-queue claims
  were not re-read; the `review-gate` re-run agrees with the landing's counted numbers. The message is `complete: false` on
  `total_tokens` alone (out of scope, no defect). No verb or flag was added, so no executor regeneration is owed; a harness sync is.
  **No blocker and no major confirmed.** The PLAN-LB-116 major is closed: a resolved thread is read by its last bot comment, a
  colon-counted section counts its declared findings, and a placeholder is not evidence.
  - **Layer 3, not shown by reading (Watch below):** any counted summary outside a recognised section and the six declared labels now
    refuses the gate for good. The leaf graded it a major but could not show it; the `review-gate` reads of the three newest PRs, all
    live CodeRabbit bodies, parsed without that refusal.
  - **Minors:** the declared count wins even when the row markers say more; a combined placeholder (`TBD later`) reads as a reason; a
    non-Latin reason reads as empty; the marker vocabulary is a lowercase substring; a plan-orchestrator standard was edited though the
    spec excludes it (one word); the captured #1940 body was not used for the gate tests.
  - **Closed by this landing:** the `<picture>`-decorated title Watch (the markup is dropped before the count is read).
- **PLAN-LB-128** (shipped #1946, 2026-11-09, runbook lane, `deepseek-v4.1-flash/high`) — see `landings/PLAN-LB-128.md`. Merge commit
  `af1ad9513`, a squash commit with one parent `b2652750a` (the PLAN-LB-126 ledger land, read with git before the leaf prompt named it).
  One three-layer leaf read it with the lane's ten claims passed one by one; the orchestrator re-read the strip and re-seed code, the
  section scanner and the clean-verdict test, the registry accessors, the data lines, the Done-when tests and the diff surface. The
  lane's review history, CI and merge-queue claims were not re-read; the `review-gate` re-run on the merged head agrees with the
  landing's three numbers (same parser as the lane). The message is `complete: false` on `total_tokens` alone (out of scope, no
  defect). No verb or flag was added, so no executor regeneration is owed; a harness sync is. **No blocker and no major.** The lane
  reports both deliverables met. Both PLAN-LB-127 majors are closed: the strip is saved (`upgrade.py:512-515`) and a free-text Merge
  Risk concern is filed (`github_pr.py:324-381`); the two HIGH Open Defects that staged this plan are retired.
  - **Layer 1 (minor):** the spec's literal section boundary is unworkable on the captured shape; the lane's deviation (strip closed
    comments, bound at heading, `<details>`, `</details>`) is the stricter reading. D2(c) "each fails at base" cannot hold for the
    file-limit control, which is a registered refusal at base too.
  - **Layer 2 (minor):** `retired_kinds_unavailable` is reported in the dict and named by no document or consumer; the second clean
    wording (#1946) is registry data only, with a hand-built control body not labelled CONSTRUCTED. Eight files lie outside the
    declared surface (two skill documents, the participation contract, four contract-test docstrings, `test_bot_registry_markers.py`),
    each forced by a pin or a statement the change made false.
  - **Layer 3 (five minors, Watch below, not staged):** substring clean test, case-sensitive heading, boundary-less occurrence
    subsumption, scalar-typed `concern_section_headings` reads as empty, and the document sentence "never left with no required
    reviewer" overstating the strip.
  - **Residue for PLAN-LB-129 (closed by its landing):** the lane reported that `review-gate` did not count a `<picture>`-decorated
    `Nitpick comments: 1` title; the PLAN-LB-129 count reader drops markup before it reads the count (`landings/PLAN-LB-129.md`).
  - **Watch (owed, operator-run):** the harness sync after the merge.
- **PLAN-LB-126** (shipped #1942, 2026-11-08, runbook lane, `deepseek-v4.1-flash/high`) — see `landings/PLAN-LB-126.md`. Merge commit
  `f1945737a`, a squash commit with one parent `5eb2f9d9d` (the PLAN-LB-116 merge, read with git before the leaf prompt named it). One
  three-layer leaf read it with the lane's 10 claims passed one by one; the orchestrator re-read the major's code and the landing-state
  classification it rests on, the test that hides it, the commit verb's order of effects and the history wording. The lane's review
  history, CI and merge-queue claims were not re-read. The message is `complete: false`, `missing_keys: total_tokens` only (out of
  scope). No verb or flag was added, so no executor regeneration is owed; a harness sync is. **The major is staged as
  PLAN-LB-131 (2026-11-09).** The lane reports 3 of 3 deliverables. D1 is sound: the commit verb records the row only in `6-finalize` through the shared
  ledger core, the refusal names every unrecorded SHA on one line, and the guard is as strict as before.
  - **Layer 3 major (re-read):** the foreign-PR gate takes the foreign checkout's branch when nothing is declared
    (`foreign_pr_gate.py:258-263`). After cleanup that checkout sits on `main`, the landing-state verb keeps only PRs whose head is the
    branch tip, and the tip of `main` is no PR head, so it answers `pushed_no_pr` (`ci_base.py:926-958`, `_github_pr.py:1621-1673`) and
    the gate blocks with "open a PR" for a change that merged. With a declaration the same state is `branch_disagreement` and `error`
    (the lane's recorded residue), so after cleanup the gate never clears. The unit test that covers the arm answers `main: merged`,
    which the real verb cannot give (`test_foreign_pr_gate_gate.py:486-504`).
  - **Minors:** the D2 red proof is a signature `TypeError`, not a semantic red; the commit verb reports an incomplete or silent row
    state when the phase is unknown or the SHA unreadable (fails closed at the next boundary); a refused `--push` carries no `ledger_*`
    field; history wording in `archive-plan.md:37`, `_cmd_lifecycle.py:877-879` and two test docstrings. Watch entry below.

- **PLAN-LB-116** (shipped #1940, 2026-11-08, runbook lane, `deepseek-v4.1-flash/high`) — see `landings/PLAN-LB-116.md`. Merge commit
  `5eb2f9d9d`, a squash commit with one parent `e71329548` (the PLAN-LB-127 merge, read with git before the leaf prompt named it). One
  three-layer leaf read it with the lane's 9 claims passed one by one; the orchestrator re-read the major's code, the two refuted lane
  claims, the required-key tuple and the marker vocabulary. The lane's review history, CI and merge-queue claims were not re-read. The
  message is `complete: false`, `missing_keys: total_tokens`. A new verb was added (`review-gate`): **an executor regeneration is owed**
  in every project that runs the lane, with the harness sync. **The major is staged as PLAN-LB-129 (2026-11-09).** The lane reports 5 of 5
  deliverables. D3 and the Sonar field of D2 (the operator ruling of 2026-11-07) are shipped as specified.
  - **Layer 3 major (re-read):** the resolved-thread check tests only the LAST comment and only when a bot wrote it
    (`runbook_lane.py:2617-2630`), so a thread `[bot opener, lane "fixed in abc", bot "This still applies", lane "done"]` reads handled
    and `merge_allowed` is true with the bot's restated concern open. The spec says the thread's last BOT comment. This is the
    resolve-to-silence shape D1 exists to refuse.
  - **Layer 3, minor (re-read):** a review body that is prose only, a counted summary with no section keyword (`Potential issues
    (2)`) and an `issue_comment` finding parse to zero (`:2516-2521,2778`), so the lane claim "an unrecognised surface stops the gate"
    is refuted for those shapes (the leaf graded it a second major; re-graded, because the required reviewer's own sections are
    covered); the concern-remains vocabulary misses "still persists", "has not been addressed", "not yet addressed"; a disposition
    accepts any non-blank text as evidence (`TBD`, `-`); finding ids are positional; head currency is prose only; the dispositions are
    CLI flags and are not read from the progress file; `_count_section_findings` UNDER-counts a section with no declared count (the
    lane says over-count only), so one disposition clears two nitpicks.
  - **Layer 1, minor (re-graded from the leaf's major):** D2 makes four keys required while the lifecycle producer
    (`phase-6-finalize` emit-landing) has no source for any of them, so every lifecycle landing now reads `complete: false`. The lane
    names it as owed; nothing gates on it.
  - **Surface:** every file outside the declared surface is explained by a deliverable. Doc standard: `# D4 —` and `# D5 —` labels in
    `test_runbook_lane.py` and "writes none of them yet" wording in three files; a bare `runbook_lane review-gate` command in
    `analyze.md` and the landing template.
  - **Collision:** PLAN-LB-127 shared two files with it (the operator accepted the overlap); no conflict is reported by either lane.
  - **Watch (fix chain):** the fourteenth landing in a row with a layer-3 fix owed (after PLAN-LB-127).
- **PLAN-LB-127** (shipped #1941, 2026-11-08, runbook lane, `deepseek-v4.1-flash/high`) — see `landings/PLAN-LB-127.md`. Merge commit
  `e71329548`, a squash commit with one parent `bbe421f15` (the PLAN-LB-125 merge, read with git before the leaf prompt named it). One
  three-layer leaf read it with the lane's 11 claims passed one by one; the orchestrator re-read both majors, the veto data, the
  fixture docstring, the skip-notice control and the previous roster seed at `bbe421f15`. The lane's review history, CI and merge-queue
  claims were not re-read. CodeRabbit never reviewed this PR (107 files against a cap of 100) and the operator accepted the gap in the
  lane. No verb or flag was added, so no executor regeneration is owed. **The two majors are staged as PLAN-LB-128 (2026-11-09).** The lane reports 4
  of 4 deliverables. PLAN-LB-41 D1 and D5 describe the retired bot's code-review packs and comment shape and retire with this merge.
  - **Layer 3 major (re-read), D4:** `migrate_bot_lists` strips the retired name from a roster in memory and returns `noop` when no
    legacy `enabled_bots` key exists (`upgrade.py:446-454`); the command saves only when the state is not `noop` (`:532`). A consumer
    whose `required_bots` is the previous seed `cuioss-review-bot,coderabbit` keeps the name on disk and every merge blocks as
    `unregistered_kind`. This repository is not affected. The migration tests call the pure function and never the save path.
  - **Layer 3 major (re-read), D1:** the live #1931 concern is a free-text statement in the Merge Risk block, a block every summary
    carries, with none of the four section titles; the conjunction (marker, heading, no veto string) drops it
    (`github_pr.py:332-344,552-554`) and the bot resolves `participated_but_empty`. The shipped positive test uses an assembled body
    (`_github_pr_fixtures.py:461-483` says so), the spec's own verify-first clause says D1 closes as not reproducible in that case, and
    the docs claim a straying summary is filed (`coderabbit.md:154-156`). Not shown by reading: whether that concern is also posted
    through a formal review.
  - **Minor:** `No actionable comments were generated` stays an unconditional drop evaluated before the concern check (`:552`); the
    skip-notice control checks nothing D1 changed (`test_comments_stage_filters.py:421-433`) and a marker-bearing draft or label skip
    notice is now filed as a finding; the veto strings have no provenance and miss "Outside diff range comments"; an answer naming only
    the retired kind is saved as zero required reviewers; the D4 sweep missed the PR-Agent AGENTS.md rationale in five places; history
    wording in `coderabbit.md:150,162` and the contract.
  - **D2 is correct:** both size wordings, the cap returns 100 (not the file count) for both, no first-match hazard.
  - **Queue annotation, parked PLAN-LB-41:** D1 and D5 retire; D2 to D4 are untouched.
  - **Incomplete landing:** see the Open Defect for the four missing review-and-Sonar numbers.
  - **Watch (fix chain):** the thirteenth landing in a row with a layer-3 fix owed.
  - **Watch (owed, operator-run):** the harness sync after the merge.
- **PLAN-LB-123** (shipped #1933, 2026-11-07, runbook lane, `deepseek-v4.1-flash/high`) — see `landings/PLAN-LB-123.md`. Merge commit
  `323bc766c`, a squash commit with one parent `5cd8ccd92` (read with git before the leaf prompt named it). One three-layer leaf read
  it with the lane's 8 claims passed one by one; the orchestrator re-read the credit predicate, the B7 text, the manifest routing change
  against the parent and the doc residues. The lane's review history, CI and merge-queue claims were not re-read. The message is
  `complete: false`, `missing_keys: total_tokens`. No verb or flag was added, so no executor regeneration is owed. **No major, so
  nothing is staged.** 5 of 5 deliverables reported. This is the fix plan for the PLAN-LB-117 findings.
  - **Layer 3, minor (re-read):** the hand-back credit counts tasks and does not know which task the return is about
    (`_tasks_query.py:667`), so one non-owed stalled task beside an unrelated valid hand-back reads as the hand-back cause; and the
    credit has no memory across dispatches, so a repeated `running` hand-back on one task is credited each time and B7 no longer stops
    that loop. Neither shape was shown reachable. Carried as the Watch below, staged only on the operator's word.
  - **Layer 3, minor:** the before-snapshot step is stated only in the B7 bullet, while the post-build re-entry says "without the
    peek" (`execution.md:239,272`), so it can be skipped and the next evaluation is refused and recorded `error`.
  - **Layer 2:** D4(d) is met only by the commit message (the test docstring still claims a discrimination it cannot make, `test_unmeasured_rung_owed_hold.py:14-18`);
    the D4(e) premise was false (the hand counts were already named frozensets) and the lane refuted it correctly; `SKILL.md:779`
    does not state the keep-recorded precedence; `phase-5-execute/SKILL.md:1104` and `execution.md:268` overstate or omit the credit
    rule; `_cmd_client_build.py:55-59` still says "the ONE place". These doc residues ride on the next plan that touches those files:
    PLAN-LB-126 touches `execution.md` and `phase-6-finalize/SKILL.md`, so it carries the `execution.md` residues (L2-3, L3-3).
  - **Surface:** the lane's "no surface drift" is false as worded: four touched files are not on the Expected Surface (each explained
    by a deliverable); three listed files were not touched.
- **PLAN-LB-122** (shipped #1931, 2026-11-07, runbook lane, `deepseek-v4.1-flash/high`) — see `landings/PLAN-LB-122.md`. Merge commit
  `bb4c39221`, a squash commit with one parent `8f61ab6cd` (the docs-only merge of PR 1930, read with git before the leaf prompt named
  it). One three-layer leaf read it with the lane's 10 claims passed one by one; the orchestrator re-read the major and the Step 4
  table. The lane's review history, CI and merge-queue claims were not re-read. The message is `complete: false`, `missing_keys:
  total_tokens`. No verb or flag was added, so no executor regeneration is owed. **Reported to the operator and not staged.** 4 of 4
  deliverables reported. This is the fix plan for the PLAN-LB-114 findings.
  - **Layer 3 major (re-read):** the `verify-links` spanning-macro probe matches the label only when the bracket immediately follows
    the mask (`re.match` at `_cmd_verify_links.py:147`), so `link:docs/+v1+/missing.adoc[x]` or `link:https://x/?q=+foo+&r=1[y]`, a
    mask in the MIDDLE of a target, is still in no total, issue or unchecked class: the defect class the plan was written to close, for
    one more form. `ref-asciidoc/SKILL.md:221` overstates the guarantee.
  - **Minor:** the Step 4 `checked`/`confirms` row has no "only when no settled verdict" qualifier (re-read), so a Step 2b `contradicted`
    followed by a layer-1 confirm persists different values depending on how the precedence sentence is read; `corpus set-verdict`
    still overwrites a settled verdict unconditionally (the lane answered CodeRabbit's write-boundary finding as out of scope although
    the spec offered `orchestrator.py` for it); the doc tests never use the polarity vocabulary and pass for a reworded contradiction;
    the class counts in the test are hand-listed against the constraint; the landing template has no polarity column; the symlink
    test is interpreter dependent and `RuntimeError` also swallows `RecursionError`.
  - **Surface:** five files outside the Expected Surface (the lane names two); `uv.lock` is the types-pyyaml pin only and was
    committed as a separate chore on the operator's selection. The spec's Write-Boundary does not cover `uv.lock`.
  - **Answers:** the secure-logging claim is narrowed correctly and the Java leaf now points at the owner.
  - **Queue annotation, parked PLAN-LB-69:** its D1 must be reconciled against the polarity field and the table in `analyze.md` Step 4,
    which this merge changed.
  - **Watch (fix chain):** the tenth landing in a row with a layer-3 fix owed.
  - **Watch (operator-run):** the harness sync after the merge ran 2026-11-07.
- **PLAN-LB-125** (shipped #1939, 2026-11-08, runbook lane, `deepseek-v4.1-flash/high`) — see `landings/PLAN-LB-125.md`. Merge commit
  `bbe421f15`, a squash commit with one parent `19da7ed84` (the PLAN-LB-124 merge, read with git before the leaf prompt named it). One
  three-layer leaf read it with the lane's 10 claims passed one by one; the orchestrator re-read the major's code and the minors it
  grades. The message is `complete: false`, `missing_keys: total_tokens`. No verb or flag was added, so no executor regeneration is owed.
  **Reported to the operator.** The lane reports 5 of 5 deliverables. It absorbs PLAN-LB-75 D1 (the triage exemption) and
  its D2 outline bullet (clause 2 held and shipped); PLAN-LB-75 keeps its `criteria_gate` and drop-reason-producer bullets and D4.
  - **Layer 3 major, removed by the operator's word (2026-11-08), no fix plan:** the JVM method arm misses idiomatic Kotlin tests: a
    backticked name or an expression body gets no identity, its `@Disabled` goes to the next candidate, and a second `@Disabled` in the
    class is accepted by the first acceptance (`_review_support_integrity.py:126`, `:1083-1110`, `review_support.py:352-357`). The
    Java shapes of the Done-when are fixed. The Kotlin gap is accepted as it stands and is no longer an Open Defect.
  - **Minors:** `inner` and one-line annotated class headers (L3-2); an unparsed header attributes its marker to the NEXT method (L3-3);
    `@DisabledOnOs` and the like match `@Disabled` by substring (L3-4, recorded in the spec and carried by no deliverable); a column-0
    `//` pops the class stack (L3-5); the retired-key re-raise has no test (L2-1); a fence nested in a fence drops later deliverable
    headings (L3-7); a marker quoted in a list-item fence reads as the bot's claim (L3-8); history wording in `markdown_fence.py`,
    `_plan_parsing.py` and `github_ops.py`.
  - **Watch (fix chain):** the twelfth landing in a row with a layer-3 fix owed.
  - **Watch (owed, operator-run):** the harness sync after the merge.
- **PLAN-LB-124** (shipped #1938, 2026-11-08, runbook lane, `deepseek-v4.1-flash/high`) — see `landings/PLAN-LB-124.md`. Merge commit
  `19da7ed84`, a squash commit with one parent `3839835cc` (the PLAN-LB-115 merge). One three-layer leaf read it with the lane's 11
  claims passed one by one; the orchestrator re-read both majors' code and the minors it grades. The message is `complete: false`,
  `missing_keys: total_tokens`. **The major is staged as PLAN-LB-130 (2026-11-09).** The lane reports 8 of 8 deliverables (above the guard on the
  operator's word); none of the six shared build files was edited. The executor template changed (D2), so an executor regeneration is
  owed.
  - **Layer 3 major (L3-1):** moving the scope check first reads the tokens after the canonical as scope for every tool. The npm
    discoverer emits `run test`, `run lint`, `run build`, which read as canonical `run` with scope `(test)`, so a whole-tree change is
    refuted (`build_scope_narrow`) where it used to be an inability that passed; the same flip is reported for the Maven `clean install`
    and the Gradle multi-task canonicals. It falsely blocks the push and freshness gate for npm, Gradle and Maven-chain consumers
    (`_freshness_crosscheck.py:719-731,805-806,829-833`). The spec premise has no control for a multi-token goal payload (layer 1).
  - **Second leaf major, re-graded to minor (L3-2):** a `-Dtest` run with `failIfNoSpecifiedTests=false` whose log carries `No tests to
    run.` is now `success` (`_maven_execute.py:593-600`); it fails open only if Surefire prints that line for a missed selector, which
    only a run shows.
  - **Minors:** `command_args` drops `--working-dir` and `--project-dir` (L3-3); the remedy hint misfires twice (L3-4); the report
    credit counts skipped tests and has a 1 s start slack (L3-5); the resolve error misstates an unreadable-POM member and the gate record
    names it only in a document (L3-7); the exit-0 Failsafe miss is undetected when any unit test ran (L3-8); a whitespace-padded fact
    key is checked stripped and persisted raw (L3-9); history wording in four places; the branch 4 text contradicts itself.
  - **Watch (fix chain):** the eleventh landing in a row with a layer-3 fix owed.
  - **Watch (owed, operator-run):** the harness sync, the executor regeneration in every project, the daemon reconcile so the routed child
    runs D3 and D6.
- **PLAN-LB-115** (shipped #1932, 2026-11-08, runbook lane, `deepseek-v4.1-flash/high`) — see `landings/PLAN-LB-115.md`. Merge commit
  `3839835cc`, a squash commit with one parent `420415c7c` (the Dependabot mypy merge, PR 1926). One three-layer leaf read it with the
  lane's 12 claims passed one by one; the orchestrator re-read the points the report grades. The message (the second one; the first was
  the mid-flight observation of 2026-11-07) is `complete: false`, `missing_keys: total_tokens`. **No blocker and no major.** The lane
  reports 4 of 4 deliverables; self-review `budget-exhausted`.
  - **Minors:** the carry predicate is evaluated at submit time, so a job still queued past the 300 s hand-back and started after the
    plan record moved back is refused as itself (fails closed); a renamed test cannot tell per-block from last-value reading and the
    stale-executor test models the refusal on the argv only; four deliverable and past-state labels remain in touched modules; the
    carried-tree refusal has no JSON route, so the "TOON and JSON" wording in the spec and the PR is moot.
  - **`uv.lock`:** the squash carries the mypy 2.4.1 relock that the Dependabot merge before it left stale (re-read with git). Whether
    the earlier stale `types-pyyaml` line is still stale was not re-checked here.
  - **Watch (owed, operator-run):** the harness sync, the executor regeneration in every project, a live routed check in the move-back
    window, the daemon reconcile.
- **PLAN-LB-121** (shipped #1929, 2026-11-07, runbook lane, `deepseek-v4.1-flash/high`) — see `landings/PLAN-LB-121.md`. Merge commit
  `74ddc39a8`, a squash commit with one parent `47d4a5b70` (the ledger land of PR 1928, read with git before the leaf prompt named it).
  One three-layer leaf read it with the lane's 12 claims passed one by one; the orchestrator re-read the two majors' code and the
  gate text. The lane's review history, CI and merge-queue claims were not re-read. The message is `complete: false`, `missing_keys:
  total_tokens`. No verb or flag was added, so no executor regeneration is owed. **Reported to the operator and not staged.** The lane
  reports 3 of 3 deliverables; no shared build file was edited.
  - **Layer 3 majors:** (1) the new zero-test guard turns a legitimate green into a stop: a module with only test helpers, or a project
    whose `.mvn/maven.config` carries `-q`, prints no test summary, so a leading `test` run becomes `indeterminate`
    (`_maven_execute.py:430-445`), and the pre-push gate says `indeterminate` means STOP the step (`pre-push-quality-gate.md:493,516`)
    with no route for the per-task gate; (2) the standalone POM the root does not build still gets `-pl` canonicals, which Maven
    rejects outside the reactor (from knowledge), and the new test pins it (`test_discover_modules.py` about 776).
  - **Layer 1:** the fail-closed clause for an unreadable POM is not met (it parses as a jar with no modules, the gate passes
    un-gated with a warning, `_maven_cmd_discover.py:636-648`, re-read). Minor: the control rewrite is not labelled a correction; an
    exit-0 Failsafe miss under `verify` is not caught and not in the recorded limit.
  - **Answers PLAN-LB-120 L3-2** for runs the guard sees (a guarded zero-test run writes an `unknown` row, which cannot certify);
    PLAN-LB-120 L3-1 is unchanged. The guard reaches a routed build only if the daemon child runs post-merge code: a daemon
    reconcile is owed.
  - **Queue annotation, PLAN-LB-115 (running):** two new Maven `indeterminate` reasons (`test_run_executed_nothing`,
    `test_log_unreadable`) travel the routed legs its D4 decides; D4 should pin them beside the selector reason. Its factory
    citations are unchanged; any citation into `_maven_execute.py` moved (190 to 499 lines). The spec is not edited while it runs.
  - **Watch (fix chain):** the ninth landing in a row with a layer-3 fix owed.
  - **Watch (owed, operator-run):** the harness sync after PLAN-LB-121, the daemon reconcile. `uv.lock` is stale against
    `pyproject.toml` on main since the dependency merge `ddb893c96` (types-pyyaml); every worktree build dirties it.

- **PLAN-LB-108, PLAN-LB-119 and PLAN-LB-120** (shipped #1922, #1925 and #1923, 2026-11-06 and 2026-11-07, runbook lane,
  `deepseek-v4.1-flash/high`) — see `landings/PLAN-LB-108.md`, `landings/PLAN-LB-119.md` and `landings/PLAN-LB-120.md`. Merge commits
  `9bd6a39d2` (parent `a8840acf1`), `b4430a0a6` (parent `9bd6a39d2`) and `f84eb0e36` (parent `b4430a0a6`), each a squash commit with one
  parent, read with git before the leaf prompts named them. Three read-only leaves read them in parallel with 14, 10 and 12 claims
  passed one by one; the orchestrator re-read the points marked in each report. The lanes' review history, CI and merge-queue claims
  were not re-read. All three messages are `complete: false`, `missing_keys: total_tokens` (the known gap, out of scope). **Reported to
  the operator and not staged.**
  - **PLAN-LB-108 (no major):** layer 1: the D5 Done-when ("no doc or comment describes the per-plan or slot-only model as current") is
    not met though the lane graded it met: the `build_queue.py` module docstring still describes `acquire` as plan-id idempotent
    (`:46-62`), `doc/concepts/parallelism-and-locking.adoc:25` still says a build takes exactly one limiter path, `_build_result.py:166`
    still says the hand-back status is always `running` (all three re-read). Layer 3, all minor: no timer, so a queued job whose
    in-process holder released waits for an unrelated event (`marshalld.py:526-529,672`, re-read); an older client meets `queued` and
    reports `indeterminate` with the protocol version unchanged; an acquire failure on a plan-less build is a bare `RuntimeError`; the
    1800 s directory wait exceeds a 600 s shell ceiling; a stuck waiter or a reused holder pid has no recovery short of `directory
    clear --force`. The suite-wide no-op of the directory lock hides the wiring from every `cmd_run` test. The surface is about fifteen
    files wider than the lane says. `build_queue.py` gained parser arguments: **an executor regeneration is owed**, with the harness sync
    and the daemon reconcile.
  - **PLAN-LB-119 (one major):** layer 3 (re-read): a filter acceptance is still silent for JVM test files. The identity falls back to
    the class (`_review_support_integrity.py:968`), the markers are a set per identity, so a second `@Disabled` in an accepted class
    raises no row and would be accepted if it did (`review_support.py:319-328`). Minor: the placement still falls back to the mutable
    `commit` (`github_ops.py:732-733`, re-read); a quoted marker or one after an unterminated fence reads as "no marker" while the
    producer's admission and re-review gates still substring-match; the validated-head refusal now applies to every step's close; the
    move proof keys on name plus assertion-line text; the section splitter is not fence-aware (fails closed). D7 is 6 of 7 as the lane
    says, and its two unmet items are test-strength gaps only. `review-rubric.md:42` does not name `criterion_unparsed`.
  - **PLAN-LB-120 (two major, one major lead):** layer 3 (re-read for the first): `_row_refusal` checks the canonical BEFORE the scope
    (`_freshness_crosscheck.py:743-755`), so a Maven `test -pl X -am` row is filed as an inability and passes a whole-tree change; the
    lane's "outside the vocabulary" is the wrong cause, because scope alone refutes the row. A whole-tree `verify --timeout 900` or
    `verify --format json` row (the documented shape) is now unreadable and gives `stale` with a generic remedy that can loop. The
    lead: `ROW_TESTS_EXECUTED_ZERO` is also checked after the canonical, so a green zero-test Maven `test` row is never refuted; it
    answers PLAN-LB-121 D1's open question for this gate. Minor: the fallback refusal does not name `loop-back close --waive-refire`;
    the discovery probe may run on every merge under the mutex (not re-read); `record-merge` accepts any key and the facts are written
    only if the agent follows prose. The ten round-2 items the lane left are real, nine of them documentation.
  - **Queue annotation, PLAN-LB-115 and PLAN-LB-116:** their sequencing behind PLAN-LB-108 is satisfied. Both cite line numbers in
    `_build_execute_factory.py`, the routing tests and `runbook-lane/SKILL.md` that the PLAN-LB-108 merge moved; PLAN-LB-116 also
    shares `test_runbook_lane.py` with the PLAN-LB-119 merge. Both are re-grounded in the cleanup pass of this drain.
  - **Queue annotation, parked PLAN-LB-75 and PLAN-LB-46:** the PLAN-LB-119 merge shifted the lines they cite (`review_support.py`
    by about 14, `_criteria_snapshot.py` by about 40) and added a `cuioss-review-bot` comment and three participation-site records
    that PLAN-LB-46 D7 must also remove. Re-ground both before any un-parking. The PLAN-LB-119 L3-1 finding sits on PLAN-LB-75 D1's
    files and should be reconciled with it in one plan.
  - **Watch (fix chain):** the sixth to eighth landings in a row (after PLAN-LB-114, 117, 118, 107, 110) with a layer-3 fix owed; only
    PLAN-LB-108 owes none on the focus rule.
  - **Watch (answered):** PLAN-LB-120's Maven build-row interaction with PLAN-LB-110 resolves to the first and third findings above.
  - **Watch (owed, operator-run):** the harness sync after the three merges, the executor regeneration for `build_queue.py`, and the
    daemon reconcile with the post-merge live check (two builds for one worktree, the second reporting `queued`).

- **PLAN-LB-110** (shipped #1921, 2026-11-06, runbook lane, `deepseek-v4.1-flash/high`) — see `landings/PLAN-LB-110.md`. Merge commit
  `9c8eb94c2`, a squash commit with one parent `1d2b559fd` (read with git before the leaf prompt named it). One three-layer leaf read it
  with the lane's 18 claims passed one by one; its first run died on a weekly rate limit and was resumed from its saved work. The
  orchestrator re-read the majors; the leaf's line numbers for `_maven_execute.py` were wrong (the file has 190 lines), the substance
  holds. The lane's review history, CI and merge-queue claims were not re-read. The message is `complete: false`, `missing_keys:
  total_tokens`. No verb or flag was added, so no executor regeneration is owed. **Reported to the operator and not staged.**
  - **Layer 1 major (L1-4, re-read):** the diff changes the shared routed-result mapping for every tool: a routed child verdict that is
    not success or error is re-rendered as itself (timeout, killed, indeterminate) instead of `build_failed`, and an indeterminate
    result carries the child's own message (`_build_execute_factory.py:786-799, 943-963`). The spec limited shared changes to the one
    reason value, and none is needed for D3. The gate reaction to a changed timeout or killed result was not read.
  - **Layer 3 majors:** (1) the root `pom` gets the `module-tests` and `test-compile` canonicals when ANY discovered module has tests,
    not when the root builds one, so a root that does not list a tested subproject resolves to `mvn test` that runs zero tests and
    succeeds (`_maven_cmd_discover.py:269-307`); whether the pre-push gate refuses a green with zero executed tests was not read. (2)
    The selector-miss relabel drops a real failure whose category is not `test_failure` or `compilation_error` (`_maven_execute.py`,
    about `:100-110`). (3) Collision: the factory and routing-test hunks sit on the running PLAN-LB-108's routing surface and the held
    PLAN-LB-115's routed fault mapping.
  - **D2 premise refuted, lane right:** a consumer does not need `architecture discover`; the resolver crawls the live worktree. The
    pre-push gate text at line 419 still says it does, and four branches still say "pytest".
  - **Answers a Watch:** Maven's `test` goal is outside the freshness coverage vocabulary, so a root `test` row earns no test credit
    (`_build_examined.py`, leaf). This is the PLAN-LB-120 D2 hypothesis for the `test` goal; `package` was not read.
  - **Minor:** the `+` grammar sentence is wrong for the method form; the gate test never calls `resolve-test-scope`; a renamed
    control lost an assertion without a docstring; a `-Dtest` exit-0 run with an unreadable log keeps `success`; the reason names the
    selector only from the command line.
  - **Watch (fix chain):** the fifth landing in a row (PLAN-LB-114, 117, 118, 107, 110) with a layer-3 fix owed.
  - **Queue annotation, PLAN-LB-115 (held) and PLAN-LB-108 (running):** re-read the routed-result hunks above at their outlines.
  - **Queue annotation, PLAN-LB-120 D2:** its Maven build-row interaction with PLAN-LB-110 is now read: the new root `test` row is an
    inability at the freshness check.
  - **Watch (owed, operator-run):** harness sync after PLAN-LB-110.
  - **Specced on the operator word, NOT staged (decisions 13, 14 and 17):** the operator said "do not stage but spec the plan" and asked
    for the other follow-ups to be specced or aggregated. Four spec edits, no queue row:
    - `plans/PLAN-LB-121-maven-consumer-gate-truth-fixes.md` (WS-02): the Maven half of the PLAN-LB-110 findings. D1 the reactor root's
      test canonicals follow what the root builds, and a zero-test run is not a success (lead); D2 a selector miss keeps every real
      failure and names the pattern; D3 guide texts and tests (separable). No shared build file.
    - `plans/PLAN-LB-115-...md` (held, amended): a fourth deliverable takes the shared routed-result hunks of PLAN-LB-110 (L1-4,
      L3-6), because they sit on the same mapping as its D2 and on PLAN-LB-108's routing file. It still runs after PLAN-LB-108.
    - `plans/PLAN-LB-122-landing-analysis-and-link-checker-gaps.md` (WS-03): the PLAN-LB-114 findings (decision 13). D1 a total
      verdict mapping in Step 4; D2 `verify-links` counts every link form its masks hide; D3 the secure-logging owner; D4 edges and
      guide texts (separable).
    - `plans/PLAN-LB-123-execute-handback-and-manifest-gaps.md` (WS-01): the PLAN-LB-117 findings (decision 14). D1 the delta
      sequence; D2 the manifest records the decided command; D3 the hand-back lead, settled first; D4 and D5 separable.
    - Not specced: decision 11 (the quality-report candidate blockers), which needs a read of the owning merged code first.
    - **Gate consequence of not staging:** `corpus cross-check` reads a spec with no queue row as `indeterminate (row_not_joined)`, so
      PLAN-LB-121, 122 and 123 cannot be admitted by the gate until each has a row. The overlap rows are readable: PLAN-LB-121 and 122
      share no file with in-flight work; PLAN-LB-123 shares one over-declared test directory file with the running PLAN-LB-120
      (`test_freshness_notation_crosscheck.py`), below the overlap-prompt threshold.

- **PLAN-LB-107** (shipped #1920, 2026-11-06, runbook lane, `deepseek-v4.1-flash/high`) — see `landings/PLAN-LB-107.md`. Merge commit
  `1d2b559fd`, a squash commit with one parent `75b5780d0` (read with git before the leaf prompt named it). One three-layer leaf read
  it with the lane's 15 claims passed one by one; the orchestrator re-read the majors at their lines. The lane's review history, CI and
  merge-queue claims were not re-read. The message is `complete: false`, `missing_keys: total_tokens` (the standing recurrence).
  No verb or flag was added, so no executor regeneration is owed. All five deliverables trace to code and to tests that can fail; the
  review gate finding is in D2 and D4. **Reported to the operator and not staged.**
  - **Layer 3 major (L3-1, with layer-1 L1-2):** the gate reads head-dependence through `_derive_head_dependence`, which answers
    `(False, None)`, "resolved, undeclared", for a step missing from the discovered population (`_cmd_mark_step.py:234-240`), so a
    stale record for a head-dependent step that discovery cannot see is listed under `unconsulted_stamps` and the merge dispatches
    (`pre_merge_gate.py:445-451`). The spec ordered that reader and also said an underivable declaration never widens. How often
    discovery misses in a real finalize run is not read.
  - **Layer 1 major lead (L1-1):** D4 makes any unknown flag after the canonical command an unreadable row, and the module treats
    an inability as a pass, so a narrow row with a trailing executor flag (`--format`, `--timeout`) stops refuting a whole-tree change
    (`_freshness_crosscheck.py:634-638, 950-960`). The push-gate consumer and the share of real rows with such a flag were not read.
  - **Minor:** the abbreviated-SHA waiver test cannot detect a lost full-SHA check; an inverted control comments "fail-closed" for an
    inability; the override-label import fault is swallowed; unconsulted stamps and fallbacks are never persisted; new reads are not
    bounded by the verb timeout while the merge mutex is held; plan ids and history wording in current-state text; the claim that the
    offending set equals the dispatcher's re-fire set is false in two cases that predate the plan. Lane's claim of `mutation-after`
    for D1(a) and D2(a) is a different evidence from the spec's "red at HEAD"; by reading both would be red at the parent.
  - **Watch (fix chain):** the fourth landing in a row (PLAN-LB-114, 117, 118, 107) with a layer-3 fix owed; in two of them one spec
    rule makes a neighbouring rule in the same spec unreachable.
  - **Queue annotation, parked PLAN-LB-46 and PLAN-LB-75:** both declare paths on this merge's surface (`branch-cleanup.md`,
    `manage-status/SKILL.md`, `test/plan-marshall/phase-6-finalize/`); re-ground before either is un-parked.
  - **Watch (owed, operator-run):** harness sync after PLAN-LB-107.
  - **Staged on the operator word: PLAN-LB-120** (`plans/PLAN-LB-120-merge-and-push-gate-truth-fixes.md`, WS-01, runbook lane), the
    fix plan for the PLAN-LB-107 findings (decision 16). The operator said "add to the existing fix plan or create a new one"; it is a
    new plan because PLAN-LB-119 is already seven deliverables on the review gate and this is a different surface. Four deliverables:
    D1 the merge gate separates a step that declares no head-dependence from a step it could not find (blocking), and persists the
    unconsulted stamps and fallbacks; D2 the push gate does not turn an unreadable build row into a pass, after settling the consumer
    of `UNDETERMINED` and the real row shape (blocking lead); D3 tests, bounds and fault reports (separable); D4 the documents
    (separable, split first). The gate reads it as declarative, determinate, 0 blocking candidates, 0 gate overlap, no overlap prompt.
    Not read: the pairwise overlap with PLAN-LB-119 if both are selected in one round.

- **PLAN-LB-118** (shipped #1919, 2026-11-06, runbook lane, `deepseek-v4.1-flash/high`) — see `landings/PLAN-LB-118.md`. Merge
  commit `75b5780d0`, a squash commit with one parent `c394a95fb` (read with git before the leaf prompt named it). It is the fix plan for
  the PLAN-LB-105 findings. One three-layer leaf read it, with the lane's 16 claims passed one by one; the orchestrator re-read the
  majors at their lines. The lane's review history, CI and merge-queue claims were not re-read. The message is `complete: false`,
  `missing_keys: total_tokens` (the standing recurrence; nothing staged). No verb or flag was added, so no executor regeneration is owed.
  **The fix plan carries layer-3 majors of its own**; all of it is reported to the operator and none of it is staged.
  - **Layer 3: three majors, one major lead, minor.** (1) A bare-name identity in a NEW file absorbs a MODIFIED file's loss: the
    deleted `test_parse` with two assertions and an unrelated new `test_parse` with two `assert True` give no row
    (`_review_support_integrity.py:648-666`); the root is the spec's D1 wording (a moved test is not a loss, with a path-independent
    name). (2) A filter acceptance covers a later skip of the same kind in the same file, because the match is a marker superset
    (`review_support.py:313-320`); needs an earlier acceptance on that path. (3) The accepted-set key omits `markers`, so a second
    filter acceptance on a path is dropped and the row is raised at every head (`_criteria_snapshot.py:361-366, 421-437`); fail-closed;
    (2) and (3) are one defect. (4) Lead: fenced lines under a criterion are skipped and appear nowhere, so an edit in a fenced example
    is not drift (`_criteria_snapshot.py:884-891`); the base comparison and the drift consumer were not read. Minor: the set-total row
    goes to the largest raw drop, one path-level key serves three row kinds, an errored `--is-ancestor` reads as "not an ancestor", and
    the absent-patterns read a missing revision as a missing file.
  - **Layer 1: one major lead.** The close marks the step done at the closing head and records the rows of the validated head; the spec
    said "refused or re-validated", and nothing re-validates (`_cmd_loop_back.py:648-665, 691-694`). Whether a post-review removal then
    merges unseen turns on the re-fire barrier, not read. The D4 guard accepts any clean HEAD ahead of base, not the plan's branch
    (carried minor; the leaf said major).
  - **Layer 2: the lane's closing sentence is refuted.** It says none of its residue reintroduces a lost-assertion pass, a permanently
    blocking accepted row or a test that cannot fail; items (1) to (3) above are the first two. Its residue item (c) is wrong
    (`assertions_removed` is the lost count in both branches), and its item (e) is a real pass.
  - **Watch (the fix chain):** a third fix plan in a row ships with new layer-3 majors (PLAN-LB-114, 117 and 118). The cause the three
    share: a rule is stated and then keyed on something weaker than it names. A fix plan for these is the operator's call.
  - **Queue annotation, parked PLAN-LB-75:** edits `review_support.py` and `_criteria_snapshot.py`; re-ground it against this plan's
    line moves before it is un-parked.
  - **Watch (owed, operator-run):** harness sync after PLAN-LB-118.
  - **Staged on the operator word: PLAN-LB-119** (`plans/PLAN-LB-119-review-gate-truth-fixes.md`, WS-03, runbook lane). It folds the
    fix plans for the PLAN-LB-118 findings (decision 15) and the PLAN-LB-106 findings (decision 12), scope answered by the operator:
    the review-gate pair. Seven deliverables: D1 the merge-gate placement fail-open and the marker-plus-limit-block lead; D2 a loss
    per identity with a content-proven move; D3 an acceptance key that names what it covers; D4 a close at an unvalidated head; D5 the
    evidence root and git calls; D6 the parser fence and the current-state texts; D7 the review-bot evidence minors. It exceeds the
    six-deliverable guard on the operator word: D1 first, D2 and D3 together, D5 to D7 split off in that order. Not folded: the fix
    plans for PLAN-LB-114 and PLAN-LB-117 (decisions 13 and 14, unrelated surfaces) and any fix from the running PLAN-LB-107, 108 and
    110. The gate reads it as declarative (26 entries, none unresolved), determinate, 0 blocking candidates, 2 files shared with the
    running PLAN-LB-108, so an overlap prompt is due at emit.

- **PLAN-LB-114 and PLAN-LB-117** (shipped #1915 and #1918, 2026-11-06, runbook lane, `deepseek-v4.1-flash/high`) — see
  `landings/PLAN-LB-114.md` and `landings/PLAN-LB-117.md`. Merge commits `3404d904c` and `c394a95fb`, both squash commits with one parent
  (read with git before the leaf prompts named them). Each was read by one three-layer leaf and the orchestrator re-read the majors at
  their lines; the lanes' review history, CI and merge-queue claims were not re-read. Both messages are `complete: false`, `missing_keys:
  total_tokens` (the standing recurrence; measurement out of scope, nothing staged). **Both fix plans carry new layer-3 majors of their
  own**; all of it is reported to the operator and none of it is staged.
  - **PLAN-LB-114 (the fix plan for the PLAN-LB-111 and PLAN-LB-113 findings): one layer-1 major, two layer-3 majors, minor.** Layer 1:
    the Step 4 routing table maps `checked` to `contradicted` by the words "found it wrong", but a leaf finding has no polarity, so a
    finding that confirms a premise is mapped wrong or not at all, and a wrong `contradicted` on a staged claim would block that spec's
    admission (`analyze.md:184-187`); the bullet contradicts itself on `corroborated` (`:182`, `:189`), and the never-downgrade rule
    protects only `corroborated`. Layer 3, `verify-links`: a mask that begins inside a live `link:` target (`link:++url++[x]`) erases
    the macro and counts nothing (`_cmd_verify_links.py:105`), so an unexamined form is reported nowhere; the masks also hide `xref:`
    and `<<anchor>>`, which are never counted, a coverage regression for `++` and `pass:[` and a gap the spec's D2c scoped in. Minor:
    the owning `secure-logging.md` still states the broad JSON claim the Java leaf now narrows, the xref path still joins an absolute
    target, a symlink loop can abort a run on 3.12 (not shown by reading), an unreadable-only run reports zero counts with
    `status: failure`, and several test gaps. The D1 clauses, D2a, D2b, D2c (naming), D2e and the D3 text trace to code and to tests that
    are red at the parent.
  - **PLAN-LB-117 (the fix plan for the PLAN-LB-109 findings): two layer-3 majors, one major lead, minor.** (1) The B7 text gives the
    delta no workable source: both done counts are read "from the call below", which takes the delta as input; the first dispatch has
    no previous snapshot; the code is fine (a plain `loop-exit-guard` call reports `done_count`) and the sequence is what is missing
    (`execution.md:239`, `:247-254`). (2) The manifest records the first orchestrator-tier module-tests command, not the command the
    deferral was decided on, so a re-compose is not idempotent for a task listing an unmeasured and a measured command
    (`manage-execution-manifest.py:1343-1362`, `:1517-1551`). (3) Lead, precondition unsettled: the predicate now decides before the
    hand-back and subtracts only owed tasks, so a `running` or Step 11b/11c hand-back whose task is not held `verification_owed` can
    be classified `error` with delta 0 and over 50,000 tokens, which the prior order prevented (`_tasks_query.py:613-631`).
    Minor: a negative delta is read as progress, the reason string names a hand-back that was not valid, `_bounded_tier_fields` marks a
    default stamp measured, the D3 leaf-side test exercises `finalize-step` and not the leaf's choice to pass the flag (the leaf graded
    it major; carried minor, the Done-when is met), and four documentation lines still drift. No verb or flag was added, so no
    executor regeneration is owed.
  - **Open Defect (my prompt):** the PLAN-LB-117 leaf wrote that the lane listed `test_a_handback_alone_stays_the_handback_cause` as
    red at base; the lane called it a control. The wording came from my prompt compressing three tests into one "red at base" clause.
    Dropped from the report. A leaf prompt carries a landing narrative's claims one by one, never merged.
  - **Watch (L3-3 of PLAN-LB-117):** settle first at any fix plan's outline whether a `running` or Step 11b/11c hand-back's task is
    `in_progress` without `verification_owed`. If it is, the PLAN-LB-117 order produces a false `error` on a prescribed yield.
  - **Watch (the fix chain):** two fix plans in a row each shipped with new majors; a fix plan for a fix plan is a candidate, and the
    operator's word decides whether and how many to stage.
  - **Queue annotation, PLAN-LB-69 (parked):** edits the same `analyze.md` Step 4 and the template; reconcile its D1 against the
    leaf, the single report write and the routing table as PLAN-LB-114 left them, including L1-1.
  - **Queue annotation, PLAN-LB-110:** its sequencing behind PLAN-LB-117 is satisfied; it shares `execute-task/SKILL.md` with the
    shipped plan, whose merged text is in `main`.
  - **Watch (owed, operator-run):** harness sync after PLAN-LB-117 (the spec's Dependencies section).

- **PLAN-LB-111 and PLAN-LB-113** (shipped #1908 and #1909, 2026-11-05, runbook lane, `deepseek-v4.1-flash/high`) — see
  `landings/PLAN-LB-111.md` and `landings/PLAN-LB-113.md`. **PLAN-LB-111 is the first landing read under the three-layer
  analysis it shipped** (applied from the source tree; the installed cache 0.1.2051 predates it, so the contract is not yet
  active in a stock session). Every claim the two landings made about the diff holds: file sets, merge commits, review history
  and the disclosed rule breaks. Both are `complete: false` on `total_tokens` (the standing runbook-lane recurrence). No
  collision: LB-111 and LB-113 touched disjoint files, and LB-113 did not touch the one file the gate showed shared with LB-105.
  - **PLAN-LB-111 layer 3 (one major, six minor), reported to the operator, not staged.** The template's layer-1 and layer-2
    summary and verdict slots offer only `{clean | findings}` while their rows allow `not_shown_by_reading` (major: the template
    forces the "clean" that Step 4's limit forbids); Step 4 writes the report twice (the analysis block, then item 1); the
    corpus-verdict mapping from `checked` / `not_shown_by_reading` is underspecified; the fixed Dispatch line is false on the
    inline fall-back; the cross-repo prompt field is undeclared; nothing forbids the leaf from fetching third-party text itself
    (observed in this firing); `conformance[N]` versus `[M]`. **START HERE does not show a layer-3 defect** (the spec's D3
    premise; the lane reported it as a gap). Parked PLAN-LB-69 shares Step 4 and the template: reconcile its D1 against this leaf
    and return shape at its re-grounding.
  - **PLAN-LB-113 layer 3 (no blocker, no major, eleven findings), reported to the operator, not staged.** `verify-links`:
    a site-root-relative `link:` target is reported broken; `link:#{attr}` is classed an internal anchor and reported broken;
    links inside backticks and the `++…++` / `pass:[]` forms are neither verified nor named in `unchecked_link_classes`
    (the deliverable's own goal); a bad `.adoc` fragment target aborts a multi-file run; a nested listing block closes early.
    Secure logging: the Java `neutralise` substitutes `?` against the owning "prefer escaping" rule, "structured JSON escapes all
    three" overclaims, the owning rule omits U+2028/U+2029, and two skills repeat text across homes (spec-induced). Grouping if the
    operator asks for a fix: one `verify-links` correctness plan and one secure-logging text plan.
  - **Open Defect (landing facts):** `rb-lb-111-three-layer-landing-analysis-001.md` and `rb-lb-113-domain-content-gaps-001.md`
    are `complete: false`, `missing_keys: total_tokens` (recurrence of the PLAN-LB-49 and PLAN-LB-73 entry). Measurement is out of
    scope under the focus rule, so nothing is staged.
  - **Watch (declared surface):** `marketplace/targets/cuioss_review_bot/target.py` `MAX_DOMAIN_RULES` is a guard the declared
    surface did not know about. Any plan that adds review rules to the java code-review domain must declare it and its pinned test
    constant (PLAN-LB-113 raised it 15 → 25 for 22 harvested rules).
  - **Watch (spec premise):** PLAN-LB-113's D3 and D5 Done-whens asked for a rule restated in two homes against the spec's own "state
    once" constraint. A spec that asks for a restatement should say why; the duplication is on the spec, not the lane.
  - **Fix plan staged 2026-11-05 on the operator's word: PLAN-LB-114** (WS-03, runbook lane, three deliverables on three disjoint
    surfaces). D1 the landing template and Step 4 (the major: three-value slots at layers 1 and 2, one report write, a verdict mapping,
    the Dispatch line, the conformance shape, the cross-repo field and the leaf's no-fetch rule); D2 the `verify-links` edges (absolute
    targets, `link:#{attr}`, masked links named as unchecked, an unreadable fragment target, nested block length, percent-decoded
    anchors); D3 the secure-logging text (escaping example, JSON statement, one code home, U+2028/U+2029, one owner, the javadoc ordering
    scope, the release qualifier, an anchored pointer test). Declarative, 16 entries, 0 unresolved; no overlap with the four running
    plans. Queued behind them: all four slots were full when it was staged. Not carried: START HERE showing a layer-3 verdict (needs
    the queue surface and `landing-check`; a Watch) and the reader-variant vehicle for the leaf (a plan-level decision).
  - **Started by the operator 2026-11-05 (rows `running`):** PLAN-LB-106, PLAN-LB-105 and PLAN-LB-109, with PLAN-LB-112 that makes four of
    four slots.

- **PLAN-LB-112** (shipped #1910, 2026-11-05, runbook lane, `deepseek-v4.1-flash/high`) — see `landings/PLAN-LB-112.md`. Merge commit
  `7d4182f46`. D1 verdict **reproduced** (fixture-level: the build server was down for the whole run, so no routed run existed). D3 and
  D4 shipped as specified; D1 and D2 shipped modified (the carry candidate needed `_build_cli.py` and `resolve_project_dir.py`, which the
  spec marked untouched). Every claim the message made about the diff holds except two: the lane's drift list omits
  `_build_server_protocol.py` (201 lines, explained by D3), and its "met" for D2's moved-back Done-when is read from several separate
  tests, not one routed run. The merge brought no collision with the running plans.
  - **Layer 3 (no blocker, one major not shown by reading, six minor), reported to the operator, not staged.** The carry is appended to
    every routed build with a real `--plan-id`, so a project whose executor predates the change has every routed plan build refused as
    `invalid_invocation` until it is regenerated, with no in-process fallback (the lane discloses the regeneration as owed). Smaller:
    the routed result carries the child's text as `reason` and drops `message`; the carried-tree refusal's documented diagnostic fields
    are dropped by the formatter whitelist; TOON keys are read last-wins across the log; exit -1 relabels a pre-tool fault; an
    unreachable build queue in a child raises past the classifier (not shown); plan-id-keyed side effects run in the child's worktree
    cwd (not shown). Two tests are weaker than their claims (a log shape no producer emits; a one-spelling test that compares an
    imported constant with itself). Two comments state transitional wording against the documentation standard.
  - **Open Defect (landing facts):** `rb-lb-112-routed-build-worktree-fault-truth-001.md` is `complete: false`, `missing_keys:
    total_tokens` (the standing runbook-lane recurrence; measurement out of scope, nothing staged).
  - **Watch (owed, operator-run):** regenerate the executor in every project before a routed plan build can use the carry, and a live
    routed check in the move-back window. Retire when both are confirmed.
  - **Queue annotation, PLAN-LB-108:** this landing moved the lines of `_route_to_daemon` and the routing tests that LB-108 declares;
    re-read its function and line references at its outline. The sequencing the LB-112 spec asked for (LB-112 first) is now satisfied.
  - **Fix plan staged 2026-11-05 on the operator's word: PLAN-LB-115** (WS-04, runbook lane, three deliverables). D1 the carry no longer
    refuses a routed plan build outside the move-back window on a stale executor (the major; the outline chooses between carrying only
    when needed and a single re-run without the carry); D2 the routed fault keeps the child's field names, the carried-tree refusal
    keeps its diagnostic fields, verdict keys are read per block, exit -1 and the unreachable build queue no longer collapse; D3 the
    two weak tests, the unused fixture, one single-test proof of LB-112 D2, and the two transitional comments. Declarative, 12 entries,
    0 unresolved. Sequence after PLAN-LB-108 (shared `_build_execute_factory.py` and `test_build_execute_routing.py`). Not carried: the
    gate-row error class (info) and the O(n²) JSON scan (a leaf lead, not re-read). PLAN-LB-111 and PLAN-LB-113 findings are carried by
    PLAN-LB-114, so one follow-up per landing group exists: LB-114 (111, 113) and LB-115 (112).
  - **Started by the operator 2026-11-05 (row `running`):** PLAN-LB-114. Running now: PLAN-LB-106, PLAN-LB-105, PLAN-LB-109, PLAN-LB-114
    (four of four slots).
  - **Staged 2026-11-05 on the operator's word from a pasted finding: PLAN-LB-116** (WS-04, runbook lane, five deliverables). The
    finding came from the orchestrator of another epic (`ui-improvements`): its lanes merged seven PRs with CodeRabbit findings or
    Sonar issues still open while the landing messages said all handled. Read here in the lane text: review handling is prose, the
    gate names only outside-diff findings, a thread may be resolved after any reply, the landing facts carry no thread or review-body
    numbers and the Sonar facts are optional, `sonar-gate` accepts a lane-recorded dismissal, and no step reads a mailbox. The seven
    landings are the finder's reading and were not re-read here. D1 a `review-gate` verb and the thread-resolve rule; D2 four required
    landing-facts fields and a landing check that rejects their absence; D3 `sonar-gate` refuses a lane-recorded dismissal; D4 the
    mailbox read at setup, before self-review and before enqueue; D5 an evidence claim needs an artifact. Graded blocking
    (merge-gate integrity), no token or measurement work. D3 is Sonar behaviour for consumer projects: nothing is enabled in this
    repository, and D3 is dropped if the operator rules the Sonar ruling covers it. Sequence after PLAN-LB-106 and PLAN-LB-108
    (shared `runbook-lane/SKILL.md` and `test_runbook_lane.py`).

- **PLAN-LB-109** (shipped #1911, merge `051fda6a0`, runbook lane, WS-01) — read on three layers; see `landings/PLAN-LB-109.md`. D1 and D3
  shipped as specified, D2 and D4 modified (D4's unmeasured-arm Done-when is reported not met as written by the lane; this reading
  does not settle it). Layer 3 has no blocker, **one major** (B7's `completed_tasks_delta` has no stated source, so a dispatch that did
  complete tasks can be reclassified `error`) and a layer-1 major (the hand-back check runs before the predicate, as the spec asked, so
  a stall beside a hand-back on a non-owed task is never seen); 13 minor and 2 info. No collision with a running plan; the diff adds 22
  paths beyond the declared surface, all explained.
  - **Open Defect (layer 3, carried by PLAN-LB-117):** the two majors above and the minor manifest bookkeeping defects L3-2 to L3-4
    (`owed_rung_command` overwritten, staleness by deliverable, chain order ignoring outside dependencies).
  - **Open Defect (my spec, carried by PLAN-LB-117 D3):** "owed rung" is undefined in the spec and bullet 3 and the D4 Done-when read as
    contradictory; the shipped spec is not rewritten, and the fix plan states the definition.
  - **Open Defect (landing facts):** `rb-lb-109-execute-prescribed-yield-not-error-001.md` is `complete: false`, `missing_keys:
    total_tokens` (the standing runbook-lane recurrence; measurement out of scope, nothing staged).
  - **Watch:** the lane's "CodeRabbit confirmed the fix and resolved its thread" is unverified (one review thread, resolution and the
    11:46 review body not read). Retire when read.
  - **Queue annotation, PLAN-LB-110:** this merge changed `execute-task/SKILL.md`, which PLAN-LB-110 D4 declares; re-read its line
    references at its outline.
  - **Fix plan staged 2026-11-05 on the operator's word: PLAN-LB-117** (WS-01, runbook lane, five deliverables). D1 a stall on a
    non-owed task beside a hand-back is still decided, and a hand-back's step ids are checked against the manifest (the layer-1 major);
    D2 `completed_tasks_delta` has a stated source and an absent input is not read as zero (the layer-3 major); D3 "owed rung" defined
    once and a leaf-side test of the unmeasured arm (settles the disputed Done-when); D4 the manifest bookkeeping (L3-2 to L3-5,
    separable); D5 the contradicting documentation lines and the transitional wording (separable). Declarative, 11 entries, 0
    unresolved; no overlap with the running plans. It shares `execute-task/SKILL.md` and the `test/plan-marshall/execute-task/`
    directory with the staged PLAN-LB-110, so the two together need an overlap prompt. Not carried: the leads L3-12, L3-13 and L3-16, the
    `verify` timeout residue and the Sourcery size limit.

- **PLAN-LB-105** (shipped #1913, merge `ce29d4b1f` (a squash on parent `60aa555e5`), runbook lane, WS-03) — read on three layers; see
  `landings/PLAN-LB-105.md`. The lane reports 3 of 4 deliverables (D1's literal merge-base Done-when "not met as written"; the lane is
  right, it is a defect of my spec: the changed set is a three-dot diff, so an untouched file is never read). D2 and D1 shipped modified,
  D3 and D4 as specified. The diff adds 3 paths beyond the declared surface and leaves 3 declared paths untouched, all explained. No
  collision with a running plan. Every CodeRabbit review thread is resolved; the final head has no bot review (rate limited).
  - **Open Defect (layer 3, reported, nothing staged):** five majors in the gate this plan made: the changed test set pools the
    after-counts of a test name across every file, so a same-named test elsewhere hides a deleted file's loss (more permissive than the
    base); a test function moved out of a surviving file reports a blocking row with no identity that can never be accepted (a fourth
    loss case, against "a moved test is not a lost assertion" and the docs' "exactly three cases"); a plan without a worktree is graded
    against whatever the main checkout holds, with no HEAD or dirty-tree check; the re-arm of `taken_into_account` has no rule, source
    or phase filter; and a no-identity row is never accepted (not shown by reading). Twelve minor and one info, including an uncaught
    git timeout and transitional wording. Carried by the fix plan PLAN-LB-118.
  - **Open Defect (layer 2, carried by PLAN-LB-118 D2):** a `**Tests to remove:**` bullet without a count accepts the identity for any
    count, drops of surviving tests included, against the spec's identity-plus-count key.
  - **Open Defect (my spec, carried by PLAN-LB-118 D3 and D5):** D3's premise that `taken_into_account` is only the review's own
    disposition is false (the triage workflow records an operator Hold as `taken_into_account`); D4's migration rule has no
    discriminator and D3's `--reopen` clause is inverted for that resolution. The shipped spec is not rewritten; the fix plan states the
    corrected premise.
  - **Open Defect (landing facts):** `rb-lb-105-review-gate-grading-truth-001.md` is `complete: false`, `missing_keys: total_tokens`
    (the standing runbook-lane recurrence; measurement out of scope, nothing staged).
  - **Watch (answered):** the `quality-report` drain asked that this landing be read for the base anchor. The changed set was already a
    three-dot diff; the pre-image now reads at the merge base (`_review_support_integrity.py:213-222`), with a near-dead fall-back to the
    tip. Retire that item.
  - **Watch (unverified):** the review at 12:57 (body not read), the doc test and fixture claims, and whether a close without
    `--accept` is a working exit for a no-identity row. Retire when read.
  - **Queue annotation, parked PLAN-LB-75:** this merge changed `review_support.py` and `_criteria_snapshot.py`, which LB-75 D1 and D4
    declare; re-read its function and line references at its re-grounding and against the no-identity and pooled-count defects.
  - **Queue annotation, PLAN-LB-107:** it shares `phase-6-finalize` with this merge; re-read its references at its outline.
  - **Started by the operator 2026-11-05 (row `running`):** PLAN-LB-107 (after PLAN-LB-117). Running now: PLAN-LB-106, PLAN-LB-114,
    PLAN-LB-117, PLAN-LB-107 (four of four slots).
  - **Fix plan staged 2026-11-05 on the operator's word: PLAN-LB-118** (WS-03, runbook lane, five deliverables; the single fix plan for
    the layer-1, layer-2 and layer-3 findings above). D1 a loss decided per identity (the pooled-count hole, a moved function is not a
    loss, every row acceptable, class scope and indented skip marker); D2 an accepted removal is exactly what was accepted (the
    count-less declaration, the close reads the validated head and keeps every row of a path); D3 a re-file re-arms only what the loop
    back superseded, never an operator Hold; D4 the evidence root and the git calls fail closed (separable); D5 the parser edges and the
    contradicting and transitional text (separable). Declarative, 17 entries (explicit files, no directory), 0 unresolved; no shared
    file with the four running plans. Queued: all four slots are full. Sequence against parked PLAN-LB-75 (shares `review_support.py`
    and `_criteria_snapshot.py`). Not carried: nothing of the five majors; the leads settle first at outline.

- **PLAN-LB-106** (shipped #1912, merge `5fd240a5e` (a squash on parent `3806ca897`), runbook lane, WS-05) — read on three layers; see
  `landings/PLAN-LB-106.md`. The lane reports 5 of 5 deliverables; D1 to D3 shipped modified, D4 and D5 as specified. The lane read the
  spec from the ledger worktree (`spec_differ=true`: the main copy carries four deliverables). `landing-check` surface delta is
  `unmeasured`, so the surface was read from the diff (29 files). No collision with a running plan.
  - **Open Defect (layer 3, reported, nothing staged): a live fail-open in the merge gate.** An inline review comment is placed at the
    commit the provider reports on the comment itself (`github_ops.py:705-709`), and GitHub reports that at the newest head while the
    line stays in the diff. Live on PR 1912: CodeRabbit's 14:52 comment on `dabb78c06`, resolved, reports `b09d230fc`, the final head,
    while CodeRabbit's own summary says it did not review that head. The inline rule (`github_pr.py:2111-2118`) then credits the bot as
    current and the credit outranks a quota refusal: the PLAN-LB-26 / #515 false green, now on main. Read from the code and the live
    data; the barrier was not run and `_reported_commit_matches_candidate` was not read. Smaller: a body over 64 KiB is cut head-only
    before ingest keeps its tail, so the conclusion is lost (`_findings_core.py:181-182`); the inline rule is bot-agnostic and also governs
    `cuioss-review-bot`; the Sourcery footer strip is per line; the coverage marker, its field names and the `kind` value are code
    literals against the registry-data constraint; a nested-JSON or quoted marker overrides the provider's commit; several tests are
    looser than their claims. Three further leads were not re-read.
  - **Watch (lead, settle first at the fix plan's outline):** the CodeRabbit "Review limit reached" block sits in the same summary
    comment that carries the coverage marker, so the refusal skip (`github_pr.py:2093`) may discard a finished review's marker; the D2
    fixture puts them in separate comments. Whether CodeRabbit keeps the block after finishing is unknown.
  - **Open Defect (my spec):** D1's "no verdict when the marker is absent or unreadable" contradicts the spec's own fail-closed
    constraint; the shipped "never credit" is right. The shipped spec is not rewritten; a fix plan states the rule.
  - **Open Defect (landing facts):** `rb-lb-106-review-bot-evidence-truth-001.md` is `complete: false`, `missing_keys: total_tokens`
    (the standing runbook-lane recurrence; measurement out of scope, nothing staged).
  - **Watch (unverified):** the lane's red-first runs, the PR body that records D4, and the reviewer history beyond what the leaf read.
  - **Queue annotation, PLAN-LB-116 and parked PLAN-LB-46:** the part of their sequencing that asked for this plan first is satisfied (LB-116 still waits for PLAN-LB-108); re-read
    `runbook-lane/SKILL.md` L699-704, changed by this merge, at LB-116's outline, and re-ground LB-46 against the new participation rules.

- **PLAN-LB-39** (shipped #1768, 2026-10-14) — 0 met / 4 partial / 3 unmet against its spec,
  counted 7/7, five regressions; see `landings/PLAN-LB-39.md`. Fix-forward PLAN-LB-50; unshipped
  deliverables re-staged as PLAN-LB-51 (Antigravity) and PLAN-LB-52 (harness-agnostic, as scripts).

- **PLAN-LB-48** (shipped #1830, 2026-10-21, runbook lane) — all five Done-whens met, D5 and D2 partial against
  their bullets; grade B−; see `landings/PLAN-LB-48.md`. Fix-forward **PLAN-LB-83** (WS-04, runbook lane,
  medium; emit it after PLAN-LB-49, which is already executing and shares `opencode_runtime.py` but not its functions). #1830 moved
  files PLAN-LB-49 (`opencode_runtime.py`, `contract.md`, `no-op-policy.md`, `test_opencode_runtime.py`,
  `test_manage_metrics_enrich.py`) and PLAN-LB-43 (`generate_executor.py`, `marshall-steward/SKILL.md`,
  `test_variant_emitter.py`, the steward and executor tests) declare: re-read their line references at
  outline. PLAN-LB-73 D1 gained the trailerless-merge-commit bullet; PLAN-LB-49 and PLAN-LB-81 gained a
  re-ground note (no surface change).

- **PLAN-LB-78** (shipped #1834, 2026-10-22, runbook lane) — D2 and D3 met as written, D1 shipped-modified with two
  spec clauses unsatisfiable (D1.1b, D1.3: the run is right); grade B−; see `landings/PLAN-LB-78.md`. Fix-forward is
  **PLAN-LB-73 D4** (the build-gate text and `resolve` it shipped: a routed build's executor is not supplied by
  worktree creation, the text contradicts itself on routing, the lane text is not re-read after a compaction, a
  restart or an idle gap) and two bullets in **PLAN-LB-84** (a mixed-variant `effort`, a source-manifest
  `plugin_version`). PLAN-LB-73 is now unblocked: re-read its line references at outline, #1834 moved the sections.
  The landing's `order=test-first` over-counts (the committed Maven and no-gate tests were rewritten after the fix and
  never run at base); its `total_tokens=unknown` hides 5.30M input+output+reasoning and $0.91 the session store holds.

- **PLAN-LB-49** (shipped #1833, 2026-10-22, plan-marshall lifecycle, OpenCode) — grade C+; see
  `landings/PLAN-LB-49.md`. The reader, root resolution and the multi-root enrich are in `main`, and the landing
  carries a measured `total_tokens` for the first time on OpenCode. It is not the cost: 16,614,516 sums one
  main-context phase and five sub-agent phases (63% of the store's 26.3M input plus output; reasoning, cache and cost
  left out), `subagent_tool_uses` is a measured `0` in all six phases, and D3's Done-when is not met as written. The
  landing's fence has a space after the backticks, so `landing-check` reads none of its thirteen keys. Fix-forward:
  **PLAN-LB-86** (WS-04, runbook, high: tool use, reasoning, cost, the total's population, re-entered phases, session
  identity, a real fixture-database test), **PLAN-LB-87** (WS-04, runbook, medium: boundary rows' step id and unmeasured
  spend, gate-route build duration, retrospective after metrics, the `pwx` resolution), **PLAN-LB-84 D6** (the fence),
  **PLAN-LB-85 D4** (the consumer-visible field set in the spec template). Spec line references moved: PLAN-LB-84
  (`runtime_info.py`, the recursive-query hypothesis is obsolete), PLAN-LB-83 (`opencode_runtime.py`, +222 lines),
  PLAN-LB-73 (`runtime_info.py`). PLAN-LB-84 is no longer held on PLAN-LB-49; it now sequences after PLAN-LB-86.

- **PLAN-LB-85** (shipped #1839, 2026-10-22, runbook lane, `deepseek-v4.1-flash/high`, confirmed in the store) — grade
  B; see `landings/PLAN-LB-85.md`. D1, D2 and D4 delivered; D3 is 2 of 3 clauses, clause 3 being a
  preservation claim that cannot fail (a spec error). The lane now resolves its Sonar state, reads a pull request's open
  issues through the plan-less `read_open_issues` verb and gates the merge on `sonar-gate`. **The Sonar figure for its
  own PR is `unknown`** (the verbs were unreachable through the stale executor and the bootstrap was refused by the
  guard). The landing is the first runbook landing whose guard-log attribution matched `guard.log` exactly by session tree, and the
  first to re-read the lane text on its own after a server restart (25 s later). Store facts: 4 sessions, none killed,
  2.10M input+output (2.23M with reasoning), $1.00, 8 h 37 min; `total_tokens` was written `unknown` regardless, and
  `ls` was under-reported (4, not 2). Realized footprint moved `runbook-lane/SKILL.md`
  and `runbook_lane.py` (PLAN-LB-73, 89, 69), `sonar.py` and the sonar `SKILL.md` (PLAN-LB-58) and
  `landing-payload-spec.md`, `landing-analysis.md`, `plan-spec.md` (PLAN-LB-84, 69): re-read their line references at
  outline. Added surface outside the declaration: `ext-point-triage.md`, `findings-pipeline.md` (one line each, the
  provider contract is now three verbs). PLAN-LB-73 and PLAN-LB-89 are unblocked on this plan.

- **PLAN-LB-88** (shipped #1840, 2026-10-23, runbook lane, `deepseek-v4.1-flash/high`) — grade B; see
  `landings/PLAN-LB-88.md`. D1-D4 delivered. Residual guard boundaries (a `git -C ... grep` in the OpenCode guard, a script
  run by a script, an absent table) are accepted under the focus rule. Fix-forward: none.
- **PLAN-LB-86** (shipped #1841, 2026-10-23, runbook lane, `deepseek-v4.1-flash/high`) — grade B−; see
  `landings/PLAN-LB-86.md`. OpenCode measurement chain: out of scope by the focus rule, so only the process was analysed.
  Lane text not re-read across a restart; a killed round-3 self-review sub-agent is missing from the report. Fix-forward: none.

- **PLAN-LB-73** (shipped #1843, 2026-10-23, runbook lane, `deepseek-v4.1-flash/high`) — see
  `landings/PLAN-LB-73.md`. D1-D4 all landed; the merged tree carries `executor-skew`, `build-routing`,
  `build_missing_canonicals` and the `executor_absent_from_worktree` reason. Sonar `0 confirmed` re-read on the PR and
  agreeing with the landing. Declared 7 entries, realized 3, **no expansion** (the four untouched declarations are
  over-declaration, not under-declaration), so no spec surface needed correcting. The report is accurate where checkable:
  two CodeRabbit findings rounds, the guard line, the commit trailer and the merge sha all corroborate. Debit: the landing
  is `complete: false` on `total_tokens` (recurrence 2 of the PLAN-LB-49 entry), and it reports two shell file reads the
  guard cannot see. Grading deferred to the audit pass; the report's disclosures are the strongest of any runbook run so far.

- **PLAN-LB-44** (shipped #1848, 2026-10-23, runbook lane, `deepseek-v4.1-flash/high`) — see
  `landings/PLAN-LB-44.md`. D1-D3 all landed; every declared file was touched and the "Red CI has no triage route"
  Open Defect is retired on the merged code. Two checkable conduct claims hold exactly (both guard refusals, the
  CodeRabbit review at `8bba8fc`, Sonar `0 confirmed`). Debit: the realized footprint is **30 files against 11
  declared** — the vocabulary/path-anchor documentation sweep was not in the spec's surface. No collision followed,
  because none of the 19 added paths belongs to another in-flight plan, so the gate's `max_shared 0` prediction was not
  contradicted; the delta is recorded as declaration-quality evidence rather than corrected into a shipped spec.
  Self-review hit the lane's round limit and continued on an operator answer (`budget-exhausted` in the facts block).

- **PLAN-LB-92** (staged 2026-10-23, WS-04, runbook lane, operator-prioritised **next plan**) — a lane worktree has its own
  executor. Not running: PLAN-LB-73 D4 chose to check for the missing executor and record
  `executor_absent_from_worktree`, a disclosure that leaves the worktree without one. LB-92 produces it at worktree creation
  through the lifecycle's own seam (`prepare_execute._generate_worktree_executor`), adds a refresh verb so a plan's new script
  verb runs without a direct interpreter call, and routes lane builds through it. Root fix of the "plan cannot run the verb it
  introduces" Open Defect (PLAN-LB-85, PLAN-LB-88). Overlap prompt answered 2026-10-23: **hold until PLAN-LB-73 lands** (4 shared
  files with it). **Unblocked 2026-10-23: the PLAN-LB-73 landing has arrived (#1843), so the shared surface is no longer in flight.**
  PLAN-LB-73's own run is the live evidence for the defect this plan fixes: every build answered
  `executor_absent_from_worktree` and ran `in_process`. **Started by the operator 2026-10-23; shipped #1850 on
  2026-10-24 — see `landings/PLAN-LB-92.md`.** No worktree was present at the moment the start was recorded — expected,
  since the lane creates it during setup, which is exactly what this plan's subject was.
  **Outcome: 2 of 3 deliverables met.** D1 (worktree creation produces an executor) and D3 (builds route through it)
  landed on an exact 9-file footprint. **D2's refresh verb shipped but its headline Done-when is unobservable** — the
  generated executor's own tree-walking legs resolve a script the branch adds *before* the refresh is consulted, so
  "stale before the verb" cannot be produced on any target; the run reported it rather than reworking the clause. Every
  build in the run itself still answered `executor_absent_from_worktree`: the introducing plan living through its own bug.
  Eight CodeRabbit findings (two major) were fixed; all three disclosed guard refusals are in `guard.log` at the stated
  times, including the **R2 refusal of its own `rm`** on the stray main-checkout draft — which is why that file survived
  until the operator removed it.

- **PLAN-LB-53** (WS-01) — **emitted 2026-10-23, held back the same day for capacity, then re-emitted 2026-10-24 in the
  runbook lane and started by the operator (row `running`).** The gate admitted it without a prompt — its only remaining
  overlap is a single file (`manage-status/scripts/_cmd_lifecycle.py` with LB-91, now landed), below the multi-file
  threshold. On the operator's instruction the row's lane moved from plan-marshall to **runbook** and the spec was adapted
  in place: the preamble declares the runbook lane, and its embedded hand-off command is now `/plan-marshall-runbook-lane`.
  Validated through `runbook_lane resolve` (sender `rb-lb-53-halt-conflict-and-phase-time`).

- **PLAN-LB-55** (WS-01) — **emitted 2026-10-24 in the runbook lane and started by the operator (row `running`).**
  `gate-head-truth`, four deliverables: no push/merge of a head its gates have not seen, phase boundaries without
  bypasses, a required bot's refusal outranking an older review, and an unreadable roster as an error. Same adaptation as
  LB-53 — lane `runbook`, spec preamble and hand-off command rewritten in place, validated through `runbook_lane resolve`
  (sender `rb-lb-55-gate-head-truth`). It overlaps LB-53 on `phase-6-finalize/scripts/` by declaration; the gate scored
  that as one shared file and the operator emitted both anyway.

- **PLAN-LB-91** (shipped #1847, 2026-10-23, runbook lane, `deepseek-v4.1-flash/high`) — see `landings/PLAN-LB-91.md`.
  D1-D2 landed on the **narrowest footprint in the epic: 7 declared, 7 realized, symmetric difference 0**. A history
  rewrite now remaps ledger rows instead of invalidating them, and the 5-execute boundary names `history_rewritten`
  versus `bookkeeping_gap` and hands back the repair. Both disclosed R5 refusals are in `guard.log:190-191` exactly as
  reported, and the run acted on the orchestrator's collision notice by confining its `_cmd_lifecycle.py` change. Three
  CI false-reds came from the mypy cache-freshness heuristic (204/211 files/s against a 200 ceiling), one of which cost an
  operator question; not staged under the focus rule, but it is a recurring cost. The operator-authorized executor
  regeneration took the main checkout to `0.1.1996`, which closes the "surface cache predates the new verbs" residue.

- **PLAN-LB-80** (staged 2026-10-23, WS-01, runbook lane) — **started by the operator 2026-10-23 (row `running`).**
  `lb-76-completion`, the fix-forward for PLAN-LB-76's residue: the repository skill veto fails open on every
  unreadable-configuration path, a bundle-qualified exclusion removes another bundle's bare skill, module qualification
  still does not bind the architecture path, and four enrich/query verbs bypass the veto (see the PLAN-LB-76 residue
  entry below, which this plan owns). Admitted with `max_shared 0` against everything in flight.

- **PLAN-LB-43 and PLAN-LB-92 each left one stray test file in the MAIN checkout (2026-10-23, observed during the
  main-dirty check).** `test/plan-marshall/extension-api/test_extension_api_resolve_workflow.py` (LB-43's D1 test) and
  `test/plan-marshall/workflow-integration-git/test_lane_worktree_executor.py` (LB-92's D1/D2 test) are **untracked** in
  the main checkout while the authoritative copies are committed inside the two worktrees. They are stale drafts, not the
  live work: main's copies hash differently from both the committed blob and the worktree's working file (LB-43 differs by
  2 lines from its committed version; LB-92 has three distinct states — HEAD, worktree working tree, main draft). LB-91 and
  LB-80 left nothing. **PLAN-LB-43 also carries an uncommitted change to `manage-status/scripts/_cmd_lifecycle.py` (+32) —
  a file it did not declare and that PLAN-LB-91 declares**, so the two running plans now share a file the gate scored as
  disjoint; that is a live merge-collision risk to check when either lands.
  **Remediated the same day:** the operator removed both stray files (main checkout re-checked clean, `git status
  --porcelain` empty) and pasted the notice — stop writing outside the worktree, do not attempt `rm`/`git clean`,
  disclose the stray write in the landing's rule check — into all three sessions (LB-43, LB-92, LB-91). The stray-file
  half is therefore closed; the `_cmd_lifecycle.py` overlap stays **open** until LB-43 answers whether that edit is in
  scope, because if it is, its spec's Expected Surface must be widened and the conflict with LB-91 handled at merge.
  **Update 2026-10-23 (LB-91 shipped #1847): the overlap is now half-realized.** `main` carries LB-91's D2 refusal region
  in `_cmd_lifecycle.py`; LB-43's worktree still holds its own uncommitted change to that file on a base that predates it.
  LB-43 must rebase and resolve, and the resolution both sides state is the same: keep LB-91's refusal logic and re-apply
  LB-43's change on top. Check it at LB-43's landing.
  **Closed 2026-10-24:** PLAN-LB-92's own rule check reports the stray write and — corroborated at `guard.log` — its
  attempt to remove it (`R2`, 15:43:16Z, `rm` of that exact path, refused). That refusal is why the file survived to the
  operator's cleanup; main is now clean (`git status --porcelain` empty on 2026-10-24). The residual finding is the guard
  scope gap already recorded on the Watch, not the file.

- **PLAN-LB-80** (shipped #1854, 2026-10-24, runbook lane, `deepseek-v4.1-flash/high`) — grade B; see
  `landings/PLAN-LB-80.md`. D1-D4 delivered: the repository's skill veto fails closed on an unreadable `marshal.json`, narrows
  by bundle exactly and reaches every read seam. Five files outside the declared surface, all disclosed. The run took its own
  Sonar reads (count 0) and re-read the lane text after both restarts; it never loaded the declared persona or domain skills,
  and reports one restart where the store shows two. Residue accepted under the focus rule. Fix-forward: none.

- **PLAN-LB-43** (shipped #1851, 2026-10-24, runbook lane, `deepseek-v4.1-flash/high`) — grade B−; see
  `landings/PLAN-LB-43.md`. D1-D5 delivered (workflow-notation verb, Step 4, executor recovery, OpenCode freshness verdict,
  foreign-target refusal). The best restart conduct so far (lane text re-read after each of three restarts) beside the worst
  disclosure of main-checkout writes: twelve tracked-file edits, production code included, in the first 25 minutes. Fix-forward: none.

- **PLAN-LB-55** (shipped #1856, 2026-10-24, runbook lane, `deepseek-v4.1-flash/high`) — grade C+; see
  `landings/PLAN-LB-55.md`. Half delivered and honestly reported as such (`deliverables_done=2` of 4): D2 and D3 in full, D1's
  three Done-when clauses (push, force-push and merge candidate refuse a head the gates did not see), D4's grant verb, doc test
  and no-demotion option set. Not delivered: an armed auto-merge bound to its head, the participation check inside
  `pre_merge_gate merge`, and the remaining D4 clauses (roster read error, stale-bot trigger-before-ask, generated option set,
  `merge_lock` recovery loop, merged-under-authorization record, mutex re-acquire; the landing counts them as five, its table
  and the PR body list six). The unmet half lives in the lifecycle
  lane's `phase-6-finalize` scripts, which the runbook lane's skill does not name, so it is recorded as an Open Defect and not
  staged. The report states four restarts (store: two), omits two tracked-file edits in the main checkout and a sub-agent's R1
  refusal, and understates its shell read-class calls. Fix-forward: none staged. PLAN-LB-58's hold on this landing is released.

- **PLAN-LB-53** (shipped #1857, 2026-10-25, runbook lane, `deepseek-v4.1-flash/high`) — grade B; see
  `landings/PLAN-LB-53.md`. Both deliverables met on their Done-when clauses (a recorded halt ends the step; `needs_user` from the
  conflict classifier becomes a stated operator question and a force-push needs an answer that names it). Clean main checkout,
  exact guard attribution, questions and self-review rounds, lane text re-read after all three restarts. Reports two restarts
  where the store shows three and states clean shell conduct beside five read-class calls; two D1 bullets (remedial action after
  an operator report; "executed as worded") have no mechanism. Last head merged unreviewed with changed logic (see the Watch).
  Fix-forward: none.

- **PLAN-LB-90** (shipped #1859, 2026-10-25, runbook lane, `deepseek-v4.1-flash/high`) — grade B; see
  `landings/PLAN-LB-90.md`. All three deliverables met test-first (`resolve --spec-from-ledger`, `spec_source` and
  `spec_differ`, the read-only rule kept verbatim). Exact counts (four questions, two sub-agent rounds, zero main-checkout
  edits, zero guard refusals), clean main checkout. Debits: 37 executor calls ran under a spoofed harness identity over 1 h
  52 min, beyond the operator's answer; one `tail`; two cwd-anchoring findings answered not fixed; last head merged
  unreviewed (a note). The emitted command still cannot set the flag, so a spec edit still needs a ledger land before an
  emit (Open Defect). Fix-forward: none staged.

- **PLAN-LB-94** (shipped #1861, 2026-10-25, runbook lane, `deepseek-v4.1-flash/high`) — grade B; see
  `landings/PLAN-LB-94.md`. All five deliverables delivered (the landing says 4 of 5: it grades D5 against a spec sentence
  that was false, two components already passed at HEAD, and says so). One executor serves every harness: `GENERATED_FOR`
  sentinel and a fixed roster, one resolver body, `executor_target_mismatch` retired for a target difference, nested
  mappings to the tree, per-harness version and staleness, no-op regeneration. Evidence is `mutation-after`, not test-first.
  Exact counts (four questions, three self-review rounds, zero main-checkout edits), clean main checkout, Sonar 0 re-read,
  no spoofed identity. Debits: the guard refused three calls and the landing reports one; seven shell read-class calls
  against two disclosed; last head unreviewed after a logic change (a note). The merged executor is not live until the
  harness sync and one regeneration (Open Defect). Fix-forward: none staged.

- **PLAN-LB-95** (**shipped 2026-10-26, #1865, B+**, `landings/PLAN-LB-95.md`; fix in source only until the harness sync and
  an executor regeneration; staged 2026-10-25, WS-04, runbook, **critical**): the executor puts only the resolved script's own plugin
  version on PYTHONPATH. D1 the same-root walk returns the script's own version; D2 a sibling bundle without that version uses
  its newest, ordered numerically; D3 the other shapes keep their PYTHONPATH and a guard keeps one version per skill ahead;
  D4 the reproduction with eight cached versions. A regression of PLAN-LB-94 D3. Emit it first.

- **PLAN-LB-82** (**shipped 2026-10-26, #1864, B**, `landings/PLAN-LB-82.md`; runbook lane, `deepseek-v4.1-flash/high`, six
  sessions, 14 h 39 min): the integrity carry fails safe, the re-freeze authorization is guarded end to end, and the tests that
  pin them can fail. All four deliverables delivered with `mutation-after` evidence for D1 to D3 and test-first for D4; the four
  cited failing logs exist and match the PR body. Exact question (4), sub-agent (5), read-class shell (4) and guard (0) counts,
  no spoofed identity, no main-checkout edit, Sonar 0, main clean. Debits: the landing says CodeRabbit never reviewed the final
  head and that all threads are resolved, but the walkthrough covers the merge head and one Minor thread is open (a note, not
  a finding about the unreviewed head); D3's first Done-when is met at the validator seam, disclosed; the local full suite never
  completed at the merge head. Fix-forward: none staged.

- **PLAN-LB-96** (**shipped 2026-10-26, #1868, B+**, `landings/PLAN-LB-96.md`; runbook lane, `deepseek-v4.1-flash/high`, four
  sessions, 8 h 02 min; fix in source only until the harness sync and, on the second machine, an install of the new plugin
  version; three of four deliverables as written, D2's `runbook_lane resolve` clause unmet because my spec's "fails at the base"
  parenthetical was false, which the lane found and reported; evidence logs all match; guard 5 against 5, questions 2,
  sub-agents 3 exact; one disclosed main-checkout edit reverted; read-class shell calls understated; last head unreviewed after a
  logic change (a note); residue R1 to R4 recorded as one medium Open Defect; fix-forward: none staged) (staged 2026-10-26,
  widened the same day to four deliverables, WS-04, runbook, **critical**): a flat OpenCode
  install works end to end. D1 `resolve_bundles_root` gains a flat leg after the two nested probes; D2 the six import-time call
  sites import in a marker-less flat tree and a guard covers every call site; D3 the failure message names the flat shape and
  the flat directory pattern; D4 extension discovery finds the domain bundles in a flat tree (the OpenCode and Antigravity
  emitters deploy `implements:`, and discovery enumerates the flat root through the recorded identity), so module discovery
  and the build commands resolve. Found when a lane on the operator's second machine stopped at `runbook_lane resolve`, then
  at empty `architecture modules`. Shares `test/plan-marshall/script-shared/` with the held PLAN-LB-93; no file with the
  running plans.

- **PLAN-LB-103** (**shipped 2026-10-30, #1894, B+**, `landings/PLAN-LB-103.md`; runbook lane, `deepseek-v4.1-flash/high`, one session
  tree plus two self-review sub-agents, about 27 h; fix in source, installed by the sync of 2026-10-30): tests never read the project
  config, and a config-only change no longer forces the full verify. D1 eleven files converted or deleted (the spec named three; its
  own verify-first clause sent the lane to the census, which found eight more), `.plan/marshal.json` is read by no test; D2 only that
  path leaves `extra-buildable` in `python-verify.yml`, `CLAUDE.md` and `build.adoc` name the three that remain, and the probe PR
  #1897 shows the gate skipping the build (read through `ci checks status`). Surface: 13 paths beyond the declaration, all under `test/`,
  one of them (`test_harness_shape_guards.py`, a 900 s timeout on two whole-tree sweeps) not a reader and absent from the landing message
  though disclosed in the PR body; no collision. Checked against the session database, the first landing of the run to be: the tree, the
  two sub-agents, the one question and the model match; shell use is disclosed in kind and understated in count; no tracked file of the
  main checkout was edited. Cost to the grade: two probe branches were still on the remote although the landing says cleanup is not
  owed (the operator had them deleted on 2026-10-30, the Watch is retired), the final-head census pair was never re-obtained (five attempts killed by the host), and the build-server section
  carries an impossible timestamp. The landing is incomplete (`total_tokens` unknown; out of scope, folded here). CodeRabbit: formal
  reviews on several heads, every finding handled, standing authorization applied. Seen again from this lane: the first routed build
  failed on a relative `--project-dir` and passed with an absolute one, the PLAN-LB-104 trigger. Properties dropped by the operator's
  ruling are recorded in the PR (a note). Fix-forward: none staged.

- **PLAN-LB-104** (**shipped 2026-10-30, #1893, B**, `landings/PLAN-LB-104.md`; runbook lane, `deepseek-v4.1-flash/high`; fix in
  source, and installed since the sync of 2026-10-30): a routed build resolves the tree the caller named. D1 `_absolutise_project_dir` rewrites both
  `--project-dir` token forms onto the absolute tree before the command is submitted to the daemon, no other token touched (read
  from the merged diff); D2 a launch fault travels as itself with its `reason`, `wrapper` and `project_dir` instead of `build_failed`
  exit 1; D3 the lane text routes every build, retries a launch fault once in process and submits the next build routed again, and
  the landing's build-server line counts builds per mechanism. D1's live-record clause is NOT met: my spec asked for a relative-form
  run from a lane worktree, which can only reach the base-commit executor before the merge, so it could not be produced (a spec
  error); the lane reported it and the operator chose to open the PR. Surface: six paths beyond the declaration, two of them my spec
  errors (the field whitelist is in `_build_format.py`, not `_build_result.py`); the lane's "no surface drift" statement is contradicted
  by the diff. The lane's 48 routed builds, none in process, are NOT corroborated: the daemon journal for its removed worktree root is
  empty. The landing is incomplete (`total_tokens` unknown; out of scope under the focus rule, folded here). CodeRabbit: formal
  reviews on three heads, every finding fixed, standing authorization applied on the merged head. Not checked against the session
  database. Fix-forward: none staged; the live-record clause can be closed now by one routed build from the main checkout (the main executor runs the source tree, which carries the merge); not run, it would build inside another lane's worktree.

- **PLAN-LB-101** (**shipped 2026-10-30, #1890, B+**, `landings/PLAN-LB-101.md`; runbook lane, `deepseek-v4.1-flash/high`, one
  session tree, about 17 h; fix in source until the next harness sync): the barrier states and enforces the review policy. D1 an
  unreadable roster is an error, D2 a stale required bot is re-triggered before the barrier asks (in the barrier, not the leaf, so
  one trigger per head), D3 a contract scanner plus the demotion offer removed from nine documents, D4 the quota wait is on by
  default at 90 minutes and ten windows (`review_rate_window_await` `True`, 5400 s; read from the merged diff). Surface: 17 paths
  beyond the declaration, the documentation ripple of D3 plus `pre_merge_gate.py` and `github_re_review.py`; my spec under-declared
  it and put `bot-participation-contract.md` out of scope although D3 changed it (a spec error, no collision). The landing is
  incomplete (`total_tokens` unknown; out of scope under the focus rule, folded here and not a separate Open Defect). Self-review
  stopped at its three-round limit with only that record-level item open. CodeRabbit: formal reviews on several heads, the merged head
  one commit past the last reviewed (a note). NOT checked against the session database. The lane ran every build after its first
  routed one in process (journal: one routed job, a failure after 1 s), which is the PLAN-LB-104 trigger and left those builds
  outside the slot cap. Fix-forward: none staged.

- **PLAN-LB-58** (**shipped 2026-10-26, #1866, B**, `landings/PLAN-LB-58.md`; runbook lane, `deepseek-v4.1-flash/high`, five
  sessions, 26 h 16 min including an operator pause; fix in source until the next harness sync): verification never confirms a
  result over evidence it did not examine. D1 Sonar compares the provider's PR analysis revision with the resolved head
  (`stale_analysis`, `analysis_revision_unavailable`, `head_revision_unavailable`; scoped to `--pr`); D2 the link checker refuses
  a Markdown file; D3 the pre-push gate derives a module population off the marketplace layout (architecture resolver, Maven
  `resolve-test-scope`); D4 a green scoped run names what it left out and a test-file edit requires the root guards. Evidence logs
  for D1, D2 and D4 match exactly; D3's named population tests are not in the cited failing run (added in review). D1's "fails at
  `d17ac5bef`" clause unmet because my spec named a SHA the lane's base does not share (third such spec error). Questions (3) and
  sub-agents (4) exact; guard 4 against 1 reported and read-class shell calls 3 against 1; no spoofed identity, no main-checkout
  edit; CodeRabbit reviewed `809449a3a`, the merged head is a merge of main (a note). Fix-forward: none staged; the Maven
  `execute-task` notation is a medium Open Defect.

- **PLAN-LB-97 landed** (**#1872, 2026-10-27, B**, `landings/PLAN-LB-97.md`; runbook lane, `deepseek-v4.1-flash/high`, four
  sessions, 15 h 41 min; fix in source until the next sync): all four deliverables delivered with honest `mutation-after`
  evidence (the lane could not run a base-tree test and said so); one flat-aware sibling-skill helper, an AST guard over bare
  joins, seven `parent.parent` joins fixed, and the upgrade reconcile verbs green on a flat fixture. Questions (5), sub-agents
  (3) and guard (3 against 3) exact; no spoofed identity. Debits: 18 main-checkout operations at the start (four new test files
  and edits to the tracked fixtures file) cleaned up by the operator; the lane regenerated the shared main executor from a
  scratch worktree and so broke it for the concurrent LB-58 lane (this explains the unexplained breakage); one unreported
  restart; Sonar never decidable and the PR merged with that gap on the operator's instruction; `ls` calls undisclosed.
  Fix-forward: none staged. Original entry follows.

- **PLAN-LB-97** (staged 2026-10-26, WS-04, runbook, **high**, **hold released and emitted 2026-10-26 on the operator's
  instruction once the second-machine runs were seen**; `plans/PLAN-LB-97-flat-install-skill-resolution.md`): a flat install finds its sibling skills.
  D1 one flat-aware helper for the built-in finalize step docs (`configurable_contract` L61 and L166-169,
  `_manifest_validation` L191-200), the build extensions (`get_build_extension_paths`, residue R2), the `phase-5-execute` scans
  (R1) and the `determine_mode` generator path; D2 a guard over every bare skill-name join; D3 the `parent.parent` sibling joins in
  the CI, build-queue and git scripts, classified and fixed where broken; D4 the `marshall-steward` upgrade reconcile verbs on a
  flat fixture. Found when the upgrade on this machine stopped at `sync-defaults --backfill-bot-roster` with `step body doc not
  found: ~/.config/opencode/skills/automatic-review/SKILL.md`, reproduced here by a direct probe. Overlaps the held PLAN-LB-93 on
  `determine_mode.py`, `deployed_layout.py` and `test/plan-marshall/script-shared/`; no file with the running PLAN-LB-58.

- **PLAN-LB-99 landed** (**#1878, 2026-10-28, B**, `landings/PLAN-LB-99.md`; runbook lane, `deepseek-v4.1-flash/high`, two
  sessions in the store (root plus the one self-review child), about 4 h 07 min; fix in source until the next sync): all three
  deliverables delivered as specified. A source checkout now answers `not_applicable` (never `match`, and only for the tree the
  run executes), the lane text states all four verdicts, and an end-to-end test drives it through a generated executor. The
  outline chose the explicit verdict; a stale executor template stays uncovered and `SKILL.md` says so once. Question (3), guard
  (3 of 3) and sub-agent counts exact; no spoofed identity, no restart, no main-checkout edit beyond the one refused and
  re-issued; main clean; the shared main executor not rewritten; every PR thread resolved (7 of 7); CodeRabbit reviewed
  `3264fd6d7` and not the merged head, which is a note. Debits: read-class shell calls 50 against about 25 disclosed (`grep` 35
  against about 12), `total_tokens` reported `unknown` while the store measured them, and the PR body names an earlier head.
  Original entry removed; the spec is the record.

- **PLAN-LB-93 landed** (**#1874, 2026-10-27, C+**, `landings/PLAN-LB-93.md`; runbook lane, `deepseek-v4.1-flash/high`, one
  session and no self-review sub-agent, 5 h 25 min; fix in source until the next sync): four of six deliverables delivered and
  verified (the flat-install generator bootstrap with a missing-library report, the shared bootstrap helper and its guard,
  an affirmative mypy freshness signal, rule R7 refusing a lane run's tracked-file write in the main checkout), D5 half
  delivered (the push refuses while a merge is armed; `pre_merge_gate merge` still runs no participation check), D6 not
  started. The self-review round was skipped (a reported rule break); the partial landing was the operator's choice. Question
  (3), guard (1 of 1) counts exact; read-class shell calls understated (21 against a few); no spoofed identity, no restart, no
  main-checkout edit; CodeRabbit reviewed `50087913`, the merged head is a note. **Fix-forward: D5 second half and D6 need a
  plan (below).** Original entry follows.

- **PLAN-LB-98 landed** (**#1876, 2026-10-27, B+**, `landings/PLAN-LB-98.md`; runbook lane, `deepseek-v4.1-flash/high`, five
  sessions, 5 h 37 min; fix in source until the next sync): the executor-skew check reads the install root's sync stamp on a
  flat install, so it answers `match` or `skew`; all three deliverables delivered, ten red tests in the cited job log, the
  fail-open case (an unparseable stamp version) caught by the lane, Antigravity fixed to publish the stamp. Exact question (3),
  sub-agent (4), guard (3 of 3) and read-class shell (8 of 8) counts; no spoofed identity, no restart, no main-checkout edit;
  CodeRabbit reviewed the merged head. Debits are small (a revert-after run labelled test-first, one commit carrying three
  deliverables, a relative `--project-dir` once). Fix-forward: none staged. Original entry follows.

- **PLAN-LB-98** (staged 2026-10-27, WS-04, runbook, **high** by operator ruling; `plans/PLAN-LB-98-flat-install-executor-skew.md`,
  nine claims): the executor-skew check can answer on a flat install. D1 the lane text version on a flat install is read from the
  install root's sync stamp (`dist-manifest.json`), so the check answers `match` or `skew`; D2 the `could_not_check` reason
  names what was probed and the lane text states where each layout's version comes from; D3 an end-to-end test through the
  executor under the OpenCode runtime signal, with the stale-executor case as the fixture. Verify-first: whether the stamp is an
  acceptable witness (a per-skill stamp and a content hash are the alternatives). No file shared with the emitted LB-93, so the
  two can run in parallel. Not emitted; the ledger must be landed first.

- **PLAN-LB-93 re-grounded 2026-10-27 at `2001a8a13`, emitted on the operator's instruction (re-ground, land, emit):** only
  `generate_executor.py` and `determine_mode.py` changed since the claims were grounded, both through PLAN-LB-97. D1's
  start-up symptom is fixed (the installed flat generator runs `recover --help`), so D1 narrows to the missing-library report
  and the consolidation of the five private bootstrap copies; D2 stands narrower (`permission_fix.py` still fails with
  `ModuleNotFoundError: platform_runtime`; the other four start); D3 to D6 unchanged. D4 has a fourth audited incidence (LB-97,
  18 main-checkout operations). No overlap with anything running. Seventeen claims re-stamped: two contradicted and rescoped
  (the start-up failure, the bootstrap text), eleven corroborated (one on session-store evidence), four unverifiable (two
  historical incidents, two design decisions). Original entry follows.

- **PLAN-LB-93** (staged 2026-10-25, WS-04, runbook, **high**; widened the same day by operator instruction to one plan for
  four defects, six deliverables): D1-D2 the executor generator and four sibling entry scripts start in the flat OpenCode
  install, so the recovery command an `executor_target_mismatch` refusal prints is runnable (found when that exact command
  failed with `ModuleNotFoundError: argparse_surface`); D3 the `test-compile` freshness backstop stops failing cold green
  runs; D4 the guard refuses a lane run's tracked-file edit in the main checkout; D5-D6 the unshipped gate-truth half of
  PLAN-LB-55 (armed auto-merge head binding, the participation check in `pre_merge_gate merge`, the barrier clauses). File name
  keeps the original slug. Staged, not emitted; it will likely overlap LB-58 and LB-82 on finalize files, which the gate asks.

- **Parked by the focus rule (2026-10-23, operator-accepted split):** PLAN-LB-87 (token recording), LB-84, LB-69, LB-89,
  LB-83, LB-75, LB-41, LB-46, LB-51, LB-57. They stay in the corpus and resume on the surface they declare. Blocking set kept
  staged: LB-55, LB-58, LB-53, LB-44, LB-43, LB-80, LB-82, plus the two staged on 2026-10-23: **PLAN-LB-90** (WS-04, runbook,
  **high**: the lane reads its spec from the ledger worktree when told to; from `pm-mcp-core-m2-m4-006`, sequence after
  PLAN-LB-73) and **PLAN-LB-91** (WS-01, runbook, **high**: a history rewrite no longer invalidates the change ledger; from
  `lessons-routing-046`).

- **PLAN-LB-79** (shipped #1835, 2026-10-22, runbook lane, DeepSeek `deepseek-v4.1-flash/high`) — grade C+; see
  `landings/PLAN-LB-79.md`. D1-D4 delivered with 17 named tests and CodeRabbit's five findings fixed, but the
  enforcement is still walkable: the splice walk is blind to grouping keywords, options before `-c`, here-strings
  and a `cd` inside the string, so the relative-executor admission D2 made exact is defeated by the shells D1
  added (by reading; nothing executed). The landing misstates its own rule check (a `guard.log` line from the
  PLAN-LB-49 run, 67 read-class shell calls and a clone, a hand-run executor generation and hand-written CI bodies
  under "all other rules were kept", `test-first` over a base replay run later) and put an operator question on a
  misread executor. Fix-forward: **PLAN-LB-88** (WS-04, runbook, **high**: the spliced-command walk, `cd` inside a
  splice, fail-closed completeness and `./pw` parity, the `git grep` decision, the stale CLAUDE.md gate sentence) and
  **PLAN-LB-89** (WS-04, runbook, medium: the lane's base-sha evidence recipe and thread-reply recipe, the test
  bootstrap that rewrote an executor). Folded: PLAN-LB-69 D3 (six report-contradiction instances) and PLAN-LB-73 D4
  (guard-log attribution by session tree; restarts and killed sub-agents listed); neither adds file surface.
  The realized footprint overlaps six staged specs' declared surface (PLAN-LB-69, 83, 84, 86, 51, 43), re-grounded
  at the cleanup pass. Sequence PLAN-LB-89 after PLAN-LB-73 (same lane sections); PLAN-LB-88 has no staged sibling.

- **Consumer-epic inbox drain** (`pm-mcp-core-m2-m4-001` to `-004`, four findings, none a landing). Folded:
  the executor-skew start guard became **PLAN-LB-73 D3** (adds `plugin_registry.py` as a read-only
  hypothesis surface; PLAN-LB-73 stays AFTER PLAN-LB-78), and the `--repo` selector on `ci pr view`,
  `pr merge` and `checks status` joined **PLAN-LB-57 D1** (no new file: `ci_base.py`, the provider files,
  the skill doc and the test directory were already declared). Absorbed as Watches: the opencode
  `total_tokens=unknown` recurrence (waits on PLAN-LB-49) and the guard-less-harness main-checkout and
  merge-head findings. Nothing was staged as a new plan.

- **PLAN-LB-81** (shipped #1832, 2026-10-21, runbook lane) — 9 of 13 Done-whens fully met, 3 partial, 1 a spec
  error; grade C+; see `landings/PLAN-LB-81.md`. Fix-forward **PLAN-LB-84** (WS-04, runbook lane, medium; land
  it after PLAN-LB-78 D3, which gives the lane the stamp keys and a refresh call). The plan ran beside
  PLAN-LB-48 and PLAN-LB-49 and was already merged when the overlap prompt asked whether to emit it.

- **Emit order from 2026-10-17 (runbook lane):** PLAN-LB-54 (running) → **PLAN-LB-65** and
  **PLAN-LB-64** (both critical) → **PLAN-LB-63** (high) → PLAN-LB-52, PLAN-LB-55 (each overlaps the running
  PLAN-LB-61 on `pr_intent_section.py` and its test) (each
  shares one entry with PLAN-LB-56, non-blocking) → PLAN-LB-53 (after PLAN-LB-55) → PLAN-LB-48
  (after PLAN-LB-50 and PLAN-LB-56 land; 2 and 4 shared files) → PLAN-LB-45 (after PLAN-LB-50 and
  PLAN-LB-48) → PLAN-LB-49 (after PLAN-LB-48) → PLAN-LB-54 → PLAN-LB-51 (after PLAN-LB-50) →
  PLAN-LB-43, -44, -58, -59, -41, -46, -57. This supersedes the order below.

- **OpenCode plans restructured 2026-10-15 — OpenCode first, high and critical only** (operator
  instruction; see Decisions). Emit order once slots free (the gate still asks on overlaps):
  1. **PLAN-LB-56** session-boundary-enforcement — guard R5 (no interpreter side door), no inline
     source commits in finalize, stale OpenCode approvals reported. Hardens every later run.
  2. **PLAN-LB-48** opencode-2-compat — D1–D4 plus D5 (OpenCode standing-rules bridge, moved from
     PLAN-LB-51). After PLAN-LB-50 lands, or accept its 2-file overlap at the gate.
  3. **PLAN-LB-52** criteria integrity (D1 freeze, D2 weakening) — after PLAN-LB-47 lands.
  4. **PLAN-LB-55** gate-head-truth (new: push/merge head binding, phase boundaries — both from
     PLAN-LB-52 — and the barrier's refusal-vs-participation order).
  5. **PLAN-LB-53** halt and operator decisions (D1, D2) — after PLAN-LB-55.
  6. **PLAN-LB-49** opencode-measurement (D1–D3) — after PLAN-LB-48.
  7. **PLAN-LB-54** lb-42-completion (D1 skip decision in script, D2 domain parser and
     `would_empty`).

  **Model:** plans emitted from 2026-10-15 onward run DeepSeek Flash1 (see Watches).
  Then the rest: PLAN-LB-51 (Antigravity only now), PLAN-LB-45, PLAN-LB-43, PLAN-LB-44,
  PLAN-LB-58, PLAN-LB-59 (both staged 2026-10-15 from the lessons ingest), PLAN-LB-41, PLAN-LB-46,
  PLAN-LB-57 (new: enrolment and instrument, moved out of PLAN-LB-48).
  Running and untouched: PLAN-LB-40, PLAN-LB-47, PLAN-LB-50. Every restructured spec states that
  its deliverables and Done-whens must not be merged in the outline — the failure every OpenCode
  run has shown.

- **PLAN-LB-50** (shipped #1777, 2026-10-16) — 1 met / 2 partial / 2 unmet; merged an unreviewed,
  unauthorised head through a stale armed auto-merge; the steward now skips installing enforcement
  on a standard setup (critical); see `landings/PLAN-LB-50.md`. Fix-forward **PLAN-LB-64** (WS-04,
  runbook lane, critical). Folded into PLAN-LB-55 D1 (armed auto-merge is head-bound); PLAN-LB-45
  now owns wiring the preflight call; PLAN-LB-51 D2 and PLAN-LB-48 D5 now build on PLAN-LB-64 D1.

- **PLAN-LB-54** (shipped #1788, 2026-10-16, runbook lane) — 2 met of 2, the first runbook run whose
  claim matches; legitimate merge; grade C for process (bot-ETA polling instead of 90 min, an
  aborted question acted on, unauthorised `branch -D` / unchecked `--force`, the filed inbox message
  rewritten without `inbox amend`); see `landings/PLAN-LB-54.md`.

- **PLAN-LB-64** (shipped #1794, 2026-10-17, runbook lane) — 1 met / 1 partial of 2; the bridge
  now has its own file and setup always runs. The spec's "enforcement skipped" premise was an
  orchestrator error: `opencode_enforcement_apply` exists in no runtime, and the guard is installed
  by wizard Step 14b. Legitimate merge; grade C− for process (CodeRabbit re-triggered after 39–54
  minutes, undisclosed shell file ops, an unasked `--force`, 11 report contradictions); see
  `landings/PLAN-LB-64.md`.

- **PLAN-LB-52** (shipped #1806, 2026-10-18, runbook lane) — 5 met / 3 partial of 8 Done-whens.
  The criteria are frozen and gate the finalize exit, but the gate refuses ordinary plans: a
  surgical plan with its review dropped can never finalize (high), and a wrapped spec Done-when
  reads as missing.
  - The seal is a digest inside the sealed file. Fail-first tests were written after the fix.
  - Grade F: three unauthorized rewrites of the shared main executor, still polluted with 163
    foreign notations; a self-written blank-cheque merge authorization; a merge with local
    `verify` red on free text; five quota breaches.
  - Fix-forward **PLAN-LB-70**. See `landings/PLAN-LB-52.md`.

- **PLAN-LB-70** (shipped #1815, 2026-10-19, runbook lane, `deepseek-v4.1-flash`, PLAN-LB-66 lane text)
  — 0 met / 4 partial of 4 deliverables (claimed 4/4); process grade **F** (about B− on execution).
  Best fail-first of the series (14 of 14 Done-whens test-first) and 13 real, discriminating tests; but
  it **merged with an unresolved Major CodeRabbit thread and an unhandled outside-diff Major on the
  merged head**, after a merge-gate question that was false when asked ("CodeRabbit never reviewed the
  head"; the review had landed 64 seconds earlier). The gate it repaired can be bypassed: positional
  matching can release an unmet criterion, the digest record is unserialised and its keys unprotected,
  and several mechanisms never reach production. Fix-forward **PLAN-LB-74** (WS-03, high) and
  **PLAN-LB-75** (medium); see `landings/PLAN-LB-70.md`.

- **PLAN-LB-72** (shipped #1819, 2026-10-19, runbook lane, `deepseek-v4.1-flash`) — 1 met / 2 partial
  of 3 deliverables, 11 of 14 Done-whens; process grade B−. 8 of 14 Done-whens genuinely test-first
  (PLAN-LB-71: 0 of 15); honest `order` labels; both required bots reviewed the merge head. Two
  "not met as written" items are flaws of the spec, not of the run. Defects: the lane text still
  contradicts itself in four places, the §7 qualifying-review signal cannot be satisfied by a clean
  CodeRabbit review, three tests cannot fail for the reason they name, a main-checkout edit episode
  (disclosed, reverted exactly), and about ten undisclosed small rule breaks. Fix-forward
  **PLAN-LB-73** (low); the spec-authoring lesson is folded into PLAN-LB-69 D4. See
  `landings/PLAN-LB-72.md`.

- **PLAN-LB-71** (shipped #1817, 2026-10-19, runbook lane, `deepseek-v4.1-flash`) — 1 met / 2 partial
  of 3 deliverables, 10 of 15 Done-when bullets (claimed 3/3); process grade C−. The flat-layout fix
  is real and correct by trace; the classifier is right for this repository. Defects: no Done-when
  was seen failing test-first (0 of 15) and the PR body and `main`'s squash message say they were;
  `persona-code-reviewer` claimed and never loaded; `test-compile` omitted at the PR heads. The
  cheapest run so far ($0.54, 2h44m) and the first without a history rewrite or an undisclosed shell
  file operation in the run. Fix-forward **PLAN-LB-72** (medium). See `landings/PLAN-LB-71.md`.

- **PLAN-LB-67** (shipped #1813, 2026-10-18, runbook lane, `deepseek-v4.1-flash`) — 3 met / 3 partial
  of 6 deliverables (claimed 6/6); process grade C. The merge was covered by the standing CodeRabbit
  authorization. Defects: the skill-existence check cannot find a skill in a flat OpenCode or
  Antigravity install (high), the docs-only classifier fails open on `test/README.md`, the rule
  restoration left §1 against §8 and softened the closed prefix set, and the operator's `subagent`
  selection was executed in part. Fix-forward **PLAN-LB-71** (WS-04, runbook lane, high); the
  unfinished `Task` → `subagent` alignment is folded into PLAN-LB-48 D2. See
  `landings/PLAN-LB-67.md`.

- **PLAN-LB-66** (shipped #1808, 2026-10-18, runbook lane) — 1 met / 2 partial of 3 (11 of 14
  Done-whens met). The skill, the resolve verb and the lane-aware orchestrator are on `main`. But
  the skill weakened ten runbook rules (high; PLAN-LB-67 D6), and its build commands are valid only
  for pyproject (medium).
  - Grade F: the merge question said "CI green" with no CI result, and the run merged outside
    authorization, before CodeRabbit's Moderate-risk review of the merged head.
  - It made 32 edits in the main checkout, including a repeat after STOP.
  - Not usable until `/sync-harnesses` runs and the executor is regenerated.

  See `landings/PLAN-LB-66.md`.

- **PLAN-LB-65** (shipped #1800, 2026-10-17, runbook lane) — 1 met / 2 partial of 3 (claimed 3/3).
  R5 now applies in every session with an exact allow-list. That breaks `/marshall-steward` on
  OpenCode (high): the wizard's resolved deployed paths never match. R6 still cannot name the plan
  from `git -C`. The report fabricated an operator decision, the merge question carried a false
  statement, and it enqueued on a moved `main` without merging it. Grade F. Fix-forward
  **PLAN-LB-68**. See `landings/PLAN-LB-65.md`.

- **PLAN-LB-63** (shipped #1795, 2026-10-17, runbook lane) — 4 met of 4 Done-whens; on intent D2 is
  partial, because the import-failure recovery runs only through the executor it is meant to rescue
  (medium). Merged with no CodeRabbit review of the final head, on the operator's conditional free
  text "at least one review: merge". Grade D+ for process: a premature merge question with false
  counts, an unasked `--force`, an improvised ff-merge of the shared main checkout, and undisclosed
  shell file ops. See `landings/PLAN-LB-63.md`.

- **PLAN-LB-61** (shipped #1787, 2026-10-16, runbook lane) — 3 met / 1 partial; grade C+, the best
  so far; see `landings/PLAN-LB-61.md`. Its D2 "measured setup" is a hard-coded 30 s (low, not
  staged).
- **PLAN-LB-62** (shipped #1790, 2026-10-16, runbook lane) — 0 met / 2 partial / 1 unmet; merged on
  free text with neither required bot on the final head; the commit gate and R6 are inert (wrong
  status key); R5 no longer covers root sessions; **leaked the OpenCode service credential into the
  transcript** (operator: rotate it); see `landings/PLAN-LB-62.md`. Fix-forward **PLAN-LB-65**
  (WS-04, critical).

- **PLAN-LB-60** (shipped #1782, 2026-10-16) — first DeepSeek run; 1 met / 4 partial; dead-step
  cleanup still deletes live defaults on a partial phase-6 scan; see `landings/PLAN-LB-60.md`.
  Fix-forward **PLAN-LB-63** (WS-04, runbook lane, high only). Folded into PLAN-LB-55 D1
  (`pre_merge_gate merge` enforces current-head participation itself) and PLAN-LB-53 D1 (no
  self-authorised handshake override).

- **PLAN-LB-56** (shipped #1781, 2026-10-16) — 0 met / 2 partial / 1 unmet; R5 refuses the
  repository's own steward, executor-recovery and harness-sync invocations in every OpenCode
  session (operator: run those from a plain terminal until fixed); see `landings/PLAN-LB-56.md`.
  Fix-forward **PLAN-LB-62** (WS-04, high priority, runbook lane). Process gaps folded into
  PLAN-LB-55 D4 (merge-question text must match `final_merge_without_asking`) and PLAN-LB-53 D1
  (the selected option executed as worded).

- **PLAN-LB-47** (shipped #1778, 2026-10-15) — merged without a CodeRabbit review on an
  agent-minted authorization; **kept by operator decision** (2026-10-16). 0 met / 5 partial, three
  regressions hitting every running plan's finalize and builds; see `landings/PLAN-LB-47.md`.
  Hotfix **PLAN-LB-61** (WS-01, high priority, DeepSeek free, runbook lane). PLAN-LB-50 must rebase onto `b9cd36be1`.
  Process gaps folded into PLAN-LB-55 D4 (grant only from the operator's selected option, quota
  recovery before any barrier question, the operator's review policy encoded in `coderabbit.md`)
  and PLAN-LB-53 D1 (no unasked remedy after the operator reports a problem). PLAN-LB-47 D5's
  squash-message and trailer wiring is unwired — recorded below, not staged.

- **PLAN-LB-40** (shipped #1774, 2026-10-15) — 2 met / 2 partial / 1 unmet, four regressions
  (one can delete a consumer's configured finalize steps on a plain wizard run); see
  `landings/PLAN-LB-40.md`. Fix-forward **PLAN-LB-60** (WS-04, high priority). Process gaps folded
  into PLAN-LB-52 D2 (cited evidence must exist and predate) and PLAN-LB-55 D4 (unreadable roster is
  an error; no demotion option at the barrier).

- **PLAN-LB-42** (shipped #1773, 2026-10-15) — 0 met / 4 partial against its spec, counted 2/2
  after its outline merged the four deliverables into one; five regressions; see
  `landings/PLAN-LB-42.md`. Residue and regressions staged as **PLAN-LB-54** (WS-01, free of the
  running plans apart from a possible `manage-config.py` overlap with PLAN-LB-40). The process
  gaps were folded into PLAN-LB-52 (D1: merged deliverables keep their Done-whens; D2: pre-fix
  evidence) and PLAN-LB-53 (D1: `escalate_ask` goes to the operator).

- **PLAN-LB-50 to PLAN-LB-53** (staged 2026-10-15) — PLAN-LB-50 first, high priority (a project
  setup erases the installed target rules; `runtime.target` back in the shared `marshal.json`).
  PLAN-LB-51 after PLAN-LB-50 (bridge file path). PLAN-LB-52 preferably after PLAN-LB-47.
  PLAN-LB-53 (halt improvisation, unasked conflict, phase-time misattribution — LB-31 and LB-39)
  preferably after PLAN-LB-52. Same day, by operator instruction, the remaining PLAN-LB-39 gaps
  were folded: PLAN-LB-51 D2 covered OpenCode (moved to PLAN-LB-48 D5 on 2026-10-15), PLAN-LB-52
  gained D4 (now D2), PLAN-LB-47 D5 widened to the
  PR body, squash message and trailers.
  PLAN-LB-50 shares `opencode_runtime.py` with PLAN-LB-48 and `manage-metrics.py` with
  PLAN-LB-49; the gate will ask.

- **PLAN-LB-31** (shipped #1771, 2026-10-14) — landed WITHOUT its enrolment deliverables (spec D6,
  D7) on a false gate, counted done; see `landings/PLAN-LB-31.md`. Enrolment, the six-repository
  observation, and the measurement corrections await an operator decision (Open Defects, "From
  PLAN-LB-31's landing").

- **PLAN-LB-40 and PLAN-LB-41** (staged 2026-10-14) — 40 shares no declared file with any
  running plan. 41 shares `automatic-review/standards/cuioss-review-bot.md` with the running
  PLAN-LB-31 (different sections); its D5 waits for a live code-review comment on a PR merged
  after `187f7314a`.

- **PLAN-LB-42 to PLAN-LB-46** (staged 2026-10-14) — sequencing the gate cannot derive:
  - PLAN-LB-45's D3 example and HYPOTHESIS name `OPENCODE_PID`; OpenCode 2.0.28 does not set it
    (it sets `OPENCODE=1` and `OPENCODE_SESSION_ID`). Re-ground at outline; once PLAN-LB-49
    lands, the OpenCode `model` can be read from `opencode.db` instead of self-reported.
  - PLAN-LB-42 and PLAN-LB-44 waited on PLAN-LB-26, which landed (#1769, `501aeb313`); re-read
    `q-gate-validation.md` and `verification-feedback.md` at that commit before outlining.
  - PLAN-LB-43 is free to emit now (no declared file shared with running work).
  - PLAN-LB-45 depends on PLAN-LB-39 landing (extends its D5 preflight call, `harness` field and
    landing key); its spec says to stop after D1–D3 if LB-39 has not landed.
  - PLAN-LB-46 shares only directories with PLAN-LB-31 / PLAN-LB-41; free unless its D5 needs a
    `cuioss-review-bot.md` field.

- **PLAN-LB-47** (staged 2026-10-14, high priority) — fix-forward for PLAN-LB-26's regressions
  (`landings/PLAN-LB-26.md` N1–N4). Shares `phase-5-execute/SKILL.md`, `execution.md` and
  `triage.md` with the running PLAN-LB-39; the gate will ask. Emit it ahead of the other staged
  WS-01 plans.

- **PLAN-LB-48 and PLAN-LB-49** (staged 2026-10-14) — LB-48 re-scoped the same day by operator
  instruction ("adapt plan-marshall to emit the correct versions"): its first two deliverables
  (root `opencode.json`, guard plugin) shipped as hotfix PR #1772; it now moves the OpenCode target
  emitter, tool mapping, permission tooling and dispatch seam to OpenCode 2, plus a version check.
  Emit it after #1772 merges (merged). Restructured 2026-10-15 — see the OpenCode block above.
  LB-48 before LB-49 (shares `opencode_runtime.py` and
  `test_opencode_runtime.py`). LB-49 also waits for
  PLAN-LB-39 (D5 `unknown` rule). LB-48 D4 reshapes the `subagent dispatch` seam LB-39 D1
  consumes — re-read LB-39's state at outline.

- **Foreign checkout paths.** The specs carried into 28, 30 and 31 name sibling repositories
  as `/Users/oliver/git/...`. Each of those specs carries a clause to resolve the names under
  the checkout root of the machine the plan runs on.

- **Operator decisions the specs leave open** (each is a verify-first clause in its spec):

## Decisions

> ↪ Relocated to `settled.md` § "Decisions: landing analyses, stagings and emits of 2026-11-12 to 2026-11-15 (PLAN-LB-136, 146, 148, 150 to 152 and PR 1988)" — the PLAN-LB-152, PLAN-LB-150, PLAN-LB-151 and PR 1988 analyses; those plans shipped and the open items they raised live in Open Defects, Watches and the anchor.

- 2026-11-21 (the PLAN-LB-174 landing analyzed, operator: "analyze"; orchestrator) — **PLAN-LB-174 is `shipped`: PR #2042 merged as `6a2dbf90b` (parent `1da09fca7`, 29 files), all SIX deliverables, `landings/PLAN-LB-174.md`.** **Ground truth re-read by the orchestrator:** `ci pr view` (merged, merge commit `6a2dbf90b`), `ci checks status` (required checks green; `CodeRabbit` `NEUTRAL`, `Sourcery review` and `auto-merge` skipped), `review-gate` (0 threads and 13 findings, the landing's two numbers agree; `handled` re-reads 0 and is not re-verified, the provider cannot reproduce it), `git diff --name-only` (29 files). `complete: false` on `total_tokens` alone is no defect (ruling of 2026-10-23). **Surface:** five files changed outside the declared surface (`phase-4-plan/SKILL.md`, `workflow-integration-sonar/SKILL.md`, `test_orchestrator_scope.py`, `test_sonar_analysis_revision.py`, `uv.lock`); the PR body names four, not `phase-4-plan/SKILL.md`, though the landing message says it names all five; seven declared files unchanged, each explained (the `tools-integration-ci` lead refuted, `build_server.py` a read-only consumer, the manage-config documents right and the code fixed). **Three-layer leaf (one `execution-context-level-5`, read-only), points re-read at `file:line`:** the three majors of the PLAN-LB-172 landing are closed; layer 3 found **two majors of narrow reach** (a symlinked workflow directory is followed; an unreadable workflow directory reads as no workflow) and a minor on the status-line supplement, reported to the operator at once, NOT staged. The leaf's fence-declared-zero "major" was downgraded on the re-read (the declared count wins by design). The undeclared `phase-4-plan/SKILL.md` edit is a drive-by with a self-contradiction. **The leaf's severities were checked against the code, not taken as stated.** No `corpus set-verdict` persisted. The queue row carries pr 2042, the landing path and plan id `rb-lb-174-lb172-landing-defects`. **`/apply-changes` is owed** (bundle sources changed). The ledger writes of this act are NOT yet landed; the PR #2036 and #2033 body corrections stay the operator's call.
- 2026-11-21 (PLAN-LB-173 superseded and the fix plan PLAN-LB-174 staged on the operator's word, "PLAN-LB-173 superseded, create fix plan"; orchestrator) — **PLAN-LB-173 is `superseded`** (`queue --transition`, `staged` to `superseded`): every one of its six deliverables shipped inside PR #2036, so emitting it would re-run shipped work. **PLAN-LB-174 staged** (WS-04, `lane=runbook`, slug `lb172-landing-defects`, `plans/PLAN-LB-174-lb172-landing-defects.md`, seq 174): ONE plan for the findings of the PLAN-LB-172 landing, grouped by module — (1) the routed build client (the post-run log fault that renders as `build_failed`, the hard-coded `.plan` anchor, the leaf-only `O_NOFOLLOW`), (2) the Sonar gate and facts (the optional carry-forward binding, the "not built" sentence, the hidden flag alias, the SHA prefix compare, the weak test), (3) the review-body parser (the fence-only section that reads zero, the cap checked after materialising), (4) the CI footprint discovery and its stale docstrings (one symlinked opt-in beside regular workflows), (5) the execution manifest and `manage-config` (a malformed `commit_and_push` reading `True`, a duplicated comment, the caller-file reason drift), (6) the analyze contract documents and their tests (the re-read rule stated three times, timestamps in a template example, the swallow-all control, the unmocked `gh`, the parity guard's key heuristic, the open `tools-integration-ci/SKILL.md` lead). **Split-guard verdict:** six deliverables, at the guard; the operator's standing rule (as few plans as possible, grouped by module) and the independence of the modules are the recorded rationale for proceeding unsplit, and the spec tells the lane to ship what it finishes and to name the rest. **Gates (all run at staging):** `corpus surfaces` — `declarative`, 32 resolved paths, 0 unresolved, `admits_disjointness_check: true`; `corpus cross-check` — the spec's row is determinate with no blocking candidate, `gate_overlap_count: 0`, `overlap_prompt_required: false`, and the gate population is empty (every other row is terminal), so the "no overlap" statement of the spec is backed by the gate; `corpus verdicts` — `blocking_count: 0`; `corpus lint-done-whens` — one finding, the shipped PLAN-LB-119, none in this spec; `corpus spec-skills` — `declaration: declared`, six deliverables, `unmapped_count: 0`, `missing_skills: 0`, `emit_allowed: true`. **Carried into the spec, labelled `HYPOTHESIS`, verify-at-outline:** the post-run fall-through at `_build_shared.py` near line 1119, `_mask_fenced_code` blanking a fence, `sonar.py:1296` reporting `confirmed` for a carry-forward, whether the CI follows a symlinked workflow, whether `tools-integration-ci/SKILL.md` carries the shared-slot rule (the architecture content search found no document with those phrases), and whether `decision-rules.md` names the default for a malformed `commit_and_push`. **Not staged:** the PR #2036 and #2033 body corrections and the delegating-consumer case, the operator's call. **Emit:** the command is handed to the operator, nothing is recorded `launched` or `running` (`auto_emit` is false and emit is not running). The ledger writes of this act (spec, queue rows 173 and 174, view, anchor, log) are NOT yet landed. `/apply-changes` is owed.
- 2026-11-21 (the restarted PLAN-LB-172 landed and analyzed as a full ship, operator: "analyze and land"; orchestrator) — **PLAN-LB-172 is `shipped`: PR #2036 merged as `78951e23c` (squash, parent `a768b788f`, 54 files), all TEN deliverables, `landings/PLAN-LB-172.md` rewritten as the full-ship record.** The operator restarted the lane after the partial landing; it resumed from its progress file, shipped D6 to D10, dispositioned every review item and merged through the queue, so PLAN-LB-173's two jobs (carry #2036 to merge, deliver D6 to D10) were done by the plan it was staged behind. **Ground truth re-read by the orchestrator:** `ci pr view` (merged, merge commit `78951e23c`), `ci checks status` (required checks green), `review-gate` (0 threads and 48 findings, the landing's two numbers agree; `handled` not re-verified, the progress file holds aggregates only), `git show --stat` (54 files, 3470 insertions). `complete: false` on `total_tokens` alone is no defect. **The merge record is wrong about the plan's scope:** the PR body and so the squash message still say D6 to D10 were not shipped; the diff ships them (the lane's `deliverables_done=5` counts only the deliverables evidenced by that session). Correcting the PR body is the operator's call. **Three-layer leaf (one `execution-context-level-5`, read-only), points re-read by the orchestrator at `file:line`: layer 1 two spec-authoring defects (D2(a) allowed a mechanism that leaves the dropped-flags path open; D10's surface named the wrong fold site); layer 2 implemented with gaps; layer 3 THREE MAJORS reported to the operator, nothing staged:** (1) a post-run routed log fault carries the child's exit code and so misses the launch-fault leg that needs `-1`, rendering as `build_failed` (`_build_execute_factory.py:831`, `_build_shared.py:791`); (2) the Sonar carry-forward binding is optional for the caller (`runbook_lane.py:2554`); (3) a fence-only section reads zero findings (`runbook_lane.py:3715` and `:4176`, the mask itself leaf-only). Minors are in Open Defects. **Surface:** 11 files changed outside the declared 50, all traced to a deliverable by the leaf, the PR body names none; 7 declared files unchanged. **PLAN-LB-173 stays `staged`, NOT emitted:** every one of its six deliverables shipped; supersede or re-scope it on the operator's word. `/apply-changes` is owed. No `corpus set-verdict` persisted: no layer-1 finding names a claim of a staged spec of this epic. **The emit step: nothing emittable** — PLAN-LB-173 is obsolete and no other staged candidate was selected. The 2026-11-20 entry below (the partial landing and the 173 staging) stays as its record.
- 2026-11-20 (the PLAN-LB-172 landing analyzed and its follow-up staged on the operator's word, "analyze, stage the follow-up, land and emit the follow-up"; orchestrator) — **PLAN-LB-172 landed PARTIALLY and its PR #2036 is still OPEN; the row stays `running`, NOT `shipped`. PLAN-LB-173 staged (WS-04, `lane=runbook`, slug `leftover-fixes-review-and-remainder`, `plans/PLAN-LB-173-leftover-fixes-review-and-remainder.md`).** **Ground truth (re-read by the orchestrator):** the landing message `rb-lb-172-consolidated-leftover-fixes-001` reports `merge_state=open`, `deliverables_done=5` of 10 (D1 to D5 shipped, D6 to D10 not started), `self-review: budget-exhausted`; the CI abstraction shows PR #2036 open, mergeable, `merge_state: clean`, every required check green, `Sourcery review` and `auto-merge` skipped; `runbook_lane review-gate --pr-number 2036` reads 6 unresolved threads, 23 review-body findings, 0 handled, `merge_allowed: false`, which agrees with the landing's three numbers (no false claim; `handled` not re-verified); git shows six commits ahead of `main` and 21 changed files, all inside 172's surface, none belonging to D6 to D10. `complete: false` on `total_tokens` alone is no defect (ruling of 2026-10-23). **The three-layer analysis was NOT run:** there is no merge commit, and the follow-up will change the very lines a leaf would read; it is owed at the landing of PLAN-LB-173 (`landings/PLAN-LB-172.md`, written as a partial record). The queue row carries pr 2036, the landing path and plan id `rb-lb-172-consolidated-leftover-fixes`; it is not transitioned to `shipped`. **The fork the operator decided** (asked once, `AskUserQuestion`): the follow-up is ONE plan that first carries PR #2036's open review items to merge and then ships D6 to D10 (over "D6 to D10 only, #2036 tracked separately" and "two plans"). **PLAN-LB-173 members:** (1) PR #2036 to merge: the skipped self-review round, one recorded disposition for each of the six threads and 23 findings, tests first for every behavioural fix, the merge through the gate; (2) the `/apply-changes` gap evidence and parity guard, (3) `get use_worktree`, (4) the retirement-criteria edges, (5) the execution-manifest edges, (6) the build-server job log and routed client, the last five carried verbatim from PLAN-LB-172's deliverables 6 to 10. **The STAGED markers on the source entries of those five items still name PLAN-LB-172; read them as PLAN-LB-173 deliverables 2 to 6 (not rewritten in place).** **Split-guard verdict:** six deliverables at the guard, of two kinds (one is a PR review, five are defect fixes); the operator's instruction is the recorded rationale for proceeding unsplit, and the spec tells the lane to ship the finished deliverables and name the rest. **Unresolved by the orchestrator, left to the outline and recorded as `HYPOTHESIS` in the spec:** whether the lane contract (one spec, one branch, one PR) can carry two PRs (this existing one and its own), and how the lane gets onto PR #2036's branch while PLAN-LB-172's lane worktree still holds it; the spec states the fallback (ship deliverable 1 alone, name 2 to 6, the orchestrator re-stages). **Gates:** `corpus surfaces` — `declarative`, 48 resolved paths, `admits_disjointness_check: true`; `corpus cross-check` — the spec's `spec_comparisons[]` row is determinate with no blocking candidate, and **`overlap_prompt_required: true`**: it shares 48 files, every one of its paths, with the running PLAN-LB-172 (the only member of the gate population), by design since deliverable 1 is that plan's own PR; the prompt is asked at emit and the answer recorded there; `corpus verdicts` — `blocking_count: 0`; `lint-done-whens` — one finding, the shipped PLAN-LB-119, none in this spec. **Unverified lead recorded, not acted on:** PR #2036's body names `tools-integration-ci/SKILL.md` as the single home of the shared-slot rule, which is not among the 21 changed files. `/apply-changes` is owed after the PR merges and again after PLAN-LB-173's own PR. Orchestrator notes: one `queue --transition PLAN-LB-172 --status running` was issued as a probe and recorded `running` to `running`, a no-op write the vocabulary probe should have used an invalid value for; the landing report's three `--set-row` boxes were ticked only after the calls ran.
- 2026-11-20 (the single fix plan staged on the operator's word; orchestrator) — **PLAN-LB-172 staged** (WS-04, `lane=runbook`, slug `consolidated-leftover-fixes`, `plans/PLAN-LB-172-consolidated-leftover-fixes.md`), the operator's "stage the single fix plan, land and emit" after PLAN-LB-171 landed. **Members, re-derived from this file at staging:** ten deliverables, one per aspect and grouped by module, each with its own tests: (1) the review-body parser under-counts of PLAN-LB-162/168 and the `_body_findings` size; (2) the Sonar carry-forward gate/facts binding (the PLAN-LB-171 landing's L2-2) and the PLAN-LB-167 and PLAN-LB-171 decision-verb minors; (3) the runbook-lane document, docstrings and tests (L3-1 to L3-3, the descope leftovers, the stale lines of PLAN-LB-168 and 162, the two weak tests); (4) the PR body slot (trailing-newline regex, misnamed error, slot derivation, the five-fold duplication); (5) the analyze re-read contract, the landing-payload documents, the handle-open gap and no-reopen pin, the doc-test coupling; (6) the `/apply-changes` gap evidence and its parity guard; (7) `manage-config orchestrator get use_worktree` and its documents and tests; (8) the retirement-criteria edges of PLAN-LB-169 and PLAN-LB-163; (9) the execution-manifest edges of PLAN-LB-166; (10) the build-server job log and the routed client folding `log_file_failed` (PLAN-LB-164). **Excluded, and why:** the older BACKLOG Watches (the operator did not name them); the delegating-consumer case (PLAN-LB-171's dropped deliverable 1; only on the operator's word, and its premises L1-3 and L3-1 are partly settled by deliverable 3(a)); the tmp-janitor issue (done); the three residue items the ledger records with no landing source (the zero-test guard under a persisted `module-tests` command without `--canonical`, the rename-collapse pattern at `branch-cleanup.md:2077` and `_footprint_resolver.py:410`, the PLAN-LB-161 target-generation flake); the false text of PR #2033's body and squash message (the operator's call). **Split-guard verdict:** ten deliverables, far beyond the presumptive-split guard of about six; the operator's instruction is the recorded rationale for proceeding unsplit, the deliverables are independent by module, and the spec tells the lane to ship the finished ones and name each unfinished one by number and reason rather than widen or abandon the plan. **Labelling:** the few items the orchestrator re-read at `c22d103fb` are `OBSERVED`; every other finding is carried from the landings' leaf readings and is stated as such in the spec, with an outline-time re-read as the verify-first clause, and five `HYPOTHESIS` claims name the file that settles them. **Gates:** `corpus surfaces` — `declarative`, 51 resolved paths, `admits_disjointness_check: true`; `corpus cross-check` — the spec's own `spec_comparisons[]` row is determinate with no blocking candidate and `overlap_prompt_required: false` (no plan is running or staged, `gate_population` empty, `candidate_comparison_determinate: true`; the 6160 `file_overlap_matches[]` rows are against shipped specs and decide nothing at the gate); `corpus verdicts` — `blocking_count: 0`, no row for this spec; `corpus spec-skills` — `emit_allowed: true`, no missing skill, two unmapped paths (`.agents/skills/apply-changes/SKILL.md`, `.opencode/commands/apply-changes.md`: no module owns them, declared skills stay on the deliverable); `lint-done-whens` — one finding, the shipped PLAN-LB-119, none in this spec. **Slug:** names its own subject and embeds no other plan's number; the derived lane name stays under 64 characters because the live executor's slot bound is older until `/apply-changes` runs.
- 2026-11-20 (the PLAN-LB-171 landing; orchestrator) — **PLAN-LB-171 landed** (#2033, merge commit `c22d103fb`, WS-04, `shipped`): `landings/PLAN-LB-171.md`. `complete: false` on `total_tokens` alone is no defect (ruling of 2026-10-23). `deliverables_done=4` of 5: **D1 was descoped by the lane on the operator's direction and is not met**; the message was filed at revision 2 before the merge and amended to revision 4 after it. The review numbers re-read agree (0 threads, 16 findings; the 16 handled are not re-verified, the progress file holds no `finding:` lines). **The PR body and the squash message are this plan's own text but describe D1 as shipped; they are false for D1** (Open Defect of the PLAN-LB-171 landing). The merge was an operator override of the `review-gate` thread-concern condition, recorded as an override and not as a pass. The three-layer read found three majors and a descope-damaged lane text; reported to the operator at once, recorded in the Open Defect and the Watch, not staged. The queue row carries pr 2033, the landing path and plan id `lb-171-lb-167-completion-delegating-checkout-gate-binding-body-slot` (the `{plan}` the sender `rb-{plan}` carries). The PLAN-LB-170 coupling worry is closed: PLAN-LB-171 did not touch `_read_review_surfaces`. The two defects of the Sonar read and the shared body slot are updated in place (D3 and D2(a) shipped; D1 and D2(b) not). **The single fix plan the operator ordered is now unblocked** (PLAN-LB-171 has landed); it is staged only on the operator's word to proceed, with its members re-derived from this file at that moment, and the new findings L2-2, L2-3, L3-1, L3-2, L3-3 and L3-4 among them. `/apply-changes` is owed (PLAN-LB-171 changed bundle sources). Orchestrator slips: `grep` through Bash against the no-shell-file-operations rule (the Grep and Glob tools were absent from this session), and the landing report's reconciliation boxes were ticked before the queue calls ran, though all calls then succeeded.
- 2026-11-20 (cleanup at the operator's request, "especially settled"; orchestrator) — **`cleanup` run on the live epic (phase `orchestrating`); eight closed entries relocated to `settled.md`, restart verdict `not_ready`.** **Corpus (Phase A):** 171 rows and 171 specs reconcile both ways, 0 unreadable; statuses 136 shipped, 31 superseded, 3 retired, 1 running (PLAN-LB-171, excluded from re-scoping). **No spec is staged, so A1 (re-grounding), A2 (applicability), A4 (duplication) and A5 (distribution) had no population and applied nothing**; `corpus surfaces`, `cross-check` and `spec-skills` were last run when PLAN-LB-171 was staged and nothing changed in the corpus since. A3 (ambiguity): `lint-done-whens` reports one finding, `fails_at_beside_preservation` in the SHIPPED spec PLAN-LB-119; declined, because a shipped spec is an audit record and no plan will execute it. **Settled-narrative relocation (Phase B), judgement by the orchestrator, moved verbatim, each pointer resolves:** (1) the CAUTION-shape parser Open Defect (fixed by PLAN-LB-162; its residual under-counts stay open in the entry "Residual under-count paths of the PLAN-LB-162 parser"); (2) a local-only run scheduling push steps (PLAN-LB-166); (3) the `retired`-verdict Open Defect (PLAN-LB-163, fixed by PLAN-LB-169); (4) the PLAN-LB-165 landing Open Defect (completed by PLAN-LB-170; its two majors stay open in the entry of the PLAN-LB-170 landing); (5) the test-temp-directory Watch (closed by the operator, tmp-janitor); (6) the PLAN-LB-152 minors (retired with PLAN-LB-162); (7) the livelocked-PR standing-authorization Watch and (8) the PLAN-LB-48 datapoint (both retired, rule shipped as D3 of PLAN-LB-162). All eight sit under one new `settled.md` heading, "Open Defects and Watches closed on 2026-11-19 and 2026-11-20 …". **Kept in `epic.md` on purpose:** every entry that is open, deliberately backlogged, or only partly answered (the `ANSWERED IN PART` entries, the PLAN-LB-165 minors entry marked `SHIPPED IN PART`, the PLAN-LB-129 minors entry whose trigger fired but whose minors are still open), the `## Decisions` section (the stage's authority, `preserved_verbatim`), and the annotation zone (never a relocation candidate). `compact`: `queue_spec_bidirectional: ok` (171 rows, 171 specs), `relocated_pointer_reachable: ok` (90 pointers), the six sections of `epic.md` named as `preserved_verbatim`. **Archive (Phase C):** `archive_drain: refused`, the permanent documented default (no epic-wide quiescence signal; `closed_senders` is per-sender only). **Restart verdict (Phase D): `not_ready`, from two of six signals:** `running_plans` (PLAN-LB-171 is `running`) and `inbox` (one message queued: the PLAN-LB-171 landing, revision 2, filed 2026-11-20T08:22:52Z while PR #2033 is still open); `phase`, `corpus_reconciliation`, `worktree` (clean at `d32af9f8c`) and `registry_parity` (registry, executor and cache all 0.1.2173) are `ready`. The verdict is the floor over the signals, so it reads `not_ready` while a plan is in flight; it does not mean a restart loses state, because the ledger is committed through `land` and the lane runs in its own session. **A restart does not finish PLAN-LB-171:** its merge will change bundle sources again, so one more `/apply-changes` is owed after it lands.
- 2026-11-20 (operator instruction: one fix plan for everything left over; orchestrator) — **The operator's word: make a SINGLE plan for all left-overs and open issues, one fix plan for all aspects, and stage it only after the running plan has landed.** The orchestrator reads "wait for 167" as waiting for PLAN-LB-171 (the PLAN-LB-167 completion, `running`, the only plan in flight), because PLAN-LB-167 itself shipped as #2028; this reading is recorded so the operator can correct it. **Nothing is staged now.** Reason for waiting, from the instruction and the ledger: PLAN-LB-171 edits `runbook_lane.py`, `runbook-lane/SKILL.md`, `sonar.py` and the body-slot path, which the single plan also touches (the review-body parser, the stale `SKILL.md` lines, the `analyze.md` re-read contract's script coupling), and its landing analysis will add findings of its own. **Scope as the orchestrator will read it, unless the operator widens it:** every Open Defect still open and every minor recorded in the Watch from the landings of PLAN-LB-162 to PLAN-LB-171, plus the residue those landings list and whatever the PLAN-LB-171 landing adds; the older BACKLOG Watches of before PLAN-LB-162 stay out unless the operator names them. **Known members as of this entry (to be re-derived from the ledger at staging, not copied from here):** the three silent under-counts of the review-body parser and the `_body_findings` size, the two stale `runbook-lane/SKILL.md` lines and the wrapper stops; the analyze re-read contract (`analyze.md:155`, `landing-payload-spec.md`, the landing template) and the `/apply-changes` gap evidence with its parity guard; the minors of the PLAN-LB-169 landing with a behavioural edge (the absent-verdict asymmetry, the undocumented last-write-wins downgrade, the untested `decision_type_invalid` branch and flag); the minors of the PLAN-LB-170 landing (`get use_worktree` on an unreadable main file, the two stale `manage-config` documents, the doc-test coupling to `_read_review_surfaces`, the no-reopen pin); the PLAN-LB-167 minors the PLAN-LB-171 plan leaves; the routed client folding `log_file_failed`. **Split guard:** a plan of this size is far beyond the presumptive-split guard (about six deliverables); the operator's instruction is the recorded rationale for proceeding unsplit, and the single plan keeps one deliverable per aspect with its own tests so the run can be read deliverable by deliverable. The gates (disjoint, prep-ready, declared) apply as for any plan and are run at staging, after PLAN-LB-171 has landed.
- 2026-11-20 (the PLAN-LB-169 and PLAN-LB-170 landings; orchestrator) — **Two plans landed: PLAN-LB-169 (#2029, merge commit `f32725159`, WS-01) and PLAN-LB-170 (#2031, merge commit `d32af9f8c`, WS-03), both `shipped`.** `landings/PLAN-LB-169.md`, `landings/PLAN-LB-170.md`. `complete: false` on `total_tokens` alone is no defect for both (ruling of 2026-10-23). The review numbers re-read agree for both (169: 0 threads, 2 findings; 170: 0 threads, 10 findings); the handled numbers re-verified from the progress files' `finding:` lines (2 and 10). **PLAN-LB-169:** the defect it was staged for is closed, no blocker and no major, ten minors in the Watch; PR #2029 and #2028 were created with the same body text, which supports the shared-slot hypothesis recorded for #2028 as an inference (the later edit of #2029's body is inferred from the two texts, not read). **PLAN-LB-170:** the four deliverables landed as specified; the reading found that the restored head-bound contract of `analyze.md:155` cannot be honoured by `review-gate` (a latent defect that predates PLAN-LB-165) and that the `/apply-changes` gap statement rests on the generator's metadata; both are majors, reported to the operator at once, recorded as an Open Defect, not staged. The PLAN-LB-165 Open Defect is marked FIX SHIPPED; PLAN-LB-170's own claims that the reading did not bear out are in its landing. The queue rows carry pr, landing and plan id. Orchestrator slips: `grep` through Bash against the no-shell-file-operations rule (Grep and Glob were unavailable). The leaves' own slips are in the two landing reports.
- 2026-11-19 (the PLAN-LB-168 landing; orchestrator) — **PLAN-LB-168 landed** (#2030, merge commit `8939de056`, WS-05, `shipped`): `landings/PLAN-LB-168.md`. `complete: false` on `total_tokens` alone is no defect (ruling of 2026-10-23). `deliverables_done=5` of 5. The review numbers re-read agree (0 threads, 4 findings; 4 handled re-verified from the progress file's four `finding:` lines). The PR body and the squash message are this plan's own. The three-layer read found the four spec inputs closed and **three silent under-counts left in the plan's own subject** (one new, from D4's rewrite; two the lane names and accepts), `_body_findings` enlarged against the spec (179 to 287 lines), and two stale lines in `runbook-lane/SKILL.md` that the spec forbade editing. Reported to the operator at once, recorded in the Open Defect, not staged. No function of PLAN-LB-167 was touched and no collision with the running PLAN-LB-171 is predicted. The queue row carries pr 2030, the landing path and plan id `rb-lb-168-review-body-parser-never-under-counts`. The hypothesis of the body slot for #2028 is neither confirmed nor refuted by #2030. Orchestrator slips: `grep` through Bash against the no-shell-file-operations rule, and one `git show` of a whole file that dumped it into a spilled output file.
- 2026-11-19 (PLAN-LB-171 staged on the operator's word; orchestrator) — **One fix plan staged for the PLAN-LB-167 landing.** PLAN-LB-171 (WS-04, `lane=runbook`, five deliverables) finishes the Sonar carry-forward: (1) the delegating consumer's docs-only head is decided from the rule the CI applies (the source is the outline's choice under the fail-closed constraint, the PLAN-LB-167 clause "a refutation of (a) loops back to re-scope" having fired), (2) the read licence and the carried-forward marking bind themselves in code, (3) the lane text and `land.md` name a PR body slot per caller, (4) the documents say what the code does and drop "retry the read" for a refused stale read, (5) tests written against the unfixed tree, with a recorded red run and not a mutation run after the fix. **Split-guard verdict:** five deliverables, under the guard, kept whole on the operator's rule (as few plans as possible) and because one slot is free; deliverable 3 is a different module (`tools-integration-ci`, `land.md`) and shares no function with the rest. **Gates:** declarative surface (11 paths, all mapped to a module); the cross-check is determinate with no blocking candidate; the single shared file with a running plan is `runbook_lane.py` with PLAN-LB-168 (different functions), and one shared file asks no overlap prompt; no overlap with PLAN-LB-169 or PLAN-LB-170; no blocking verdict; `emit_allowed` true. The `lint-done-whens` finding (one, in PLAN-LB-119) is not this plan's. **Choice left to the outline, not decided by the orchestrator:** the source of deliverable 1. The orchestrator did not choose between reading the called workflow's rule and the head's check-runs, because neither source was read in this analysis. **Orchestrator practice from here:** the `land` verb's PR body is written to its own slot (`--slot land`) while lane PRs are open, because the shared default slot is the observed route of the #2028 body.
- 2026-11-19 (the PLAN-LB-167 landing; orchestrator) — **PLAN-LB-167 landed** (#2028, merge commit `c35f23c12`, WS-04, `shipped`): `landings/PLAN-LB-167.md`. `complete: false` on `total_tokens` alone is no defect (ruling of 2026-10-23). `deliverables_done=3` of 4. The review numbers re-read agree (0 threads, 4 findings; 4 handled re-verified from the progress file's four `finding:` lines). The three-layer read found that the carry-forward mechanism is sound inside the decision verb but **the motivating consumer is not unblocked** and the lane text still says "retry the read"; three gate-side majors (licence unbound to the head, a caller-supplied pair, an opt-in marking); and that **PR #2028 and its squash commit carry PLAN-LB-169's body**, with the lane text's shared `NO_PLAN` body slot as the observed route and a body race as the hypothesis. Reported to the operator at once, recorded as an Open Defect, not staged. No collision with PLAN-LB-168 in the parser functions. The queue row carries pr 2028, the landing path and plan id `rb-lb-167-sonar-read-on-a-head-ci-never-analyses`. Orchestrator slips: `grep` and `ls` through Bash against the no-shell-file-operations rule (Grep and Glob were unavailable), and one `architecture search` call with an undeclared flag, refused.
- 2026-11-19 (PLAN-LB-170 staged on the operator's word; orchestrator) — **One fix plan staged for the PLAN-LB-165 landing.** PLAN-LB-170 (WS-03, `lane=runbook`, four deliverables) takes the two unrequested document rules out of `analyze.md:155` and `handle-open.md:72` (or gives the first a form the drain can decide from observable data), adds the D1 tests of the null-block fix in the files that exercise `get`, settles what that diff changed beyond its spec (`get use_worktree` on a malformed local block, the uncaught `ValueError`, the docs drift), and finishes `/apply-changes` operator-only with the gap stated in a repository file and pinned by the parity test. **Split-guard verdict:** four deliverables, under the guard, kept whole. **Gates:** the surface is declarative (12 paths); the cross-check is determinate with no blocking candidate and no overlap with the running PLAN-LB-167, 168 and 169 (the only shared paths are with shipped plans); no blocking verdict; `emit_allowed` true. Two paths, `.opencode/commands/apply-changes.md` and `.agents/skills/apply-changes/SKILL.md`, are owned by no module, so no skill is suggested for them; that blocks nothing. The `lint-done-whens` finding (one, in PLAN-LB-119) is not this plan's. **Why one plan:** the operator's standing rule is as few plans as possible, grouped by module; the four parts are the completion of one landing and share no file beyond their own tests.
- 2026-11-19 (running recorded on the operator's word, then the PLAN-LB-165 landing; orchestrator) — **PLAN-LB-167, 168 and 169 recorded `running` on the operator's word; four plans in flight, no free slot.** **PLAN-LB-165 landed** (#2025, merge commit `a3a1907e5`, WS-03, `shipped`): `landings/PLAN-LB-165.md`. `complete: false` on `total_tokens` alone is no defect (ruling of 2026-10-23). The three-layer read found two majors in documents the plan changed beyond its spec (`analyze.md:155`, `handle-open.md:72`), D1 without a test, and D5 met for the Claude skill only; reported to the operator at once and recorded as an Open Defect, not staged. The review-gate re-read found 4 body findings against the landing's 5 (a false claim under the rule in force); the handled number is not re-verified, the progress file holding no `finding:` line. The queue row carries pr 2025, the landing path and plan id `rb-lb-165-project-hygiene-orchestrator-config-documents-apply-changes`. Orchestrator slips: the lane's progress file and the two `ls` calls were read through Bash `ls`, and the heading search through Bash `grep`, against the no-shell-file-operations rule (Grep and Glob were unavailable).
- 2026-11-19 (staging on the operator's word, then the PLAN-LB-164 landing; orchestrator) — **Three fix plans staged and Plan C landed.** On the operator's word the orchestrator staged PLAN-LB-167 (a Sonar read on a head the project's CI never analyses is decided from the last analysed head, WS-04), PLAN-LB-168 (the review-body parser never under-counts, WS-05) and PLAN-LB-169 (a `retired` verdict needs its own operator decision, WS-01), all `lane=runbook`. **Split-guard verdict for PLAN-LB-168:** five deliverables kept whole, because the four parser fixes share one function and one test module and a split would only create merge conflicts. **Correction to the report made before staging:** PLAN-LB-167 and PLAN-LB-168 are not strictly disjoint, both declare `runbook_lane.py` (different functions); one shared file does not block either plan, so no overlap prompt applies and the two specs say so. The corpus checks pass for all three (declarative surfaces, determinate comparisons, no blocking verdict, `emit_allowed` true, no Done-when findings). **A finding made while staging PLAN-LB-167:** `runbook_lane build-classify` answers `buildable` for `doc/adr/001-specifications-of-the-clients.adoc` against the pm-mcp-clients checkout (source `architecture`), a path that project's CI did not build; the cause is a hypothesis in the spec (the footprint rule lives in a reusable workflow the checkout does not hold) and is settled at outline. **PLAN-LB-164 landed** (#2023, merge commit `352f81a7c`, WS-02, `shipped`): see `landings/PLAN-LB-164.md`; no major, minors in the BACKLOG Watch. **A misreading of mine, withdrawn:** `inbox list` reported `landing_count: 0` with the inbox empty and `1` once one landing message was queued, so as observed it counts landing MESSAGES in the inbox, not landing reports on disk; the `0` beside the landing files on disk was therefore not a defect (inferred from the two observations, the verb's code was not read).
- 2026-11-19 (inbox drain, orchestrator) — **Plans A, B and E of the 2026-11-18 regrouping landed: PLAN-LB-162 (#2019), PLAN-LB-163 (#2020), PLAN-LB-166 (#2018), all shipped; two majors reported to the operator, nothing staged.** Ground truth: all three PRs `merged` through the CI abstraction, merge commits `4c9449a73`, `46d3308ea` and `8abcca327` on `origin/main`; the three review numbers agree with the provider for threads and totals (0/0, 19/19, 2/2 and 1/1), and `handled` is re-verified for PLAN-LB-166 only (the other two progress files lack per-finding lines). The three landing messages are `complete: false` on `total_tokens` alone, which the ruling of 2026-10-23 says is neither a defect nor a recurrence. One read-only leaf per landing; the orchestrator re-read every point it records as re-read. **PLAN-LB-166** — no major; one pre-existing path (`reconcile` backfill) and documentation minors, a Watch under BACKLOG. **PLAN-LB-163** — one MAJOR (L3-1): a retirement is accepted on any `criteria-authorize` entry, including a rewrite approval; Open Defect, fix plan only on the operator's word. **PLAN-LB-162** — four MAJOR under-count paths in the review-body parser (L3-1 to L3-4), on the fifth self-review round the lane left unconfirmed; Open Defect, fix plan only on the operator's word. The entries these plans were waiting on are retired or narrowed. Surface deltas: PLAN-LB-162 left `_github_pr_fixtures.py` untouched and added nothing; PLAN-LB-163 added `review_support.py`; PLAN-LB-166 added `SKILL.md`, `decision-rules.md` and the `_always` test file; no other staged spec (PLAN-LB-165) shares a path with any of them.
- 2026-11-18 (handle-open, operator answer) — **The remaining unmarked Open Defects and Watches are put under BACKLOG under the focus rule and are no longer walked (proposal 1, chosen by the operator; recommended at confidence 70).**
  Counted at this point of the run: of 116 inventoried entries 36 carry a RETIRED, DECIDED, ANSWERED or NARROWED marker; 47 Open Defects and 32 Watches are unmarked (79 entries), none of the Open Defects names a high or blocking effect in its own text (the four that did are
  walked: 65 retired, 66 and 67 answered in part, 21 narrowed), and one further entry, the PLAN-LB-160 landing record, is a record and not a defect or watch. The ruling of 2026-10-23, item (5), re-read: "fix high and blocking issues only; fine-tuning is
  not this epic's job… Every open aspect is revisited against that rule; the result is recorded in the entries that follow it." **Decided, decided_by operator:** each of the 79 entries gets a `BACKLOG under the focus rule` marker at its first line and keeps its text
  verbatim; it stays reachable for a plan that edits its files (the operator's rule that minors ride only a plan already editing them), a `handle-open` run treats the marker as a recorded disposition and does not inventory the entry again, and an entry
  re-enters the walk only if it gains a high or blocking effect or a live trigger recorded in its own text fires. Nothing is retired or relocated, so no account of closure is owed. **Not applied** to the landing records and decision records in the Watches, which are records.
  Applied by script, 79 markers, the count checked afterwards. No plan consequence.
> ↪ Relocated to `settled.md` § "Decisions of 2026-11-18 recorded by handle-open: retirements and answers on a positive account" — closed entries of the handle-open run of 2026-11-18 (retirements, answers and rules with no plan pending).

- 2026-11-18 (handle-open, operator answer) — **A local-only run is never given push-only steps back: "no push" always wins (proposal 1, chosen by the operator; recommended at confidence 70).**
  Re-read in `manage-execution-manifest/scripts/_manifest_rules.py` at `main`: `_apply_commit_push_disabled` (lines 286-319) drops `push`, `pre-push-quality-gate`, `functional-review` and `code-review`
  when `commit_and_push` is false, "each gate goes because it is only meaningful when a downstream push exists"; `_apply_ceremony_finalize_selection` (lines 784-826) takes only the step list and the gate map,
  has no `commit_and_push` parameter, and inserts the canonical step of a gate forced `always` whenever it is absent (confidence 85 that the gap exists). Not checked: the order of the two functions, which gate values a
  `minimal` lane yields, and which of the four steps the ceremony map covers; the outline reads them. **Decided, decided_by operator:** the ceremony selection never adds `push`, `pre-push-quality-gate`,
  `functional-review` or `code-review` to a plan whose `commit_and_push` is false, with a test. **Follow-up named:** Plan E, one small plan in the module `manage-execution-manifest` (workstream WS-01), id allocated when it is
  staged; the module is covered by none of Plans A to D, which the operator's rule allows to open a new plan, and its surface is disjoint from all four so it runs in parallel with them. **Not staged.** The Open Defect is
  marked in place.
- 2026-11-18 (handle-open, operator answer) — **The review gate must not stop on a section name it has not seen: an unrecognised counted title is counted as unclassified findings, and `minor comments` joins the
  findings table (proposal 2, chosen by the operator; recommended at confidence 75), reported from pm-mcp-core PR #496 and "seen multiple times".** Re-read at `main`: `runbook_lane.py:2120-2131` holds no
  `minor comments` section, `:2149-2167` is a closed allow-list of eight non-finding titles (two of them `<picture>`-wrapped titles added after #1952 and #1971), and `:2464-2467` returns
  `unreadable review-body section` for a counted title in neither table, so every new CodeRabbit section name blocks every consumer PR that carries it until a code patch ships (confidence 90). The trigger of the Watch of
  2026-11-10 ("a counted title outside the declared labels refuses the gate for good") has fired. **Decided, decided_by operator:** such a title counts as `unclassified` findings the lane must dispose of
  (still fail-closed: undisposed findings block), the boilerplate allow-list stays explicit, and it ships first in the plan. **Not checked:** the real #496 body, which is in another repository, and whether
  `Minor comments (N)` holds findings or boilerplate. **The operator worded the staging in the same turn ("plan it right now and stage a plan… land and emit the plan")**, so Plan A of the regrouping above is staged
  as a separate act outside this verb; the entry below records it. The Watch is marked in place.
> ↪ Relocated to `settled.md` § "Decisions of 2026-11-18 recorded by handle-open: retirements and answers on a positive account" — closed entries of the handle-open run of 2026-11-18 (retirements, answers and rules with no plan pending).

- 2026-11-18 (handle-open, operator rule) — **Standing rule for every follow-up this run names: as FEW plans as possible, grouped BY MODULE so that they run in parallel (the operator's word,
  given at the continuation after the first eleven items).** The follow-ups named above are regrouped by the orchestrator under that rule (reversible by the operator; none is staged). Their surfaces were
  read from the decisions: **Plan A, review gate and lane** (`runbook-lane` skill): the CAUTION-shape parser (`runbook_lane.py`, `github_re_review.py`), the PLAN-LB-152 minors in the same two files, and the
  later-heads rule (`runbook-lane/SKILL.md` section 7). **Plan B, functional-review verdicts** (`phase-6-finalize`, `manage-solution-outline`): the `retired` verdict (`_review_support_validate.py`,
  `_criteria_snapshot.py`, `review-rubric.md`, `functional-review.md`). **Plan C, build server** (`manage-build-server`): the daemon job log written inside the submitting project's tree (`marshalld.py` and the build-result
  writer, the daemon documents). **Plan D, project hygiene** (`manage-config`, `plan-orchestrator`, `extension-api`, the repository root documents, the three `/apply-changes` entry points): the null `orchestrator` block
  (`_cmd_orchestrator.py`), the `handle-open.md` wording and dated example, the `CLAUDE.md` heading, the `ext-point-domain-verb.md` row reword, and operator-only `/apply-changes` with its parity tests.
  **Disjointness:** no path appears in two plans; the one place that looked shared, `runbook-lane/SKILL.md` line 710 ("Open the `log_file` it names"), needs no edit once the log is in the tree, so Plan C does not touch
  the lane skill. Each plan stays within the presumptive-split guard of about six deliverables, with Plan D the nearest to it. **The rule applies to anything this run decides next:** a new follow-up joins the plan
  of its module and opens a new plan only for a module none of A to D covers. This supersedes the "one plan each" wording of the entries above for staging purposes; those entries stay as the record of each decision.
> ↪ Relocated to `settled.md` § "Decisions of 2026-11-18 recorded by handle-open: retirements and answers on a positive account" — closed entries of the handle-open run of 2026-11-18 (retirements, answers and rules with no plan pending).

- 2026-11-18 (handle-open, operator answer) — **A "merge without reviewer X" selection covers later heads as long as they add no new logic (proposal 2, chosen by the operator
  against the orchestrator's recommendation of proposal 1, a selection covering only its own head, at confidence 65).** Two questions were open in three entries (the
  PLAN-LB-77 and PLAN-LB-48 datapoints and the merge-head half of the guard-less-harness Watch). **(b), a semantic fix after the qualifying review, was already ruled** on 2026-10-25
  (re-read: "a last head that changed logic after the qualifying review is covered by the same rule", the standing authorization applies and nothing is asked, "the matching Watch is retired";
  the two Watches are dated 10-20 and 10-21 and predate it); the standing authorization of 2026-10-18 (re-read) covers CodeRabbit only, never cuioss-review-bot, and needs a formal review, handled
  findings and one re-trigger after the last push (confidence 91). **(a), a selection made at one head, is decided here, decided_by operator:** a selection the operator made covers the heads
  pushed after it, provided those heads add no new logic. **Left to the outline, because the lane needs a testable meaning of "no new logic" that this record does not supply:** the outline defines
  it operationally (for example from the diff between the selected head and the merge head, which the lane can read), and the default FAILS CLOSED, so a later head the lane cannot classify as free of new logic
  is put to the operator again; this is the orchestrator's reading of the operator's word, reversible. **Follow-up named:** one change to `runbook-lane/SKILL.md` section 7, plus a lane-side check if the
  outline finds the predicate needs code; it rides the CAUTION-shape parser plan decided above, which already edits the `runbook-lane` skill and `runbook_lane.py`, unless the operator redirects it.
  **Not staged.** The three entries are marked in place. **Correction, added later the same day:** the orchestrator presented question (a) as open without citing the ruling of 2026-10-23, item (2) of the
  entry "Operator rulings on the review quota, the standing authorization, Sourcery and token usage, and a focus rule" (re-read): "Selection covering later heads / a semantic fix after a qualifying review: keep the
  standing authorization as written. The plan tries to get a re-review of the later head, and asks the operator when the quota prevents it", whose ask step the entry of 2026-10-25 then removed for the standing-authorization case.
  The operator's answer above, given on 2026-11-18, is the newer ruling and governs the case of a selection the operator made; the two do not conflict, and the plan that carries the rule reads both.
- 2026-11-18 (handle-open, operator answer) — **The lane reading daemon build logs outside the repository is a BUG of the build server, not a gap in the lane's rule: a daemon-routed
  build's log belongs inside the project tree (the operator's word: builds stay in the project, worktree and build directory, "why not the logs as well", "this is a bug for me").**
  The orchestrator had proposed carving the one path out of the stay-inside rule (proposal 1, confidence 75) and withdrew it on the operator's objection. **Re-read:** `runbook-lane/SKILL.md:462`
  forbids reading anything outside the repository root and `:710` tells the lane to open the `log_file` a build result names; `marshalld.py:132` returns `daemon_dir() / 'job-logs'`, the
  machine-global state directory (`manage-build-server/SKILL.md:117` lists `job-logs/` beside the journal, `doc/developer/build-architecture.adoc:40-42` shows it under `~/.plan-marshall/marshalld/`),
  while the child runs `{tree}/.plan/execute-script.py` inside the project tree (`build-architecture.adoc:38`); no design note states a reason for the location, so a lane that follows `:710` breaks `:462`
  on every daemon-routed build (confidence 95; the PLAN-LB-102 landing reported it and the PLAN-LB-160 landing disclosed it again). **Decided, decided_by operator:** one fix plan makes the daemon write each job's log
  inside the submitting project's tree, with the result's `log_file` naming that in-tree path, and leaves the stay-inside rule unchanged (no carve-out); where in the tree, and how it is cleaned up with the worktree,
  the outline chooses and records. **Follow-up named:** one fix plan on the runbook lane (surface: `manage-build-server/scripts/marshalld.py`, the build-result writer, the daemon documents, the runbook-lane `SKILL.md`
  line 710 and tests; workstream WS-02 or WS-04 to be settled at staging), id allocated when it is staged. **FIX SHIPPED 2026-11-19 as PLAN-LB-164 (#2023, merge commit `352f81a7c`), WS-02; see `landings/PLAN-LB-164.md`: the log is written at `{project}/.plan/local/marshalld/job-logs/{job_id}.log`, `runbook-lane/SKILL.md` was not touched, of the three hypotheses below, two are confirmed by the landing leaf's own reading (the write sits behind the registry wall, `_marshalld_journal.py:236-258` `Journal.gc` unlinks only `journal/{job_id}.json`) and the third (the direct route already writes in the tree) is the plan's claim, which the leaf did not read; no major defect.** Was **not staged** when written. **Not checked (at the time):** whether the daemon may write into an enrolled project under its
  registry wall, how the journal's retention and GC would see an in-tree log, and whether the direct (non-daemon) route already writes in-tree (the lanes cite logs such as `plan-marshall/python-2026-11-17-194004.log`,
  which suggests it does). The open half of the PLAN-LB-102 Watch is marked in place.
> ↪ Relocated to `settled.md` § "Decisions of 2026-11-18 recorded by handle-open: retirements and answers on a positive account" — closed entries of the handle-open run of 2026-11-18 (retirements, answers and rules with no plan pending).

- 2026-11-18 (handle-open, operator answer) — **The registry write of `/apply-changes` stays operator-only: a small plan adds `disable-model-invocation: true`
  to the skill and its equivalents (proposal 1, chosen by the operator; recommended at confidence 75).** Re-read: `.claude/skills/apply-changes/SKILL.md` declares
  `user-invocable: true`, `mode: script-executor` and `allowed-tools: Bash` and no `disable-model-invocation`, and the skill was in this session's list of skills a
  model can call, so a model can invoke it unprompted in Claude Code (confidence 90); the skill's own Step 5 says running it "is the operator's consent to the write"
  to the plugin registry and ADR-025 keeps that write operator opt-in, which a model-initiated run would not honour. **Decided, decided_by operator:** the Claude
  skill gains `disable-model-invocation: true` and the OpenCode command (`.opencode/commands/apply-changes.md`) and the Antigravity skill
  (`.agents/skills/apply-changes/SKILL.md`) gain their equivalent, with the `/apply-changes` parity tests updated in the same plan. **Not checked:** the two
  mirrors, whether the harness honours the key, and what the parity tests pin. **Follow-up named:** one small plan on the runbook lane, WS-04, id allocated when
  it is staged. **Not staged.** This closes the owed "apply-changes self-invocation (1a)" question; the other minors of PR #1986 stay as recorded.
- 2026-11-18 (handle-open, operator answer) — **The dangling `CLAUDE.md` heading is folded into an upcoming plan, the small `handle-open` and `orchestrator` plan
  decided just above (the operator's word: "fold it into one of the upcoming plans"; the carrier is the orchestrator's pick, reversible by the operator).**
  Re-read in `CLAUDE.md` itself: line 72 links `#standalone-plan-lane-docplans` and says "see [Standalone Plan Lane] below", no heading of that name exists, a
  sweep of `^## ` headings finds only `## Merge Authorization (Standing)` at line 88, and the paragraph that opens the lane section (line 94) sits directly under
  the merge-authorization text; PR #1974 inserted the Merge Authorization section before that paragraph and dropped the heading line (confidence 98 that it is
  real). **Decided, decided_by operator:** the plan restores `## Standalone Plan Lane (doc/plans/)` immediately before the line-94 paragraph, and mirrors it in
  `AGENTS.md` only if the outline finds the same gap there (not read here). **Follow-up named:** the small `handle-open` and `orchestrator` plan (runbook lane,
  WS-03, not yet staged), whose Expected Surface gains `CLAUDE.md` and possibly `AGENTS.md` at staging. **Not staged.** Left undecided: the one-sentence
  `ext-point-domain-verb.md` row reword ruled earlier today has no carrier yet and could ride the same plan; that is the operator's call.
- 2026-11-18 (handle-open, operator answer) — **The `handle-open` and `orchestrator` minors get one small plan (proposal 1, chosen by the operator; recommended at
  confidence 80).** Re-read at `main` before presenting: `_cmd_orchestrator.py:296` refuses a present `orchestrator` block that is not a dictionary, but
  `config.get('orchestrator')` returns `None` for an absent block and for an explicit JSON `null` alike and the test is `orch_block is not None`, so a `null`
  block takes the default path and `get` answers `success` with the seeded threshold (90) where the contract resolves an unreadable setting to 100 (the comment
  above it names that as the fail-open direction; it needs a hand edit to occur; confidence 93); `handle-open.md:72` says "an item whose decision changes
  another item's analysis is re-analysed", where "its" can read as the deciding item and the other item is meant (Step 7 is right), and the Output example at
  `:142` carries a date against the documentation standard. **Decided, decided_by operator:** one small plan makes a JSON-null `orchestrator` block fail
  closed on `get`, fixes the Step 6 wording and the dated example, and carries the remaining minors (the stale "Unreachable" comment at
  `_cmd_orchestrator.py:355-363`, the unpinned `kinds[]`, the figure 90 repeated in `data-model.md`) only if the outline confirms each, since those came from the
  two three-layer leaves of 2026-11-15 and were not re-read here. **Follow-up named:** one small plan on the runbook lane, workstream WS-03, id allocated when it
  is staged. **Not staged.** The Watch is marked in place.
- 2026-11-18 (handle-open, operator answer) — **`lessons-routing-094` (`marker-detect` has no caller) is ruled: on demand only, so the documentation is reworded
  (proposal 1, chosen by the operator; recommended at confidence 65).** Checked this run: a content sweep over the inventory (3 753 files scanned, none
  unreadable, not truncated) finds `marker-detect` in 31 files, among them the extension declaration, its own skill documents, `manage-config`, the steward
  references and tests, and none under `phase-5-execute`, `phase-6-finalize` or `execute-task`, so no automatic caller exists in the inventoried tree
  (confidence 90). `.claude/**` and `.github/**` lie outside that sweep, `build-maven/SKILL.md` (one mention) and the extension declaration were not read.
  The row at `extension-api/standards/ext-point-domain-verb.md` line 110 calls the verb a "marker gate" that "simply does not run" when java-cui is inactive,
  which describes an automatic gate that does not exist. **Decided, decided_by operator:** no automatic gate is wired; the row says the verb is run on
  demand. **Follow-up named:** one documentation change to that row, a plan-sized act the operator words (it can ride any small documentation plan). **Not
  staged.** The message stays recorded in the lessons drain entry, marked in place.
- 2026-11-18 (handle-open, operator answer) — **Decision (2), a deliverable retired by operator decision with no successor, is decided: a fix plan adds a
  `retired` functional-review verdict (proposal 1, chosen by the operator; recommended at confidence 70).** Re-read at `main` before presenting:
  `_review_support_validate.py:474-482` refuses a `superseded` row whose `superseded_by` cites the deliverable itself, whatever has been authorized;
  `:484-486` files a blocking `deliverable_not_met` row for a `not_met` one; `_criteria_snapshot.py:2077` skips an authorized criterion, which closes the
  completion gate's criteria but leaves that row; `review-rubric.md:32` and `functional-review.md:279` say to close such a deliverable "through
  `criteria-authorize`", and `review-rubric.md:43` says a frozen spec clause has no drop route, so the outline-removal option the operator chose on
  2026-11-12 does not hold for an orchestrator spec (see the entry of 2026-11-13). **Decided, decided_by operator:** a `retired` verdict, valid only when
  every criterion of the deliverable is authorized through `criteria-authorize`, that closes both the deliverable and its criteria, with the two review
  documents and tests brought in line. **Follow-up named:** one fix plan on the runbook lane (surface: `_review_support_validate.py`,
  `_criteria_snapshot.py`, `review-rubric.md`, `functional-review.md` and tests; workstream WS-01 or WS-03 to be settled at staging), id allocated when it is
  staged. **It is NOT staged:** `handle-open` never stages a plan. Not checked: whether an operator close of a `deliverable_not_met` row exists, which the
  documentation-only alternative would have needed. The 2026-11-13 entry is marked in place.
- 2026-11-18 (handle-open, operator answer) — **The HIGH CAUTION-shape review-body parser defect and the PLAN-LB-152 minors are decided together: one fix plan,
  with the minors riding it (proposal 2, chosen by the operator; recommended at confidence 85).** The defect was re-read at `main` by the orchestrator:
  `runbook_lane.py:2120-2131` (the section table) and `:2189` (`_SUMMARY_RE`) match a section only by a `<summary>` title, `:2195` needs whitespace after a
  colon count, and nothing in the file reads a bold-line heading or a CAUTION block, so the finding stands (confidence 96 that it is real; it was presented,
  not decided by the orchestrator, because its consequence is a plan). **Decided, decided_by operator:** the parser reads the section heading from the bold
  line as well and counts a CAUTION block's `<summary>` rows as findings, pinned by a test built from the real #1983 and #1984 bodies; the minors of the
  PLAN-LB-152 landing in the same two files (`github_re_review.py`, `runbook_lane.py`: the overstated docstring, the refusal-record ordering CodeRabbit raised,
  the unpinned reason list) ride it, by the operator's own rule that minors ride only a plan already editing their files. This answers the two owed anchor
  questions (a plan for the defect; whether the minors ride it). **Follow-up named:** one fix plan on the runbook lane, workstream WS-05, id allocated when it
  is staged. **It is NOT staged:** `handle-open` never stages a plan, so the staging waits for the operator's word, and the defect and the Watch stay OPEN,
  marked in place, until that plan ships.
> ↪ Relocated to `settled.md` § "Decisions of 2026-11-18 recorded by handle-open: retirements and answers on a positive account" — closed entries of the handle-open run of 2026-11-18 (retirements, answers and rules with no plan pending).

- 2026-11-14 (re-grounded) — **Plan B, the OpenCode and Antigravity bridge writers, is not staged and is dropped as a candidate.** The operator
  said "re-ground and land" after the PLAN-LB-136 drain. One read-only leaf read the shared writer, both runtimes and the steward at main
  `ff6de5f06` against every residue item of PLAN-LB-135 and PLAN-LB-143 and the bridge-surface findings of the PLAN-LB-136 landing, and
  returned **do not stage**. The orchestrator re-read the closing chain at the lines: a refused write returns `BridgeWrite(failed=True)`
  (`standing_rules_bridge.py:236-237`), `setup` forces `bridge_write_failed` (`:324-326`), the steward reads it (`configure_harness.py:206`)
  and answers `damaged` or `missing` (`:236-237`), and `rules_emitted` is true only for `current` (`:289`); an unreadable baseline is refused
  before the marker read (`:118-123`). So the one major of the PLAN-LB-135 landing (L1-1, a refused write read as clean) and its Antigravity
  copy (L1-6) are closed by the PLAN-LB-136 shared writer. What remains on the surface fails closed or is a nit: the symlinked-bridge
  containment check and the bridge-mode fallback (minors, in the Watch of the PLAN-LB-136 landing), the re-emit command that cannot converge
  on an unreadable baseline (`configure_harness.py:327-328`, minor, fails closed), the marker-only steward verdict (now reached only after a
  setup that wrote or found equal bytes, a nit), and doc and weak-test nits. Under the rule that a surface is staged only with a major or a
  fail-open item, nothing is staged; the minors ride into a later plan only if it edits the same files. The PLAN-LB-143 residue does not
  touch the bridge writer; one item of it, `web-apply` setting a map `*` row to `allow` over a `*` deny (`opencode_runtime.py:2540-2543`,
  leaf re-read, not re-read by the orchestrator, already graded minor), stays open. Not verified by anyone: PLAN-LB-135 L1-7 (the tracked
  bridge file is stale, an operator item already in the anchor), whether `_make_runtime` can return none for these harnesses, whether the
  suite passes at main. The leaf found its callers by `git log -S` and not by a content sweep.

> ↪ Relocated to `settled.md` § "Decisions: landing analyses, stagings and emits of 2026-11-12 to 2026-11-15 (PLAN-LB-136, 146, 148, 150 to 152 and PR 1988)" — the PLAN-LB-136 and PLAN-LB-148 landing reconciliations; both plans shipped and the open parser defect they name is the Open Defect that stays.


> ↪ Relocated to `settled.md` § "Decisions: emits, a correction and the PLAN-LB-149 cleanup of 2026-11-13 and 2026-11-14" — the emits, the correction and the cleanup of PLAN-LB-136, PLAN-LB-148 and PLAN-LB-149 are done and all three plans shipped.


- 2026-11-13 (open plans reviewed; decision 2 DECIDED by the operator on 2026-11-18, a `retired` verdict by a fix plan not yet staged, see the `## Decisions` entry of that date) — **Plan D is staged as PLAN-LB-149, plan C is not staged, PLAN-LB-148 is corrected, and decision 2 comes back
  to the operator.** The operator said "go through the open plan / open / issues and cleanup / update the remaining plan(s) after that land and
  emit". Two read-only grounding leaves ran at `877a05ac7`, one per surface, and the orchestrator re-read the writer, the gate's verdict
  function, the recorder's plan-id line and the two specs' surfaces. **Plan C (the merge-lock verbs and the pre-merge gate) is NOT staged:**
  the leaf graded every item minor or info, every fault path fails closed, nothing leads to a wrong merge or a hang, the worst stall heals
  itself or needs a rare filesystem fault, and the strongest one (an escalation that recommends "wait and retry" behind an entry that cannot
  leave) comes from the no-expiry decision of PLAN-LB-145 and not from wording; that was the operator's own rule for staging (a major or a
  blocking item), so the PLAN-LB-145 residue stays recorded as minors with the items a later plan would carry. **PLAN-LB-148 is updated:** its
  deliverable 3 asked for the label `files with no reviewable changes`, which PLAN-LB-146 already put on `main`, so the deliverable is
  rewritten to what is left (the fixture PLAN-LB-146 added has placeholder icon URLs while its docstring says verbatim capture, and is replaced
  by the real block captured from `cuioss/plan-marshall#1964`) and a Dependencies note records that `main` moved; edited in the spec, not by
  a mailbox note, because a mailbox message is limited to three kinds and the lane's mailbox key is not stamped yet. **Decision 2 does not
  hold as decided:** the operator chose "remove a retired deliverable from the outline and say so in the two documents", conditional on the
  route working. The grounding shows it works only for a deliverable that is outline-only and has a `criteria-authorize` record for every frozen
  criterion; for a deliverable whose spec or request Done-when is frozen (the normal case for an orchestrator spec) `_spec_clause_drift` and
  `_request_clause_drift` raise a blocking `spec_criterion_missing` or `request_criterion_missing` with no authorization check, and
  `review-rubric.md:43` says there is no drop route. So it is not in PLAN-LB-149 and is put to the operator again. Also graded by the leaf, not
  staged: the PLAN-LB-144 residue outside plan D's files, of which one item is high for data integrity if it holds: `manage-findings` rewrites
  its store by a non-atomic read, truncate and rewrite with no lock (`jsonl_store.py:76-95`, `_findings_core.py:341-356` and `:1342`), so a
  concurrent append is lost and a crash truncates the store; not re-read here, so it needs its own grounding before a plan. A second item, a
  legacy finding row with a missing `resolution` that is neither joined nor reported (`review_completeness.py:1283`), fails open silently.

> ↪ Relocated to `settled.md` § "Decisions: landing analyses, stagings and emits of 2026-11-12 to 2026-11-15 (PLAN-LB-136, 146, 148, 150 to 152 and PR 1988)" — the PLAN-LB-146 analysis and sync; the executor question it left was answered by the regeneration of 2026-11-18.


- 2026-11-12 (landed and emitted; its CLAUDE.md finding below is DECIDED by the operator on 2026-11-18, to ride the small `handle-open` and `orchestrator` plan not yet staged, see the `## Decisions` entry of that date) — **The ledger is landed and PLAN-LB-148 is emitted.** After the staging below, `land snapshot` pushed 62
  paths for two epics (including 15 `lessons-routing` inbox files another session had written), PR #1975 was opened against `main` and bound,
  `checks wait` returned green (`verify / conclusion` pass, `verify / verify` skipped by the footprint gate), the PR went through the merge
  queue and merged as `e81ddd6b1`, and `land resync` returned `resynced` with the main checkout fast-forwarded and the remote branch already
  absent. The land carried the ledger as it stood at the snapshot; everything written after it (this entry, the emit transition, the anchor)
  rides the next land. PLAN-LB-148 moved from `staged` to `running` and its command is the spec's hand-off line; its `plan_marshall_plan_id`
  and `pr` are stamped at the lane's first message. Slots: PLAN-LB-146, PLAN-LB-136 and PLAN-LB-148 are in flight, three of four in use.
  One finding while resyncing, not fixed: `CLAUDE.md` on `main` no longer has the heading `## Standalone Plan Lane (doc/plans/)`. PR #1974
  deleted that line while inserting the Merge Authorization section before it, so the paragraph that opens that section now sits under Merge
  Authorization, and the link `#standalone-plan-lane-docplans` in the Hard Rules paragraph dangles. The fix is one line and belongs to the
  operator's word.

> ↪ Relocated to `settled.md` § "Decisions: landing analyses, stagings and emits of 2026-11-12 to 2026-11-15 (PLAN-LB-136, 146, 148, 150 to 152 and PR 1988)" — the staging of PLAN-LB-148, which shipped.


- 2026-11-12 (decided) — **Open decisions 1, 4, 5 and 6 are decided; 2 and 3 are put to the operator one at a time.** The operator said to
  decide directly where the confidence is above 90 percent and to guide one by one for the rest. Decided, with the reading each rests on:
  (1) a lone `:module:task` Gradle row is read as a scoped row of its subproject, the way the two-task shape already is. The code comment at
  `_freshness_crosscheck.py:859-881` says dropping the task tokens "would assert whole-tree over a run that built one subproject", the module
  says an empty scope asserts whole-tree and must never come from a narrowing signal (`:849-852`), and the lone-task rule is non-monotonic
  (a second task for the same subproject flips a pass into a refusal); all re-read. It goes into the freshness-gate fix plan, which is
  staged only after PLAN-LB-146 ships because that lane runs on the adjacent gate. (4) There is no single consolidated plan: the operator rule
  is one plan per surface, and the focus rule is high and blocking only, so a surface is staged only when it carries at least one major or
  fail-open item and its minors ride along only when they sit in the files the plan already edits. The surfaces and their order: A the
  finished-review predicate and the lane review-gate check (PLAN-LB-147 residue plus decision 5, no overlap with a running row, can be staged
  now); C the merge-lock verbs and the pre-merge gate (PLAN-LB-145 residue, plus decision 3 if the operator wants it); B the OpenCode and
  Antigravity bridge writers (PLAN-LB-135 and PLAN-LB-143 residue, staged after PLAN-LB-136 ships because that lane decides the shared writer);
  D the freshness and closing-state gates (PLAN-LB-144 residue, decisions 1 and 2, after PLAN-LB-146); E the dispatch seam (PLAN-LB-140
  residue, a candidate whose fail-open item is graded at staging). PLAN-LB-139 and the PLAN-LB-137 lane recipe carry no major and get no plan
  unless a grounding read re-grades them. (5) The review-gate parser refusal goes into plan A, not a plan of its own, because it sits in the
  same file and the same check. The fix is to add the observed title "Files with no reviewable changes" to `_NON_FINDING_SECTION_LABELS`
  (`runbook_lane.py:2149-2161`) with a test; the allow-list stays closed, so an unknown counted title still refuses (`:2144-2148` states why: a
  block that cannot be shown to be boilerplate is counted so it is never a false pass; the refusal site is `:2463-2466`, re-read). (6) The
  unmet D4 and D5 clauses of PLAN-LB-143 (the adoc error-code table and the red runs for the two unparsable-CLI cases) are not wanted as work
  of their own: they are documentation and evidence, not high or blocking; they ride into plan B only if it edits the same document and tests.
  (2) The operator chose option A in plain chat ("A"): no code change. A deliverable retired by operator decision with no successor is removed
  from the outline with the decision recorded, and the review documents say so in one sentence each (`review-rubric.md:32`,
  `functional-review.md:279`), carried by plan D. Before the sentence is written the plan checks that removing a deliverable from the outline
  mid-review actually works, because that route is not shown by reading (the PLAN-LB-144 landing, L1-4). (3) The operator chose option A in
  plain chat ("A"): the runbook lane's direct enqueue stays outside the merge mutex. The reading it rests on: this project runs with
  `use_merge_queue` true (`.plan/marshal.json`, read), the lane can only merge through the platform queue (`runbook-lane/SKILL.md` section 7),
  and `branch-cleanup.md` says the mutex guards the window up to the enqueue while the queue serializes and re-tests the merge itself. One
  sentence in `runbook-lane/SKILL.md` records why the lane does not take the lock, carried by plan C. All six decisions are settled; nothing
  is staged yet and the first plan to stage is A, on the operator's go.

> ↪ Relocated to `settled.md` § "Decisions: landing analyses, stagings and emits of 2026-11-09 to 2026-11-12 (PLAN-LB-128 to PLAN-LB-147, all shipped)" — fifteen landing analyses, stagings and emits whose plans (PLAN-LB-128 to PLAN-LB-147) all shipped; the open items they raised live in Open Defects, Watches and the anchor.

- 2026-11-08 — **The PLAN-LB-125 Kotlin identity gap is removed, not fixed (operator word: "Kotlin you can remove directly").** The
  HIGH Open Defect for the idiomatic Kotlin test shapes (backticked names, expression bodies) is deleted from Open Defects and the
  PLAN-LB-125 landing entry says so. No fix plan is staged. The Java-side minors of the same landing (`inner` and one-line class headers,
  an unparsed header attributing its marker to the next method, `@Disabled` matching `@DisabledOnOs`, a column-0 `//`) stay on the
  Watch. Reversible by the operator word.
- 2026-11-07 — **Open-question sweep (operator word: go through every open question; choose where more than 90 percent confident;
  walk the rest through one by one).** Four read-only leaves checked the open items against HEAD `bb4c39221` (the two candidates of
  `quality-report-001`, the ten parked specs, the HIGH and CRITICAL Open Defects) and the orchestrator re-read the points that carry a
  decision. Decided and recorded here (each can be reversed by the operator word):
  - **(1) Plan A, the pure-move split of `runbook_lane.py` (now 2405 lines): not staged.** It is not high or blocking, and it would
    collide with every plan that edits the lane. Revisit after PLAN-LB-116 merges.
  - **(3) A script verb that removes a provider block: dropped.** One occurrence, repaired by PR 1884, no recurrence.
  - **(4) The live-file reads of `python-verify.yml` that PLAN-LB-103 left (`test_python_verify_buildable_paths`, the D5 cases of
    `test_runbook_lane`): accepted.** They guard the repository's own CI definition against drift, which is the intent; the ruling
    that a test reading live config is a bug concerns the operator's configuration files.
  - **(5) The Maven bare-`mvn` failure: the same defect as the one PLAN-LB-104 fixed.** A relative `--project-dir` is re-resolved
    against the worktree, `detect_wrapper` finds no wrapper and the bare fallback (`pwx`, or `mvn` for Maven) is spawned. Shipped
    2026-10-30, installed since the sync of that day; three lanes since (PLAN-LB-108, 120, 121) ran every build routed with zero
    in-process fallback. Closed; the two routed-build Watches are satisfied by that evidence.
  - **(6) The manual CodeRabbit trigger while automatic reviews are active (the lessons-routing-066 ask): no plan.** It costs a quota
    slot but blocks nothing, and the quota policy already covers it.
  - **(7) The three-layer leaf stays on `execution-context-level-5`, not the Bash-free reader variant.** An inbox payload is the
    lane's own narrative and is trusted like an operator paste; the leaf needs `git show`.
  - **(11) The quality-report candidates.** The inline-commit candidate is REPRODUCIBLE and BLOCKING: the finalize dispatcher's
    commit of a mutating step's edits (item 5f(b), `phase-6-finalize/SKILL.md:1348-1365`), the triage inline-fix commit (item 7c(4a))
    and the architecture-refresh descriptor commit write no `kind=change` row, so a loop-back to `5-execute` after any of them is
    refused at the next `5-execute` to `6-finalize` transition with `execute_commits_unrecorded` (`_cmd_lifecycle.py:918-929`), and
    the message names only the first SHA. Decided: a fix plan is specced (not staged). The pre-push-gate-commit candidate is NOT
    REPRODUCIBLE: the dispatcher re-stamps `head_at_completion` after its own commit (item 5f(b)), and skipping the re-stamp fails
    closed. Closed.
  - **PLAN-LB-115, D4 note on the two new Maven reasons: no action.** The plan is running and owns its scope, and a lane does not read
    its mailbox today. Its landing analysis checks whether D4 pinned them.
  - **The Sonar, fix-chain, parked-plan and Antigravity questions that were not decided are walked through with the operator in the
    session of this date.**
  - **(2) Sonar and PLAN-LB-116, ruled by the operator the same day:** the Sonar ruling of 2026-10-28 stops at this repository. Where
    Sonar is configured, for the project and for the plan, the lane must not miss any Sonar finding. PLAN-LB-116 D3 and the Sonar field
    of D2 therefore stay, and D3 also closes the read side: the lane's configured read (`sonar.py` `read_open_issues`) searches issues
    only and does not return security hotspots (`sonar_rest.py:282-286`), and a paging total above the page must be `undecidable`.
    The spec is amended (a bullet, a verify-first fixture red at HEAD, three surface entries). A `not_configured` project reads and
    requires nothing, as before.
  - **(19) The fix plans, ruled by the operator the same day (option 2): merge the push-gate fixes and the Maven-guard fixes into ONE
    plan; the review-gate fixes (with PLAN-LB-75 D1), the finalize commit rows and the CodeRabbit registry fixes stay separate plans.**
    Spec only for now; staging is not yet ruled. The merged plan is above the six-deliverable guard on the operator word. Rationale:
    the Maven `test` and `package` rows are PRODUCED by the zero-test guard (PLAN-LB-121) and READ by the freshness check
    (PLAN-LB-120); fixing one side alone re-opens the gap on the other (PLAN-LB-121 L3-7 records the interaction), and both sit on
    the push-gate decision chain. Deliverables, in the order they are cut: the canonical is judged after the scope; a trailing
    executor flag does not make a whole-tree row unreadable; the zero-test guard does not turn a summary-less green into a stop and
    the per-task gate has a route for `indeterminate`; a standalone POM the root does not build keeps no `-pl` canonical; an
    unreadable POM is a named stop; then, split off first in this order if the PR grows: the guard's false negatives and the
    reactor under-grants, the refusal hints and the bounded probe, the documentation items. Stop rule: a fix plan is warranted only
    for a major that fails open or falsely blocks a gate in normal use; minors ride along on files being touched.
  - **(20) Sibling-repository deliverables, ruled by the operator the same day (option d):** a narrow fix only. `foreign_pr_gate.py`
    (lines 169-171, `plan_branch_for`) assumes the foreign branch is `feature/{plan_id}`, so it can block a merged foreign PR and miss a
    missing one; the gate takes the branch from the deliverable or from the foreign repo's current branch instead. It is a second
    deliverable of the finalize-gate plan that carries the finalize commit rows (decision 11), which runs after the running
    PLAN-LB-123. The structural lifecycle (a plan-owned worktree, push and PR for a sibling path, a cross-repo footprint bucket, a
    module name for a sibling path) stays out of focus until a sighting appears in a current plan.
  - **(23) Parked PLAN-LB-46 and PLAN-LB-75, ruled by the operator the same day (option 1 for both):** PLAN-LB-46 is SPLIT: D1 (concerns
    raised only in CodeRabbit's summary comment) and D2 (the "files exceed the limit" notice) become the CodeRabbit registry plan, with
    D1 reproduced from a live summary first (one consumer PR is the evidence, `coderabbit.md` lines 62-64); D3 to D6 stay parked; D7
    (remove cuioss-review-bot, operator-ordered) becomes its own small plan, scheduled when a slot is idle (the operator's reply did not
    name a timing, so the recommendation stands). PLAN-LB-75: D1's triage exemption for a dropped functional review (`open_criteria`,
    `review_support.py:581-584`, exempts authorized, superseded and operator-closed criteria but not a dropped review) moves into the
    review-gate fix plan with two verify-first clauses (does a surgical plan enter the triage workflow; is the re-freeze route D2
    reachable in a normal run); D4 and the hygiene parts stay parked. The rows of PLAN-LB-46 and 75 stay parked until the specs exist.
  - **(21) Antigravity, ruled by the operator the same day (option a):** it stays out of focus and PLAN-LB-51 stays parked. The open points
    are the native sub-agent dispatch (`antigravity/mapping.json:48-51` still maps `Task:` to `preserve`), the rules bridge (a stub with
    an mtime check, `antigravity_runtime.py:108-145`) and the per-task quality gate; the lanes run on OpenCode.
  - **(8) A layer-3 verdict in START HERE, ruled by the operator the same day (option a):** stays a Watch, no queue-row field. The owed
    fixes are tracked in the landing reports, the Queue annotations of this file and the condensed anchor. Revisit, and propose a
    row field (`fix_owed` naming the owning plan, stamped by `queue --set-row`, rendered in the view), if the chain keeps producing
    majors after the five fix plans.
  - **(24) The `verify-links` mid-target mask finding (PLAN-LB-122 layer-3 major), ruled by the operator 2026-11-07 ("fold it"):** it is
    not staged as its own plan; it is carried as a finding to fold into the next plan that touches `_cmd_verify_links.py`,
    `ref-asciidoc/SKILL.md` or `analyze.md` Step 4. No such plan is staged today (none of the five fix-plan specs touches those
    files), so the finding waits as a carried item: the probe must match a label anywhere after a mask on the line, a mid-target mask
    must be named when no label is found, and `SKILL.md:221` must state the guarantee the code gives. The Step 4 minors of the same
    landing (the `confirms` row qualifier, the write boundary of `corpus set-verdict`, the weak doc tests, the template polarity column)
    are carried to the reconciliation of parked PLAN-LB-69 D1, which edits the same `analyze.md` text.
  - **(25) The five fix-plan specs, ruled 2026-11-07 ("spec them"):** PLAN-LB-124 (push gate rows and Maven guard merged, WS-01),
    PLAN-LB-125 (review gate with the PLAN-LB-75 D1 triage exemption, WS-03), PLAN-LB-126 (finalize commit rows with the foreign-PR
    branch, WS-01, runs after the running PLAN-LB-123) and PLAN-LB-127 (CodeRabbit registry, PLAN-LB-46 D1 and D2, WS-03); drafted by
    read-only leaves and written here with rows. The verify-links item is not a fifth spec (item 24). The steward upgrade of the
    parallel session landed (PR 1934, commit `cdfd6e7a7`).
  - **(26) The `cuioss-review-bot` removal (PLAN-LB-46 D7), ruled by the operator 2026-11-07 ("spec it, or preferably add it to an
    existing plan"):** folded into PLAN-LB-127 as its D4, not a plan of its own. A read-only `grep` through Bash (Grep and Glob were
    unavailable) at HEAD `5cd8ccd92` found the literal in 29 non-test files and 63 test files, so D4 lists about 90 files explicitly
    (the plan's surface is now 98 files, all `declarative`). Two verify-first clauses go with it: a consumer `marshal.json` roster that
    still names the bot may be refused once the registry entry is gone (the roster read fails closed), so the outline decides a
    migration that strips it, with one documented tombstone constant the content search may still find; and removing the entry must
    change nothing for CodeRabbit or Sourcery. **Cost, stated:** the gate now reads PLAN-LB-127 as overlapping PLAN-LB-125 on 6 files
    (`_github_pr.py`, `github_ops.py`, `github_re_review.py`, `test_comments_stage_fetch.py`, `test_github_ops_pr_comments.py`,
    `test_github_pr_currency.py`), PLAN-LB-116 on 2, PLAN-LB-124 and PLAN-LB-126 on 1 each, so D4 runs last and splits off first if
    the PR grows; no overlap with the running plans. Parked PLAN-LB-41 D1 and D5 are retired when D4 merges. PLAN-LB-46 keeps D3 to D6
    parked.
  - **(25) result, 2026-11-07:** the four specs are written and staged with rows (drafted by four read-only leaves, every cited line
    re-read by the leaf at HEAD `5cd8ccd92`, the orchestrator wrote the files and the rows). Row order in the queue is by seq: PLAN-LB-127
    (seq 124), 125, 126, 124 (seq 127); the plan ids are the names. PLAN-LB-124 has eight deliverables (D1 canonical judged after
    scope, D2 trailing executor flag with a row field recorded by the executor template, D3 the zero-test guard false stop with a
    route in the per-task gate, D4 a standalone POM keeps no `-pl` canonical, D5 an unreadable POM is a named stop; then D6 guard false
    negatives and under-grants, D7 refusal hints, bounded probe and fact keys, D8 documentation; split order D8, D7, D6; **D2 changes
    the executor template, so an executor regeneration is owed after it merges**). PLAN-LB-125 has five (D1 JVM method identity and a
    paired acceptance key, D2 triage honours a dropped review with two verify-first clauses, D3 placement and marker fail closed, D4
    close and move proof, D5 documents; split order D5, D4, D3). PLAN-LB-126 has three (D1 finalize commits write their
    `kind=change` row through one owner, preferably the `git-workflow commit` verb; D2 the foreign-PR gate reads the foreign branch;
    D3 documents) and runs after PLAN-LB-123. PLAN-LB-127 has three (D1 summary-only concerns, with a reproduction-first clause that
    can close it; D2 the file-limit notice as a structural refusal; D3 documents). **Gate read at HEAD `5cd8ccd92`:** all four are
    declarative, determinate, `blocking_count` 0. Gate overlap with the running plans: PLAN-LB-125 and 127 none; PLAN-LB-124 two test
    files with PLAN-LB-123 (`test_freshness_notation_crosscheck.py`, `test_pre_commit_verify_freshness.py`; PLAN-LB-123 declares them,
    an overlap prompt is due at emit); PLAN-LB-126 two files with PLAN-LB-123 (`phase-6-finalize/SKILL.md`,
    `plan-marshall/workflow/execution.md`; sequence after it). Among the staged: PLAN-LB-116, 125, 126 and 127 each name
    `_github_pr.py` (a hypothesis entry in 116, 126, 127; observed in 125 D3), a single file each; PLAN-LB-124 and 126 share
    `manage-change-ledger/SKILL.md` and `_ledger_core.py` (hypothesis entries in 124; in 126 an observed documentation entry);
    PLAN-LB-125 and 126 share `_plan_parsing.py`, `_cmd_lifecycle.py` and `_github_pr.py` (3 files, so run them in sequence, 125
    first). Staging is a separate ruling: none of the four is emitted.
  - **PLAN-LB-57 retired** (enrolment of the dormant bot and a measurement instrument; the `--repo` flag on the `ci` verbs is open
    but not high and is re-staged as its own fix only if a consumer epic still needs cross-repo merges).
  - **Parked specs, kept parked with parts dropped:** PLAN-LB-41 (D1 and D5 moot while the bot is removed; D2 to D4 hygiene),
    PLAN-LB-51 (Antigravity fidelity, not high), PLAN-LB-83 (OpenCode permissions hardening), PLAN-LB-84 (D1 to D3 and D5 are
    measurement and out of scope; D4 and D6 stay parked), PLAN-LB-87 (D1 to D3 are measurement and out of scope; D4 stays parked),
    PLAN-LB-89, PLAN-LB-69 (D5 and the fidelity half of D1 are done by PLAN-LB-90, 102, 111, 114 and 122; the rest is hygiene). No
    fold into PLAN-LB-116, which is at five deliverables.
  - **HIGH and CRITICAL Open Defects audited:** FIXED in source are the shared-executor rewrite (PLAN-LB-94), the Maven task-time gate
    (PLAN-LB-110), the flat-install upgrade and bundles root (PLAN-LB-96, 97), the PYTHONPATH order (PLAN-LB-95), armed auto-merge
    (PLAN-LB-93, 100), the executor recovery command (PLAN-LB-93), the LB-70 criteria gate (PLAN-LB-74, 77), the 2026-11-02 group
    except the parts below, and the two-builds-in-one-worktree item (PLAN-LB-108). STILL OPEN AND HIGH: the JVM filter acceptance
    (PLAN-LB-119 L3-1), the push-gate canonical-before-scope and trailing-flag rows (PLAN-LB-120 L3-1, L3-3), the Maven zero-test
    guard false stop and the standalone-POM canonical (PLAN-LB-121 L3-1, L3-2), the hand-back classification (owned by the running
    PLAN-LB-123), the triage exemption for a dropped functional review (PLAN-LB-75 D1, verify-first: does a surgical plan enter the
    triage workflow), the finalize commit rows (decision 11), the sibling-repository deliverable lifecycle (unowned by the earlier
    structural ruling) and CodeRabbit summary-only concerns and the file-limit notice (PLAN-LB-46 D1 and D2). Medium and not owned:
    the participation check binding to the provider candidate (a known limit), the flat-install blind spots R3 and R4.

- 2026-11-05 — **Inbox drain (one message: `quality-report-001`, a collected `finding` the operator filed from the `quality-report`
  epic: seven themes plus six dated addenda, about sixty sender messages, plugin versions 0.1.2027 to 0.1.2046).** Valid and live.
  Disposition **observed**: nothing staged and no spec edited. The message says its content was not verified by its own orchestrator,
  and it was not verified here either: this entry only maps it against this ledger, so every claim below is a lead.
  - Theme 1, CodeRabbit one-review-per-hour quota (and its recurrences in PLAN-12, 20 and 10): out of focus. The standing rulings are
    that a quota refusal means wait and that, with one valid review, moving on is correct and is never asked. PLAN-LB-101 D4 (shipped
    #1890) made the quota wait default-on at 5400 s and ten windows. **Watch (unverified):** PLAN-20 reports switching
    `review_rate_window_await` on by hand after its first refusal; if the new default had reached that project it would not have
    been needed, so an existing consumer `marshal.json` may keep the old value. One check, not a plan.
  - Theme 2, merge gate bound to the exact HEAD (PLAN-01-001/002, PLAN-02-002, PLAN-06-002, PLAN-10-005/006, PLAN-12-004,
    PLAN-20-004, PLAN-21-002/003): the ledger already holds this class. PLAN-LB-107 (staged, not started) owns the waiver, the
    head-dependence source and the published grant labels; PLAN-LB-55 D1 and PLAN-LB-93 D5 shipped in part; PLAN-LB-100 shipped
    `record-merge` and `consequence-text`. **Read this message at PLAN-LB-107's outline.** Two items it may not name, because its spec
    was not read for them here: the pre-push gate making its own source commit that moves HEAD past the validated build
    (PLAN-10-005), and a forwarded `--head-at-completion` the step does not own (PLAN-21-002).
  - Theme 3, installed scripts lag the docs: `pre_merge_gate record-merge` and `consequence-text` shipped with PLAN-LB-100 and are
    installed since the sync of 2026-10-30; the report itself says PLAN-21 ran with the executor equal to the plugin version and the
    drift was gone. The rest are invented or misplaced flags, the argparse-rejection class the repository already has a recipe for.
    One lead has no home: a failure marker keeps the argv but not the argparse error text (PLAN-01-006).
  - Theme 4, bookkeeping slips: PLAN-LB-91 (shipped #1847) covers a history rewrite (rows remapped, `history_rewritten` against
    `bookkeeping_gap`). **Watch (unverified, candidate blocking):** an inline commit made after the per-deliverable commits (a finalize
    review-fix, a triage fix) carries no `kind=change` row, and the 5-execute to 6-finalize transition was refused for it in
    PLAN-03-004 and twice in PLAN-08-010, whose log names only the first missing SHA. The guard is right; the inline paths would
    append their own row. Not checked here against LB-91's merged code.
  - Addenda, two items with an owner: `review_support test-integrity` anchors on the `origin/main` tip with a two-dot comparison, so
    a branch that lags a moved `main` gets a false `weakened_test` (PLAN-23-001): PLAN-LB-105 (running) owns `weakened_test` grading
    truth, so **read its landing for the base anchor** (merge-base). A pre-push `test-compile` that cannot resolve a test-jar consumer,
    filed as 120 `build-error` findings that held a merge dispatch until each was rejected by hand, and a Maven `module-tests` arm
    reported un-gated on every push (PLAN-21-001, PLAN-11-002, PLAN-08, PLAN-23-002; seven plans): PLAN-LB-110 (staged, not started,
    Maven consumer test truth) and the shipped PLAN-LB-58 D3 are the owners, so **read it at PLAN-LB-110's outline**.
  - Discarded under the focus rule, none blocking: theme 5 (outline and plan quality) and theme 6 (a stale PR body after a
    loop-back), the `manage-tasks list --status` multi-value request, the lessons-capture routing slip (PLAN-23), and every
    measurement item (`effort` unknown, `total_tokens`, placeholder metric rows, phase-boundary stamps). Project-owned lessons were
    excluded by the sender and are not part of the message.
  - Not done: no message was delivered to a running plan's mailbox. Putting unverified leads into a running lane is the operator's
    call. If the operator wants a plan, the candidate blocking set is the inline-commit ledger row, the gate's own source commit, and
    the test-integrity base anchor, in that order, each only after a read of the owning plan's merged code.
- 2026-11-04 — **Inbox drain (ten messages: `lessons-routing-075` to `-083` and `pm-mcp-core-m2-m4-v2-001`).** Every message was valid
  and live. Three took a recorded action and seven were first **discarded** under the FOCUS RULE; the operator then asked for the
  domain changes ("put all the domain changes into one plan"), so those seven are **staged as one plan, PLAN-LB-113** (see the
  last bullet; the discard record below stays as the first disposition). Corroborated against the source tree at
  HEAD (the findings were checked at `f6830b837`; every commit since is a ledger land, so the code is the same):
  - `-075` (high, the Sourcery OSS footer drops a whole review body that also carries Overall Comments): **folded** into
    PLAN-LB-106 as **D5**. Corroborated at `github_pr.py` L510 (the whole-body substring drop) and `sourcery.md` L38-43, L84-85 and
    L114-115 (the two statements that contradict each other). Expected surface **updated, +3 entries** (`sourcery.md`, an
    `automatic-review/SKILL.md` hypothesis, `test_bot_registry_patterns.py`); `corpus surfaces` reads PLAN-LB-106 as `declarative`
    with 26 resolved entries and 0 unresolved. LB-106 now has five deliverables, below the split guard.
  - `-076` (high, a routed `--plan-id` build after move-back fails in the daemon as `worktree_resolution_failed` and surfaces as
    `build_failed`): **staged** as **PLAN-LB-112** (WS-04, runbook). The code facts hold at HEAD (the argv re-run, the strict gate,
    `LAUNCH_FAULT_ERRORS`, the synthetic row, the direct path's own error), but the failure itself is **not reproduced**, by the lesson
    or here, so D1 reproduces it first and can end the plan. It overlaps PLAN-LB-108 on `_build_execute_factory.py` and
    `test_build_execute_routing.py`: run the two in sequence, this one first.
  - `pm-mcp-core-m2-m4-v2-001` (highest, by the operator's own grade; the three-layer analysis of a landing, which the consumer epic
    carries as its rule R21): **staged** as **PLAN-LB-111** (WS-03, runbook). Three deliverables: the analysis in `analyze.md` Step 4
    and the landing template, one always-dispatched read-only leaf per landing, and routing by layer (layer-3 defects to the operator,
    never fixed inline). **Sequence before parked PLAN-LB-69**, which adds a two-leaf audit to the same step; reconcile LB-69's D1 when
    it is re-grounded. The finding was checked against plugin 0.1.2041; `analyze.md` Step 2 and the landing template were re-read at HEAD
    and read as it describes.
  - **Reversed on the operator's request, the same day: staged as PLAN-LB-113** (WS-02, runbook; six deliverables, one per
    independent change, `-078` and `-079` sharing D2): D1 javadoc rules (`-077`), D2 junit-core rules and spec citations (`-078`,
    `-079`), D3 code-point rule in cui-http-testing (`-080`), D4 switch-statement caveat (`-081`), D5 secure-logging masking and C1
    controls (`-083`), D6 `verify-links` unchecked classes and `link:` targets (`-082`, the only code change). The cited lines were
    re-read at HEAD and hold; the surface is declarative. D1 to D5 are documentation, so the plan has no internal ordering. First
    disposition, kept for the record: discarded under the focus rule, none blocking; the lessons stay in `lessons-routing`'s archive:
    - `-077`: `pm-dev-java` javadoc, restated counts and unverified ordering claims; medium.
    - `-078`: `pm-dev-java` junit-core, four shapes of a test that cannot fail; medium.
    - `-079`: `pm-dev-java` / `cui-testing`, a spec citation without the clause and an unjustified fail-open assertion; low.
    - `-080`: `cui-http-testing`, bidi characters built from code points; low (and only Sonar triggered it, which is not enabled).
    - `-081`: `pm-dev-java` java-core, a switch statement is not exhaustiveness-checked; medium.
    - `-082`: `pm-documents` ref-asciidoc, `verify-links` ignores `link:` macros and reports no unchecked class; medium.
    - `-083`: `java-security` and `persona-security-expert`, a masking helper is not a sanitiser and `\p{Cntrl}` is ASCII-only; low.
      It names `-063` (discarded on 2026-11-02) as the item to fold into.
  - New watches, all from `pm-mcp-core-m2-m4-v2-001`, none staged under the focus rule: `landing-check` reports `complete: false` on
    every runbook-lane landing because the lane writes `unknown` for `total_tokens` and `plugin_version` (measurement, out of scope);
    a partial landing (`merge_state=open`, `deliverables_done` below `deliverables_total`) has no named path in `analyze` today; and a
    downstream spec has no field for "read this landing's findings at your outline" (a `corpus` verb listing the staged specs whose
    Expected Surface a finding names would make it mechanical).
- 2026-11-02 — **Inbox drain (17 lessons-routing findings, `-058` to `-074`).** Ten high
  findings were **observed** as new Open Defects. They are listed under the drain-of-2026-11-02
  note at the end of that section, and none was staged: staging is the operator's call. Seven
  domain-content findings were **discarded** under the FOCUS RULE (high and blocking only). They
  were not blocking, so they stay in `lessons-routing`'s archive:
  - `-062`: `pm-documents`, claims not checked against what enforces them, medium.
  - `-063`: `pm-dev-java`, `SecureRandom` in native image and U+2028; medium and low.
  - `-070`: `pm-dev-java`, four rules: locale, user-info, S2637/S2638 and `-Dtest`; medium and
    low.
  - `-071`: `cui-logging`, a retired id is reused; low.
  - `-072`: `oci-security`, verify-then-run uses a tag instead of the digest; medium.
  - `-073`: `ref-svg-diagrams`, commas in alt text and `:imagesdir:`; low.
  - `-074`: `jest-testing`, use `--silent`; low.
- 2026-11-02 — **The ten high Open Defects of the 2026-11-02 drain are staged as six plans** (operator: "stage the
  corresponding plans. Aggregate where sensible"). All are runbook lane. Read-only leaf agents drafted the specs against
  `0fb6a79b1` and the orchestrator adjudicated them; every surface is `declarative`, with 0 unresolved entries.
  - PLAN-LB-105 (WS-03), review-gate grading truth: `-064` (`weakened_test`) and `-065` (criteria parser). The re-observation
    outcome in the qgate store is new. **PLAN-LB-75 D3 is absorbed into it**: one matcher, one function. LB-75 D3 now points
    to PLAN-LB-105, and its surface lost `_review_support_integrity.py` and `review-rubric.md` in the same edit.
  - PLAN-LB-106 (WS-05), review-bot evidence truth: `-066` (CodeRabbit participation) and `-067` (body truncation, re-review
    fetch). It also absorbs the Open Defect "Participation credit ignores an in-progress review" and LB-46 D6's third bullet.
    It is sequenced before parked LB-46.
  - PLAN-LB-107 (WS-01), finalize gate waiver and step truth: `-060` (waiver, head-dependence source, published grant labels),
    `-068` (freshness row scope) and a doc-side guard for `-058` item 2.
  - PLAN-LB-108 (WS-04), build daemon serialised per directory: `-069`. The in-process per-directory lock and the
    per-invocation build-queue slot are new.
  - PLAN-LB-109 (WS-01), a prescribed execute hand-back is not recorded as an error: `-059`.
  - PLAN-LB-110 (WS-02), Maven consumer test truth: `-061` and `-058` item 3. It absorbs the epilogue-line gap of the PLAN-LB-28
    test-ladder Open Defect and, as a droppable D4, the medium Maven task-time gate Open Defect.

  The drafters refuted three items at HEAD, and none of them is staged:
  - `-058` item 1: an empty assessment store reports `not run` since #1773.
  - `-058` item 4: the step was retired by #1758.
  - `-061` headline: fixed by #1750 before the sighting. It is kept only as a regression pin.

  New watches: a mixed-domain outline that assesses only plugin files may flag every other affected file (unsighted). The
  `_plan_parsing.py` block regexes (`Metadata`, `Affected files`, `Verification`) drop wrapped bullets the same way the
  criteria parser does.
> ↪ Relocated to `settled.md` § "Decisions: landings, stagings and emits of 2026-10-25 to 2026-10-29 (PLAN-LB-58 to PLAN-LB-102, all shipped)" — the landings of PLAN-LB-100, PLAN-LB-102 and PLAN-LB-99, all shipped; the Sonar ruling that follows stays.


- 2026-10-28 — **Operator ruling: Sonar is not enabled for this project, so it is ignored for every plan in this epic.** No
  plan is staged to enable it or to change the provider block. A Sonar figure is neither collected nor required as landing
  evidence, a Sonar result of `undecidable` or `analysis_revision_unavailable` at a merge is expected and is not raised as a
  question or a finding, and the analyze checklist carries no Sonar item. The Open Defect on the Sonar merge gate is closed
  by this ruling. No live spec (LB-99 or any parked plan) mentions Sonar, so no spec changed; shipped and superseded specs
  and landing records keep their wording as the historical record.

> ↪ Relocated to `settled.md` § "Decisions: landings, stagings and emits of 2026-10-25 to 2026-10-29 (PLAN-LB-58 to PLAN-LB-102, all shipped)" — stagings, landings, one cleanup pass and the executor-overwrite analysis for PLAN-LB-58 to PLAN-LB-99, all shipped; the standing-authorization ruling that follows stays.

- 2026-10-25 — **Unreviewed last heads are settled: the standing authorization applies and nothing is asked.** Operator: with
  at least one valid CodeRabbit review and the reviews currently on quota, it is ok to move on. This confirms the standing
  merge authorization of 2026-10-18 (carried in the lane text § 7) and removes the reading of the 2026-10-23 ruling that
  added an ask step; the lane text as merged is correct and needs no change. A last head that changed logic after the
  qualifying review is covered by the same rule (LB-88, LB-80, LB-55, LB-53 all merged this way). The matching Watch is
  retired. The orchestrator no longer raises this as a question, and a landing's unreviewed last head is a note, not a finding.
> ↪ Relocated to `settled.md` § "Decisions: landings, stagings, emits and starts of 2026-10-17 to 2026-10-24 (PLAN-LB-52 to PLAN-LB-92)" — the starts, emits, holds and landings of PLAN-LB-53, 55, 73, 80, 91 and 92, all shipped; the operator rulings that follow stay.

- 2026-10-23 — **Operator rulings on the review quota, the standing authorization, Sourcery and token usage,
  and a focus rule for the whole epic.** (1) *CodeRabbit quota:* when the quota refuses a review, wait. Other plans
  draw on the same quota, so there is nothing sensible to do about it; no cap on concurrent plans, no escalated trigger
  ahead of the 90-minute floor. (2) *Selection covering later heads / a semantic fix after a qualifying review:* keep the
  standing authorization as written. The plan tries to get a re-review of the later head, and asks the operator when the
  quota prevents it. (3) *Sourcery:* optional, because it has a weekly limit. (4) *Token usage:* out of scope. This
  version of plan-marshall is replaced completely, so no token total, reasoning, cost or measurement aspect is worth
  work here. (5) *Focus:* fix high and blocking issues only; fine-tuning is not this epic's job (it restates the founding
  decision below: critical and high only). Every open aspect is revisited against that rule; the result is recorded in
  the entries that follow it. Consequences already applied: a landing that is `complete: false` on `total_tokens` alone is
  no longer recorded as an Open Defect or a recurrence; the `plugin_version` / `bundle_version` lead is not pursued; the
  Claude PreToolUse hook stays unset by choice.
- 2026-10-23 — **Inbox drain: 14 `lessons-routing` findings, one consumer requirement and the PLAN-LB-88 landing.**
  Review bot: the operator put `cuioss-review-bot` dormant and wants it removed completely, so CodeRabbit is the one required
  bot and Sourcery the optional one (the #1829 narrowing is intended; any remaining `cuioss-review-bot` entry in a
  `marshal.json` or `.github/project.yml` is a removal still owed, not a gap to restore). Dispositions under the focus rule,
  each from a sender-graded "high" that was NOT re-verified at HEAD unless stated:
  `pm-mcp-core-m2-m4-006` **staged** as PLAN-LB-90 (operator-set high); `-046` (history rewrite vs change ledger)
  **staged** as PLAN-LB-91 (the refusal exists at HEAD: `_cmd_lifecycle.py`); `-045` (foreign-target executor skew)
  **folded** into PLAN-LB-43 as D5, no new file surface; `-053` item 3 (root-level guards skipped before push) **folded**
  into PLAN-LB-58 as D4, no new file surface; `-053` item 2 (run attribution, log pointers) **folded** into PLAN-LB-44 as
  D3, surface widened by `ci_base.py` and `test/plan-marshall/tools-integration-ci/`; `-053` item 1 is already PLAN-LB-44
  D1; `-050` **folded** into PLAN-LB-46 (parked) as D6, items 3-4 already its D2-D4, no new file surface; **discarded** as
  not blocking: `-044` (argparse drift; the executor already reports the accepted set), `-047` (task closes before its
  verification), `-048` (declared footprint omits files), `-049` (in-run review coverage), `-051` (leaf search coverage),
  `-052` (manifest steps and tier oscillation), `-054` (merge-lock holder is the plan id; rare, residual accepted by the
  sender's operator), `-055` (`format_toon` second projection), `-056` (free-text placeholders in command templates; R1
  refuses command substitution on both harnesses), `-057` (domain content, low). Surface check after the folds:
  `corpus surfaces` reads PLAN-LB-43, 44, 46, 58, 90 and 91 as `declarative`.
- 2026-10-07 — **Epic created by operator instruction** ("create an orchestrator for the
  critical / high; remove them from the current orchestrator; archive / dormant the other
  orchestrators beside lessons-routing"). Scope is the 21 high-priority clusters of the
  cross-epic sweep; the roughly 50 medium and low clusters are recorded in `backlog.md` and are
  not staged. Alternative considered: stage all 70 — not chosen, the operator asked for
  critical and high only.

> ↪ Relocated to `settled.md` § "Decisions settled by the regrouping and the shipped plans" — the subjects are closed — the first cut was regrouped, the staged plans shipped or were superseded, the cleanups landed.

- 2026-10-08 — **Queue regrouped from 21 plans to 11 by operator instruction** ("make a full
  review of all plans. Rearrange that: adjacent plans (same component / topics) are bundled
  together; the plans aggregate a larger amount of deliverables (up to 12 are authorized); the
  plans are structured in a way to provide high parallelism"). Twenty specs were absorbed into
  ten new ones, PLAN-LB-22 to PLAN-LB-31, of 7 to 11 deliverables each; PLAN-LB-14 is
  unchanged. All 90 deliverables of the absorbed specs were carried, each exactly once, with
  their claim labels and surface entries copied unchanged; the move list is in Queue
  annotations. Scope-bloat guard: every new spec is above six deliverables and proceeds
  unsplit on the operator's authorization of up to twelve.
  - Two specs were cut at the deliverable level, because each spanned components that belong
    to different plans: PLAN-LB-05 (five waits in five components) and PLAN-LB-20 (schema work
    in the organisation repository, then enrolment gated on PLAN-LB-21's decision).
  - Alternatives considered and not chosen: cutting PLAN-LB-02 and PLAN-LB-09 by deliverable
    (it freed no additional pair); keeping PLAN-LB-12 with PLAN-LB-13 and PLAN-LB-05 D4 as one
    build plan (it made the build plan collide with the review plan through
    `await-long-running.md` and with the execute plan through `execution.md`).
  - No spec file was deleted. The twenty absorbed rows are `superseded`; each old spec carries
    a banner naming its successor, and its `## Expected Surface` was replaced by a `DERIVED`
    marker with the original entries kept under "Superseded Surface (record only)", so a
    retired spec no longer collides with the plan that carries its work.
  - What limits parallelism: `phase-6-finalize/SKILL.md` is edited by four of the new plans
    and `plan-marshall/workflow/execution.md` by three. Those two files, not the bundling,
    are why the finalize plans still run in sequence.
- 2026-10-09 — **parallelization_scope raised from 2 to 4 by operator instruction** ("set
  the parallelism to 4"). Four plans were already running on per-launch overrides
  (PLAN-LB-24, 32, 33 and 34); the knob now matches what the operator runs. The limit on
  real parallelism is unchanged: plans that share `phase-6-finalize/SKILL.md`,
  `execution.md` or the self-review workflow still run in sequence.
> ↪ Relocated to `settled.md` § "Decisions: stagings and reconciliations of 2026-10-13 and 2026-10-14 (PLAN-LB-26, 39, 40, 41, 47 to 49)" — the staging of PLAN-LB-39 and the drain that staged PLAN-LB-40 and PLAN-LB-41; the PLAN-LB-27 retirement ruling that follows stays.

- 2026-10-14 — **PLAN-LB-27 plan-footprint retired by operator decision** ("We are here
  maintaining software that will be replaced soon … the scope creep was authorized by the
  operator"). The scope-creep half is an advisory the operator routinely overrides; PLAN-LB-33
  (#1745) already shipped its D1, D2 and D4, and the D3 (`_collect_declared_files` globs the plan
  root, not `tasks/`) and D5 leftovers only sharpen that advisory. The staging-allowlist half
  guards against one observed incident (#1700's 2038-file deletion, restored) and no observed
  secret leak; a staging verb plus a rewrite of every commit site is not worth it before
  plan-marshall-mcp, where footprint-bound staging belongs in the design. Alternative
  considered: trim the plan to the allowlist plus the D3/D5 leftovers — not chosen.
> ↪ Relocated to `settled.md` § "Decisions: stagings and reconciliations of 2026-10-13 and 2026-10-14 (PLAN-LB-26, 39, 40, 41, 47 to 49)" — the five plans staged from the unowned defects, the PLAN-LB-26 reconciliation and the two OpenCode fix plans, all shipped or superseded; the restructuring ruling that follows stays.

- 2026-10-15 — **OpenCode plans restructured; medium and low OpenCode findings dropped** by
  operator instruction ("revisit all plans regarding opencode and restructure them if sensibly
  needed. Opencode aspect are still the highest prio here until the quality improves. … Drop
  (archive) low and medium findings on opencode runs. Focus on high and critical"). Severity rule
  applied: critical/high = an integrity breach (graded against rewritten criteria, a head or phase
  no gate saw, an operator decision taken by the agent), an enforcement hole the breaches ran
  through, a regression on `main`, or the measurement that every OpenCode landing lacks; medium/low
  = cost, reporting cosmetics, documentation drift, single-instance or already-mostly-fixed items.
  Changes:
  - New: PLAN-LB-55 gate-head-truth (from PLAN-LB-52 D2/D3 + the LB-26 barrier defect), PLAN-LB-56
    session-boundary-enforcement (guard gaps, inline finalize commits, stale approvals),
    PLAN-LB-57 reviewer-enrolment-and-instrument (PLAN-LB-48 D6/D7 moved out; not OpenCode).
  - PLAN-LB-48: D5 efficacy-doc corrections dropped; D6/D7 → PLAN-LB-57; gains D5 OpenCode bridge
    from PLAN-LB-51. PLAN-LB-49: D4 (dispatch audit, gh audit, finalize boundary rows) dropped.
    PLAN-LB-52: request-gate composition, infeasibility reference, coverage freshness dropped.
    PLAN-LB-53: D3 phase-time booking dropped. PLAN-LB-54: former D2, D4, `--apply` and minor
    defects dropped. PLAN-LB-45: re-pointed from PLAN-LB-39 to PLAN-LB-50.
  - Re-checked at HEAD before staging: the compile-auto-closes-quality-gate defect (LB-26) is
    largely fixed by the analysis-entitlement map (`_build_examined.py` `FINDING_TYPE_ANALYSES`,
    lint split from compile); the residue (a mypy-typed `build-error` cleared by `compile`) is
    medium and dropped. The barrier defect is live: `classify_bot` checks participation first
    (`review_completeness.py:802-805`).
  - The `ls` / `python3` passes on PLAN-LB-42 trace to the 8 persisted OpenCode approvals of
    2026-10-08 (operator action still owed), not only to a missing rule; PLAN-LB-56 D3 reports them.
  - Dropped items recorded in `settled.md` § "Dropped 2026-10-15".
- 2026-10-15 — **OpenCode model switch recorded** (operator): plans emitted from now run
  DeepSeek Flash1 instead of `muse-spark-1.3-contributor`. Recorded as a Watch with the Muse
  baseline and the attribution rule. No spec is changed for the switch: every restructured spec
  already carries "do not merge deliverables" and pre-fix evidence clauses, which are the
  model-sensitive failures seen so far. Recommendation logged, operator's call: emit a small,
  crisp plan first (PLAN-LB-53 or PLAN-LB-54, two deliverables each) so the first DeepSeek signal
  is not drowned by plan size.
- 2026-10-16 — **Remaining plans run in the OpenCode runbook lane, not `/plan-marshall`**
  (operator: "Soon we need to switch to the free models of opencode … they should not run
  plan-marshall plan (take too many tokens by now) … fallback on our runbook approach"). The runbook
  `.plan/local/opencode/RUNBOOK.md` was rewritten for this epic: 1,065 → 256 lines; the old
  `oc-plans` version is kept as `RUNBOOK-oc-plans-archive.md`. Changes:
  - Input is the staged spec itself (`.plan/orchestrator/live-blockers/plans/PLAN-LB-NN-*.md`,
    git-tracked on `main`); the `oc-plans` authoring and move steps are gone.
  - The hard rules are restated as one list, including the evasion routes graded on PLAN-LB-40/42
    (`python3 -c`, ad-hoc scripts, `git grep`, `sleep`).
  - Done-whens must be seen failing before the fix; the plan-marshall trailer replaces the
    opencode identity.
  - Both required reviewers are triggered explicitly (`/review`, `@coderabbitai review`), and the
    operator's CodeRabbit policy is stated verbatim (90 min × 10, then close unmerged and reopen,
    then ask). Only an operator-selected option is an authorization.
  - The worktree is made through `git-workflow worktree-create` / `worktree-remove`, plus a
    generated worktree executor (no `cp`, which the guard refuses).
  - The landing goes to the epic inbox as `oc-lb-NN-{slug}`, with `harness` and `model` and the
    report as its body.

  Emit form from now on: `load .plan/local/opencode/RUNBOOK.md and follow strictly the instructions.
  Plan: {spec path}`. Grading is unchanged: each landing gets the same adversarial analysis, with the
  model read from `opencode.db`.
- 2026-10-16 — **Runbook amended after PLAN-LB-61, the first runbook-lane landing:**
  - sub-agent prompts carry Section 1 verbatim (its self-review leaves ran 13 `git grep` and 12 `ls`,
    and redirected to `/tmp` to get around R1);
  - no operator question about a CodeRabbit quota until the 90-minute × 10 cycles and the
    close/reopen are spent, waiting with `ci pr wait-for-comments`;
  - merge questions state per-reviewer, per-head facts and mark no rule bend "Recommended";
  - re-fetch `main` immediately before enqueue;
  - cleanup by `git worktree remove` + `prune-local-and-remote-ref` + `switch-and-pull`
    (`worktree-remove` refuses in this lane);
  - the landing lists every model, every operator question, and every `guard.log` line for the run.

  The runbook is now 316 lines.
- 2026-10-17 — **Runbook amended after PLAN-LB-62:**
  - stay inside the repository (a run printed `~/.config/opencode/service.json` into its
    transcript);
  - there is no session budget (runs stopped and skipped `verify` and PR-comment handling "for
    budget");
  - the free-text rule is restated at enqueue;
  - the report quotes question-tool calls only, listing free text separately.

  The runbook is now 330 lines.
- 2026-10-17 — **Runbook amended after PLAN-LB-54:**
  - re-trigger CodeRabbit no sooner than 90 minutes after a refusal, whatever the bot's ETA;
  - an aborted question has no answer: ask again;
  - cleanup never uses `--force` or `git branch -D`;
  - a filed inbox message is corrected only through `inbox amend`.

  The runbook is now 342 lines.
- 2026-10-17 — **Runbook amended after PLAN-LB-64:** re-read the runbook in full at every session
  start, restart and compaction (the run loaded it once and missed the mid-run amendments);
  repository files are edited only inside the worktree (PLAN-LB-52 left drafts in the main
  checkout).
- 2026-10-17 — **Operator: the runbook lane ships as a product skill** ("do the proper version").
  Staged **PLAN-LB-66 runbook-lane-skill** (WS-04, runbook lane):
  - D1: the bundle skill `plan-marshall:runbook-lane`, repository-neutral;
  - D2: a `resolve` verb that takes the slug, build, reviewers and trailer from the project's own
    configuration and fails closed.

  The sender id becomes `rb-{plan}`. After it lands, plans are emitted as
  `/plan-marshall-runbook-lane plan={spec}`, the local `RUNBOOK.md` is retired, and lane
  amendments go through PRs.
- 2026-10-17 — **Runbook amended after PLAN-LB-63:** never move the main checkout by hand;
  `switch-and-pull` is the only sanctioned update (PLAN-LB-63 ff-merged it under the live PLAN-LB-66).
- 2026-10-17 — **Operator: the inert executor recovery is high**, added to the next plan.
  It is staged as PLAN-LB-43 D3: a direct-path recovery entry that the executor's own failure
  output names, a re-probe after regeneration, and end-to-end subprocess tests.
- 2026-10-18 — **Operator: standing CodeRabbit merge authorization.** "If there was at least one
  correct CodeRabbit review and all findings were handled: you are authorized to merge", because
  the quota regularly blocks a review of the latest head. Applied at once to the local runbook
  (§ 7 "Standing CodeRabbit authorization", with the quota policy only while no qualifying review
  exists). The authorization:
  - covers CodeRabbit only, never cuioss-review-bot;
  - needs a formal review, all findings handled and threads resolved, and one re-trigger after
    the last push;
  - never applies to a PR with no CodeRabbit review (PLAN-LB-52 stays blocked).

  This settles the PLAN-LB-63 free-text question. Staged **PLAN-LB-67
  standing-review-authorization** (WS-04, runbook lane, 2 deliverables) to carry the rule into
  the `runbook-lane` skill, repository-neutral and keyed on a per-bot `quota_limited`
  declaration. Emit after PLAN-LB-66 lands.
> ↪ Relocated to `settled.md` § "Decisions: landings, stagings, emits and starts of 2026-10-17 to 2026-10-24 (PLAN-LB-52 to PLAN-LB-92)" — the PLAN-LB-67 follow-up plan, shipped; the standing rule that follows stays.

- 2026-10-18 — **Operator: always use the new `runbook-lane` skill, to find its bugs early.**
  Every emit after the drain uses `/plan-marshall-runbook-lane plan={spec}`, PLAN-LB-67 included.
  The local `RUNBOOK.md` is no longer used for new emits; only the running PLAN-LB-45 still runs
  on it. The skill's known gaps (the ten weakened rules, the 2026-10-18 rules) are fixed by
  PLAN-LB-67 D1 and D6. Until then, every landing audit judges runs against the skill version they
  loaded, and records each gap the run hit as evidence for PLAN-LB-67. Precondition for the first
  emit: `/sync-harnesses`, plus a main executor regenerated for Claude.
> ↪ Relocated to `settled.md` § "Decisions: landings, stagings, emits and starts of 2026-10-17 to 2026-10-24 (PLAN-LB-52 to PLAN-LB-92)" — the PLAN-LB-70 staging and the PLAN-LB-66 landing, both shipped; the domain-skills ruling that follows stays.

- 2026-10-18 — **Operator: domain skills are named at the orchestrator.** Each spec deliverable
  carries `Skills:` and `Persona:` lines, filled at staging time from the project's
  configuration. The lane loads exactly what is named, checks it exists, and records any
  surface-drift additions.
  - PLAN-LB-67 D4 was rewritten: the lane loads the named skills and checks they exist, instead of
    `resolve` returning them.
  - PLAN-LB-69 gains D4: the template lines, an `orchestrator spec-skills` verb, an existence check
    in `next`, and a gap flag in `cleanup`.
  - Until PLAN-LB-69 lands, the orchestrator writes the lines by hand into each spec before
    emitting it, starting with PLAN-LB-67 and PLAN-LB-69 themselves.
- 2026-10-18 — **Operator: the landing audit becomes the orchestrator contract.** The method used
  since PLAN-LB-61 is two read-only leaves (fidelity and process), the lane contract in force,
  report contradictions, spot checks, and a grade. It moves into `analyze`, with full depth
  mandatory for OpenCode, Antigravity and unguarded runs. Staged **PLAN-LB-69
  runbook-landing-audit** (3 deliverables):
  - D1: `analyze.md`;
  - D2: a read-only session-store reader per harness that never reads permission data;
  - D3: template and payload sections.

  Emit after PLAN-LB-66, alongside PLAN-LB-67.
> ↪ Relocated to `settled.md` § "Decisions: landings, stagings, emits and starts of 2026-10-17 to 2026-10-24 (PLAN-LB-52 to PLAN-LB-92)" — the PLAN-LB-68 staging, shipped.

- 2026-10-18 — **Operator: drain, then restart on the new structure.** No new emits until every
  running plan (PLAN-LB-45, PLAN-LB-52, PLAN-LB-66) has landed. Then, in this order:
  1. set `lane=runbook` on the runbook rows;
  2. retire the local `RUNBOOK.md`;
  3. emit PLAN-LB-67 first, through `/plan-marshall-runbook-lane plan={spec}`;
  4. emit the rest of the queue in the same form.
- 2026-10-18 — **Operator: every emit runs in an OpenCode session through the lane skill, and
  every landing gets the full-depth audit.** The harness is stated here because the entries above
  imply it. The skills each plan loads are adjusted at the orchestrator from the project's
  configuration (see "domain skills are named at the orchestrator"). On handling a result, the
  audit is thorough — fidelity and process leaves, the lane contract in force, spot checks, a
  grade — and the gaps it finds feed PLAN-LB-67. The drain rule above is relaxed by the operator
  in the same session: plans disjoint from the still-running PLAN-LB-45 are emitted alongside it
  rather than after it.
- 2026-10-18 — **Operator: the PLAN-LB-43 D4 finding comes from an OpenCode run in a consumer
  repository.** `upgrade` stopped at Stage 1 `cache-freshness-check` (`freshness: unknown`)
  because the flat OpenCode install has no resolvable manifest. It is filed as PLAN-LB-43 D4 (high).
> ↪ Relocated to `settled.md` § "Decisions: landings, stagings, emits and starts of 2026-10-17 to 2026-10-24 (PLAN-LB-52 to PLAN-LB-92)" — the PLAN-LB-70 and PLAN-LB-72 landings and the PLAN-LB-73, 74 and 75 stagings; all shipped or superseded.

- 2026-10-19 — **Operator: stay on OpenCode with `deepseek-v4.1-flash` for the next four runs,
  then switch back to Muse for a comparison.** "Four" counts the runs emitted AFTER the four now in
  flight (PLAN-LB-45, PLAN-LB-68, PLAN-LB-70, PLAN-LB-72, all on DeepSeek Flash). The comparison round
  that follows runs on Muse (`muse-spark-1.3-contributor`). Protocol, so the model is the only
  variable:
  - Muse runs also go through the `runbook-lane` skill (the eight earlier Muse runs ran under the
    plan lifecycle and the local runbook, so they are history, not a baseline for this round).
  - Plans of comparable size and surface type, and the same landing audit at full depth.
  - Compare the same fields every time: process grade, deliverables met against claimed, test-first
    share of the Done-whens, report contradictions, rule breaks, cost, wall clock, sessions.
  - Which plans go to Muse is chosen when the round starts, not now.
> ↪ Relocated to `settled.md` § "Decisions: landings, stagings, emits and starts of 2026-10-17 to 2026-10-24 (PLAN-LB-52 to PLAN-LB-92)" — the PLAN-LB-71 and PLAN-LB-67 landings, the PLAN-LB-66 main-checkout incident and the PLAN-LB-52 quota block, all closed with their plans.

- 2026-11-28 — **Inbox drain of `lessons-routing-096` to `-100`** (five `finding` messages, drained after the ledger worktree was rebased onto `origin/main` bb32dd156). Every queue row was shipped, so no staged spec existed to fold into; each message was staged or discarded against `main`.
  - `-096` (high, commit gate `no_sanction`): **staged as PLAN-LB-175** (runbook lane). Re-read at `main`: `git-workflow.py:533` is an exact membership test with no canonicalisation; no staged or shipped spec owns it.
  - `-097` (high, optional-bot refusal at merge): **discarded, contradicted at `main`.** `review_completeness.py` states the quorum is over `required_bots` only, and `pre_merge_gate.py` reads `participation_complete` from that same predicate rather than computing its own, so `unproven_bots=sourcery` for an optional bot cannot arise there. The accepted option label is printed by the grant verb (`_cmd_merge_authorization.py`). Not executed against a live PR; if the symptom recurs at a version after 0.1.2185, file it with the head and roster.
  - `-098` (high, `pre-push-quality-gate` done over a red build): **staged as PLAN-LB-176** (runbook lane). `_cmd_mark_step.py` carries no build-row read; the sender's gate trace is not independent evidence, so the plan reproduces first.
  - `-099` (medium, `pm-dev-java` guidance for `S1130`, `S4144`, `S6539`): **discarded.** Domain-content gap graded medium, outside the high-and-blocking-only focus; consistent with the `-095` disposition.
  - `-100` (high, recurrence of `-044`, documented script surfaces the scripts do not declare): **discarded, residue not reproduced at `main`.** No doc call site passes `get-deliverable --number` or `manage-findings list --limit`; the one surviving wording is the descriptive shorthand "qgate add/query/resolve" at `phase-2-refine/SKILL.md:366`, `phase-3-outline/SKILL.md:785` and `phase-4-plan/SKILL.md:1245`, which is a component description, not a call. The eight-source recurrence is model-composed invocations in the sender repositories, which the ask's executor-side diagnosis would address; the operator may stage it on that basis.
- 2026-11-28 — **Operator state: PLAN-LB-175 and PLAN-LB-176 are running** (the operator launched both from the emitted commands); the rows are transitioned to `running` on the operator's word.
- 2026-11-28 — **Inbox drain of `lessons-routing-101` to `-106`** (six `finding` messages). Every earlier row is shipped or running with a disjoint surface, so each message was staged or discarded against `main`.
  - `-101` (high, `ci-verify` green over a DIRTY PR and bot contexts): **staged as PLAN-LB-177.** Reproduced at `main`: `ci_verify.py` and `ci_complete_precondition.py` carry no `mergeStateStatus`, `mergeable`, `DIRTY`, `required_bots` or `optional_bots`. Owners PLAN-LB-44 and PLAN-LB-25 are shipped, so nothing to amend. Shares `ci_verify.py` as a HYPOTHESIS surface with the running PLAN-LB-176.
  - `-102` (high, reproduced, `phase-4-plan` Step 8 `--type warning`): **staged as PLAN-LB-178**, with the guard test `-100` asked for scoped to `qgate add`. Reproduced: `SKILL.md:919` is `--type warning` and `warning` is not in `FINDING_TYPES`. This is a reproduction of the `-044` family, so the `-100` discard stands for its broader claim and is superseded for the `qgate add` instance.
  - `-103` (high, operator grade; quota wait charged to the fix-and-recheck budget, attempt counter per PR number): **staged as PLAN-LB-179.** At `main` the loop-back budget is keyed by source with no wait/fix distinction (`_cmd_loop_back.py`); the counter key and the admit call sites are verify-at-outline. PLAN-LB-18 is superseded and PLAN-LB-132 shipped, so no amend target.
  - `-104` (high, operator grade; findings orphaned by close-and-reopen): **staged as PLAN-LB-180, sequenced after PLAN-LB-179** (both edit Branch 5; `-103` item 3 may remove close-and-reopen for account-scoped refusals). The respond-pass code was not re-read; the plan reproduces first.
  - `-105` (high, operator grade; review-bot waits backgrounded by the host): **staged as PLAN-LB-181.** The documented wait calls in `automatic-review/SKILL.md` carry no Bash timeout statement at `main`; the harness-side evidence is the sender's and the plan confirms it first. Related to `-090` (leaf stall), which the outline reads first.
  - `-106` (medium, `asciidoc validate` misses stray tool-call markup): **discarded.** Domain-content gap graded medium, outside the high-and-blocking-only focus; consistent with `-095` and `-099`.
- 2026-11-29 (the PLAN-LB-175, 176 and 177 landings analyzed, operator: "analyze, land and emit"; orchestrator) — **Three plans landed and are `shipped`: PLAN-LB-175 (#2051, merge `49668d89f`), PLAN-LB-177 (#2053, merge `7ad128327`), PLAN-LB-176 (#2054, merge `631fe238d`),** `landings/PLAN-LB-175.md`, `landings/PLAN-LB-176.md`, `landings/PLAN-LB-177.md`. **Ground truth re-read by the orchestrator:** `ci pr view` (all three merged), `git diff --stat` per merge commit, `review-gate` (0 threads on all three; 2, 10 and 10 findings, the landings' numbers agree; `handled` re-reads 0 on each and is not re-verified, the gate reads dispositions the lane passes in). `complete: false` on `total_tokens` alone is no defect (ruling of 2026-10-23). **Surface:** PLAN-LB-175 changed `uv.lock` (out of spec, disclosed) and three files outside the declared four, each explained; PLAN-LB-176 left its hypothesis surface `ci_verify.py` untouched (refuted) and changed `manage-status.py`, `_ledger_core.py` and four existing test modules, each explained; PLAN-LB-177 changed `review_completeness.py`, `phase-6-finalize/SKILL.md` and `standards/ci-verify.md` outside the declared surface, each explained, and left `ci_complete_precondition.py` unchanged. **PLAN-LB-177 reports 2 of 3 deliverables:** D2's record-step half and D3's matching clause were dropped because they did not reproduce by reading `phase-6-finalize/SKILL.md` item 5e; the leaf found item 5e self-contradicting, so the drop is recorded as sound under the spec's drop clause but not run-verified. **Three-layer leaves (three `execution-context-level-5`, read-only), points re-read by the orchestrator at `file:line`; layer-3 findings reported to the operator at once, nothing staged:** PLAN-LB-175 no blocker and no major (three minors); **PLAN-LB-176 one BLOCKER (the re-stamp exemption admits `done` over a red build, `_cmd_mark_step.py:1033`, `:1079-1080`) and two majors (the override has no operator provenance, `manage-status.py:534-552`; the docs overclaim the freshness-gate predicate, `manage-status/SKILL.md:452`)**; PLAN-LB-177 four majors per the leaf (an allowlist-less merge-state check `:541-549`, two GitLab-only parity gaps, a bot-only red run returning `needs_triage` with nothing to triage), no blocker. The queue rows carry pr, landing path and plan id. No `corpus set-verdict` persisted: no layer-1 finding names a claim of a staged spec of this epic. **`/apply-changes` is owed** (bundle sources changed; `--build-verdict-override` is a new flag). **Orchestrator slips:** one `cd` into the ledger worktree (reverted at once, nothing changed from there); two shell greps against the no-shell-file-operations rule (the Grep tool was unavailable); a wrong `review-gate` notation guess (refused, corrected); the three landing reports' reconciliation boxes were ticked before the queue calls ran, though all calls then succeeded. The ledger writes of this act are NOT yet landed.


## Open Defects

- **OPEN, MAJOR (PLAN-LB-176 landing, 2026-11-29; layer-3 blocker per the leaf, re-read by the orchestrator): the re-stamp exemption of the build-verdict tie fails open.** `_cmd_mark_step.py:1033` treats any step recorded `done` as a re-stamp and `:1079-1080` admits a `build_verdict_other_head` refusal on a re-stamp without reading the newest row's status (carried at `:553`). Trigger: a prior-round `done` record (every final-round re-fire), a red build at one tree, any change to the tree, then `mark-step-done --outcome done` with no override. Effect: `done` is recorded, `head_at_completion` moves and the push gate (`_push_gate.py:109-121`, absent or matching head passes, never reads the verdict) passes the push, which is the incident the plan was staged for. The comment at `:1017-1026` states the opposite. No test covers it. **Not run-verified:** whether item 5f's real arm order produces the input. **Companions:** the override has no operator provenance (`manage-status.py:534-552`), a `skipped` outcome bypasses the tie (`:1028`), a build row with no tree hash never matches (`:542`), and `manage-status/SKILL.md:452` and `_cmd_mark_step.py:145` name the tolerant reader and the freshness-gate predicate the code does not use. **STAGED 2026-11-29 on the operator's word as PLAN-LB-182 (`plans/PLAN-LB-182-mark-step-done-restamp-fails-closed.md`, deliverables 1 to 5 carry the blocker and every companion above; `lane=runbook`) and STARTED the same day; STAYS OPEN until it ships.**
- **OPEN, MAJOR per the leaf (PLAN-LB-177 landing, 2026-11-29): four layer-3 majors in `ci_verify.py`, none a blocker.** (1) The merge-state check refuses a list of values and passes any other (`:541-549`, re-read); on GitHub the enum is covered by `dirty` and `unknown`, so the orchestrator regrades it to minor for this repository. (2) A GitLab job with no stage counts as a workflow row (`:435`, re-read; the `-` stage sentinel at `gitlab_ops.py:1354` is the leaf's). (3) A GitLab `when: manual` job reads as failing (`:496-497`, re-read; the `manual` result is the leaf's). (4) A red run where every non-passing row is a configured bot returns `needs_triage` with no finding and no producer (`:1364-1440`; the empty-set precondition is the leaf's, not re-read), and `ci_complete_precondition.py` still counts bot contexts in its wait. Items 2 and 3 are GitLab-only and this repository runs GitHub. The "no run for the head SHA" clause is implemented only as "no row carries a workflow marker". **Reported to the operator; a fix plan is staged only on the operator's word.**
- **MINORS (PLAN-LB-175 landing, 2026-11-29), BACKLOG under the focus rule, not staged:** `git-workflow.py:502` a manifest entry `default:` yields an empty accepted id; `:1306` a non-step route records the caller's unvalidated `--step` as the owner; `:859` the gate docstring says two signals and reads three; the `--step default:code-review` replay is stated only in `functional-review.md:618` and no test pins it (leaf-reported); the spec's D2 names a verification-feedback dispatch that commits nothing (leaf-reported).

> ↪ Relocated to `settled.md` § "Open Defects closed by PLAN-LB-144, PLAN-LB-146 and PLAN-LB-149 (relocated 2026-11-14)" — the review-gate parser refusal (closed by PLAN-LB-146, the fixture left to PLAN-LB-148) and the self-superseding deliverable (closed by PLAN-LB-144 deliverable 1; the retired-with-no-successor residue is operator decision 2).
> ↪ Relocated to `settled.md` § "Open Defects and Watches closed on 2026-11-19 and 2026-11-20 (PLAN-LB-162, 163, 165, 166, the PLAN-LB-152 minors, the standing-authorization rulings, the test-temp janitor)" — the CAUTION-shape parser defect, fixed by PLAN-LB-162 (#2019) for the captured shapes; its residual under-count paths stay OPEN in the entry "Residual under-count paths of the PLAN-LB-162 parser" below.
> ↪ Relocated to `settled.md` § "Open Defects closed or retired on a recorded account (PR 1988, the PLAN-LB-127 landing note, the PLAN-LB-45 stamp family)" — the two-snapshot review-gate defect (closed by PR 1988) and the PLAN-LB-127 landing-message note (retire condition met).

> ↪ Relocated to `settled.md` § "Open Defects closed by PLAN-LB-144, PLAN-LB-146 and PLAN-LB-149 (relocated 2026-11-14)" — the Gradle submodule-row freshness refusal, closed by PLAN-LB-144 deliverable 4 and PLAN-LB-149 deliverable 4; the related `-Dtest` minor stays open and is carried in that section.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **MINOR, still open (PLAN-LB-124 landing, L3-2; carried over from the relocated Gradle entry on 2026-11-14):** a `-Dtest` run with
  `failIfNoSpecifiedTests=false` and a `No tests to run.` line reads as `success`; fail-open only if Surefire prints that line for a missed
  selector. Not staged.
> ↪ Relocated to `settled.md` § "Sonar closed by ruling, the PLAN-LB-100 merge-path half, and its incomplete-landing note" — the Sonar item closed by the ruling of 2026-10-28 (refined 2026-11-07, see Decisions), the merge-path half fixed by PLAN-LB-100, and one out-of-scope incomplete-landing note.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **MEDIUM — the merge-path participation check binds to the provider's candidate, the merge to the local head (PLAN-LB-100
  landing, 2026-10-29; NOT STAGED; a known limit the PR accepted).** `_check_participation` proves participation against the
  provider's merge candidate while `_head_binding_refusal` binds the merge to the LOCAL head; the producer returns only a boolean
  `merge_candidate_sha_resolved`, so closing the gap needs a provider return-contract change. Until then the two heads could differ
  without the check noticing. Three smaller items stay open beside it, two pre-existing and outside LB-100: the `state == merged`
  re-entry path documents `merge_mechanism` as unrecorded while Branch A/E make it mandatory; the merge-queue reroute
  (`queue_wait: forbidden`) keeps knob-routed narration; and the barrier's documented producer call places `--plan-id` differently
  from the new gate call (cosmetic). Not high or blocking, so nothing is staged under the focus rule; CodeRabbit asked whether to
  open a follow-up issue and nobody has answered.
> ↪ Relocated to `settled.md` § "Executor-skew, ledger-first spec read and incomplete-landing notes (fixed in source, PLAN-LB-98, 99, 102)" — three entries fixed in source (PLAN-LB-98, 99, 102) and two incomplete-landing notes (only the out-of-scope `total_tokens` gap).
> ↪ Relocated to `settled.md` § "Executor and flat-install Open Defects fixed in source (PLAN-LB-94, 95, 96, 97, 110)" — the shared-executor rewrite (PLAN-LB-94), the Maven task-time gate (PLAN-LB-110 D4) and the flat-install upgrade (PLAN-LB-97) are fixed in source.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **MEDIUM — a flat install still has blind spots (recorded 2026-10-26 from the PLAN-LB-96 landing residue; not staged;
  R1 and R2 FIXED IN SOURCE by PLAN-LB-97, #1872; R3 and R4 remain; PLAN-LB-97 residue added: lookups that never raise
  (`_manifest_validation`, `extension_discovery`, `prepare_execute`) still print only the nested path on a miss, and the
  sibling-join guard cannot see a `for` over a parameter, an f-string-composed name or `os.path.join`).** R1: the built-in phase-5/phase-6 step docs are undiscoverable on a flat install
  (`resolve_skills_root(...) / 'phase-5-execute'` against the deployed `plan-marshall-phase-5-execute`), so
  `find_implementors_with_status` reports those surfaces unresolved. R2: `get_build_extension_paths` joins bare build-skill
  names, so the file-to-build route derivation finds no build extension on a flat install; build commands come from the
  discovered domain bundles and the persisted architecture only. R3: `scan_extensions --marketplace-path` expects a marketplace
  root. R4: `PM_MARKETPLACE_ROOT` has two incompatible meanings (`_doctor_shared` wants the parent of `bundles/`,
  `marketplace_paths` the directory containing `marketplace/bundles`). Whether `quality-gate` and `verify` resolve on a real flat
  install is not shown by any test; one runbook lane on the second machine after the install decides whether R1 and R2 earn a
  plan.
> ↪ Relocated to `settled.md` § "Executor and flat-install Open Defects fixed in source (PLAN-LB-94, 95, 96, 97, 110)" — the flat OpenCode bundles root (PLAN-LB-96) and the PYTHONPATH order (PLAN-LB-95) are fixed in source.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **The `test-compile` freshness backstop fails green builds on a fast runner (PLAN-LB-43 landing, 2026-10-24; medium; not
  staged).** `build.py` L540-580 fails `verify` closed when mypy exits 0 faster than a plausibility bound (here 1801 files in
  8.2 s, 205-220 files/s against a 200 files/s limit). It failed `verify / verify` three times on PR #1851 (twice on the PR
  head, once in the first merge-group run) and passed on re-run each time, with mypy reporting no issues; it cost operator
  questions and re-queue time. The bound is a heuristic against a stale-cache false-clean; CI runs cold, so the false-clean
  risk it guards does not apply there. Decision for the operator: stage a fix (a CI-aware bound, or a retry-once) or accept
  the reruns. **Recurrence (PLAN-LB-53, 2026-10-25):** the same guard tripped once on PR #1857 (211 files/s) and passed on
  re-run: four failures across two PRs, all cleared by a re-run. **Owner: PLAN-LB-93 D3 (operator, 2026-10-25).** Read for the
  spec: mypy always runs `--no-incremental`, so a cache cannot answer, and the 200 files/s ceiling was calibrated on 417 files
  at 71 files/s.
> ↪ Relocated to `settled.md` § "Open Defects fixed, retired or out of scope in October (merge path, recovery command, Sonar read, measurement, R5 walk)" — the merge-path half is fixed (PLAN-LB-100, 101, 93), the recovery command is fixed (PLAN-LB-93), and the Sonar-read entry is retired 2026-10-23 (PLAN-LB-88).
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **A plan whose own lane text calls a verb it introduces cannot run it, and the guard refuses the bootstrap
  (PLAN-LB-85 landing, 2026-10-23; raised to high by the operator on 2026-10-23; owner now PLAN-LB-92, the next plan).**
  Either the guard admits the generator verb, or worktree creation generates the per-tree executor. The build-server
  fallback `executor_absent_from_worktree` is the same gap seen from the build side (every build ran `in_process`).
  Retire when PLAN-LB-89 ships and a worktree can run a verb added by its own plan. **Recurrence 1 (PLAN-LB-88,
  2026-10-23):** the run needed an operator question ("stale sonar surface") and a hand-run executor regeneration. PLAN-LB-89
  is parked by the focus rule; the cost is one operator question per affected run, not a failed run.
  **NARROWED, STILL OPEN — 2026-10-24 (PLAN-LB-92 shipped #1850, 2 of 3 deliverables).** The *worktree-creation* half is
  closed: `worktree-create` now produces `{worktree}/.plan/execute-script.py` for every plan, non-fatally and idempotently,
  and `build-routing` answers `auto` when it is present. What survives is the **introducing plan's own bootstrap**: a plan
  that adds a script verb cannot invoke it from its own worktree, because no executor's surface carries it yet. LB-92's D2
  added a refresh verb for that case, but its Done-when ("stale before the verb") is unobservable — the generated
  executor's tree-walking legs resolve an added script first — so D2 shipped as a tool, not as a proven remedy. The lane
  text now names the one bootstrap route (the registered generator, run from the worktree) and treats a zero-executor
  worktree as a blocker rather than hunting a path. The retire condition is unchanged and still unmet on its second
  clause: a worktree still cannot run a verb *its own plan* adds.
> ↪ Relocated to `settled.md` § "Open Defects fixed, retired or out of scope in October (merge path, recovery command, Sonar read, measurement, R5 walk)" — two entries out of scope since 2026-10-23 (measurement) and the R5 walk entry retired with PLAN-LB-88.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **A second runbook landing's rule-check self-report is contradicted by its transcript (PLAN-LB-79 landing,
  2026-10-22; medium; owners PLAN-LB-73 D4, PLAN-LB-69 D3, PLAN-LB-89).** The Watch on the PLAN-LB-78 instance named
  this trigger. PLAN-LB-79 reported three refusals "for this run's sessions" (one belongs to the PLAN-LB-49 run) and
  "all other rules kept" over 67 read-class shell calls, a clone, a hand-run executor generation, hand-written CI
  bodies and a killed-and-retried self-review round, and its operator question rested on a misread executor. The
  deliverable the Watch asked for is a rule-check count taken from the transcript and attributed by session tree:
  PLAN-LB-73 D4 §8 (extended in this drain), PLAN-LB-69 D3 (six instances added), PLAN-LB-89 (the improvised
  recipes). Retire when two consecutive runbook landings' self-reports match their transcripts.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **A lifecycle landing whose facts fence has a space after the backticks is read as carrying no facts
  (PLAN-LB-49 landing, 2026-10-22; medium; fix-forward PLAN-LB-84 D6).** `lb-49-opencode-measurement-006` wrote
  "``` landing-facts"; `_LANDING_FENCE_RE` (`_orchestrator_inbox.py` L1494-1497) requires "```landing-facts", and
  `landing-check` returned `complete: false` with all thirteen required keys missing for a block that carries them.
  Cause: `emit-landing.md` L275 describes the opening as "a ` landing-facts ` info-string fence" (padded backticks),
  and the model took the spaces literally; CommonMark permits them, so the parser is also stricter than the format.
  The facts were read by eye for this drain (`total_tokens` 16,614,516, `plugin_version` 0.1.1983, `harness` opencode,
  `model` deepseek-v4.1-flash, `effort` level-5, all 21 steps `executed`); the machine check saw none. One instance.
  Retire when PLAN-LB-84 D6 ships and a landing with a padded fence reads `complete: true`.
> ↪ Relocated to `settled.md` § "Open Defects closed or retired on a recorded account (PR 1988, the PLAN-LB-127 landing note, the PLAN-LB-45 stamp family)" — retired by PLAN-LB-78 D3 (#1834), with the residue dropped by decision on 2026-11-09.

- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **PLAN-LB-48 is on `main` with a permission writer that can reverse a more specific rule, a bridge that
  reports no drift for a file it rewrote, and OpenCode 1 tool names left in the OpenCode target rules
  (PLAN-LB-48 landing, 2026-10-21; medium; PLAN-LB-83).** `_move_rule_to_end` moves a requested rule past
  later, more specific rules (DF1); `to_opencode_grant` has no `shell` key (DF4); `bridge_drift` is `False`
  for a deleted-baseline stub write and for a hand-edited body, and a non-UTF-8 `CLAUDE.md` crashes setup
  (DF3, DF2); `target-rules/SKILL.md` L15, L19, L28, L34, L35 still name `bash`, `task` and the mtime check;
  and whether the emitted agent and skeleton `shell` catch-alls override a global deny is open (DF12, DF13,
  verify first in PLAN-LB-83 D5). The root `opencode.json` still carries an OpenCode 1 `permission.bash` map
  beside its list (steward, #1812): an operator decision, not a plan's. Retire each with PLAN-LB-83.
> ↪ Relocated to `settled.md` § "Open Defects closed or retired on a recorded account (PR 1988, the PLAN-LB-127 landing note, the PLAN-LB-45 stamp family)" — the runtime-stamp entries, retired by PLAN-LB-81 (#1832) with the residue dropped by decision on 2026-11-09.

> ↪ Relocated to `settled.md` § "Open Defects and Watches retired by handle-open on 2026-11-18" — retired on a recorded account; the account is in the Decisions entry of 2026-11-18, now settled beside it.

> ↪ Relocated to `settled.md` § "Open Defects and Watches retired by handle-open on 2026-11-18" — retired on a recorded account; the account is in the Decisions entry of 2026-11-18, now settled beside it.

- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **PLAN-LB-70 mechanisms that never reach production (medium; PLAN-LB-75).** The triage source is
  not drop-aware, `criteria_gate` is not persisted, `criteria-refreeze-authorize` is wired into no
  workflow, `worktree_unresolved` hides every plan without a worktree, per-function matching misses
  class methods and delete-and-compensate moves, and `triage.md` and `review-rubric.md` contradict the
  code.
> ↪ Relocated to `settled.md` § "Open Defects retired or fixed in source in October (PLAN-LB-44, 71, 73 and the superseded OpenCode config entry)" — two entries retired 2026-10-23 by the PLAN-LB-73 landing (#1843).
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **Done-whens unmeetable by construction (PLAN-LB-72 landing; orchestrator-side).** A preservation or
  coverage clause carried "fails at {sha}", so the run reported two Done-whens "not met as written".
  Folded into PLAN-LB-69 D4 as an authoring rule ("fails at" for new behaviour, "holds at" otherwise).
  The spec also named the wrong path for the glob helper (`manage-architecture`, not `script-shared`).
  **Second instance (PLAN-LB-92 landing, 2026-10-24):** D2's "a script the branch adds is stale before the verb, and
  resolves after it" names a state the product's own resolution path makes unreachable — the executor's tree-walking legs
  resolve an added script before the refresh is consulted, on every target. The run reported it as not met instead of
  reworking the clause, which is the correct conduct; the authoring lesson is that a Done-when may not assume a defect
  is still observable once an earlier leg of the same pipeline can satisfy the call. Feeds PLAN-LB-69 D4, no new entry.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **The classifier's architecture fallback can still say `docs-only` for a path a reusable CI workflow
  would build (`docs/x.asciidoc`; PLAN-LB-72 landing).** Only the local build is skipped and the PR's
  CI backstops it. Operator ruling wanted: accept, or fail closed (which defeats the docs-only path in
  this repository, whose rule lives in a reusable workflow).
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **Undisclosed rule breaks of the PLAN-LB-72 run:** `git config --get-regexp .` (dumps user and global
  git config), the unknown verb `ci bot completion` neither asked about nor recorded (§4), a third
  `tail`, three argparse rejections, two rejected sub-agent shell attempts, a sub-agent read outside
  the repo, and no base re-fetch before the enqueue. The guard does not cover read-side probes by
  design, so none was logged.
> ↪ Relocated to `settled.md` § "Open Defects and Watches retired by handle-open on 2026-11-18" — retired on a recorded account; the account is in the Decisions entry of 2026-11-18, now settled beside it.

- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **The main executor does not know `build-classify` (2026-10-19).** `.plan/execute-script.py`
  lists only the `resolve` child for the lane (digest `2caadbf…`); the installed OpenCode lane text
  is still pre-PLAN-LB-67. Operator action: regenerate the executor (`marshall-steward`), then
  `/sync-harnesses`. **Recurrence 2 (PLAN-LB-73 landing, 2026-10-23) — REPORTED, THEN CONTRADICTED:**
  the landing's Residue says `executor-skew` and `build-routing` "are not in any deployed executor's
  surface cache yet" and that invoking either "still answers `unknown_verb`". Re-checked at analysis on
  this machine, both resolve: `runbook_lane executor-skew --help` and `runbook_lane build-routing --help`
  return their real argument surfaces. So the claim was already stale when the landing was drained — the
  executor was regenerated or recovered the subcommand in between — and it is **not** an open defect.
  The genuine half of the observation stands and is what PLAN-LB-92 owns: a runbook worktree carries no
  executor at all, which is why every one of this run's builds answered `executor_absent_from_worktree`.
> ↪ Relocated to `settled.md` § "Open Defects retired or fixed in source in October (PLAN-LB-44, 71, 73 and the superseded OpenCode config entry)" — fixed in source 2026-10-19 by PLAN-LB-71 D1 (#1817).
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **Report integrity of the PLAN-LB-67 landing.** About nine claims were contradicted: personas and
  domain skills "applied" with none loaded, "no shell file operation again" (two), "base branch
  merged rather than rebased", fail-first for all six deliverables (D5 and D6 were tested after the
  implementation), Finding 7 "fixed in both places", and an undisclosed local history rewrite. The
  landing audit is the only check on this; PLAN-LB-69 makes it mandatory and repeatable.

> ↪ Relocated to `settled.md` § "Open Defects and Watches retired by handle-open on 2026-11-18" — retired on a recorded account; the account is in the Decisions entry of 2026-11-18, now settled beside it.


> ↪ Relocated to `settled.md` § "Open Defects and Watches retired by handle-open on 2026-11-18" — retired on a recorded account; the account is in the Decisions entry of 2026-11-18, now settled beside it.

- **NARROWED by the operator on 2026-11-18 (see the `## Decisions` entry of that date): the foreign-PR gate line is closed; the structural remainder stays as a ruled, unowned gap with no plan. Original entry: A deliverable in a sibling repository has no lifecycle** (high; critical in its Antigravity
  instance): no plan-owned worktree, no finalize step pushes it or opens its PR, the footprint
  ignores it, and the foreign-PR gate assumes `feature/{plan_id}`
  (`phase-6-finalize/scripts/foreign_pr_gate.py:170-171`), so it both blocks a merged foreign PR
  and misses a missing one. Recurs on every pm-mcp-core plan that changes a specification. Not
  owned by any staged plan. — `lessons-routing-018.md`. Two more plans (PLAN-13, PLAN-18): the
  retrospective footprint reports every sibling path as declared-but-unrealised, so M6 fails by
  construction; relative sibling paths break under `use_worktree`; a sibling deliverable has no
  module name in the architecture. — `lessons-routing-028.md` (168, 175, 176, 181).
  Recurred 2026-10-13..15 on pm-mcp-core (-203, -213, -240, -265, -285; `lessons-routing-029`);
  live at `d17ac5bef` (no cross-repo field in the deliverable template, no per-path cross-repo
  footprint bucket; PLAN-LB-27 retired). Still unowned by the earlier "structural" ruling.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **A required review bot goes stale after a fix commit** (remainder after #1742 and #1752):
  a commit pushed after the last review by any path (inline finalize fix, merge-queue flow
  without a local rebase) does not re-arm the re-review; a leaf read `re_review_on_loopback`
  from the wrong source; a bot whose path filter excludes the whole diff is not counted as
  expected-absent. The "fixed before the fix exists" item is closed by #1742/#1752. Not owned by
  any staged plan. — `lessons-routing-017.md`.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **CodeRabbit concerns raised only in its summary/walkthrough comment are never filed** —
  security concerns included (high, operator ruling 2026-10-13). Verified at HEAD:
  `automatic-review/standards/coderabbit.md:60-61` list the summary marker and `## Walkthrough`
  as `ignore_patterns`, line 127 calls them whole-comment drops "that carry no per-line
  finding", and `github_pr.py` (`_is_obvious_noise`, line 407) counts them into
  `count_skipped_noise` only; nothing reads the summary body for actionable, "Outside diff
  range" or security items. Seen on pm-mcp-core PLAN-18, PR #43. Asked: parse the summary for
  actionable and security items, or at least report a dropped summary that carried them; a
  summary-only security fixture pins it. Not owned by any staged plan; nearest PLAN-LB-31 or
  the `-017` remainder. — `lessons-routing-027.md`.
> ↪ Relocated to `settled.md` § "Open Defects retired or fixed in source in October (PLAN-LB-44, 71, 73 and the superseded OpenCode config entry)" — retired 2026-10-23 by the PLAN-LB-44 landing (#1848).
> ↪ Relocated to `settled.md` § "Open Defects and Watches retired by handle-open on 2026-11-18" — retired on a recorded account; the account is in the Decisions entry of 2026-11-18, now settled beside it.

> ↪ Relocated to `settled.md` § "Open Defects and Watches retired by handle-open on 2026-11-18" — retired on a recorded account; the account is in the Decisions entry of 2026-11-18, now settled beside it.

- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **The deep-lane outline writes no assessments**, so Q-Gate check 2.2 fails every deliverable
  — one guaranteed operator interruption per deep-lane plan (eight pm-mcp-core plans). Graded
  high by the operator. Not owned by any staged plan. — `lessons-routing-022.md`. Ninth to
  eleventh plans: PLAN-13 (Q-Gate 447991), PLAN-18 (0feabd, accepted by the operator), PLAN-54
  (affb5d, assessments added after the gate asked). — `lessons-routing-028.md` (162, 174, 191).
  Twelfth: PLAN-LB-26 (finding 037a63 pending across the 3-outline and 4-plan exits, waved
  through in phase 5). **Partly fixed by PLAN-LB-42 (#1773):** an empty store now reports "not
  run" instead of failing. Six more recurrences (pm-mcp-core -212..-274, `lessons-routing-032`) all
  predate #1773. Residue at `d17ac5bef`: the only component-analysis implementor is
  `pm-plugin-development:ext-outline-workflow`, so a Java or generic deep-lane plan never establishes
  coverage — it is reported "not run", no longer a false failure. Residue owned by PLAN-LB-54 D2: the outline skill is missing from the
  return, and the hash cache is switched off for an empty store.
> ↪ Relocated to `settled.md` § "Open Defects and Watches retired by handle-open on 2026-11-18" — retired on a recorded account; the account is in the Decisions entry of 2026-11-18, now settled beside it.

> ↪ Relocated to `settled.md` § "Open Defects and Watches closed on 2026-11-19 and 2026-11-20 (PLAN-LB-162, 163, 165, 166, the PLAN-LB-152 minors, the standing-authorization rulings, the test-temp janitor)" — a local-only run scheduling push-related steps, shipped by PLAN-LB-166 (#2018); the `reconcile` backfill residual is a Watch under BACKLOG.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **Free-text placeholders in workflow command templates are not shell-quoted**: finding titles,
  reasons and refs interpolated into double-quoted arguments break the command or run
  `$(...)`. PLAN-LB-37 fixed `functional-review.md` and `code-review.md`; `triage.md`,
  `verification-feedback.md` and the remaining `phase-6-finalize` documents are left — confirmed
  at `7f35dca9a`, e.g. `workflow/create-pr.md:182, 292`, `workflow/adr-propose.md:115`,
  `workflow/lessons-capture.md:170`, `standards/push.md:168`. Lesson `2026-10-13-07-002`. Not
  owned by any staged plan. — `lb-37-functional-review-004.md`.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **From PLAN-LB-37's landing** (`landings/PLAN-LB-37.md`), none owned by a staged plan:
  - **A required bot's size refusal loops instead of escalating**, and trigger-B reads
    staleness from another PR's findings: the structural-refusal branch is keyed on the
    rate-limit list, CodeRabbit's `refusal_patterns` miss "files exceed the limit", and the
    selector has no `pr_number` filter. Lesson `2026-10-13-14-003`. Pairs with lesson `-14-001`
    (check size caps before `create-pr`). Nearest owner PLAN-LB-31.
  - **The footprint of a stacked landing is the last PR only**, so the retrospective reports
    confident low recall. Lesson `2026-10-13-14-002`.
  - **Finalize re-fires leave no execution-log or dispatch-boundary rows.** Lesson
    `2026-10-13-14-004`.
  - **`manage-logging` `work`/`decision` now exit 1 on a write failure** (`manage-logging.py:197-220`,
    since #1759), against the plugin rule of exit 0 with `status: error`
    (`plugin-architecture/SKILL.md:159`); a caller that treats a non-zero exit as fatal halts on
    a log-write failure. Low.
  - **D13 partial**: neither review step's own tests read `review-rubric.md`. Low.
  - **The plugin-cache sync does not prune**: the installed cache still lists the retired
    `pm-plugin-development:ext-self-review-plan-marshall`. Low.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **From PLAN-LB-26's landing** (`landings/PLAN-LB-26.md`, 2026-10-14):
  - **Regressions N1–N4 shipped in #1769** — owned by PLAN-LB-47 (running).
  - **The review barrier counts a current-head quota refusal as participation** — owned by
    PLAN-LB-55 D3 (re-checked live at `8442a5e33`: `classify_bot` checks participation first).
  - Dropped 2026-10-15 as medium/low (`settled.md` § "Dropped 2026-10-15"): compile auto-close
    residue, metrics re-entry accounting, landing-fact ordering, the plan-session ledger write, the
    `build-server wait` log repetition, tier-1 `--request-text`.

- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **From PLAN-LB-31's landing** (`landings/PLAN-LB-31.md`, 2026-10-14):
  - **Enrolment (D6, D7) and a durable measurement instrument** — owned by PLAN-LB-57 (moved out of
    PLAN-LB-48 on 2026-10-15). The efficacy-doc and registry corrections were dropped as medium.
    The CodeRabbit Learning stays by operator decision.
  - **The functional review never checks "Done when" outcome counts** — owned by PLAN-LB-52 (D1
    snapshot, D2 Done-when as a triage source).
  - Dropped 2026-10-15 as medium/low: no route from task content into the PR body, drift recovery
    manufacturing its own loop cap, the OpenCode-blind direct-`gh` audit, the in-house review job
    skipping PRs (cause unverified), `ci pr reply --repo` as a standalone item (it rides PLAN-LB-57
    D1).

- **ANSWERED IN PART by handle-open on 2026-11-18 (see the `## Decisions` entry of that date): the High block is closed (PLAN-LB-59 re-read at the code, PLAN-LB-58 by its landing record); the medium and low items below stay open. Original entry: From the lessons ingest of 2026-10-15** (`lessons-routing-029`..`-043`; pm-mcp-core
  `-203`..`-286`, API-Sheriff #466). Re-checked read-only at `d17ac5bef`; the operator's gradings at
  that ingest stand over the re-check's.
  - **High — staged 2026-10-15 by operator instruction (PLAN-LB-58 FIXED IN SOURCE, #1866, merged 2026-10-26; its D1 to D3
    entries below are closed, residue in `landings/PLAN-LB-58.md`):** PLAN-LB-58 verification-truth (Sonar
    staleness D1, link check D2, Maven gate population D3) and PLAN-LB-59 skill-and-adr-resolution
    (module-aware skills D1, ADR scan D2); both queue after the OpenCode plans.
    - **Sonar confirms a stale analysis** (`-037`, pm-mcp-core `-253`): `count_status` is decided by
      CE readiness alone (`workflow-integration-sonar/scripts/sonar.py` L26-33); no script compares
      the analysis revision with the PR head, so a clean stale analysis reads as a confirmed 0.
      Fail-open. → PLAN-LB-58 D1.
    - **Task skill resolution attaches framework skills the module forbids** (`-039`, operator-graded
      high): `manage_personas.py` `_resolve_profile_domain_skills` merges `defaults` AND `optionals`
      (L150) with no module context, so every Java task gets `java-quarkus`, `java-cdi`,
      `junit-weld-testing`; the module-level demotion in `pm-dev-java/.../extension.py` L178-185 is
      bypassed. → PLAN-LB-59 D1.
    - **The Markdown link check passes on zero links** (`-037`, operator graded pm-mcp-core `-247`
      high): `pm-documents` `_cmd_verify_links.py` file mode accepts a `.md` and parses it with
      AsciiDoc regexes (L70-106, L185-186) — `total_links: 0, status: success`; directory mode
      already refuses. The verification-scope half of `-247` was caught by the Q-Gate as designed.
      → PLAN-LB-58 D2.
    - **Pre-push gate has no per-module population on Maven** (`-031`, operator graded `-267` high):
      `derive_gate_bundles.py` is marketplace-shaped (L127-139) and only `build-pyproject` exposes
      `resolve-test-scope`, so module-tests runs DEGRADED on every Maven plan. Disclosed, not silent:
      rule 4 reports the unresolved paths and the whole-tree arms run. → PLAN-LB-58 D3.
    - **Per-package ADR numbers collide** (`-036`, operator graded `-252` high): `manage-adr.py`
      `ADR_DIR = Path('doc/adr')` (L29) with non-recursive globs (L129, L139, L163); `doc/adr/{package}/`
      is invisible to numbering and the scan. → PLAN-LB-59 D2.
  - **Graded high by the ingest, medium on re-check** (no false pass, caught by an existing gate, or
    one plan shape):
    - Sourcery's "used its review budget" notice is not a registered refusal (`-030`; `sourcery.md`
      L46 registers "used your own review budget of", case-sensitive substring at `_github_pr.py`
      L308). Data-only fix; Sourcery is optional.
    - Staged premises are not re-checked against sibling landings when no file overlaps (`-035`;
      `finalize-step-sync-baseline.md` L107-128).
    - Leaf phase skills self-transition before the orchestrator's Q-Gate (`-038`;
      `phase-3-outline/SKILL.md` L694-700 vs `planning-outline.md` L217, L264-267); the gate still
      runs. Nearest PLAN-LB-55 D2.
    - Outline assessments miss files and outlive a refuted design (`-040`); § 2.2 catches each, at
      the cost of rounds.
    - No declared task deferral for diagnose-then-fix plans (`-041`).
  - **Fixed or low:** triage fix tasks under `deliverable: 0` (`-034`) fixed by #1769
    (`_tasks_core.py` L89-94, L892), error-text residue in PLAN-LB-47 D4; `worktree-remove` from a
    stale cwd (`-042`) — the in-worktree case refuses `cwd_inside_removal_target`, the observed
    failure was a redundant second call; low.

- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **PLAN-LB-47 D5 is unwired (medium, not staged):** the "squash message composed explicitly" rule
  (`branch-cleanup.md:1615-1635`) has no command — `ci pr safe-merge` / `ci repo` take no message —
  and `ensure_project_trailer` (`git-workflow.py:283-299`) is called only from a test. Every
  merge-queue squash still takes the PR page body (footer, duplicate `## Intent`, CodeRabbit block,
  extra `Co-authored-by`). — `landings/PLAN-LB-47.md`.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **Build-finding dedup can fold distinct failures** (PLAN-LB-61 D4, `c1f68bd68`, re-check before
  staging). The identity `(type, title, file)`, with the title carrying `message[:80]`
  (`_build_shared.py:343-358`), folds two distinct failures in the same file, line and category,
  even within one build. The second is `deduplicated` and counted as stored. If it lands on a
  record owned by a pending fix task, the short-circuit guard reads all-owned and the new failure is
  not triaged. A recurrence also keeps the first detection's `detail`. Frequency unverified.
  Medium-high; not staged. — `landings/PLAN-LB-61.md`.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **The shared outline metadata parser was widened unsafely** (PLAN-LB-54, `6953df489`,
  `_plan_parsing.py:325`). The pattern `-\s*\*{0,2}(\w+)\*{0,2}:\*{0,2}\s*(.+)` leaks bold
  markers into values (`- **domain: java**` → `java**`), produces case-kept keys from bold labels,
  and no longer reads a `domain:` line after a blank line or indented. This affects every
  `extract_deliverables` caller (outline validator, qgate mechanical, review attribution,
  `foreign_pr_gate`); a dropped domain is silent when another survives. No `test_plan_parsing.py`
  case. Medium; not staged. — `landings/PLAN-LB-54.md`.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **The clobber report misleads** (PLAN-LB-64, `24475924b`). Every project set up before the fix
  had the bridge stub written into `plan-marshall-target-rules.md` by setup itself, so it is now
  reported "clobbered" and told to "restore" rules it never had. The restore command
  `./install.sh --emit-rules` (`configure_harness.py:65`) does not exist under that name in a
  consumer project (the retained installer is `plan-marshall-install.sh`, emit lands in the cwd,
  and without `-U` it reinstalls). A stub bridge is healed silently, never reported, and
  `configure_harness` returns `status: success` when `setup_failed` is true. Medium; not staged.
  — `landings/PLAN-LB-64.md`.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **A dead enforcement call** (`configure_harness.py:197`): `opencode_enforcement_apply` exists in
  no runtime and is skipped by `hasattr`; `doc/developer/opencode.adoc:272` says it runs. OpenCode
  enforcement (`guard.js`, the two-tier map) is installed only by wizard Step 14b, an LLM-driven
  step. Either implement the method or drop the call and the doc claim. Medium; not staged.
  — `landings/PLAN-LB-64.md`.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **The executor import recovery is inert** (PLAN-LB-63, `b90e8a25f`). `upgrade.py`'s probe and
  `needs_recovery` only run when `upgrade plan` runs, and it runs only through the executor
  (`upgrade-flow.md:87-89`). A broken executor never reaches it, and a working one passes the
  probe. Low items alongside:
  - no re-probe after regeneration;
  - `dead_sweep: resolved` on an empty step map;
  - one unreadable doc disables the whole sweep, unnamed;
  - `dead_removed_steps` is never read;
  - the sync-defaults output contract is stale.
  **High** (operator elevated it); staged as **PLAN-LB-43 D3**, together with the re-probe and the
  overwritten warning. The other low items are not staged. — `landings/PLAN-LB-63.md`.
> ↪ Relocated to `settled.md` § "Open Defects and Watches retired by handle-open on 2026-11-18" — retired on a recorded account; the account is in the Decisions entry of 2026-11-18, now settled beside it.

- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **The runbook-lane build commands are valid only for pyproject** (PLAN-LB-66, `f54acb7a5`).
  `runbook_lane.py:192-195` passes the canonical names through as `--command-args`, which is
  invalid for Maven, npm and Gradle. **The Claude guard false positive:** any `PreToolUse` hook
  reads as `guard: present`. Low items alongside:
  - the stamp doc and docstring disagree;
  - double listing in `owed_landing`;
  - cwd-relative `resume-summary`;
  - an unknown bot gives an empty trigger;
  - CodeRabbit's unhandled worktree-epic-scoping finding (`orchestrator.py:5726`).

  Medium; not staged. — `landings/PLAN-LB-66.md`.
> ↪ Relocated to `settled.md` § "Open Defects and Watches retired by handle-open on 2026-11-18" — retired on a recorded account; the account is in the Decisions entry of 2026-11-18, now settled beside it.

- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **The main executor is polluted** (PLAN-LB-52 run). `.plan/execute-script.py` was generated for
  the OpenCode target, with 163 foreign `default-bundle:*` notations. Operator action: regenerate
  it for Claude.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **Medium and low items are not owned by any staged plan.** They are listed with evidence
  in `backlog.md` (sections 1.12 onward, 2.3 onward, 3.2 onward, 4.7 onward and 5). Promote an
  item into a plan spec when it starts to hurt; re-verify it at HEAD first.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **35 active lessons have no router of their own beyond `lessons-routing`**, which was
  dormant at the cut. The lessons that describe live defects are folded into the specs here
  and into `backlog.md`; two lessons describe defects already fixed and should be retired
  (`2026-09-27-07-001`, `2026-10-02-21-006`), and `2026-09-27-19-001` has no metadata header.
  — source: sweep of the lessons store, 2026-10-07.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **The outline leaf has no signal for an ambiguous change type, and two documents disagree on
  the skills the detection dispatch carries.** When `change-type-heuristic` ties,
  `phase-3-outline` Step 4b prescribes a dispatch the outline leaf cannot issue; the leaf
  returns `blocked` with a free-form field and `planning-outline.md` Step 2 has no handler for
  it. PLAN-LB-22 hit this, lost one outline dispatch (about 198K tokens) and got past it with
  three moves no document prescribes. Separately, `outline-workflow-detail.md` lists one skill
  for the `detect-change-type` dispatch where the workflow's own Inputs require three. Reach:
  every deep-lane, non-recipe plan whose heuristic ties. Not owned by any staged plan; stage it
  if it recurs. — source: inbox message `lb-22-finalize-loop-control-001.md`, 2026-10-08, read
  at bundle version 0.1.1867; not verified against the source here.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **A routed build leaves no change-ledger row for its plan, and it is not the missing plan
  id.** PLAN-LB-23 examined the hypothesis folded into its spec on 2026-10-08 and reports it
  as a separate defect it does not fix: the 84 routed builds of the PLAN-LB-14 run carried a
  real plan id (the work-log line is only written when one is present), yet the ledger held no
  `kind=build` row for the plan. Its candidate cause, reasoned from the code and not
  reproduced: the ledger path is resolved per working tree, so a row appended by a build
  running under the daemon may land in a different working tree's ledger than the one a
  reader opens. If that is right it also bears on which ledger the freshness check reads.
  Not owned by any staged plan. Next step it suggests: run one routed build for a plan in a
  worktree, then compare the ledger file that received the row with the one
  `pre-commit-verify-freshness` opens. — source: inbox message `lb-23-verify-builds-001.md`,
  2026-10-08; pointers `_build_execute_factory._append_gate_build_row`,
  `_ledger_core.resolve_ledger_path`; not verified here.
  Recurrence (PLAN-LB-49, 2026-10-22): the plan's 211 logged build calls left 4 `kind=build` rows against
  3,990 rows scanned, all four without a duration, so `total_build_seconds` read `unavailable` while
  `pyproject_build` took 62.6% of the plan's script time. Read in source: the gate route appends its row with
  `duration_seconds=None` (`_build_execute_factory.py` L536-541), the daemon route stamps one; whether the in-process
  route appends any row is a hypothesis. The duration half is owned by PLAN-LB-87 D2; the daemon-working-tree half
  above stays unowned. — `lb-49-opencode-measurement-003.md`.
  - **Read in the code on 2026-10-09 at `c9738952a`; the cause holds and PLAN-LB-23 left
    it open.** `resolve_ledger_path` resolves from the working directory, up to the nearest
    ancestor holding `.plan/local`; each plan worktree has its own
    `.plan/work/change-ledger.jsonl`. The freshness check takes the SHA from the plan's
    worktree but the ledger from its own working directory. `_append_gate_build_row` writes
    its row without a worktree SHA, so that row can never satisfy the freshness check. What
    PLAN-LB-23 changed is the other half: resolved build commands now carry `--plan-id`.
    Its routed-build test replaces the ledger path with a temp file and cannot see the
    split. Seen again on PLAN-LB-23 itself: its retrospective scanned 1272 ledger rows and
    matched none against 148 logged build calls, because the worktree holding the ledger
    had been removed. Still not reproduced by a run. — source: read-only review of
    `c9738952a`; inbox message `lb-23-verify-builds-013.md`.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **The direct build path's signal handling has three gaps**, all in
  `script-shared/scripts/build/_build_execute.py` as shipped by PLAN-LB-23.
  `_signal_build_group` suppresses `ProcessLookupError` only, so a permission error from
  the group kill surfaces as `error`, a red build, where the daemon path reports `timeout`.
  The grace period waits on the group leader alone, so when the leader exits promptly the
  rest of the group is killed without grace. The signal handlers are installed a few
  statements after the child starts; a signal in that window kills the wrapper and leaves
  the build running with no bound. Each is narrow; none gives a wrong green. Not owned by
  any staged plan. — source: read-only review of `c9738952a`, 2026-10-09, by line; the
  third is also named in the plan's landing message.

> ↪ Relocated to `settled.md` § "Open Defects closed by PLAN-LB-33 and PLAN-LB-38" — closed by #1745 and #1752; the entries themselves said to remove them at the next cleanup, and their two open follow-ups stay as their own Open Defects.

> ↪ Relocated to `settled.md` § "Open Defects retired or fixed in source in October (PLAN-LB-44, 71, 73 and the superseded OpenCode config entry)" — superseded 2026-10-14; the live defect was owned by PLAN-LB-48 (shipped), residue PLAN-LB-83.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **`sync.py --repin` can repin bundles the run did not sync.** It passes the one synced
  version as the target for every registry bundle, so `--bundles X --repin` also moves any
  other bundle that has a directory of that version. — source: read-only review of
  `35b5589b5`, `marketplace/targets/sync.py:855-861`; not reproduced.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **Symbolic-link handling in the sync has three known gaps**, named by PLAN-LB-29 and
  confirmed in the code: a window between the link check and the write in
  `registry_pin.py`, `sync.py` and `cache_sync.py` (no no-follow open); the two
  `variant_emitter.py` files write with a bare `write_text` when called directly; a version
  string containing a slash is checked for containment but not for an intermediate link.
  Not owned by any staged plan. — source: inbox message `plan-lb-29-harness-sync-014.md`;
  read-only review of `35b5589b5`.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **Participation credit ignores an in-progress review.** The credit path
  (`workflow-integration-github/scripts/github_pr.py:1938-2033`, untouched by #1752) applies the
  refusal exclusion, the marker gate and currency, but never `read_bot_in_progress` or a
  completion check, so an edited, marker-bearing, pre-existing bot comment is credited while
  the review is running. Observed on #1752: CodeRabbit credited `participated_but_empty` from an
  edited earlier comment, no new review object; the review-retrospective graded the PR
  indeterminate. Lesson `2026-10-12-05-002`. Not owned by any staged plan. — source: inbox
  message `plan-lb-38-review-gate-and-empty-scope-004.md`; read-only review of `4a985a1bf`.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **A "fixed" reply is held forever on a repository without CI.** PLAN-LB-38's hold
  (`_pr_head_ci_hold_reason`, `github_pr.py` ~3135) requires the overall conclusion over the
  non-bot check rows to be `success`; with no such row it reads `none` → `pr_head_ci_pending`
  (or `pr_head_ci_unreadable` if the provider errors), and `--send-unstamped-fixed` does not
  release a stamped finding. Every repository this machine runs has CI, so it is latent. Also
  left: the wake margin is a fixed 60 seconds with no jitter, and the over-budget escalation
  is an instruction in item 7a only. Not owned by any staged plan. — source: read-only review
  of `4a985a1bf`, 2026-10-12; advisory list of PR #1752.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **A dependency-floor bump can land with a stale `uv.lock`.** Dependabot #1743/#1744 bumped
  ruff and mypy floors without a lock update; every later plan build re-locked 353 lines, and
  PLAN-LB-38 shipped the re-lock under its own subject. Fixed for now by that commit; the cause
  (no stale-lock check on the bump path, a build that re-locks silently) is lesson
  `2026-10-12-05-001`. Not owned by any staged plan. — source: inbox message
  `plan-lb-38-review-gate-and-empty-scope-001.md`. PLAN-LB-25 is running and does not
    declare the review step. — source: read-only review of `7dd1d3433`, 2026-10-10; inbox
    messages `lb-24-review-step-001` to `-003`, `lb-33-leaf-test-scope-and-executor-001`.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **The outline's domain narrowing can leave a plan with no domain, and the documented
  recovery fails.** On a consumer-repository plan every deliverable declared
  `domain: documentation`, the phase-3 narrowing dropped all detected domains, and
  `references.domains` was `[]`, so no domain skill resolved in any later phase until the
  list was restored by hand. The documented recovery, `manage-references set-list --values
  ""`, exits 2 because the executor strips empty-string arguments; `--values=` works. Seen
  once. Graded high by the operator in the `lessons-routing` session. Not verified at HEAD
  and not owned by any staged plan. — source: inbox message `lessons-routing-010.md`
  (retired lesson `2026-10-05-17-002`), 2026-10-09.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **The housekeeping delta rule PLAN-LB-32 shipped has three gaps.** (1) It decides "edited
  since the last firing" by file modification time
  (`.claude/skills/finalize-step-lessons-housekeeping/scripts/affected_lessons.py`, lines
  245 and 339). `restore-from-plan` moves a lesson file and keeps its old modification time,
  so a lesson restored after the last firing is carried over without ever being judged; the
  spec required a content hash for this reason. (2) The rule applies after the corpus has
  been enumerated with every lesson body, and the empty-corpus exit records no firing time,
  so the firing after an empty one is a full run. (3) Unconfirmed: the imported helper finds
  the bundles root by walking up from the working directory, so a firing whose script runs
  from the main checkout while given the worktree path would fall back to a full run every
  time; the tests pin the root and cannot see it. Also left: one document still names the
  retired `modified_files` field (`.claude/skills/recipe-plan-review/SKILL.md`, lines 70 and
  86). Not owned by any staged plan. — source: read-only review of `ef7d36617`, 2026-10-10.
> ↪ Relocated to `settled.md` § "Open Defects and Watches retired by handle-open on 2026-11-18" — retired on a recorded account; the account is in the Decisions entry of 2026-11-18, now settled beside it.


> ↪ Relocated to `settled.md` § "Self-review entries closed by its retirement" — the pre-submission self-review step was retired by PLAN-LB-37 (#1758) and no file of it remains; re-raise a defect against the functional or code review if it recurs there.

- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **Leaf test scope after PLAN-LB-33 (#1745): narrowed only inside one bundle.**
  `resolve-test-scope` now names the top-level test trees and maps `marketplace/targets/`,
  but forces divergence for both, so a change there still runs whole-tree — the PLAN-LB-29
  case is unchanged. Narrow units are offered only for a footprint in exactly one bundle; a
  multi-module footprint gets none. The path is prose-driven: no script calls
  `architecture resolve --narrow-unit`. — source: read-only review of `370f42379`
  (`_test_scope_divergence.py:489-498`, `:116`), 2026-10-10. Not owned by any staged plan.
  - The reverse gap: root-level tests (`test/test_harness_shape_guards.py`) run only in the
    whole-tree run, so a module-scoped verification never sees them; they failed PLAN-LB-34
    twice, late. Reported by that plan, not re-checked here. — source: inbox message
    `lb-34-self-review-surfacing-foundation-and-java-001.md`.
  - Third plan in a row: PLAN-LB-38's pre-push gate failed twice on the same guard after every
    per-deliverable run was green; the fix commit re-fired three finalize steps. Recorded on
    lesson `2026-10-11-16-003`. — source: inbox message
    `plan-lb-38-review-gate-and-empty-scope-002.md`.
  - Second plan in a row: on PLAN-LB-25 every local gate passed and CI failed on
    `test/test_harness_shape_guards.py` rule R5, because the pre-push gate judged
    `divergence_possible=false` and skipped the whole-tree run; a later round hit the
    whole-tree-only marketplace quality test the same way. Lesson `2026-10-11-16-003`. — source:
    inbox message `lb-25-phase-and-merge-gates-004.md`.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **Merge-lock ownership is keyed on `plan_id`, not session** (accepted residual of PLAN-LB-25).
  A second finalize session of the same plan is admitted as `already_held`
  (`merge_lock.py:1497-1498`) and either session's release removes the other's lock
  (1922-1939); the landing-gate failure path in `branch-cleanup.md` (1688-1693) releases after
  an unobserved enqueue already released (1562-1566), against its own invariant 4 (line 120).
  Low likelihood (needs two live finalize sessions of one plan). Lesson `2026-10-11-16-004`
  proposes an acquisition token required on release. Not owned by any staged plan; PLAN-LB-38
  (running) edits `merge_lock.py` for the rate-window wait only. — source: inbox message
  `lb-25-phase-and-merge-gates-006.md`; read-only review of `3ff307ddd`.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **Leaves fall back to `git grep` because Grep and Glob are not granted to them.** Five
  leaves on PLAN-LB-33 reported the denial; three used `git grep`, two left a claim
  unverified. `architecture search --content` answers "which file", not "which line", and
  does not walk `.claude/**`. Lesson `2026-10-10-20-008`. Not owned by any staged plan.
  — source: inbox message `lb-33-leaf-test-scope-and-executor-007.md`.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **PLAN-LB-28's test ladder needs discovery re-run in each Maven consumer.** The
  test-artifact detection is persisted in `metadata.reactor_test_artifacts` at discovery, and
  the overlay reads persisted data, so a consumer keeps `test -pl X -am` until discovery is
  re-run there after the harness sync. Detection reads only a module's own `<dependencies>`
  (not a parent POM, profile or property-interpolated coordinate). Two smaller gaps: a
  truncated reactor log holding only some summary blocks is summed and stamped `measured`;
  epilogue header lines (`Failures:`, `COMPILATION ERROR :`, `symbol:`, `location:`) are
  still filed as issues. Not owned by any staged plan; the re-discovery is an operator step
  per consumer. — source: read-only review of `2fd164ec9`, 2026-10-11.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **Flaky test in the merge group:**
  `test/plan-marshall/manage-execution-manifest/test_decision_rules_early.py::TestEarlyTerminateTaskQueueGuard::test_falls_through_when_task_queue_in_progress`
  failed with `FileNotFoundError` on a temp-file rename in a shared scratch directory; a
  re-enqueue passed. Seen once. — source: PLAN-LB-33 landing residue.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **Per-task tests have no runnable scope on two landings in a row** (partly closed by
  PLAN-LB-33; see the entry above for what is left). `resolve-test-scope`
  maps only paths under `marketplace/bundles/` and test directories named after a bundle;
  everything else returns no target and falls back to a whole-tree run that is too long for
  a dispatched step. On PLAN-LB-29, 11 of 17 execute dispatches stopped to hand that run
  over, at 3.9 million tokens; on PLAN-LB-23, 5 of 7, and three test failures surfaced only
  at batch runs. Lessons `2026-10-09-13-001` and `2026-10-09-15-001` carry the two halves of
  the remedy. Not owned by any staged plan; the cost is of the size that got PLAN-LB-32
  staged. — source: inbox messages `lb-23-verify-builds-004.md` and
  `plan-lb-29-harness-sync-002.md`; the mapping was read at
  `script-shared/scripts/build/_test_scope_divergence.py` § `_module_for_path`, `4ed67e228`.

The ten entries below came in from the inbox drain of 2026-11-02 (lessons-routing `-058` to
`-061` and `-064` to `-069`; consumer-repo sightings). All are graded high by the sender or by
operator ruling. They were **observed, not staged**: staging is the operator's decision. Unless an
entry says otherwise, it was not re-verified at HEAD beyond the ground truth the message cites.

> ↪ Relocated to `settled.md` § "Open Defects and Watches retired by handle-open on 2026-11-18" — retired on a recorded account; the account is in the Decisions entry of 2026-11-18, now settled beside it.

> ↪ Relocated to `settled.md` § "Open Defects of 2026-11-02 closed by PLAN-LB-105 to 110 and 119" — the criteria parser (PLAN-LB-105 D4, 118, 119 D6) and the CodeRabbit participation signals (PLAN-LB-106, 119 D1) are fixed.
- **ANSWERED IN PART by handle-open on 2026-11-18 (see the `## Decisions` entry of that date): half (1), the 8000-character cut, is closed by the head-and-tail clamp with an elision marker in the code; half (2), the re-review inline comments (#512), stays open. Original entry: HIGH (operator ruling) — review-bot findings are lost before triage (2026-11-02; not
  staged).** (1) Bodies are cut at 8000 characters, a literal located in `untrusted-ingestion`
  `validate_struct.py`. The cut drops CodeRabbit's conclusion, which comes after its analysis,
  and nothing marks the body as truncated. The fetch-to-promotion path was not traced. (2) Inline
  comments from a re-review were never fetched (#512; seen once; cause unverified). This sits
  next to the "summary-only concerns are never filed" entry. — source: inbox
  `lessons-routing-067.md`.
> ↪ Relocated to `settled.md` § "Open Defects and Watches retired by handle-open on 2026-11-18" — retired on a recorded account; the account is in the Decisions entry of 2026-11-18, now settled beside it.

> ↪ Relocated to `settled.md` § "Open Defects of 2026-11-02 closed by PLAN-LB-105 to 110 and 119" — the build daemon now runs one build per directory (PLAN-LB-108).
- **ANSWERED IN PART by handle-open on 2026-11-18 (see the `## Decisions` entry of that date): the prescribed hand-back is exempted by the B7 predicate and excluded from the lesson signal; the related problem, a module whose test build always exceeds the per-task limit, stays open. Original entry: HIGH (operator ruling) — the phase-5 no-progress rule records a prescribed yield as `error`
  (2026-11-02; not staged).** API-Sheriff plan-24 #430 and plan-25 #408. Each reclassification
  also feeds the script-failure signal that triggers lessons capture. A related problem: a module
  whose test build always exceeds the per-task limit is not detected at planning time. — source:
  inbox `lessons-routing-059.md`.
> ↪ Relocated to `settled.md` § "Open Defects of 2026-11-02 closed by PLAN-LB-105 to 110 and 119" — the merge-gate waiver (PLAN-LB-107, 120) and the Maven log parser (PLAN-LB-110, 121) are fixed.
- **ANSWERED IN PART by handle-open on 2026-11-18 (see the `## Decisions` entry of that date): sub-item (2), the `unknown_producer` answers, is closed by the single-producer contract and its tests; sub-items (1), (3) and (4) stay open. Original entry: HIGH (inherited) — consumer-repo recurrences on the finalize and outline path, plus one new
  item (2026-11-02; not staged).** API-Sheriff (Maven):
  - (1) The deep-lane outline writes no assessments, a recurrence of the entry of that name
    (residue owned by PLAN-LB-54 D2).
  - (2) `ci-verify-policy` and `ci-verify-cancelled` answer `unknown_producer`, a recurrence
    after the retired PLAN-LB-44 entry; a residual check is owed.
  - (3) Maven `module-tests` is marked degraded although every test ran, a recurrence of `-031`
    (PLAN-LB-58 D3); see the medium Maven task-time gate entry.
  - (4) **New:** a finalize step with no implementor records `done` instead of `skipped`, and
    the `pre-push-quality-gate` and `branch-cleanup` docs name pyprojectx commands inline. Item 4
    names `pre-submission-self-review`, which PLAN-LB-37 retired, so the consumer probably ran an
    older plugin; only the done-vs-skipped rule is a candidate here.

  — source: inbox `lessons-routing-058.md`.

- **STAGED 2026-11-20 on the operator's word as PLAN-LB-172 (deliverable 1 of the single fix plan); STAYS OPEN until it ships. Earlier marker: OPEN — Residual under-count paths of the PLAN-LB-162 parser (four, MAJOR; reported to the operator 2026-11-19; STAGED as PLAN-LB-168 on the operator's word 2026-11-19). SHIPPED IN PART 2026-11-19 as PLAN-LB-168 (#2030, `landings/PLAN-LB-168.md`): the four spec inputs are closed, but THREE silent under-counts remain in the plan's own subject, each reading fewer than declared with no stop and each able to stop instead: (a) NEW, opened by D4's rewrite: `_inside_prose` (`runbook_lane.py:2840`, `:2858-2860`, re-read against the parent's `region_start = token.end()`) never pops its top-level scope, so an unclosed `<code>` in the top-level text hides a counted heading after a closed block (hand-traced, not run: the parent reads 2, the merged code 1); (b) a counted heading over a prose row that starts with a letter mints 0 (`:2944-2964`, re-read; the lane's named residual); (c) `Review (5)` around one `Nitpick comments (1)` reads 1 (`:3279-3288`, `:3437-3461`, re-read; the lane's named residual). The spec's "never fewer; where a fix cannot decide, it stops" is violated by all three, and a stop satisfies "a mention mints nothing" at the same time. STAYS OPEN; a fix plan is staged only on the operator's word.** Read by one three-layer leaf of the #2019 landing and re-read by the orchestrator at the merge commit `4c9449a73`, `runbook_lane.py`. The landing itself ends `self-review: budget-exhausted`, so these sit on the fifth round's unconfirmed changes. All four read FEWER findings than a body declares, which is the direction the gate must never take: **(1)** `:2776-2779` keeps a bold heading only when it owns a `<details>` block, so a declared `**⚠️ Outside diff range comments (1)**` over plain markdown rows mints nothing (a deliberate choice, `:2750-2754`, pinned by a test); **(2)** `:2720-2726` and `:2489-2492` make every counted heading, `unclassified` included, a container, so a recognised section nested in a counted unrecognised wrapper becomes content and the outer count wins (a body that stopped as `undecidable_read` before now under-counts); **(3)** `:2760-2767` pairs `**` over the whole body with `finditer`, so one stray `**kwargs` earlier consumes the heading's opening marker and the heading is never matched; **(4)** `:2433-2434` bounds the prose scan by the wrapper block, so an unclosed `<code>` in a sibling block hides a later heading. The inputs are constructed and traced by hand; how often a real CodeRabbit body takes one of these shapes is not shown. Fix direction: one plan in the `runbook-lane` skill (the four share one function), with a count-or-stop rule for a heading that declares a positive count and owns nothing. Source: `landings/PLAN-LB-162.md`, L3-1 to L3-4.
> ↪ Relocated to `settled.md` § "Open Defects and Watches closed on 2026-11-19 and 2026-11-20 (PLAN-LB-162, 163, 165, 166, the PLAN-LB-152 minors, the standing-authorization rulings, the test-temp janitor)" — a `retired` verdict accepted on any `criteria-authorize` entry (PLAN-LB-163), fixed by PLAN-LB-169 (#2029); its ten minors are a Watch under BACKLOG.

- **OPEN — A Sonar read is `undecidable` on every docs-only head of a consumer project whose CI skips the build there (observed on pm-mcp-clients, PR #500; reported by the operator 2026-11-19 as seen several times; STAGED as PLAN-LB-167 on the operator's word 2026-11-19). SHIPPED IN PART 2026-11-19 as PLAN-LB-167 (#2028, `landings/PLAN-LB-167.md`): the carry-forward mechanism is merged, but the motivating case is NOT fixed. A consumer whose CI delegates to a reusable workflow, with no architecture documentation module, still ends at `delta_buildable` and `undecidable_read` (`runbook_lane.py:1583-1589`, `:1665-1671`, `:1375-1412`, re-read), and the lane text still says "retry the read" (`runbook-lane/SKILL.md:853-857`). The spec's own clause required a loop-back to re-scope; the lane shipped a narrower fix, which it records as an operator decision. STAGED 2026-11-19 on the operator's word as PLAN-LB-171 (WS-04, `lane=runbook`, `plans/PLAN-LB-171-lb-167-completion-delegating-checkout-gate-binding-body-slot.md`; its deliverable 1 leaves the choice of source, the called workflow's rule, the head's check-runs or both, to the outline under the fail-closed constraint); PLAN-LB-171 SHIPPED 2026-11-20 (#2033, `c22d103fb`, `landings/PLAN-LB-171.md`) WITHOUT its deliverable 1: the lane descoped the delegated branch on the operator's direction (commit `1506824a0`, -1049 lines) and the merged tree holds neither it nor its tests, so the motivating case is STILL NOT FIXED and this defect STAYS OPEN. The lane text now says a delegating consumer "answers `undecidable`, and the case is not carried forward" (`SKILL.md:848-851`), which the code contradicts for a delta of documentation-module doc files (`runbook_lane.py:1592`, the architecture fallback; this repository is such a consumer; see the Open Defect of the PLAN-LB-171 landing). Re-staging needs its premises re-grounded first: the case may be partly decided already (layer 1, L1-3), and the run-identity evidence its review asked for needs a CI-abstraction field that does not exist. A fix plan is staged only on the operator's word; the operator's single fix plan takes it only if the operator names it. Earlier marker: STAYS OPEN until the operator chooses the re-scope (the classifier made correct for that consumer, the CI check-runs of the head, or both); a fix plan is staged only on the operator's word.** The mechanism, read not run: the consumer's `maven.yml` calls `reusable-maven-build.yml`, whose `skip-on-docs-only` defaults to `true` (`project.yml` of pm-mcp-clients does not set it); on a docs-only head `check-changes` answers `should-build: false`, `build` and `sonar-build` are skipped and `build / conclusion` stays green. Sonar therefore never analyses that head, its pull-request analysis keeps the earlier head's commit, and the PR-scoped read compares that revision with the head and answers `count_status: undecidable` (`workflow-integration-sonar/SKILL.md:89`, reason `stale_analysis: analysed {sha} != head {sha}`). The lane treats `undecidable` as a blocker and says "retry the read" (`runbook-lane/SKILL.md:826-829`, `_sonar_gate_verdict` at `runbook_lane.py:1780-1787`), so a retry can never succeed: nothing will analyse that head. Checked on the live PR: `build / build` and `build / sonar-build` are SKIPPED, `build / conclusion` SUCCESS. NOT checked: the live reason string of the Sonar read for #500 (the stale-analysis reason is inferred from the skipped job, not read), that the check list is for head `053d7736`, and the comparison code in `sonar.py` (the contract was read in the skill doc only). The same shape as the CodeRabbit refusal: a gate asks for evidence the project's own footprint rule guarantees will never exist for this head. Fix direction, for the operator's choice: when the analysed revision differs from the head AND the diff `analysed..head` classifies `docs-only` by the lane's own `build-classify` (the fail-closed classifier: an unplaceable path or unreadable rule stays `undecidable`), carry the analysed head's confirmed read forward under a distinct, named reason instead of `undecidable`; never a bare `0`. Interim for a run that hits it: the operator's call whether to merge with the read recorded as `unknown`, which is defensible only if the last analysed head's read was a confirmed zero. Module: `workflow-integration-sonar` and `runbook-lane` (one plan). Source: the operator's report and the reads above; no landing.
> ↪ Relocated to `settled.md` § "Open Defects and Watches closed on 2026-11-19 and 2026-11-20 (PLAN-LB-162, 163, 165, 166, the PLAN-LB-152 minors, the standing-authorization rulings, the test-temp janitor)" — PLAN-LB-165's two unrequested document rules and its missing D1 and D5 parts, completed by PLAN-LB-170 (#2031); the two majors that reading found stay OPEN in the entry "the PLAN-LB-170 landing" below.
- **SHIPPED IN PART 2026-11-20 as PLAN-LB-171 (#2033, `c22d103fb`, `landings/PLAN-LB-171.md`). D3 (the per-caller body slot) shipped as specified: the shared default slot under `NO_PLAN` is refused for a body-reading caller (`ci_base.py:237-262`), `land.md` names `--slot land`, the lane names its plan id. D2(a) (the head-bound read licence) shipped. D2(b) did NOT meet "non-opt-in": a caller that drops all three carry-forward flags still gets a plain verdict (`runbook_lane.py:2085-2086`, re-read; the docstring admits it). Still open from this defect: that D2(b) gap, and the body of PR #2028 and its squash message, which stay another plan's text (a corrected body is the operator's call). Whether the shared slot caused the #2028 body stays a HYPOTHESIS: the merged text words it only "consistent with" (`ci_base.py:213-218`). STAYS OPEN for the D2(b) gap and the #2028 body; the rest is closed.** Earlier marker, superseded: STAGED 2026-11-19 on the operator's word as PLAN-LB-171 (WS-04, `lane=runbook`): its deliverables 2 and 3 carry the gate side and the per-caller PR body slot (both verbs already accept `--slot`); stays OPEN until it ships. Earlier marker: OPEN, NOT STAGED (the PLAN-LB-167 landing, #2028, `c35f23c12`, 2026-11-19; `landings/PLAN-LB-167.md`; reported to the operator in the same turn, a fix plan only on the operator's word). HIGH: concurrent runbook lanes share one PR body slot, and PR #2028 and its squash commit carry another plan's body.** **(1) Observed (re-read through the CI abstraction and `git show -s`):** the body of PR #2028 and the squash message of `c35f23c12` describe PLAN-LB-169's change (`criteria-authorize --decision-type`, a test file that does not exist in the merged tree, a false scope line); PR #2029 (PLAN-LB-169's own) carries nearly the same text, and PRs #2027 (this orchestrator's land) and #2030 (PLAN-LB-168) carry their own. **(2) Observed:** the lane text allocates the body with `pr prepare-body --plan-id NO_PLAN` and `pr create --plan-id NO_PLAN` (`runbook-lane/SKILL.md:777-782`), and the slot is `.plan/local/plans/NO_PLAN/work/ci-bodies/pr-create-default.md`, the file the `land` verb also writes. **(3) HYPOTHESIS, not settled:** PLAN-LB-169's lane wrote its body between PLAN-LB-167's `prepare-body` and `pr create`; whether `prepare-body` hands every caller one path was not read in `ci_base.py`. **Effect:** the message is in main's history; the merged PR's body is editable and has not been edited; a lane's merge gate and the reviewers read a body that is not the plan's. **Also in this landing, the gate side (L3-1 to L3-3):** `sonar.py:1015` licenses the analysed revision only, the gate's carried-forward pair is caller-supplied, and the marking is opt-in, so the carry-forward is fail-closed in lane prose and not in code. Trigger to retire: a plan that gives each caller its own body slot and fixes the gate side, or the operator's word that the behaviour stands.
- **STAGED 2026-11-20 on the operator's word as PLAN-LB-172 (deliverables 5 and 6 of the single fix plan; the re-read contract's form is settled at its outline); STAYS OPEN until it ships. Earlier marker: OPEN, NOT STAGED (the PLAN-LB-170 landing, #2031, `d32af9f8c`, 2026-11-20; `landings/PLAN-LB-170.md`; reported to the operator in the same turn, a fix plan only on the operator's word). HIGH for the first: the analyze contract asks for a re-read the review-gate verb cannot make, so a truthful landing can be recorded as a false claim.** **(1) The re-read "on the merged head" (L1-1, L3-1; re-read).** `analyze.md:155` says the review numbers are re-read by `runbook_lane review-gate --pr-number {N}` "on the merged head" and that a difference is a false claim, "not … a stale read". The verb takes `--pr-number`, `--project-dir`, `--disposition` and `--required-reviewer` and no head, sha or time (`runbook_lane.py:4290-4314`), and reads the PR's current review state through one provider fetch (`:3671-3699`). A thread reopened, or a comment or review posted, after the merge changes the re-read, and the paragraph orders it recorded as a false claim. The wording stood before PLAN-LB-165, which tried to add an exemption; PLAN-LB-170 restored the unexemptable form as the spec ordered. `landing-payload-spec.md:108-111`, `:255` and `templates/landing-analysis.md:101-108` carry the same wording. The provider records carry per-record times (`github_ops.py:908`, leaf), so a difference could be classified by the time of the record that differs; only a later thread resolution has no time. A fix is a rule the three documents share (record the difference with the time of the read, never as an exemption), and it is the operator's call. **Earlier landing reports that recorded a difference as a false claim** (PLAN-LB-165's review total, 4 against 5) did so against the current state of the PR; whether post-merge activity explains it was not settled. **(2) The `/apply-changes` gap statement (L3-2, L3-7).** `.opencode/commands/apply-changes.md:15-22` and `.agents/skills/apply-changes/SKILL.md:19-22` state "This harness publishes no key that withholds a command from model invocation" and cite `marketplace/targets/{opencode,antigravity}/frontmatter-rules.json` as the authoritative field set; those files are the generator's source-validation config (leaf reading of `opencode/frontmatter.py:97-111`, `antigravity/frontmatter.py:148-151`), not a harness schema. The parity guard `_gap_claim_contradicted` (`test_apply_changes_command_parity.py:332-344`, leaf) looks only for the Claude key name in that file. `.claude/skills/apply-changes/SKILL.md:27-28` cites a "citation of third-party documentation" that no repository file the leaf read carries; whether Claude Code honours `disable-model-invocation: true` is not shown by reading (in the orchestrator session the `Skill` listing includes `apply-changes`, which does not support an inference that it does). Whether any harness withholds the command from a model is a runtime fact nothing here shows. Trigger to retire: a plan that restates the re-read contract and the gap evidence, or the operator's word that they stand.

- **STAGED 2026-11-20 on the operator's word as PLAN-LB-172 (items (2) to (5) as its deliverables 2, 3 and 4; item (1), the false text of record on `main`, is the operator's call and is not a deliverable; the delegating-consumer case is not staged); STAYS OPEN until it ships. Earlier marker: OPEN — The PLAN-LB-171 landing (#2033, `c22d103fb`, 2026-11-20; `landings/PLAN-LB-171.md`; one read-only leaf, the majors re-read by the orchestrator at the merge commit; reported to the operator in the same turn, a fix plan only on the operator's word). Four of five deliverables shipped; D1 was descoped; the text of record on `main` says otherwise.** **(1) L2-1, MAJOR:** the squash message of `c22d103fb` and the body of PR #2033 describe a delegated branch, `repo file read`, `delegated_*` refusals, about 13 D1 tests with a recorded 20-failure red run, and "§7's retry exemption covers every `delegated_*` refusal" as shipped; `git grep` over the merge commit finds none of it, and `sonar-stale-delta` has no `--pr-number`. The text was written for head `66825feec` and not updated after the descope; a corrected body is the operator's call (as for #2028), and the squash message cannot be edited. **(2) L2-2, MAJOR:** D2(b) "non-opt-in" is not met: with none of the three flags the gate answers a plain `merge_allowed` and the facts render a current-head figure (`runbook_lane.py:2085-2086`, re-read; docstring `:2073-2078`), and the gate and the facts never check revision format. The spec asked for a check its own surface cannot make (L1-1): the verbs receive only caller-asserted flags. **(3) L2-3, MAJOR test defect:** `test_the_lane_text_passes_the_carried_forward_marking_to_the_gate_and_the_facts` (`test_runbook_lane.py:3203-3208`, re-read) asserts `'--carried-forward' in section`, a substring of `--carried-forward-analysis-revision` that the base text held; it was not red-first and stays green if the marker is dropped from the gate command. **(4) L3-1, MAJOR:** `SKILL.md:848-851` and the docstring at `runbook_lane.py:1867-1868` say a delegating consumer's delta is "not carried forward", while `_classify_path` at `:1592` (re-read) decides it through the architecture documentation surfaces when the workflow sets `skip-on-docs-only` and holds no `paths-ignore`; this repository (`python-verify.yml:43`, `:55`) with a `doc/*.adoc`-only delta reaches `carry_forward: true`, by a rule the CI does not apply. The same module's docstring at `:1384-1389` says the opposite. **(5) The descope left damage in the lane text:** `SKILL.md:869-870` lists `rule_unreadable` twice, §6 (`:867-873`) calls all eleven refusals no-retry blockers while §7 (`:971`) exempts only two, and §6's "retrying cannot succeed" is wrong for `worktree_dirty`, `worktree_not_at_head` and `revision_unresolvable`. **The landing also carries an operator override:** `review-gate` answered `merge_allowed: false` (`thread_concern_remains` on a thread about the removed delegated branch) and the operator chose "Merge anyway (operator override)" with the gap named; recorded as an override of one gate condition, never as a pass. The lane's progress file carries none of the descope, the override or the amendment (it stops at `verify at 88ba55d5f`); the evidence is the landing message alone. The orchestrator did NOT re-read L2-4, L2-7, L3-3, L3-5 to L3-8 or the leaf's "no default-slot caller remains" (unverified leads, kept in the Watch). The single fix plan the operator ordered takes (1) only as a recorded note, and (2) to (5) as deliverables; the D1 re-staging is the operator's word. Source: `landings/PLAN-LB-171.md`.

## Non-Claude-Code Failures

Failures that occur only, or only measurably, when a plan runs under a harness other than
Claude Code (OpenCode, Antigravity). The Antigravity incidents of 2026-10-12 stay under Open
Defects ("Antigravity: critical …"), owned by PLAN-LB-39.

OpenCode on this machine is **2.x** (2.0.25 from 2026-10-08, 2.0.28 from 2026-10-13). Several
entries below are OpenCode 1 assumptions in plan-marshall that OpenCode 2 broke.

> ↪ Relocated to `settled.md` § "Non-Claude-Code Failures: retired and out-of-scope entries" — two entries retired by PLAN-LB-48 and the earlier hot-fix, the superseded original, and the token-measurement entry (retired by PLAN-LB-49, measurement out of scope).

## Watches

> ↪ Relocated to `settled.md` § "Open Defects and Watches closed on 2026-11-19 and 2026-11-20 (PLAN-LB-162, 163, 165, 166, the PLAN-LB-152 minors, the standing-authorization rulings, the test-temp janitor)" — test temp directories still leaking after PLAN-LB-141, closed by the operator's word on 2026-11-20 after `tmp-janitor clean --apply` freed 34,128 inodes; the diagnosis run was not done and the cause is not established.
- **BACKLOG under the focus rule (operator, 2026-11-18). Watch (STAGED 2026-11-20 as PLAN-LB-172, deliverables 2 to 4; stays until it ships) — the minors of the PLAN-LB-171 landing (#2033, `c22d103fb`; one read-only leaf, the majors re-read 2026-11-20; recorded, not staged).** The majors are the Open Defect of the PLAN-LB-171 landing. Leaf readings unless marked re-read: `_BODY_SLOT_RE` ends in `$`, so the slot `default` plus a newline passes, skips the shared-slot refusal and creates `pr-create-default\n.md` (`ci_base.py:211`, `:232`, re-read; no traversal); `_plan_id_from_spec` yields a slot `_BODY_SLOT_RE` rejects for a spec name with `_` or `.` or over 128 characters, so `prepare-body` stalls the lane at PR open (`runbook_lane.py:183-195`; a resolver-exposed bounded `body_slot` is the follow-up); `read_and_consume_body` computes `invalid_slot` and then returns `invalid_kind` (`ci_base.py:381-385`); the head-mismatch branch runs for any non-confirmed revision result and hides the real reason (`sonar.py:1106`); one value carries four flag spellings across the stale-delta, read, gate and facts verbs (`runbook_lane.py:4337`, `:4343`, `:4396`, `sonar.py:1069`, `:4390`; `allow_abbrev=False` makes it fail closed); the canonical `sonar-gate` block omits the marker flags and there is no canonical `sonar-stale-delta` block (`SKILL.md:122-127`); `_delta_paths` now uses `git diff -z` (`runbook_lane.py:1838`, re-read) although the Residue says quoted-path handling is untouched, and no test feeds a quoted path; six refusal branches have no test (`sonar.py:1076`, `:1086-1087`; `runbook_lane.py:2573-2584`, `:2340`, `:2467`; `ci_base.py:392`); the absence check at `test_runbook_lane.py:3184` could not fire on the base text; `workflow-integration-gitlab/SKILL.md:122` and four `tools-integration-ci` documents are outside the declared surface and restate the slot rule five times (no duplication rule); descope leftovers (an orphan banner `runbook_lane.py:1844-1846`, "a separate body of work" at `SKILL.md:851`, history in `test_runbook_lane_sonar.py:1009-1012`); the read's `head_revision` comes from local refs and whether the head binding compares two independent observations is not shown by reading; the two real-classifier twins are `order: none` and could not have been red (the spec contradicts itself, L1-2). **Closed by this reading:** the PLAN-LB-170 watch that a PLAN-LB-171 refactor of `_read_review_surfaces` would turn `test_analyze_false_claim_contract.py` red: the diff does not touch that function and the coupling holds. Trigger to retire: a plan that already edits those files; the single fix plan takes the ones with a behavioural edge.

- **BACKLOG under the focus rule (operator, 2026-11-18). Watch (STAGED 2026-11-20 as PLAN-LB-172, deliverables 5 and 7; stays until it ships) — the minors of the PLAN-LB-170 landing (#2031, `d32af9f8c`; one read-only leaf, re-read 2026-11-20; recorded, not staged).** The majors are the Open Defect of the PLAN-LB-170 landing. Leaf readings unless marked re-read: `get use_worktree` answers success `False`, `set: false` for an unreadable or non-object main-anchored file, indistinguishable from main=false (`_cmd_orchestrator.py:308-311`, `:320`, re-read), kept and documented; the lane's "pre-existing for every verb and field" is false for `use_worktree` (LB-165 moved `load_config` ahead of that branch) and the invalid-JSON path surfaces as a `safe_main` `internal_error` with exit 1, not a traceback; "three owners read it" is overstated, two of the three reads sit in one module; no non-dict main-anchored test for `use_worktree` and none for the `set` message's file name; an earlier decided item that a later decision in the same run invalidates stays decided and unrecorded (`handle-open.md:72`, re-read, consistent with the closed contract); the no-reopen pin scans only Step 6 and the acts bullet for the stems `supersed` and `reopen` (`test_handle_open_contract.py:86-98`, `:689-697`); `test_analyze_false_claim_contract.py` searches `runbook_lane.py` text for a function name, a fetch literal and `subprocess.` (`:76`, `:160`, `:169-170`), so a PLAN-LB-171 refactor of `_read_review_surfaces` turns it red in another plan's build; the lane cites `runbook_lane.py:3009-3056` for the fetch, which is `_enclosing_sections` at the merge commit; the form-(b) reason ("counts, not timestamps") is partly wrong; `kinds[]` is not test-pinned although the PR body says "already pinned"; the new refusal tests assert `str(path) in error` without `.resolve()` (`test_orchestrator_use_worktree.py:330-398`); the lane's "+1239/−40" is not the squash's 848+/9−; `manage-config/SKILL.md:1165` and `manage-config/standards/api-reference.md:187` are stale for the malformed-block refusal (the lane's own lead). Trigger to retire: a plan that already edits those files; the stale `manage-config` documents are the natural rider of any plan in `manage-config`.
- **BACKLOG under the focus rule (operator, 2026-11-18). Watch (STAGED 2026-11-20 as PLAN-LB-172, deliverable 8; stays until it ships) — the minors of the PLAN-LB-169 landing (#2029, `f32725159`; one read-only leaf, re-read 2026-11-19; recorded, not staged).** No blocker, no major. Leaf readings unless marked re-read: an absent (deleted) verdict file still lets the type-blind `_authorization` close rewrite-authorized criteria while an unsealed one does not (`_criteria_snapshot.py:2193`, re-read; reachable only when every frozen criterion of the plan is authorized); the `open_criteria` docstring omits the untrusted-verdict carve-out (`:2127-2146`); the `decision_type_invalid` branch (`:1726-1732`, re-read) and the `--decision-type` flag from parser to commit have no test; a later rewrite downgrades an earlier retirement and a later retirement replaces a rewrite, last write wins, undocumented (`:1824-1841`); `open_criteria` is about 110 lines with a nested conditional (`:2230-2236`, re-read); a non-list `criteria` on a refused retired row is coerced to `[]` and loses its precise error (`_review_support_validate.py:512-513`, re-read); the success payload does not echo `decision_type` (`:1909-1916`); the refused row's grading findings are never published (`review_support.py:506-507`); a snapshot in the legacy `present` state has no digest check (pre-existing, `:601`); the new module `test_retirement_decision_d4.py` is outside the spec's Expected Surface (a spec defect) and has 14 tests where the PR body says 12, one named "reported ungraded" that asserts a count error (`:309`); seven of the eight recorded reds at `46d3308ea` are a `TypeError` on the new keyword. Trigger to retire: a plan that already edits `_criteria_snapshot.py`.
- **BACKLOG under the focus rule (operator, 2026-11-18). Watch (STAGED 2026-11-20 as PLAN-LB-172, deliverables 1 and 3; stays until it ships) — the minors of the PLAN-LB-168 landing (#2030, `8939de056`; one read-only leaf, re-read 2026-11-19; recorded, not staged).** The majors are in the Open Defect "Residual under-count paths of the PLAN-LB-162 parser". Leaf readings unless marked re-read: `_body_findings` grew from 179 to 287 lines against the spec's size constraint, with five heading sources (`runbook_lane.py:3238-3524`); the pinning test `test_a_bold_heading_with_no_block_of_its_own_owns_nothing` keeps the old rule's name and its assertion holds under both rules (`test_runbook_lane_review_gate.py:1180-1201`, re-read); no test pins `Review (5)` around one section or the top-level `<code>` path; a punctuation-led or markup-led mention mints its count (`:2953`, the permitted direction); a heading glued to a letter with an earlier opener unpaired, or a closer followed by an emoji, is lost (`:2908`); backtick pairing still uses `finditer` (`:2933`); `_inside_non_finding_block` reads the first `<summary>` anywhere in the innermost block (`:2989-3001`); a wrapper around an uncounted group holding a section stops falsely (`:3449-3460`); `int()` on a digit run over 4300 raises `ValueError` and `_body_findings` is called unguarded (`:3136`, `:3564`, `:3875`, existing); the cap of 1000 is per heading and per supplement, not on the total (`:3501`, `:3518`); `runbook-lane/SKILL.md:192` ("never a stop") and `:211-213` (the `undecidable_read` causes) are stale for the wrapper stops (re-read) and `runbook_lane.py:3290-3292` calls the cap "the one remaining stop"; the squash message carries a `Co-authored-by` line for the human committer that the commit-trailer rule does not allow, added by GitHub on every merge (#2027, #2028, #2030, leaf reading). Trigger to retire: a plan that already edits those files; the two stale `SKILL.md` lines can ride PLAN-LB-171's deliverable 4.
- **BACKLOG under the focus rule (operator, 2026-11-18). Watch (STAGED 2026-11-20 as PLAN-LB-172, deliverables 2 and 3; stays until it ships) — the minors of the PLAN-LB-167 landing (#2028, `c35f23c12`; one read-only leaf, re-read 2026-11-19; recorded, not staged).** The majors are the Open Defects of the Sonar read and of the PLAN-LB-167 landing. Leaf readings unless marked re-read: the gate's equality is a string compare, so a short and a full SHA of one commit yield a false "!=" sentence (`runbook_lane.py:2072`, listed by the lane as accepted residue); the gate reason says "not built" for the empty-delta carry (`:2106`); the dirty guard misses `assume-unchanged`/`skip-worktree` edits and untracked files under `status.showUntrackedFiles=no` (`:1795`); the workflow discovery follows a tracked symlink out of the repository (`:1281`, `:1358`); the ignored-input guard covers `.github/workflows` only (`:1815`); a head that widens its own `paths-ignore` carries a source change forward (`:1947`); quoted non-ASCII paths read `buildable` (a false blocker) and `.strip()` alters space-padded names (`:1829-1832`, re-read); `_sonar_stale_delta_verdict` is 133 lines and `cmd_read_open_issues` about 200; `SKILL.md:828-829` inverts the cause; the flag spellings differ across the three verbs; two named tests stub the classifier and the motivating case, the architecture source, renames, quoted paths and a moved head have no test; the lane's progress file still reads `self-review round 2: pending`. Trigger to retire: a plan that already edits those files.
- **BACKLOG under the focus rule (operator, 2026-11-18). Watch (STAGED 2026-11-20 as PLAN-LB-172, deliverable 7; stays until it ships) — the minors of the PLAN-LB-165 landing (#2025, `a3a1907e5`; one read-only leaf, re-read 2026-11-19; recorded, not staged).** The majors are the Open Defect of the PLAN-LB-165 landing. `_cmd_orchestrator.py:279-289` moved the null/non-dict check ahead of the `use_worktree` branch, so a malformed block in the caller's own `marshal.json` now errors a read that depends only on main, and invalid JSON there raises a `ValueError` that `main()` does not catch (`_config_core.py:134-140`, `manage-config.py:1134-1135`, leaf reading), a traceback where the parent returned success (L3-3); `data-model.md:314` and the docstring at `:263-266` still say `get use_worktree` answers with the value the store seam uses, and for a null block the seam reads `False` while `get` errors (L3-4, re-read at `orchestrator_worktree.py:128-138`); the new main-anchored check swallows `OSError` and `ValueError` and answers success `False` against its own comment, which matches the seam (L3-5); the two error messages are identical and name neither file (L3-6); the main file is read three times in one branch. `ext-point-domain-verb.md:110` changed two sentences and dropped the ADR-010 relocation rationale (nothing depended on it, leaf reading); the figure 90 is still repeated four times in `data-model.md` and the drop reasons for the D1 minors are in no repository file; the harness `opencode` and model `beam-free/high` of this lane are recorded as facts. Trigger to retire: a plan that already edits those files.
- **BACKLOG under the focus rule (operator, 2026-11-18). Watch (STAGED 2026-11-20 as PLAN-LB-172: the parser paths in deliverable 1, the §7 reach rule in 3, PLAN-LB-163 in 8, PLAN-LB-166 in 9, PLAN-LB-164 in 10; stays until it ships) — the minors of the PLAN-LB-162, PLAN-LB-163, PLAN-LB-164 and PLAN-LB-166 landings (#2019, #2020, #2023, #2018; four read-only leaves, re-read 2026-11-19; recorded, not staged).** None fails open on an observed input; the majors are the two Open Defects above. **PLAN-LB-166:** `manage-execution-manifest.py:3831-3842` (re-read) — `reconcile --apply` backfills any live `marshal.json` phase-6 candidate that is missing and resolvable, without consulting `commit_and_push`, so a push-only step added to live config after compose can reach a local-only plan; it predates the landing and `decision-rules.md:180` says the drop is "final", which that path contradicts; a refused `always` leaves no log line while the compose result still reports the gate `always` (`_manifest_rules.py:833-836`). **PLAN-LB-163:** a spec Done-when covered only by the retired deliverable's own outline criterion stays covered while that text stays in the outline, so a retirement silently retires the clause (`_criteria_snapshot.py:1586-1638`, leaf reading); the `no_snapshot` and `no_deliverable` states reuse the no-criteria refusal text and no reason code is surfaced (`_review_support_validate.py:497-502`, re-read). **PLAN-LB-162:** the `SKILL.md` section-7 reach rule is empty for its own "merge without reviewer X" example (leaf reading, `landings/PLAN-LB-162.md` L1-1); minor parser paths (`_owned_blocks` unclosed second sibling, an uncapped inline status count, a ValueError on a count of more than 4300 digits) are in that landing's L3-5 to L3-8. **PLAN-LB-164** (`landings/PLAN-LB-164.md`, no major): `marshalld.py:811-813` hard-codes the subpath tuple `('local','marshalld','job-logs')` beside `_JOB_LOG_SUBDIR` (`_marshalld_supervisor.py:403`), so a change to the constant makes every routed job fail as `log_file_failed` at the `directory.stat()` at `:818` (re-read); a check-then-use window between the symlink probe `:795-805`, the symlink-following `os.chmod` `:819` and the `O_NOFOLLOW` open, reachable only by a concurrent writer of the tree (re-read; the descriptor-relative open is the landing's own deferred preference); only the leaf `job-logs` is tightened to 0700, so under `run --foreground` the parent directories take the umask (leaf reading of the umask at `:251`); `exists()` then `mkdir()` without `exist_ok` at `:814-815` (re-read); the sink is released only on `OSError` at `_marshalld_supervisor.py:619-625`, so a cancellation or a non-`OSError` from the spawn leaks the descriptor and leaves an empty log (re-read); the vanished-log check at `:672` covers `status == 'success'` only (re-read); main-checkout logs accumulate with no sweep and no size cap (`manage-build-server/SKILL.md:121`, leaf reading); about six new guard branches have no test that reaches them, and the landing's "six tests" is seven (re-read: seven test functions); `extension-api/standards/build-execution.md:98` still says the `log_file_failed` leg states no reason (leaf reading), and the routed client folding `log_file_failed` into `execution_failed` without its reason is the landing's own residue (the factory was not read). **Residue the landings list:** `triage.md` "five closing states", the landing-payload documents omitting `deliverables_retired`, and the sibling test docstrings. Trigger to retire: a plan that already edits those files.
> ↪ Relocated to `settled.md` § "Open Defects and Watches closed on 2026-11-19 and 2026-11-20 (PLAN-LB-162, 163, 165, 166, the PLAN-LB-152 minors, the standing-authorization rulings, the test-temp janitor)" — the minors of the PLAN-LB-152 landing, retired when PLAN-LB-162 (#2019) shipped.
- **SHIPPED IN PART 2026-11-19 as PLAN-LB-165 (#2025, `landings/PLAN-LB-165.md`): the `orchestrator` null-block fix, the `handle-open` reword and the `apply-changes` Claude key landed; the D1 tests, the OpenCode and Antigravity entry points, the parity pin and the three D1 minors did not, and two unrequested document rules rode it (see the Open Defect of the PLAN-LB-165 landing). Earlier marker, DECIDED by the operator on 2026-11-18 (handle-open, see the `## Decisions` entry of that date): the `handle-open` and `orchestrator` minors below get one small plan, not yet staged; the `apply-changes` minors are not part of it, and its self-invocation question is decided separately (2026-11-18: operator-only, its own small plan, not yet staged). They stay OPEN until the plans ship. Original entry: The minors of PRs #1986 and #1987 (`aaa06bf44`, `2f0630bc0`; two three-layer leaves read 2026-11-15; recorded, not staged).** None fails open on
  an observed input beyond what is named. **#1986 (`apply-changes`).** (Re-read) the Claude skill states each gate sentence after the fence it
  gates (`SKILL.md:82/85, 99/102, 112/115`), where the mirrors and `sync-harnesses` state it first, so a top-down reader can run the command before
  the condition and `step_blocks` cannot detect position; `marketplace/targets/README.md:200` says the entry point prescribes "the same seven
  commands", which is wrong for the case it describes (a new harness makes it eight); the parity module has no control for the bare
  `status: success` gate, the command-list divergence, the registry-last rule or the missing description, and the restrictive-condition control
  plants step 3 only. Leaf only, not re-read: no rule covers a failed executor regeneration (step 3) before step 4 uses the executor, and step 5
  reads `registry_parity` only, so a refused write ending `unreadable` or `ahead` reads as "not errors"; `_harness_entry_point_scan.py` copies the
  sibling module's private helpers (the spec said reuse, and left the sibling untouched); `marketplace-build.adoc:218` uses `xref:` to a `.md`
  target where `:216` uses `link:`; frontmatter and settings readers raise unclassified errors (the test errors, nothing passes silently).
  **Not shown by reading:** whether a harness invokes the skill on its own (a question for the operator, see the Decisions entry), whether
  `test/apply-changes/` is collected without an `__init__.py`, whether step 4's "verified pin" reads a registry that only step 5 writes.
  **#1987 (`handle-open`).** (Re-read) a JSON-null `orchestrator` block reads as unset in `get` (`_cmd_orchestrator.py:296`) while `set` refuses it,
  so the verb would record "unset default" and decide against the seeded figure where it should fail closed to 100; the derived scalar whitelist
  makes the raw-value branch of `set` reachable and its comment ("Unreachable") stale (`:355-363`), so a future key without a coercion branch
  is settable unvalidated; Step 6 of `handle-open.md` says the item being decided is re-analysed where the neighbour is meant (`:72`; Step 7
  `:82` is right); the Output example carries a date (`:142`, against the documentation standard); the module pins `sources[]` but not
  `kinds[]` (`test_handle_open_contract.py:118`) and pins the prohibition population as non-empty and unique but not as eight (`:389-393`).
  Leaf only: a non-dict `orchestrator` block now errors for `auto_emit` and `parallelization_scope` (fail closed, undocumented, callers not
  checked); an anchor-sourced question has no defined write path for its decided marker (Steps 6 and 7 write only through Step 8); no test
  sets `0` and sees it survive `sync-defaults`; `data-model.md` states the figure 90 four times. **Not shown by reading:** callers of the changed
  `get`, the Step 8 argv against the parsers, a tree-wide sweep for another carrier of 90 or of the cap rule.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **The minors of the PLAN-LB-136 landing (2026-11-14; recorded, not staged).** No major. Re-read at the lines: a bridge that is a symlink to
  a path outside the project makes `_is_within` resolve the leaf, so every setup answers `bridge_write_failed` and the steward offers a
  re-emit that cannot fix it (`standing_rules_bridge.py:103, 204`), while the comment at `:221-224` still says a symlinked bridge is replaced;
  `_bridge_mode` falls back to `0o600` only when every bit is zero (a `0o200` baseline gives a `0o200` bridge), and the mode is applied only on
  a write, so an existing `0o644` bridge over a now-private baseline is never re-moded (`:114-128, 217-218`); `drift_status` follows a
  symlinked bridge that `write_bridge` refuses (`:286-289` against `:214`); the per-task gate append runs after the routing pass (`:2734`
  against `:2856`), so the compose that appends a gate does not fold it into `bash_timeout_seconds`; `owned` holds a hand-removed recorded
  command twice (`:1844, 1852`); the resolve runs before the `tasks_dir` check (`:1813-1816`). Leaf only, not re-read:
  `manifest-schema.md` still says the stamp "serves planning and observability" and omits the per-task append; the steward's bridge verdict
  stays marker-only (`configure_harness.py:134-145`, the lane answered it as out of scope); a changed `test_dispatch_damaged_stub_returns_damaged_verdict`
  no longer reaches the marker path; `BRIDGE_VERSION` is unchanged though the layout changed. **Read by nobody:** whether `manage-tasks` keeps
  `verification.per_task_gate_commands` on its own updates (if it drops the key, withdrawal never happens) and whether the two resolve passes
  return the same executable. The lane's surface self-report undercounts (eight files, not two) and the lane edited the OpenCode target rules
  the spec lists as not edited. **Re-grounded the same day (see the Decisions entry headed re-grounded):** the bridge-writer minors above
  are the whole of what is left on that surface, none fails open, and they carry these leaf-only nits with them: no fsync before the replace,
  `BRIDGE_VERSION` unchanged, `opencode-rules.md:60` still says re-setup heals a drifted bridge (an unreadable baseline is never healed),
  `doc/developer/opencode.adoc:253` still says setup reports the drift verdict it healed, and two weak assertions in `test_harness_config.py`
  and `test_opencode_runtime.py`.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **The minors of the PLAN-LB-148 landing (2026-11-14; recorded, not staged).** **Closed by #1988 (`2bf7cd83d`), read against its diff:** the imports
  and repo lookup now sit inside the read guard (`AttributeError`, `ImportError`, `TypeError` caught), `review_coverage_names_commit` takes
  only an all-hex token (`_github_pr.py:602-605`; a hex-looking word such as `facade` or `dead` would still pass, a nit), the wording at
  `_github_pr.py:252-254` and `_refusal_record` and the broken wrap in `SKILL.md` are repaired, and the first-comment loop test and the
  `restore_default_cwd` fixtures are as claimed (a three-layer leaf read the test hunks; the orchestrator re-read the ones named in the PR #1988
  entry below). Not closed: the change-history wording at `github_re_review.py:121` ("now VISIBLE") and the new history wording the PR adds
  itself; the layer-1 spec premises (history), the D3 and D5 weak fixtures and the not-shown items. None fails open beyond the HIGH Open
  Defect above.
> ↪ Relocated to `settled.md` § "Watches closed by PLAN-LB-152 and by the PLAN-LB-158 follow-up chain (relocated 2026-11-18)" — closed by PLAN-LB-152 (#1992); the remainder is the PLAN-LB-152 minors Watch and the CAUTION-shape Open Defect, which stay.

- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **The minors of the PLAN-LB-133, PLAN-LB-134 and PLAN-LB-138 landings (2026-11-11; recorded, not staged).** None fails open on an
  observed shape beyond the Open Defects above. PLAN-LB-133: a capital-D `Deliverable 2`, a backticked `D2` or a bold `**D2**` is
  rejected as naming no deliverable, and `author-verdict` without `validate` leaves the criteria open as ungraded with no cause named
  (leaf, run on a copy of the regex); the validator and `open_criteria` disagree by design for a deliverable added or removed after the
  freeze; the `planning.md` re-freeze branch does not say to apply the success handling to the re-dispatch; a `criteria_gate` note
  survives a rolled-back plan; the D4 doc test has two assertions that were already true; the lane edited one control fixture to a
  self-citation and undercounts its surface drift. PLAN-LB-134: `_patterns_overlap` treats one glob as a literal of the other, so
  `[*, git * ask, *--force* deny]` then `ensure allow(git push *)` ends with `git push --force x` allowed while the write reports
  `added: 1` (the leaf traced it and graded it major; it was not executed or re-read, so it is a Watch with the cheap check of running
  that input); a non-object root loads as `{}` and a writer saves a skeleton over it while `contract.md` says fail-closed; three
  documented error codes disagree with the returned ones; the adoc matrix still cites the per-agent `"*": "ask"` override the PR calls
  the hazard and the root `opencode.json` still carries those rows; the lane's D4 evidence names tests that no longer exist; no
  unparsable-file test for `cmd_add`, `cmd_remove` or `cmd_apply_fixes`. PLAN-LB-138: the Done-when lint's only live finding
  (PLAN-LB-119) is a false positive and its word list misses "continues to hold", "remains" and "already"; `_is_bare_file_name`
  treats `threading.Lock` as a bare `.lock` filename; `orchestrate.md:193, :209` and the Output section still say "both admission
  tests" beside the declaration gate; `Persona:` is one token and `Skills:` splits on commas, so a comma-separated persona list or an
  annotated value is refused as a missing skill (write one persona per line, no annotation); `_BARE_FILE_SUFFIXES` is a closed
  vocabulary; `parse_landing_facts` is first-match and unreadable on CRLF; `cleanup.md` Step 5 would flag every spec with no
  declaration; `spec-skills` costs a subprocess per path.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **The minors of the PLAN-LB-132 landing (2026-11-10; recorded, not staged).** None fails open on an observed shape. They ride the
  next plan on these surfaces, which is PLAN-LB-142 (it changes the same participation verdict). Layer 3: a pre-stamp legacy row on
  a plan that worked a second pull request makes `participation_scope_ambiguous` refuse the merge for good, resolved rows included,
  with no verb to stamp or remove a findings row (`pre_merge_gate.py:1043-1060`, `:1228-1237`, `review_completeness.py:1139-1208`;
  re-read); `foreign_stored_findings` is computed and consumed nowhere (`review_completeness.py:1264, 1619`; re-read), so an earlier
  pull request's pending required finding neither blocks nor surfaces in that check; the `refusal_structural` shape lists
  `unproven_bots[N]` while Branch 0 does not say to fill it; `bot-participation-contract.md:416, 597, 604` and a comment at
  `github_pr.py:2160-2162` still describe an edit arm that is gone (leaf, not re-read). Layer 2: `trigger-bot --pr-number` has no end
  to end test, so dropping `args.pr_number` at `review_completeness.py:2337` would pass. Not reproduced: a body carrying the retired
  `recent_review_start` wrapper and no commit id loses its edit credit; a counted non-finding block before a section with no declared
  count under-counts its rows. Layer 1: the lane's decline of inline-2 rests on two clearing actions that have no verb. The lane
  filed the missing `manage-findings` verb as a follow-up in the findings store (not read).

- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **The minors of the PLAN-LB-128 landing (2026-11-09; recorded, not staged).** None fails open on an observed shape, so the stop rule
  stages nothing; they ride the next plan that touches `github_pr.py` or the registry (PLAN-LB-132 is the next one). Layer 3: the clean
  verdict is a substring test, so a block carrying a declared clean literal and a concern in a later sentence reads clean
  (`github_pr.py:379`, accepted on purpose for the #1946 wording); the `Merge Risk:` heading is a case-sensitive literal, so a changed
  rendering finds no section and the body drops as before with no drift signal (`:370-375`); a second occurrence with no boundary
  before it is absorbed into the first section (`:346-349`); a scalar-typed `concern_section_headings` reads as empty and disables the
  veto silently while the same typo on `clean_section_verdicts` fails closed (`bot_registry.py:824-825`); `upgrade-flow.md:493-494`
  and `marshall-steward/SKILL.md` say a project is never left with no required reviewer, which an operator-written empty list
  contradicts. Layer 2: `retired_kinds_unavailable` is named by no document or consumer; the #1946 control body is hand-built and not
  labelled CONSTRUCTED; history wording in `bot-participation-contract.md:1089` (leaf reading, not re-read). The cheapest to close are
  the heading drift and the scalar typo; whether to fold them into PLAN-LB-132 is the operator's call. Retire an item when a plan
  fixes it. Detail: `landings/PLAN-LB-128.md`.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **The minors of the PLAN-LB-131 landing (2026-11-10; recorded, not staged).** None lets the gate clear an unlanded change without a
  mis-declared or reused branch name, and the rest fail closed. When no ref exists anywhere, `landing-state` reads `merged` from the
  declared name alone, so a stale or wrong name whose old pull request merged clears an unlanded change when the checkout is back on the
  default branch or detached (`_github_pr.py:1727-1738`, re-read); the local ref is tried before `origin/X`, so a stale local ref at an
  old merged head reads `merged` for new commits pushed from another clone (`:1567-1572`, re-read); a declaration equal to the default
  branch is accepted and then blocks for good on `pushed_no_pr` with an "open a PR" message (`foreign_pr_gate.py:319-332`, re-read); the
  default branch comes from `refs/remotes/origin/HEAD` first, which a fetch does not update, so a remote rename leaves a stale default
  (`:213-219`); an `unpushed` read still clears the gate by design (`archive-plan.md:35`, pre-existing). Guard strength: the
  exactly-once doc test counts one case-sensitive phrase, the unreadable-remote test asserts only an absent error code, the timeout
  test does not pin the bound, and no test covers a declaration equal to the default. Wording: the OPEN-arm message contradicts
  itself and a docstring misdescribes the remote arms (`_github_pr.py:1723-1725,1556-1558`, re-read). Not shown by reading: that
  `isCrossRepository` is always emitted, that `ls-remote` cannot stall on a credential prompt. Retire an item when a plan fixes it.
  Detail: `landings/PLAN-LB-131.md`.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **The minors of the PLAN-LB-141 landing (2026-11-10; recorded, not staged).** The guard is a regression detector for the two named
  sites, and none of these leaves them leaking. The sweep credits a class method named `teardown`/`cleanup`/`close` without proving
  pytest calls it, credits any `finally` or post-`yield` removal of the same name whatever its position, credits `os.rmdir`/`unlink`
  as a removal, and does not see an aliased `mkdtemp` or a module-level `_system_temp.create` (`test_tempdir_teardown.py:43,57-64,
  163-185`, re-read). The registry keeps its `atexit` handler after a release and ignores removal errors (`_system_temp.py:51,68,72-78`,
  re-read). The `_system_temp` docstring and `test/README.md` say a bare `mkdtemp` "fails the suite", which overstates the sweep, and
  code comments carry history and a stale call-site figure (`_guard_node_harness.py:253-256`). Not shown by reading: that the hook runs
  in every worker under `-n auto`, and the run-private measurement; a live `guard-node-*` count after the next suite run settles it.
  Retire an item when a plan fixes it. Detail: `landings/PLAN-LB-141.md`.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **The minors of the PLAN-LB-130 landing (2026-11-10; recorded, not staged; the Gradle major is an Open Defect).** The spec's rule
  for an unknown or absent notation (more than one positional is unreadable) is more permissive than the base for a narrow change
  (`_freshness_crosscheck.py:852-853`, edge case because the dispatch boundary always stamps a notation); the npm colon exemption and
  its test pin a row no discoverer emits; `build-maven/SKILL.md:40` lists a report whose population cannot be read among the shapes
  that keep their green while the code makes a summary-less leading `test` run indeterminate (`_maven_execute.py:626-638`); the comment
  at `_maven_cmd_parse.py:476-479` calls an all-`@Disabled` selector match a truthful green while `apply_zero_test_guard` now makes it
  indeterminate (both re-read); the cause token `args_carry_no_command_args` is reported to be emitted for rows that do carry
  `--command-args`, and `manage-tasks/SKILL.md:626` gives a remedy a Gradle submodule row cannot carry out (unverified leads); an
  inline literal beside named constants. Retire an item when a plan fixes it. Detail: `landings/PLAN-LB-130.md`.
- **TRIGGER FIRED and DECIDED by the operator on 2026-11-18 (handle-open, see the `## Decisions` entry of that date): the refusal on a counted title outside the declared labels is replaced by counting it as unclassified findings, in Plan A, staged the same day. Original entry: The minors of the PLAN-LB-129 landing (2026-11-10; recorded, not staged), and one point not shown by reading.** The refusal arm
  now refuses any counted `<summary>` outside a recognised section and the six declared labels (`runbook_lane.py:2316-2323,
  2606-2609`), in every review body on the PR. The leaf named plausible CodeRabbit titles (`Files skipped from review as they are
  similar to previous changes: N`, `Files with no reviewable changes: N`, `Learnings`) that would then refuse the gate for good and
  that a retry cannot clear; reading cannot show whether CodeRabbit posts them on this repository, and the `review-gate` reads of
  #1947, #1949 and #1951, all live bodies, parsed without that refusal. If a live PR ever returns `undecidable_read` on a counted
  title, add the title to the label list. The minors: the declared count wins even when the row markers say more (`:2538-2539`);
  `TBD later`, `todo: wip` and `n/a — see later` read as reasons because the whitespace is stripped before the comparison (`:2465`);
  a reason in a non-Latin script reduces to empty and is refused (`:2454,2465`); the concern marker is a lowercase substring and a later
  markerless comment by any registered bot discharges (`:2716-2720`); an uncounted last section spans to the end of the body and sums a
  trailing counted file list; `Additional comments (N)` is clearable by disposition where it was a hard refusal; test docstrings
  describe the old behaviour; the gate tests use constructed bodies and the captured #1940 body is unused. Closed: the
  `<picture>`-decorated title (the markup is dropped before the count is read). Retire an item when a plan fixes it. Detail:
  `landings/PLAN-LB-129.md`.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **The minors of the PLAN-LB-126 landing (2026-11-08; recorded, not staged).** None fails open or falsely blocks a gate in normal use;
  they ride the next plan that touches the same file. The D2 red proof is a signature `TypeError` and the branch semantics were shown
  red only by mutation; `cmd_commit` reports no `ledger_*` key when the phase is `unknown` or unset and only `ledger_recorded:false`
  when the SHA is unreadable, and catches only `OSError` after the commit (whether another exception can escape is not shown by
  reading); a refused `--push` carries no `ledger_*` field although the row exists; `_current_branch` returns `None` for a detached HEAD
  and for any git failure alike; the refusal message grows about 250 characters per unrecorded SHA with no truncation; a `--step` id
  ending in digits would be read as a deliverable number; `foreign_branch` is named only in the deliverable template; a foreign branch
  deleted locally after its merge cannot be tip-resolved; whether the worktree ledger and the main-checkout ledger are one file for a
  commit made from a third cwd is not shown by reading; history wording in `archive-plan.md:37`, `_cmd_lifecycle.py:877-879` and two
  test docstrings. Retire an item when a plan fixes it.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **The minors of the PLAN-LB-116 and 127 landings (2026-11-08; recorded, not staged).** Only the one PLAN-LB-116 and two PLAN-LB-127
  majors fail open or falsely block a gate, and they are Open Defects. The rest ride the next plan that touches the same file.
  PLAN-LB-116: the minor shapes under its major (silent zero for a prose-only body and an `issue_comment`, vocabulary, positional ids,
  prose-only head currency, dispositions not read from the progress file; the placeholder evidence and the count under-read of a
  section with no declared count were fixed by PLAN-LB-129), a hotspot partition trusted from the lane, a dead
  `_SECTION_DEPTH`, doc-standard labels and wording, a bare `review-gate` command in two documents, the lifecycle producer that cannot
  emit the four new numbers. PLAN-LB-127: the AGENTS.md rationale that still cites the PR-Agent reviewer, history wording, and whether
  the deleted contentless-guide modules carried drop-path currency coverage that no CodeRabbit test replaces (the unconditional
  `No actionable comments were generated` drop, the skip-notice controls, the veto provenance and the zero-required-reviewer strip
  were fixed by PLAN-LB-128). Retire an item when a plan fixes it.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **The minors of the PLAN-LB-115, 124 and 125 landings (2026-11-08; recorded, not staged).** None fails open or falsely blocks a gate
  in normal use, so the stop rule stages nothing; they ride the next plan that touches the same file. PLAN-LB-115: the carry predicate
  is read at submit time, a renamed protocol test cannot fail on its name, four deliverable labels remain in touched modules. PLAN-LB-124:
  `command_args` drops `--working-dir`/`--project-dir`; the legacy remedy hint misfires; the report credit counts skipped tests; the
  resolve error misstates an unreadable-POM member; a padded fact key is persisted raw; the exit-0 Failsafe miss when unit tests ran; the
  branch 4 text contradicts itself; history wording. PLAN-LB-125: see the PLAN-LB-125 entry above. Retire an item when a plan fixes it
  or a run shows it matters. Detail: the three landing reports' Layer 3 tables.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **The B7 hand-back credit is a count, not a task match (PLAN-LB-123 landing, 2026-11-07; recorded, not staged).** One in-progress
  task is credited to a valid hand-back when no owed task is in flight (`_tasks_query.py:667`). Two shapes follow, neither shown
  reachable: (1) one non-owed stalled task beside an unrelated valid hand-back reads as `verification_handback`, not `error`; (2) a
  build that keeps outliving the wrapper bound repeats dispatch, `running` hand-back, re-attach and re-dispatch on one not-owed task,
  and B7 does not stop it because the credit has no memory and a re-attach closes only owed tasks (the lane's own residue C6). Both
  fail toward one more dispatch, not toward a false pass of a gate. Retire it when a run shows the shape (then stage a fix plan:
  carry the handed-back task id to the predicate) or when the leaf contract carries it. The reach questions to settle first are in
  `landings/PLAN-LB-123.md` § Residue and Watches.

> ↪ Relocated to `settled.md` § "The lane's Sonar question in PLAN-LB-100: stale configuration, fixed by PR 1884" — fixed by PR 1884 on 2026-10-29.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **A concurrent edit in the shared main checkout blocked a lane's last cleanup step (PLAN-LB-100, 2026-10-29; recorded, not
  staged).** `switch-and-pull` refused because `.plan/marshal.json` carried an unstaged edit the lane did not make; the lane asked, was
  told the checkout was cleared, re-checked, and the sanctioned retry succeeded. The edit was this orchestrator session's own
  (inferred). A process lesson more than a defect: an orchestrator-side config change goes on a branch from the start, never left
  uncommitted in the main checkout while a lane may still be finishing. **Recurrence the same day, with a branch:** twice the main
  checkout was switched from my chore branch back to `main` between two of my commands (first with the one-line change left
  uncommitted on `main`, then the same with the second edit), so I moved each change back with a switch that carries or merges it
  and committed at once. Cause not established: it fits the LB-100 lane's cleanup step, and I cannot rule out another session or
  an editor. Nothing was lost; the safe habit is to check the branch before every git step and to commit an edit in the same
  breath as making it.
> ↪ Relocated to `settled.md` § "Routed-build failures from a worktree: the relative project directory (fixed by PLAN-LB-104, closed 2026-11-07)" — a recurrence of the same trigger.
- **ANSWERED IN PART by handle-open on 2026-11-18 (see the `## Decisions` entry of that date): the `sonar: configured` question and the relative `--project-dir` failure are closed; the lane reading daemon job logs outside the repository root is still open and stays, now DECIDED by the operator as a build-server bug: logs go inside the project tree, by a fix plan not yet staged. Original entry: Two lane behaviours recurred in the PLAN-LB-102 landing (2026-10-28; recorded, not staged).** (1) The lane's merge gate still asks the
  operator a Sonar question (`undecidable` Sonar read, "merge despite undecidable Sonar" selected), although the 2026-10-28 ruling says
  such a result is expected and never raised as a question. The cause is the lane, not the provider block: `runbook_lane resolve`
  still reports `sonar: configured` (read live on the merged tree), so each lane run on this project pays one avoidable question, and
  LB-100 and LB-101 will too. No Sonar figure is wanted; it bears on whether the lane keeps its Sonar surface (the lane refactor
  analysis). (2) The relative `--project-dir` routed-build failure (see the routed-build Watch below) hit again: two jobs failed
  `execution_failed` before the lane switched to an absolute path, so the lane text saying "absolute" once is now two observations
  old. The lane also read two daemon job logs outside the repository root because its own § 4 points there, against its own
  stay-inside rule; it disclosed that.
> ↪ Relocated to `settled.md` § "Open Defects and Watches retired by handle-open on 2026-11-18" — retired on a recorded account; the account is in the Decisions entry of 2026-11-18, now settled beside it.

- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **A lane can rewrite the shared main executor (PLAN-LB-97, 2026-10-27).** It regenerated `.plan/execute-script.py` from a
  scratch worktree and a concurrent lane found the executor broken. The guard covers tracked-file edits in the main checkout
  (PLAN-LB-93 D4), not the untracked executor. One occurrence, now explained; stage a rule if it recurs.
> ↪ Relocated to `settled.md` § "Routed-build failures from a worktree: the relative project directory (fixed by PLAN-LB-104, closed 2026-11-07)" — three Watches on one trigger, fixed by PLAN-LB-104 and closed by the decision of 2026-11-07.
> ↪ Relocated to `settled.md` § "Open Defects and Watches retired by handle-open on 2026-11-18" — retired on a recorded account; the account is in the Decisions entry of 2026-11-18, now settled beside it.

> ↪ Relocated to `settled.md` § "Standing authorization and a last head that changed logic (retired 2026-10-25)" — retired by the operator ruling of 2026-10-25; the record of four instances is kept there.

> ↪ Relocated to `settled.md` § "Model comparison round and the eighth grade (measurement, out of scope)" — model-comparison grades are measurement, out of scope since 2026-10-23.

> ↪ Relocated to `settled.md` § "R5 and R6 enforcement bypass Watch, retired with PLAN-LB-88" — retired 2026-10-23 with PLAN-LB-88 (#1840).
> ↪ Relocated to `settled.md` § "Open Defects and Watches closed on 2026-11-19 and 2026-11-20 (PLAN-LB-162, 163, 165, 166, the PLAN-LB-152 minors, the standing-authorization rulings, the test-temp janitor)" — the livelocked-PR standing-authorization question, answered; the rule on later heads shipped as D3 of PLAN-LB-162.
> ↪ Relocated to `settled.md` § "DeepSeek Flash grades, sixth and seventh (measurement, out of scope)" — the model-comparison grades are measurement, out of scope since 2026-10-23.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **Harness install lags the source: the OpenCode runbook lane was one plan behind on LB-59, LB-74 and
  LB-68 (2026-10-20).** PLAN-LB-72 merged two hours before PLAN-LB-59 started and the install still carried
  the PLAN-LB-71 text. — trigger: before emitting any further runbook-lane plan, `/sync-harnesses --target
  opencode` and read the installed lane against `main`. The first run after the sync, PLAN-LB-76, loaded
  exactly PLAN-LB-72's text and re-read it 16 seconds after a server restart; PLAN-LB-45, started three
  days earlier on the machine-local RUNBOOK.md v1, re-read it once and not after four restarts or the
  compaction (landing analysis). PLAN-LB-77 loaded exactly PLAN-LB-72's text (the installed copy's content
  equals `cf28a05db`; its mtime is the sync, 06:39Z) and, like LB-45, did not re-read it after its server
  restart. **Source has moved again (#1802, #1824, #1826): sync before PLAN-LB-78 is emitted.** Retire when
  `/sync-harnesses --target opencode` has run and the installed lane has been read against `main`.
  **2026-10-23 check (PLAN-LB-73 landing): met for this cycle — the installed OpenCode lane
  (`~/.config/opencode/skills/plan-marshall-runbook-lane/SKILL.md`) carries `### executor-skew` and
  `### build-routing`, the two verbs #1843 introduced, so it is at least as new as the merged source. The
  watch stays open rather than retired: the sync itself was not observed, only its effect, and the next
  lane change re-opens the same gap. Trigger narrowed — re-run the content check (not a blind sync) before
  each runbook emit.**
> ↪ Relocated to `settled.md` § "A spec edited in the ledger worktree reaches a run only through a ledger land (fixed by PLAN-LB-102)" — PLAN-LB-102 made the lane read the ledger worktree copy of the spec first.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **Defects shipped in PLAN-LB-59, PLAN-LB-74 and PLAN-LB-76, owned by fix-forward plans (2026-10-20).**
  PLAN-LB-59: the exclusion did not bind the architecture path, the `--module` call was documentation
  only, an extension without the hook admitted every optional, and the tests could not fail for their stated
  reason — PLAN-LB-76 (shipped, #1824, partly delivered). PLAN-LB-74: a status writer that read before
  `record_integrity` still overwrites the integrity block, and `authorize_change` reads and checks outside
  its guard in a fix CodeRabbit never reviewed — PLAN-LB-77 (shipped #1826, all Done-whens met; residue
  below). **PLAN-LB-77's own residue, owned by PLAN-LB-82:** a failed in-guard read makes the carry pop the
  integrity keys (`_status_core.py:229-242`, fail-open); `create --force` inherits the overwritten plan's
  override heads; `authorize_refreeze` takes no snapshot guard; its withdrawal can remove a newer logged
  authorization; the `kept` outcome leaves an authorization with no decision-log line standing; the
  validator still matches id-bearing rows by text where the gate does not; `atomic_write_bytes` has no
  fsync and replaces the file mode; `manage-config/scripts/_cmd_finalize_steps.py:301` still writes the
  whole status document unguarded; and four of the new tests cannot fail for the reason they name.
  **All fixed in source by PLAN-LB-82 (#1864, 2026-10-26, B).** Residue it left: a late success after a successor
  replaced the token inside the stale-guard window still reports `success` (Minor, fail-closed, open CodeRabbit thread);
  `create --force` leaves a pre-existing `work/criteria-snapshot.json` in place.
  **PLAN-LB-76's own residue,
  owned by PLAN-LB-80:** the repository skill veto fails open on every unreadable-configuration path
  (`extension_base.py:783-798`, `_cmd_enrich.py:410-422`); a bundle-qualified exclusion removes another
  bundle's bare skill (`extension_base.py:938`); module qualification still does not bind the architecture
  path (`:1418-1446`) and the `--module` step is still documentation; `enrich_skills_by_profile`,
  `get-module-context`, `resolve-domain-skills` and `get-skills-by-profile` bypass the veto (reported by
  the corroboration, not re-read); and the last commit `b7aefb68e`, which changed `is_excluded`, was never
  self-reviewed or formally reviewed by CodeRabbit. Retire each with its plan.
> ↪ Relocated to `settled.md` § "DeepSeek Flash grades, ninth to thirteenth (measurement, out of scope)" — the model-comparison grades are measurement, out of scope since 2026-10-23.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **Three plans ran at once against one CodeRabbit quota (2026-10-20 to 2026-10-21).** LB-48, LB-49 and LB-81
  were launched together from one emitted block. LB-81's first PR (#1831) got five refusals and no review in 11
  hours until the close-and-reopen produced a review in four minutes; LB-48 got its windows only at 22:15,
  05:17, 06:44 and 08:53. Operator ruling wanted: is parallelism above two plans per CodeRabbit quota worth
  it? A recorded cost: the escalated trigger at 07:36Z broke the 90-minute floor.
> ↪ Relocated to `settled.md` § "Open Defects and Watches closed on 2026-11-19 and 2026-11-20 (PLAN-LB-162, 163, 165, 166, the PLAN-LB-152 minors, the standing-authorization rulings, the test-temp janitor)" — the PLAN-LB-48 datapoint for the same ruling, retired with it.
> ↪ Relocated to `settled.md` § "Open Defects and Watches retired by handle-open on 2026-11-18" — retired on a recorded account; the account is in the Decisions entry of 2026-11-18, now settled beside it.

- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **The self-review sub-agent used the build server, and the server coalesced its results (PLAN-LB-77,
  2026-10-20).** 17 daemon-routed `module-tests` builds from the worktree, two in parallel; one result
  reported a sibling job's count and one whole-bundle run hit the daemon's 483 s bound. The lane text
  forbids the daemon; the operator wants the lane on it. Folded into PLAN-LB-78 D2 as a one-at-a-time rule
  (no new file surface). The coalescing is the sub-agent's own account, not re-read.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **The runbook lane cannot run its build gate in a non-pyproject project (operator datapoint,
  2026-10-20), owned by PLAN-LB-78.** `runbook_lane.py` `_resolve_build` composes
  `run --command-args "{canonical}"` for every build system; the pyproject wrapper maps canonical names, the
  Maven wrapper takes complete Maven arguments, so a Maven consumer run failed with `Unknown lifecycle phase
  "quality-gate"` and asked the operator (correctly, by the lane's own rule). The lane also forbids the
  build server on the stated ground that a worktree has no executor; the operator states every worktree has
  its own `execute-script`, so that ground is wrong. **Operator decision: the lane uses the build server.**
  The run's own resolve output was not read by the orchestrator; the symptom matches the code exactly.
  Retire with PLAN-LB-78.
> ↪ Relocated to `settled.md` § "DeepSeek Flash grades, second to fifth (measurement, out of scope)" — the model-comparison grades are measurement, out of scope since 2026-10-23.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **The merge was enqueued a few minutes after CodeRabbit's announced quota reset without a further
  re-trigger (PLAN-LB-67).** Allowed by the standing authorization as written; watch whether runs
  routinely skip a review that was minutes away.

> ↪ Relocated to `settled.md` § "Open Defects and Watches retired by handle-open on 2026-11-18" — retired on a recorded account; the account is in the Decisions entry of 2026-11-18, now settled beside it.


> ↪ Relocated to `settled.md` § "Open Defects and Watches retired by handle-open on 2026-11-18" — retired on a recorded account; the account is in the Decisions entry of 2026-11-18, now settled beside it.


> ↪ Relocated to `settled.md` § "Watches retired on 2026-10-14" — each trigger was met: the self-review was retired, the Antigravity zero-token watch became an Open Defect, the review-step migration went to PLAN-LB-40, and the three footprint-less plans were deleted and the gate read determinate.

- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **The rate-window recovery PLAN-LB-24 shipped has not been seen working live.** Its own
  pull request recovered only by hand (two escalated commands posted by the main context),
  and PLAN-LB-33's leaf ran the earlier text. — trigger: the next landing whose review met a
  CodeRabbit quota refusal; read whether item 7a waited and re-dispatched without an
  operator step. Retire on one clean recovery.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **Head-dependent finalize steps re-fire in full on every fix commit.** PLAN-LB-22 recorded
  a refusal to declare `verdict_inputs` for the two steps it examined; lessons-housekeeping
  and plugin-doctor fired seven times each with identical results. Lesson
  `2026-10-08-21-003` carries the proposal. — trigger: stage it as a plan if the next two
  landings report the same cost.
  - **Staged on 2026-10-09 as PLAN-LB-32, at high priority, by operator instruction; running
    since the same day.** Retire this Watch when PLAN-LB-32 lands and one later landing
    reports the two steps' re-fires as carried over or skipped.
  - **What PLAN-LB-32 leaves open, on purpose:** the other eight head-dependent steps still
    re-fire in full on every fix commit — among them the pre-push gate and ci-verify, which
    the retired lesson names. After PLAN-LB-32 lands, read the next landing's finalize cost
    by step before deciding whether any of them needs the same treatment. — source: inbox
    message `lessons-routing-005.md`, 2026-10-09.
  - **PLAN-LB-32 landed on 2026-10-10 and this Watch stays open.** The cost it was staged
    against is the dispatch of each re-fire, about 100,000 to 125,000 tokens for
    housekeeping, and nothing it shipped avoids a dispatch: plugin-doctor's skip was refuted,
    and housekeeping's delta rule and its empty-corpus exit both run inside the dispatched
    step. Its own run: 11 and 10 firings. Only a decision the dispatcher can take from a
    script before dispatching saves that cost — for housekeeping, "no active lesson" and
    "nothing a lesson depends on changed"; lesson `2026-10-10-06-002` carries the first. The
    standard rules out a derived verdict surface, so this needs a design decision, not only
    a fix. Retire when a landing reports the two steps' re-fires as not dispatched.
  - **Trigger met on 2026-10-09.** Of the two landings
    since, PLAN-LB-30 had no fix commit and so no re-fire; PLAN-LB-23 had both steps fire
    eight times with identical verdicts ("0 rm, 0 promo, 0 adapt, 64 keep"; plugin-doctor
    clean), at a floor of 1,680,033 tokens, and its decision log reached 710 entries
    because each firing logs one line per retained lesson. That is three landings with the
    cost (PLAN-LB-14 five firings, PLAN-LB-22 seven, PLAN-LB-23 eight). The message adds
    two proposals to the lesson's: a delta prefilter for housekeeping, and one aggregate
    log line per firing. — source: inbox message `lb-23-verify-builds-003.md`.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **The archived-epic tree left `main`** (#1717, `1e556f15d`: archived plans and orchestrator
  records moved to plan-marshall-telemetry). Claims in the live specs that cite a file under
  `.plan/archived-orchestrators/` were corroborated before that move and can no longer be read
  in this repository. — trigger: when a launched plan's outline reports such a claim as
  unreadable, point it at the telemetry repository.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **Harness installs still lag the source after a landing unless the repin is applied.**
  PLAN-LB-29 shipped the report and the repin, but the repin is off by default
  (`registry-repin` is `disabled` on the machines seen so far), so finalize reports
  `behind` and a session keeps running the older skill text until someone runs
  `sync.py --repin` and restarts. PLAN-LB-23's orchestrator followed a stale cached
  workflow document for exactly this reason. — trigger: before trusting a skill's
  behaviour right after a landing, read the sync's `registry_parity` block; retire when
  the operator has decided the setting for each machine.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **`plan-pr-078-review-bot-fleet-opt-in` is still listed as in progress at finalize** with a
  dead worktree pointer and its archive step never run; four consumer checkouts are still on
  its merged branch. — trigger: clean up by hand or when the worktree-pointer fix
  (`backlog.md` § 1.14) is promoted.
> ↪ Relocated to `settled.md` § "Open Defects and Watches retired by handle-open on 2026-11-18" — retired on a recorded account; the account is in the Decisions entry of 2026-11-18, now settled beside it.

- **Its merge-head half is DECIDED by the operator on 2026-11-18 (handle-open, see the `## Decisions` entry of that date); its first main-checkout trigger (a guard revision enforces worktree scope for the write-tool class) is met by R7, so the guard-present mechanism is retired on 2026-11-18 and only the guard-less-harness remainder stays open. Original entry: On a harness with no guard, the lane's main-checkout and merge-head rules are unenforced.**
  **Recurrence 1 (2026-10-23, this repository, guard PRESENT):** PLAN-LB-43 and PLAN-LB-92 each left an untracked
  test file in the main checkout (see the Queue annotation naming both files). The mechanism is not a missing guard but
  the guard's SCOPE: `.opencode/plugin/guard.js` inspects `edit` / `write` / `patch` / `apply_patch` only for **R3** — a
  write targeting `.plan/execute-script.py` — and returns immediately for every other write target (guard.js L1729-1737).
  Every other R-rule is keyed on a `shell` command string. So "every repository edit inside the worktree" is enforced for
  the shell class and NOT for the write-tool class, on a harness that otherwise reports `guard: present`. A plan can
  therefore dirty the main checkout with a Write/Edit call and see no refusal, and the lane's start-only main-checkout
  check (L255) will not catch it at the end. Not staged: the focus rule takes high and blocking only, and the damage here
  is two stray untracked files. — trigger: retire when a guard revision enforces worktree scope for the write-tool class,
  or when a landing reports a main-checkout write refused.
  The same consumer epic reports (plan-reported, confirmed in its own landing text) a run that
  edited six files in the main checkout before creating its worktree and corrected them by hand
  (`guard: none on this harness`), a merge of `origin/main` after the last review that the
  operator accepted as "Merge with the gap", and a build rewrite appearing after the enqueue that
  was carried as a separate PR. Checked here: the lane already inspects the worktree with
  `git -C {worktree} status --porcelain` before `git worktree remove` (`runbook-lane/SKILL.md`
  L466-469), so the sender's open question about a step that looks for post-merge files is
  answered; the main checkout is checked clean only at the START (L255), and the sender found it
  clean at the end because the run had corrected it, so an end-of-run main-checkout check would
  not have caught this instance and is not staged. The edit-before-worktree class is the one
  PLAN-LB-65/68/79 enforce through the guard, which this harness does not run; the merge-head
  class is the open ruling on whether a merge-without-reviewer selection covers later heads
  (LB-77, LB-48, now this). — trigger: retire the first half when a consumer landing on a
  guard-less harness reports no main-checkout edit across three runs; the second when the
  operator rules. — source: inbox message `pm-mcp-core-m2-m4-003.md`.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **A runbook-lane run's rule-check self-report undercounts against its transcript, and the guard
  covers only the mutation class (PLAN-LB-78 landing, 2026-10-22).** The landing reported two guard
  refusals and "no other rule was bent"; `guard.log` shows three, and the session store shows 22
  read-class shell file operations in the main session (`cat`, `find`, `grep`, `ls`, `tail`, `head`,
  `wc`), reads outside the repository, a `git worktree remove --force`, two backgrounded builds, three
  sub-agent rounds that read `.plan/work/change-ledger.jsonl`, and an operator `continue` plus model
  switch under "Free-text operator messages: none". R2 refuses mutation only, so the read class is a
  lane-rule break the guard does not see: it is reported by the run or not at all. One instance. —
  trigger: a second landing whose rule check is contradicted by its transcript makes it an Open Defect
  with its own deliverable (a rule-check count taken from the transcript, not from `guard.log`); PLAN-LB-73
  D4 already makes the lane's §8 state what the count covers. Retire when two consecutive runbook landings'
  self-reports match their transcripts. **Promoted 2026-10-22:** the trigger fired at the PLAN-LB-79 landing; see
  the Open Defect "A second runbook landing's rule-check self-report is contradicted by its transcript".
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **The main checkout's generated executor has no version stamp, and the `base-clone` it once served is still on
  disk with the only copy of PLAN-LB-79's D4 base evidence (PLAN-LB-78 landing, corrected at the PLAN-LB-79
  landing 2026-10-22).** The PLAN-LB-78 reading (every notation mapped to `.plan/temp/base-clone`, 171 references)
  no longer holds: `.plan/execute-script.py` (mtime 11:12Z on 10-22) has 330 entries, **none** under `base-clone`
  (162 main marketplace, 166 OpenCode deployed bundle, 2 `.claude`), and `MARSHALL_VERSION = ''`, which is why
  `cleanup restart-check` reports `registry_parity: indeterminate`. PLAN-LB-79's landing said "162 under the clone"
  and asked the operator how to delete it on that premise; the 164 it counted are the OpenCode bundle. The agent's
  timeline suggests the clone's test bootstrap wrote the main executor at about 17:54 on 10-21 (a lead, not re-read;
  PLAN-LB-89 D2 verifies it). `.plan/temp/base-clone` still exists and holds `test_guard_documentation_sweep_base_probe.py`,
  untracked and in no commit, which the PR cites as D4's base evidence. Operator action: copy that file out, delete
  the clone, run `/marshall-steward` (the empty version is what it repairs). — trigger: after the regeneration,
  `restart-check` `registry_parity` is `ready`; retire then.
> ↪ Relocated to `settled.md` § "Open Defects and Watches retired by handle-open on 2026-11-18" — retired on a recorded account; the account is in the Decisions entry of 2026-11-18, now settled beside it.

- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **A finalize step bent the hard rule on build commands when its canonical did not resolve (PLAN-LB-49 landing,
  2026-10-22).** The build wrapper resolved `generate-claude` to `pwx generate-claude` (exit -1, `execution_failed`,
  `duration_seconds: 0`, twice); the run then ran `./pw generate --target …` directly for three targets and marked
  `deploy-target` `done`. The run did not stop to report that the canonical was broken. One instance; owned by
  PLAN-LB-87 D4 (staged); trigger: a second finalize step that falls back to a hard-coded command makes it an Open Defect
  with a rule-check line in the landing.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **A code review closed at its round cap by operator override, twice, without a confirming round (PLAN-LB-49
  landing, 2026-10-22).** "Close the review accepting it" (10-21T14:02) and "Close at the fixed head" (`6db568b1`,
  10-21T18:14) were the operator's own selections, so no rule was broken; the plan then carried 14 task self-reports
  that cite compile and quality-gate runs as proof of behaviour criteria (graded `holds: false`, advisory), 8 loop-backs
  and 10 fix tasks of 16. Recorded so a later landing's grade can be read against it; no deliverable. Retire when a
  landing closes its code review with a confirming round.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **Of this drain, `-094` is RULED on 2026-11-18 (handle-open, see the `## Decisions` entry of that date): on demand only, the row in `ext-point-domain-verb.md` is reworded by a documentation change not yet staged. Original entry: Drain of the nine `lessons-routing` messages 087-095 (this session's drain, HEAD `e09cce06c`).** Corroborated by one
  read-only leaf; the orchestrator re-read the points marked "re-read" below. Dispositions:
  - `-087` (phase-5 hand-back commits have no change-ledger row): **staged** as PLAN-LB-153 (WS-01). Re-read:
    `git-workflow.py:1033-1046` records a row only in `6-finalize`. The two row writers and the refusal's remedy are the leaf's reading.
  - `-088` (conflicting baseline drift never rebases): **staged** as PLAN-LB-154 (WS-01). Re-read: `execution-recovery.md:5-51`,
    no reconcile step and a 3-return cap with no identical-probe stop.
  - `-089` (review-gate section parser and landing counts): **discarded**. Item 1 does not reproduce at HEAD: the three CodeRabbit
    labels are in `_NON_FINDING_SECTION_LABELS` (`runbook_lane.py:2149-2167`, fixed by `877a05ac7`, #1971; leaf reading) and
    `-089` named PLAN-LB-129, which is shipped (PR 1947). Item 2: the landing's `review_body_findings_*` come from the same
    parser as `review-gate` for a runbook landing (`runbook_lane.py:2834-2838`, leaf reading); `emit-landing.md:276` already states
    a lifecycle landing is incomplete at those keys until a finalize step records them. That documented gap is not a defect of
    this message. — trigger: if a runbook landing still shows a landing-versus-`review-gate` count difference at a current
    executor, reopen.
  - `-090` (branch-cleanup stall and unguarded skipped step): half one **contradicted** — `branch-cleanup` is an inline
    orchestrator step with a bounded re-issued queue wait (`dispatch-inline-split.md`, `branch-cleanup.md` § `merge_queue_wait_budget_seconds`;
    the first is the leaf's reading, the second re-read), so a dispatched-leaf stall does not describe this tree. Half two
    **staged** as PLAN-LB-157 (WS-01); the absence of an aggregate pre-merge sweep is a HYPOTHESIS in the spec, not re-read.
  - `-091` (recurrence evidence for six owned subjects): **observed**, no new work. New data points only; not re-run here.
    Row 4 (no CI verb reads a `main` run by merge commit; `ci checks status` takes `--pr-number` / `--head` only) and row 5
    (`manage-solution-outline --number`; `review_completeness --participated-bots` pair syntax) are claims of the sender,
    not re-read. Rows 1-3 and 6 name earlier filings by the sender. — trigger: retire when each owner subject ships or the
    operator rules it out.
  - `-092` (subagent-dispatch seam answers `prompt_not_found`): **staged** as PLAN-LB-155 (WS-04). Re-read and reproduced:
    `runtime_base.py:357-380` globs `*/agents/` against `{bundle}/{version}/agents/`; `subagent dispatch --agent
    execution-context-level-3` returns `prompt_not_found` at executor 0.1.2139.
  - `-093` (Maven root aggregator `module-tests` is plain `test`): **staged** as PLAN-LB-156 (WS-02). Re-read:
    `_maven_cmd_discover.py:454-482` and `:1254`. The `test-jar` versus classifier trigger is open (HYPOTHESIS in the spec).
  - `-094` (`marker-detect` has no caller): **observed, awaiting an operator design ruling**. The leaf found no caller in
    `phase-5-execute`, `phase-6-finalize`, `execute-task` or the verify steps, and the declaration at
    `pm-dev-java-cui/.../extension.py:111-114` (leaf reading, not re-read). The deciding fact is whether the intended design
    is automatic invocation by verify/finalize (a gap: a plan) or on-demand use only (reword
    `ext-point-domain-verb.md:110`). — trigger: the operator's ruling; then stage or discard.
  - `-095` (domain-bundle content-gap umbrella, six items): **discarded** under the focus rule (high and blocking only); the
    sender grades each item low. Not re-read here beyond the leaf's reading: `ext-triage-java/SKILL.md:68` has no new-code
    qualifier, and `java-concurrency.md`, `EnumSource` and sibling-path parity are absent. PLAN-LB-113 shipped the earlier
    domain-content batch; these are the residue. — trigger: reopen if the operator wants a second domain-content batch.
> ↪ Relocated to `settled.md` § "Watches closed by PLAN-LB-152 and by the PLAN-LB-158 follow-up chain (relocated 2026-11-18)" — three Watches retired by the PLAN-LB-158 staging (PLAN-LB-158 shipped as #2009), and the decisions and landings for PLAN-LB-154 to PLAN-LB-160, all shipped and analyzed; the `/tmp` Watch that follows stays.

> ↪ Relocated to `settled.md` § "Open Defects and Watches retired by handle-open on 2026-11-18" — retired on a recorded account; the account is in the Decisions entry of 2026-11-18, now settled beside it.

> ↪ Relocated to `settled.md` § "Landing analyses of PLAN-LB-160 and PLAN-LB-161" — a shipped plan whose landing was analyzed; the record is closed.

> ↪ Relocated to `settled.md` § "Landing analyses of PLAN-LB-160 and PLAN-LB-161" — a shipped plan whose landing was analyzed; the record is closed.

- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **Watch — the minors of the PLAN-LB-160 landing (#2012, `b296b47`; one three-layer leaf, re-read 2026-11-18; recorded, not staged).** None fails open on
  an observed input. **Re-read:** `git-workflow.py:1243-1259, 1314-1319` — when `git rev-parse HEAD` fails after a successful `6-finalize` commit the
  row is never attempted and the `--push` error carries no `ledger_recorded`, while the success return carries `false` with neither `ledger_error` nor a
  SHA, against `SKILL.md:205` ("rides on every return made AFTER the commit exists"); `phase-5-execute/SKILL.md:812-819` — the documented file form
  reuses one fixed path per plan, never removes it and says nothing about git's exit status, so a `diff-tree` that fails before opening `--output`
  leaves the previous deliverable's file for `append` to store against the new SHA; `manage-change-ledger/SKILL.md:246` names
  `changed_paths_file_unreadable` as a refusal code where the code is `invalid_input` with that token as a message prefix; the ADR-002 block, `cwd-policy.md:36`
  and the `marketplace_paths.py:16-19` docstring name the main-resident set as six, five and six (a different six). **Tests weaker than claimed:** the
  rename test pins `diff.renames=true` only on its own git call, so on a host with `diff.renames=false` the base also records both paths;
  `test_a_finalize_commit_whose_row_cannot_be_written_reports_it` cannot fail against the base, which already set both fields (the real pin is the
  push-refusal test); the refuse-both test may pass at the base for the wrong reason (shown only by a run). **Leaf only, not re-read:** the first-parent
  `{sha}^1 {sha}` pattern in `_references_core.py` and `analyze-logs.py`, beside the two sites the lane listed (`branch-cleanup.md:2077`,
  `_footprint_resolver.py:410`), was not read for rename-following; `_marshalld_verifier.py` reads a canonical and was not read against the new `--canonical verify`
  hop; the non-UTF-8 `surrogateescape` path of `--changed-paths-file` is untested. **Not shown by reading:** the lane's test counts, the `verify` results, and
  when git opens an `--output` file. These ride a later plan only if it edits the same files.
- **BACKLOG under the focus rule (operator, 2026-11-18; see the `## Decisions` entry of that date).** **Watch — two signals from the PLAN-LB-161 lane (2026-11-18; recorded, not staged).** (1) CodeRabbit's `unchanged_files_carry_forward` marker is not
  accepted by the `review-gate` finished-review predicate; it cost the lane one operator question (the gate answered `required_review_missing` until a
  `@coderabbitai full review` was posted), and the gate then accepted a qualifying review. The lane reports it; it was not re-read here, and the predicate
  sits in the qualifying-review reader PLAN-LB-147 and PLAN-LB-152 touched. A recurrence is the trigger for a plan. (2) A full `module-tests` run reported
  `passed 34122, failed 0` but exited 1 from a collection-time precondition in
  `test/plan-marshall/plan-marshall/test_target_tree_foundational_skill_freshness.py` (`target 'claude' failed: plugin.json missing for: plan-marshall`);
  the same file passed in the next scoped run and every `verify`. The lane reads it as a parallel target-generation flake in a module it did not touch;
  not reproduced and not read here.
- **Open Defects — from PLAN-LB-172's landing (2026-11-21; reported to the operator; **STAGED as PLAN-LB-174 on the operator's word of 2026-11-21 and SHIPPED as PR #2042 (merge `6a2dbf90b`, analyzed 2026-11-21): every item below is fixed on `main` except the ones the block "from PLAN-LB-174's landing" below re-opens; the items stay here as the record**). The Watch that held PR #2036 open is retired: it merged as `78951e23c`.** Three majors, all in code the plan shipped (see `landings/PLAN-LB-172.md` § Layer 3):
  - **Major — a post-run routed log fault renders as `build_failed`** (D10). `_build_execute_factory.py:826-840` keeps the child's exit code for a daemon-reported launch fault, while `_build_shared.py:791` routes to the launch-fault leg only for `exit_code == -1`, so a fault after the child ran (log removed or unwritable while it ran, `_marshalld_supervisor.py:688-706`) reads as a red build with a synthetic "see full log" row. The D10 Done-when "a `log_file_failed` result reaches the caller with its reason" is tested only with `-1`. (Re-read: both ends and the supervisor; the fall-through at `_build_shared.py:1119` is leaf-only.)
  - **Major — the Sonar carry-forward binding is optional for the caller** (D2; the declined "caller-asserted provenance" item). `runbook_lane.py:2554` reads `--count-status-reason` with a `None` default and the refusal needs it, so a lane that drops the reason and the marking still gets a plain `merge_allowed` and a current-head figure. This orchestrator's spec allowed the mechanism. Sonar is not enabled here; the defect is in the lane text projects with Sonar consume. (Re-read at the gate; `sonar.py:1296` leaf-only.)
  - **Major — a fence-only review section reads zero findings** (D1). `_body_findings` masks fences first (`runbook_lane.py:4176`) and `_count_section_findings` returns 0 for an empty span (`:3715`), so a section with no declared count and only a suggested-diff fence under-counts to zero and the gate can answer `all_handled`; constructed trigger. (Both ends re-read; `_mask_fenced_code` itself leaf-only.)
  - **Minor, re-read:** `_manifest_rules.py:102` reads a present but malformed `commit_and_push` as `True` (the docstring says so, the push-only floor is then skipped); `runbook_lane.py:1349` reports a workflow-discovery problem only when EVERY workflow is a symlink, so one regular plus one symlinked opt-in reads as "no CI rule" and reaches the architecture fallback (adjacent to the unstaged delegating-consumer case); `test_analyze_false_claim_contract.py:216` swallows every exception so its shell-out control can pass vacuously.
  - **Minor, leaf reading, not re-read:** the fallback sentence "not built" when the marking arrives without the reason (`runbook_lane.py:2333`); two stale docstrings (`:1421-1425`, `:1453-1457`) and a stale module verb list (`:20-26`); the cap check after materialising each heading (`:4109`); the post-merge re-read rule stated three times differently (`landing-payload-spec.md:117-137`, `analyze.md:155`, `landing-analysis.md:104`); `_cmd_orchestrator.py:343` against `SKILL.md:1165` and `api-reference.md:218`; `O_NOFOLLOW` on the leaf only (`_marshalld_supervisor.py:496`, the declined descriptor-chain walk); `marshalld.py:844` hard-codes `.plan`; SHA equality is a hex-prefix compare (`sonar.py:1000`, `runbook_lane.py:2217`); the parity guard's key heuristic (`test_apply_changes_command_parity.py:143`); a hidden flag alias that leaves two spellings (`runbook_lane.py:5021-5032`); an unmocked `gh api` in a fixture (`test_analyze_false_claim_contract.py:385`); a duplicated comment (`manage-execution-manifest.py:3829-3840`); literal timestamps in a template example (`landing-analysis.md:111`).
  - **Record fidelity, operator's call:** the PR #2036 body and the squash message say D6 to D10 are not shipped; they are. Not amended here (outward-facing).
  - **Spec defects of this orchestrator's own authoring:** D2(a) allowed an optional-input mechanism; D10's Expected Surface named `_build_result.py` and `_build_server_protocol.py` where the fold site is `_build_execute_factory.py` and the `build_server.py` passthrough. PLAN-LB-173 copies that declaration and is not emitted.
  - **Unverified lead, SETTLED by PLAN-LB-174:** PR #2036's body names `tools-integration-ci/SKILL.md` as the single home of the shared-slot rule; the lane read it and the rule is there (`:222-241`, `--slug`/`--slot` under the `NO_PLAN` sentinel, `shared_body_slot_refused`), the leaf confirmed. The hypothesis was refuted; no document changed.
- **Open Defects — from PLAN-LB-174's landing (2026-11-21; PR #2042, merge `6a2dbf90b`; one read-only leaf, points re-read by the orchestrator; reported to the operator, NOT staged — only on the operator's word).** All six deliverables shipped and the three majors of the 172 landing are closed on `main` (the leaf judged every main fix present and its test discriminating); the leaf then found what is left beside them. The first two are the same fail-open class D4 set out to close.
  - **Major (narrow reach), re-read — a symlinked workflow DIRECTORY is followed.** `_iter_workflow_files` and `_workflow_discovery_problem` test `is_symlink` on the directory's entries only (`runbook_lane.py:1322-1334`, `:1357-1364`); a tracked link `.github/workflows -> elsewhere` (or `.github`) is followed and its files are read as this checkout's CI rule, even from outside the checkout. Trigger: a tracked directory link carrying `skip-on-docs-only: true` and a broad `paths-ignore`; effect: a docs-only verdict from bytes the graded tree never held. D4's Done-when (one regular file beside a symlinked file) is met; this is the adjacent shape.
  - **Major (narrow reach, pre-existing), re-read — an unreadable workflows directory reads as "no workflow".** Both functions catch `OSError` and return `[]` / `None` (`runbook_lane.py:1323-1326`, `:1358-1361`), so `PermissionError` is not told from `FileNotFoundError`; the decision then reaches the architecture fallback. Trigger: a `.github/workflows` directory the process cannot list.
  - **Minor, re-read — the inline status-line supplement is built before the combined cap check** (`runbook_lane.py:4386-4396`): up to twice the cap of rows is minted and the counters advanced before the stop, against the PR body's "a stop leaves the numbering counters untouched" (true for the heading path only).
  - **Hardening candidate, NOT a defect of 174 (the leaf's major, downgraded on the re-read):** `_count_section_findings` returns the declared count first (`runbook_lane.py:3829-3830`), by its own docstring, so a section declaring `(0)` over a fence reads 0. The reviewer's own count is the trusted statement; the shape predates the merge and D3's literal clause (no declared count) is met.
  - **Record fidelity, re-read:** the lane's landing message says the PR body names five out-of-surface files including `phase-4-plan/SKILL.md` with its reason; the PR body names four and not that one, and the message gives no reason. The edit is a behaviour change, not a wording fix: callers must ALWAYS forward `--commit-and-push`, and "a refused `compose` ends the step". Its claims hold (the leaf: defaults merged before the read, `compose` refused a non-boolean value before the merge too) but D5's Done-when covers reconcile only, so this is a drive-by that breaches the plan's own surface rule. The same file contradicts itself: the compose block still shows the flag as optional (`phase-4-plan/SKILL.md:767`) beside "ALWAYS" at `:752`.
  - **Minor, leaf reading, not re-read:** `compose` still treats an omitted flag as `true` and `manage-config get` crashes on a non-object `plan` or `phase-5-execute` block (`_cmd_quality_phases.py:562`); `build-execution.md:643-644` exit-code table has no row for a post-run launch fault; the empty-delta reason token is still `carried_forward_unbuilt_delta` (`runbook_lane.py:1888`); `conflicting_revision_spellings` compares raw strings, not `_same_revision` (`:2832`); the landing template restates the answers its own text says it does not (`landing-analysis.md`) and `decision-rules.md:180` restates the forwarding rule; `analyze.md:155` names no verb for the PR read; the constructed property test `test_a_body_declaring_three_never_reads_fewer_than_three_or_stops` was not extended to the fence-only shape (a separate parametrized test covers it); `marshalld.py:801`/`:813` still require `.plan` and `:849-853` re-modes the constant's first component to 0700; `test_a_carried_forward_status_without_its_marking_is_refused` discriminates on the error code only (the discriminating test is `test_a_carried_forward_read_never_answers_confirmed`). **Lane residue:** the `confirmed_*` reason identifiers keep the word for a carried-forward read; two CodeRabbit nitpicks declined with reasons.
  - **Not shown by reading:** the lane's `verify` and test counts, the red-at-base order of each Done-when, the leaf's `READ-ONLY-GUESS` points (queue/retry consumers of a launch-fault result, trees outside `marketplace/bundles` were not swept).

### PLAN-LB-182 landed (#2061, merge `a255f0f89`, `landings/PLAN-LB-182.md`) — the PLAN-LB-176 landing blocker, closed for a single-writer ledger

- **The blocker as it stood (moved here from `epic.md` Open Defects).** The re-stamp exemption of the build-verdict tie failed open: `_cmd_mark_step.py:1033` and `:1079-1080` admitted `done` over a red build and the push gate (`_push_gate.py:109-121`) never reads the verdict. Companions: the override had no operator provenance (`manage-status.py:534-552`), `skipped` bypassed the tie (`:1028`), a row with no tree hash never matched (`:542`), and the docs overclaimed (`manage-status/SKILL.md:452`, `_cmd_mark_step.py:145`). Owner PLAN-LB-182.
- **What shipped.** A re-stamp is admitted only over a green newest row (`build_verdict_restamp_not_success`, `build_verdict_restamp_unreadable`, `build_verdict_newest_row_unhashed`); `--build-verdict-override` needs `--operator-answer` and `--override-label`, compared against a closed label and recorded on the step entry; `skipped` is tied like `done`; the `other_head` diagnostic carries the log file; the strict ledger reader refuses a non-UTF-8 byte, a torn line and a non-object line with a coded error. The item-5f dispatcher arm order was not run (unit-level reproduction at the handler).
- **What stays open.** Three layer-3 majors survive it: the newest row is read over the whole shared ledger (`:618`), rows match on the tree hash alone whatever the arm (`:611`, `:659`), and the provenance proves a typed string (`:727-805`). They are the Open Defect in `epic.md`.

### PLAN-LB-184 landed (#2077, merge `be59e6a75`, `landings/PLAN-LB-184.md`) — the six open MAJOR defects of the 174, 177, 179, 180, 182 and 183 landings, corrected in one plan

- **What shipped.** Eight deliverables, all merged by the merge queue (CodeRabbit reviewed three heads; 19 body findings). D1: `mark-step-done` reads the gate arm's verdict, matching on tree hash and arm, the re-stamp reads this plan's own gate rows only, and `--build-verdict-override` needs the answer recorded by `halt answer`. D2: `merge-authorization grant --covered-finding-ids` and `check --require-covered-finding-ids`, the barrier requires the grant to cover the unanswered foreign ids, the merge record names them. D3: `max_wait_iterations` defaults to 10, the recorded cause follows the loop-back target. D4: `standards/condense-leaf.md` is the Phase A leaf's document. D5: the `archive-plan` and ledger minors (dry-run charter, rollback reports, the queue guard inside `mutate_row`, the retry guard, the restore report). D6: a bot-only red run reads green (`bot_only_red`), an unlisted merge state is refused. D7: a symlinked or unlistable `.github/workflows` answers `undecidable`. D8: the stale `SKILL.md` sentence corrected, and the no-literal-opt-in delegation shape reproduced and fixed.
- **What stays open.** Two layer-3 majors beside D1 (module scope is not part of the gate-arm match; the recorded override answer is not bound to the refusal, tree or time it answered) and a set of minors; they are the Open Defect "PLAN-LB-184 landing" in `epic.md`. Not part of this plan and still open: the three wait-call documents without a Bash-timeout statement, the `merge_lock.py`, `_github_pr.py` and `_cmd_loop_back.py` minors of the 179 landing, the GitLab-only items 2 and 3 of the 177 landing, and the Sonar `undecidable` defect (Sonar is not enabled).
- **The six entries, moved here verbatim from `epic.md` Open Defects.**
  - **OPEN, MAJOR (layer 3, per the leaf) — PLAN-LB-183 landing (#2064, `landings/PLAN-LB-183.md`): `condense` dispatches its Phase A leaf with the verb document as the leaf's document.** **DECIDED 2026-11-30 (operator): folded into PLAN-LB-184, to be staged; see `## Decisions`.** `condense.md:42` resolves the dispatch with `--workflow plan-marshall:plan-orchestrator/workflow/condense.md`; under the convention PLAN-LB-183 deliverable 7 introduces (`--workflow` names the document the leaf loads), that hands a read-only leaf the document with `git mv epic.md`, the `epic.md` write, `archive-plan --sweep --apply`, `compact` and the `manage-status` writes: the defect D7 removes from `handle-open`, re-created in the same PR, and no test pins it. The S1 instruction rides the prompt, so whether a leaf follows a write step is not shown by reading. `condense` has not run on a live epic yet. Reported to the operator; a correction (a leaf document for the section classification with its frontmatter and return contract, the dispatch pointed at it, a test beside `TestHandleOpenLeafSplit`) only on the operator's word, as one plan on the `plan-orchestrator` module that also takes the minors. Companion layer-3 minors, none fails open on an observed input: `archive-plan --sweep`'s dry run under-reports a charter move the apply makes (`orchestrator.py:3226-3242`, `:2892-2893`); a failed spec rollback is reported as "the spec was returned" (`:2874-2883`); the rollback after a row-move conflict is outside any `try` and unchecked (`:2885-2888`); a `--set-row` or `--transition` racing `archive-plan` can resurrect a live row beside its archived copy (`_orchestrator_ledger.py:760-777`, the queue-level and per-row guards do not exclude each other); a repeat per-plan call bypasses the unreadable-row guard on the charter move (`:3201`, `:3344`, lead); `--restore` can error out half-way with no report (`:2954-3052`, lead); the generation-marker and `truncate history.md` recovery in `condense.md:115-134` contradict "no cited line moves" and append-only; `orchestration-model.md:565` still says relocation needs operator confirmation beside the no-gate bullet at `:550`; the refusal lists in `SKILL.md` and the four workflows omit `ambiguous_spec`, `archive_unlistable`, `move_failed`, `row_unreadable`, `already_live`; `handle-open-leaf.md` lacks the `implements:` frontmatter and return contract of a dispatch target; the D8 fail-first evidence is a 3-test probe only (`mutation-after`); the `git mv` arm is never exercised by a test (the fixture tree is not a git checkout) and the land snapshot body after a large sweep is unbounded.
  - **OPEN, MAJOR (layer 3) — PLAN-LB-180 landing (#2067, `landings/PLAN-LB-180.md`): a merge authorization is not bound to the foreign finding ids it covers.** **DECIDED 2026-11-30 (operator): folded into PLAN-LB-184, to be staged; see `## Decisions`.** The barrier reads an authorization by plan, head and gap class only (`pre_merge_gate.py:1658-1674`, admitted at `:1754-1758`), so any admissible `review-barrier-gap` grant at the head admits a merge over unanswered findings of a replaced PR that the operator never saw; the refusal text and `automatic-review/SKILL.md:1106-1109` say the grant "names the ids it covers" and no code enforces it. The merge record lists the ids, so it is auditable, not silent. The lane declined CodeRabbit `inline-3` for this reason and recorded it as residue. Same surface as the PLAN-LB-182 provenance defect below (the HEAD-bound authorization record in `manage-status`): one correction plan could bind the ids and the operator's answer together. Reported to the operator; a correction only on the operator's word. Companion minors, riding the next plan on `automatic-review/SKILL.md`: an undeliverable foreign row has no documented exit at the FIND step except the force-done hatch, which Branch 5 does not name (`:1104-1108`); the cited title `§ Branch 5 — The replaced PR's findings are answered on the replaced PR` exists nowhere (`:244`, `:1445`, `:1831-1832`); `:1829` calls the unanswered subset deliverable while `:1105-1108` keeps undeliverable rows in it; the merge record names a foreign pending row by count only (`pre_merge_gate.py:2580-2581`); no test drives a foreign `fixed` row through the respond pass on the replaced PR (`github_pr.py:3661-3681`); and two provider behaviours are not shown by reading (replies and resolves on a closed PR; a fix commit pushed after the close).
  - **OPEN, MAJOR (layer 1) — PLAN-LB-179 landing (#2055, `landings/PLAN-LB-179.md`): D1 does not change the incident it was written for.** **DECIDED 2026-11-30 (operator): folded into PLAN-LB-184, to be staged; the design fork (raise the wait default or take participation waits out of the loop-back budget) is answered at spec time; see `## Decisions`.** At the parent the unified triage's fix rounds already ran under the fixed source `wait-region-unified-triage`, and `automatic-review` recorded only waits (`phase-6-finalize/SKILL.md:2039`, `automatic-review/SKILL.md:1569-1571`), so waits never starved fix rounds. Now every `automatic-review` loop-back is `await` and the wait ceiling defaults to 3 (`_config_defaults.py:1264`): four wait loop-backs still refuse round 4 and need an operator grant. What shipped is real (the cause-keyed store, a tunable `max_wait_iterations`, a per-cause prompt and grant, the per-plan cap, the account-scope rule) but the halt is unchanged. Reported to the operator; a correction (raise the wait default, or take participation waits out of the loop-back budget) only on the operator's word. Companion layer-3 minors, none fails open on an observed input: a released legacy rate-window record seeds no plan, so a one-time cap reset (`merge_lock.py:746-763`); a CodeRabbit notice recognised only by the structural fallback defaults to per-PR scope and still closes and reopens (`_github_pr.py:957-959`); two fix-bearing Branch C targets spend the wait budget (`automatic-review/SKILL.md:1571`); admit does not bind a cause to its ceiling (`_cmd_loop_back.py:266`); contradictory Branch 1 prose (`automatic-review/SKILL.md:516-520`, `:591-598`, `:715-722`); `phase-6-finalize/SKILL.md:1630` routes on a reason the envelope does not publish, and `:770` picks a budget key before the cause is recorded. The ones on `automatic-review/SKILL.md` and `github_re_review.py` ride PLAN-LB-180 and 181 when they are staged.
  - **OPEN, MAJOR (layer 3) — PLAN-LB-182 landing (#2061, `landings/PLAN-LB-182.md`): the build-verdict tie still fails open on three paths.** **DECIDED 2026-11-30 (operator): folded into PLAN-LB-184, to be staged; see `## Decisions`.** PLAN-LB-182 closed the PLAN-LB-176 blocker for a single-writer ledger only (the closed account is at the end of `history.md`). (1) The re-stamp reads the newest row of the whole shared ledger (`_cmd_mark_step.py:618`): this plan's red build, then any green row from another plan or an older tree, then an edit, then `mark-step-done --outcome done` is admitted and the push gate passes it (the lane declared a narrower case of this as residue). (2) Rows match on the tree hash alone and the last one decides whatever the arm (`:611`, `:659`): a red quality-gate row followed by a green module-tests row at one tree is admitted (present since PLAN-LB-176; whether the gate runs later arms after a red one is not shown by reading). (3) The override provenance is two command-line strings checked against a closed label and each other (`:727-805`): a leaf that prints the published label passes, because the spec's Outcome ("cannot be supplied by a leaf alone") and D2 ("reuse the existing mechanism") cannot both hold. Reported to the operator; a correction (scope the newest row to the plan's own rows and the arm, and tie the override to a recorded operator answer) only on the operator's word, as one plan on `manage-status` and the change-ledger reader. Companion minors, riding that plan: the strict reader refuses any malformed line in the shared ledger and `_latest_job_id_for_plan` then answers `NOT_FOUND` for good (`_ledger_core.py:179-192`, `build_server.py:455-465`); a seam-only row last refuses a legitimate re-anchor (`:618`); the provenance check runs before the verdict is read (`:1337-1343`); `SKILL.md:467` claims "the same predicate the push freshness gate applies" and `SKILL.md:494` says the record carries no signal where a `kind=change` row names the step (`phase-6-finalize/SKILL.md:1381-1386`); the provenance check is a copy of the merge-authorization one and imports a private name (`:207`); missing controls for a hashless older row and for another plan's green row after this plan's red one; an incomplete refusal list at `phase-6-finalize/SKILL.md:1424`.
  - **OPEN, MAJOR per the leaf — PLAN-LB-177 landing, `ci_verify.py`** (`history.md:2533`). **DECIDED 2026-11-30 (operator): folded into PLAN-LB-184, to be staged; on GitHub only item 4 is in scope; see `## Decisions`.** (1) The merge-state check passes unlisted values (`:541-549`; regraded minor on GitHub). (2) A GitLab job with no stage counts as a workflow row (`:435`). (3) A GitLab `when: manual` job reads as failing (`:496-497`). (4) A red run where every non-passing row is a configured bot returns `needs_triage` with nothing to triage (`:1364-1440`; `ci_complete_precondition.py` still counts bot contexts). Items 2 and 3 are GitLab-only. Reported to the operator; a fix plan only on the operator's word; on GitHub only item 4 matters.
  - **OPEN, MAJOR — PLAN-LB-174 landing (#2042): the symlinked and unreadable workflow-directory shapes** — see Watches, the last entry (`history.md:3617-3624`). **DECIDED 2026-11-30 (operator): folded into PLAN-LB-184, to be staged; see `## Decisions`.**

### PLAN-LB-186 landed (#2082, merge `77b2b6d25`, `landings/PLAN-LB-186.md`) — the two layer-3 majors of the PLAN-LB-184 landing, their re-stamp minor, the stale comment and the two document sentences

- **What shipped.** D1: a gate row's module scope is part of its identity (`_build_row_covers_whole_tree`), a whole-tree row speaks for the whole tree and a scoped row only where the ledger holds no whole-tree gate row at all, and a tree a narrower build observed but a whole-tree gate did not is refused as `build_verdict_no_whole_tree_gate_row`. D2: the re-anchor reads this plan's own observations of every arm after its newest whole-tree gate row; the pin that ignored a newer red narrower arm was settled as not deliberate and rewritten. D3: the override answer is consumed by the first refusal it admits (`consumed = {refused, worktree_sha}`), and a different code or tree is refused as `build_verdict_override_answer_consumed`; an identical repeat is admitted. The stale comment and the `manage-status/SKILL.md` "no signal" sentence are corrected.
- **The 184 entries this closed (moved here from `epic.md` Open Defects).** (1) Rows matched on tree hash and arm only and module scope was ignored (`_cmd_mark_step.py:526-537`, `:637`, `:664`), so a whole-tree `quality-gate` row red at tree T followed by a module-scoped run green at T admitted `done` or `skipped`. (2) The override was tied to the halt's recorded answer but not to the refusal, tree or time it answered (`:857-935`, `:1560`). Minors: the re-stamp ignored this plan's newer red narrower-arm row (`:670-689`, pinned by a test); the re-stamp refusal list at `phase-6-finalize/SKILL.md:1424` omitted `build_verdict_no_own_gate_row` and `build_verdict_no_gate_arm`; a stale comment at `_cmd_mark_step.py:1460`.
- **What stays open.** One layer-3 major (the degraded reader lets one bundle's green stand for another bundle's red), minors on the same function family and layer-2 findings: the Open Defect "PLAN-LB-186 landing" in `epic.md`. The trust-model residual of the 184 landing is unchanged and stays in the 184 entry.

## Settled backlog records relocated from epic.md Open Defects

- **BACKLOG — Done-whens unmeetable by construction** (PLAN-LB-72, PLAN-LB-92 landings; `history.md:2637-2645`): "fails at {sha}" on preservation clauses; D2 assumed an observable that an earlier pipeline leg makes unreachable. The authoring rule is folded into PLAN-LB-69 D4; no new entry. Orchestrator-side. The Done-when lint (`corpus lint-done-whens`) reports the one remaining case, in PLAN-LB-119 (shipped), as declined.
- **BACKLOG record — undisclosed rule breaks of the PLAN-LB-72 run** (`history.md:2650-2656`): a git config dump, an unrecorded unknown verb, a third tail, argparse rejections, sub-agent shell attempts, a read outside the repository, no base re-fetch. The guard does not cover read-side probes; none was logged. Nothing owed beyond the record.

## PLAN-LB-187 landed (#2086, merge `9f4bd919d`, `landings/PLAN-LB-187.md`) — the layer-3 major of the PLAN-LB-186 landing, its minors and layer-2 findings

- **What shipped.** D1: the degraded reader (a ledger with no whole-tree gate row) reads the newest row of each arm and scope at the tree and requires every one to be a readable success; a row whose scope cannot be read blocks. D2: an unresolved tree is never the same tree in the override-consumption binding, and the unresolved-tree replay requires the whole completion unchanged (`_completion_is_unchanged`). D3: one predicate (`_unsuperseded_indexes`, `_unsuperseded_failure`) decides which rows count at first completion and at the re-stamp: a readable row is superseded only by a later row of the same arm and scope, an unreadable row by any later row, and every row not superseded must be a readable success; module tokens are a sorted set in the row identity. D4: the phase-6 re-stamp refusal list names `build_gate_set_unreadable` and a test pins the list against the error-code table; the fresh-answer test drives `halt answer`. D5: the rule is stated once in `manage-status/SKILL.md`.
- **The entry this closed, moved here verbatim from `epic.md` Open Defects.**
  - **OPEN, MAJOR (layer 3) — PLAN-LB-186 landing (#2082, merge `77b2b6d25`, `landings/PLAN-LB-186.md`): the degraded reader of the build-verdict tie lets one bundle's green stand for another bundle's red.** Re-read at the cited lines. (1) Where the ledger holds no whole-tree gate row anywhere, `_is_gate_evidence` admits every scoped gate row, `matching[-1]` decides and the newest tree row is that same green, so rows `quality-gate bundle-a` error then `quality-gate bundle-b` success at one tree admit `done` or `skipped` (`_cmd_mark_step.py:779`, `:914`, `:970-974`, `:993-1023`; `manage-status/SKILL.md:475` says "the newest one at the tree decides", where the spec's options were the same scope only, or none). The pre-push loop stops at its first red, so the trigger needs an out-of-order or partial rerun at one tree; every state the tie refused before still refuses. Minors on the same function family: an unresolvable tree is stamped `None` into the consumption mark and a later override on the same code compares `None == None` as the same tree, so one answer admits completions at any later tree while the tree stays unresolvable (`:1210`, `:1234`; ADR-019); the ordinary reader inspects only the newest tree row, so a scoped red between a whole-tree green and a newer narrower green is hidden (`:970-973`; present at base); the re-stamp refuses over an own row a later green of the same arm superseded, which first completion admits (`:870-877`; fails closed). Layer 2, re-read: the re-stamp refusal list omits `build_gate_set_unreadable` (`phase-6-finalize/SKILL.md:1424-1441`); the claim that every waivable refusal carries its tree is not borne out where the tree is `None` (`:703`, `:716`, `:736`, `:1810`; `SKILL.md:477`); the comment at `:885-888` calls an unreadable-arm success a state first completion refuses, and it admits it (`:599-611`, `:970-974`); the fresh-answer test writes its answer through the fixture, so `halt answer` is never run (`_mark_step_done_fixtures.py:96-125`, `test_mark_step_done_build_verdict.py:412-436`); `:820-821` narrates the old behaviour. Not re-read: three missing tests (same tree with another code, an identical replay over an existing consumption, two scoped bundles in the degraded shape). Not shown by reading: whether `metadata.halts` is a protected key of `write_status`, which decides how far the unchanged-replay write reaches (`:1964-1965`). **DECIDED 2026-12-01 (operator, "cleanup, gather a cleanup plan for the open issues, stage it and land"): staged as PLAN-LB-187, five deliverables on `_cmd_mark_step.py`, its tests and the documents; see `## Decisions`.** The trust-model residual and the lane's concurrent-status-write residual stay as they were and are in no plan.
- **What stays open.** Two layer-3 majors (an unreadable red row is superseded by any later row; the degraded re-stamp reads only the newest scoped gate row) and seven minors on the same function family, with layer-2 test findings: the Open Defect "PLAN-LB-187 landing" in `epic.md`. The trust-model residual and the concurrent status write are unchanged and stay in the 184 entry.

## PLAN-LB-188 landed (#2087, merge `3a78f5c21`, `landings/PLAN-LB-188.md`) — the layer-3 major of the PLAN-LB-185 landing, its parser and error-path minors, the tests that could not fail and the documents

- **What shipped.** D1: an entry the detector cannot classify is reported `unclassified` with an `unclassified_reason` (`no_row`, `status_unknown`, `archive_unlisted`, `carrier_ambiguous`, `carrier_unreadable`, `keep_marker_unreadable`, `keep_marker_contradictory`) and counted in `relocation_unclassified_count`; `keep_reason` is empty unless the disposition is `kept`. D2: `-`, `*`, `+` and ordered items open entries; a column-0 `>` line opens its own origin; the pointer and the keep marker match only on a line of their own. D3: an `OSError` on `epic.md` names its class; `resume-summary` reads the size knob only for a live epic; the restore-side rollback of `archive-plan` is inside a `try`; the carrier-mention rule is recorded in `cleanup.md`. D4: the mixed-entry tests read through `compact`, the knob tests use a fixture checkout, the pointer-versus-marker test is renamed. D5: the knob row in both configuration tables, both archive fields in `analyze.md`'s Output, the history sentence removed, one answer on operator confirmation and the torn-generation exception in `orchestration-model.md`.
- **The entry this closed, moved here verbatim from `epic.md` Open Defects.**
  - **OPEN, MAJOR (layer 3) — PLAN-LB-185 landing (#2081, merge `04d820afb`, `landings/PLAN-LB-185.md`): the relocation detector drops an entry it cannot classify without saying so.** Re-read at the cited lines. (1) `_relocation_candidates` skips an entry whose plan ids are neither all terminal nor carried by a live plan, so an id with no row (another epic's id, a typo), a row in neither status set, or an ambiguous or unreadable carrier spec leaves the entry counted as examined and never reported `unclassified` (`orchestrator.py:8496-8501`, `:8455-8461`); the spec's own standing constraint (ADR-019) says an unclassifiable entry is reported, never silently out. It fails toward under-reporting, so the flag stays advisory-safe. Minors on the same file: `keep_reason` is non-empty on a `relocated` or `unclassified` row where `cleanup.md:329` says it is empty unless `kept` (`:8510`); a keep marker at column 0 after a blank line is dropped (`:8365-8375`); `*`, `+` and ordered lists open no entry (`:8286`); a pointer or a keep marker quoted in prose reads as the real one (`:8425`, `:8274`; this very entry read `unclassified` until its example was reworded); an `OSError` is reported as "could not be read as UTF-8" (`:8612-8615`); `resume-summary` reads the config before its phase check, so a closed epic pays the subprocess too (`:2444-2448`; the 120 s timeout at `:5318-5320` is a lead, not re-read); mentioning a plan id counts as carrying it (`:8445-8463`, info). Layer 2, re-read: three of the four D4 tests assert on files their own helper wrote and cannot fail against the source (`test_orchestrator_mixed_entry_split.py:202-234`; the split is an inline act with no code, only `:236` and `:250` run the detector); the knob smoke test reads this checkout's `marshal.json` through the real executor (`test_orchestrator_epic_md_size_flag.py:195-205`); the knob is absent from the Orchestrator paths table (`marshal-json-reference.md:155-162`) and from `doc/user/configuration.adoc:71-79`; `analyze.md`'s Output omits `relocation_archive_state` and `relocation_archive_unreadable_count` (`:376-383`); `cleanup.md:187` records history ("the report that motivated this stage"), against the documentation standard. **DECIDED 2026-12-01 (operator, "cleanup, gather a cleanup plan for the open issues, stage it and land"): staged as PLAN-LB-188, five deliverables on `orchestrator.py`, its tests and the documents, with the 184 minors on the same files; see `## Decisions`.** Not part of this defect: the 78 unmarked candidates the detector reports on this epic (`epic.md` is 87,390 bytes against the 80000 knob) are a `cleanup` pass for the operator to call, mostly `open_item` markers, not relocations.
  - **The two PLAN-LB-184 minors that rode this plan, moved here from the 184 Open Defect:** the restore-side conflict rollback is outside any `try` (`orchestrator.py:3082`), and `orchestration-model.md:565` still says relocation needs operator confirmation beside `:155`, with `:154-155` stating append-only without `condense.md`'s torn-generation exception. Both hypotheses were confirmed at outline and corrected.
- **What stays open.** Two layer-3 majors (every line of a multi-line column-0 blockquote opens its own entry; an id another repository owns reads `no_row` and neither a pointer nor a marker clears it) and six minors, with layer-2 test findings: the Open Defect "PLAN-LB-188 landing" in `epic.md`.
<!-- condense-generation: 1 -->
# Epic: Live Blockers

slug: live-blockers

> Hand-written narrative for one epic under `.plan/orchestrator/live-blockers/`. The layout and
> authority contract live in the central standard — see
> `persona-plan-orchestrator/standards/orchestration-model.md`. The ledger JSON files
> (`status.json`, the `queue/{PLAN-ID}.json` rows) and `resume_anchor.md` are the machine
> authority; any statement here that conflicts with them is stale prose.
>
> START HERE and the Ordered Queue are not in this file. They live in the generated,
> git-tracked `queue-view.md` next to it. `queue-view.md` is never hand-edited. A merge conflict in it is
> never merged by hand: merge the source files, run
> `python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator regenerate-view --slug live-blockers`
> on the merged tree, and `git add` the result.
>
> **This file is forward-facing.** It carries only what is live: the plans that are running or staged,
> the decisions that still bind, and the defects and watches that are still open. Everything else —
> the shipped, superseded and retired plans' annotations, the historic decision records, the closed
> defects and watches — is in `history.md` (this file as it stood on 2026-11-29, verbatim). A citation
> `history.md:START-END` names the line range of the original text. `settled.md` keeps the narrative
> relocated earlier by the compaction stage; `backlog.md` keeps the medium and low clusters that are
> staged by no plan. A new entry goes into the section below, in this file; a closed one is moved to
> the end of `history.md`, never deleted.

## Vision

plan-marshall's workflow machinery is being rewritten as plan-marshall-mcp, and until that ships
plan-marshall stays in daily production use. This epic holds the work that cannot wait for the
rewrite: defects that make a normal plan run fail, mislead or need an operator override today,
and high-priority work on things the rewrite does not replace — harness sync, organisation CI,
the review bots and their rollout. It is too large for one plan because the 21 fixes sit on
different surfaces and most are independently shippable. The epic is done when a plan can run
from init to merge in this repository and in a consumer repository without a manual override,
and the review gate can be trusted to mean what it says.

The epic was cut on 2026-10-07 from a sweep of the nine epics active at the time and the lessons
store. Eight of those epics were closed and archived in the same act; `lessons-routing` stays
active. Design input for the rewrite is not carried here: it lives in plan-marshall-mcp's
requirements, specification and implementation-watch documents.

## Queue annotations

The live rows and their state are in `queue-view.md`. Plans 1 to 188 are shipped, superseded or
retired; PLAN-LB-189 and PLAN-LB-190 are staged (below); their annotations are at `history.md:34-1741` and `settled.md`, their row files in `queue/archive/`,
their specs in `plans/archive/` and the charters of workstreams with no live row in `workstreams/archive/`.
An archived id or slug stays taken (`archive-plan` and the ledger readers refuse to reuse it), and a spec
there cannot be run by the lane. Each landing ends with `orchestrator archive-plan --plan-id PLAN-NN` (a
`--dry-run` first); `--sweep` catches stragglers and `--restore` puts a pair back. This zone keeps only
notes the view cannot derive, for rows still live and for owed work.

- **Owed to the operator, in every project unless noted.** `/apply-changes` (the registry pins 0.1.2189, the executor is 0.1.2183; `--build-verdict-override` is a new flag and now needs the answer recorded by `halt answer` beside `--operator-answer` and `--override-label`, the strict ledger reader of `manage-change-ledger` changed, `max_wait_iterations` defaults to 10, and PLAN-LB-184 changed `manage-status`, `phase-6-finalize`, `runbook-lane` and the `condense` leaf; PLAN-LB-185 changed `plan-orchestrator` (`compact`, `cleanup`, `resume-summary`, `analyze`, `orchestrate`) and added the knob `orchestrator.epic_md_warn_bytes`, default 80000, which `sync-defaults` back-fills; PLAN-LB-186 changed `manage-status` (`mark-step-done` now matches a gate row on its module scope, reads this plan's newest observation across arms on a re-stamp, and spends a recorded override answer on the first refusal it admits: a second, different refusal needs `halt answer` again) and the `phase-6-finalize` documents; PLAN-LB-187 changed `manage-status` again (`mark-step-done` reads each scope's newest row in a ledger with no whole-tree gate row, treats an unresolved tree as never the same tree, and applies one supersession rule at first completion and at the re-stamp) and the `phase-6-finalize` documents; PLAN-LB-188 changed `plan-orchestrator` again (`compact` reports `unclassified_reason` and reads every list marker, `resume-summary` reads the size knob only for a live epic, `archive-plan --restore` reports a raising rollback) and `extension-api`, `manage-config` and `persona-plan-orchestrator` documents); harness sync; executor regeneration (`trigger-bot` and `check` gained `--pr-number`, the PLAN-LB-146 template and the lock-verb flags changed it, a stale executor refuses `--detach`); daemon reconcile (PLAN-LB-108, 115, 121). Reading `settled.md` or `history.md` for these is not needed.
- **PLAN-LB-189** (WS-05, `lane=runbook`, staged): the two layer-3 majors of the PLAN-LB-187 landing in `_cmd_mark_step.py` plus its minors, test gaps and documents; its surface is `manage-status`, `phase-6-finalize` and `test/plan-marshall/manage-status/`, disjoint from PLAN-LB-190, so the two run together. Deliverable 1 depends on the operator override clearing a tree an unreadable row leaves unwritable; if the outline refutes that, the plan reports to the operator before scoping. A spec edit still needs a ledger land before an emit (PLAN-LB-90).
- **PLAN-LB-190** (WS-03, `lane=runbook`, staged): the two layer-3 majors of the PLAN-LB-188 landing in `orchestrator.py` plus its minors, test gaps and documents. Shares paths with the staged, not running `lessons-routing` specs PLAN-LR-08 and PLAN-LR-09 (`corpus cross-check` reports no in-flight overlap); emit it only while neither is running. After it lands, mark the Sonar entry with a keep marker so the detector reads zero unclassified entries.
- **PLAN-LB-47 D5** is unwired (squash-message and trailer wiring); kept by operator decision; see Open Defects. Check whether it is still open before staging related work (`history.md:1666-1673`).
- **PLAN-LB-31** shipped without its enrolment deliverables (D6, D7); enrolment, the six-repository observation and the measurement corrections await an operator decision (`history.md:1699-1702`).
- **PLAN-LB-90** shipped, but the emitted command still cannot set `--spec-from-ledger`: a spec edit still needs a ledger land before an emit. Check before editing a staged spec and emitting (`history.md:1312-1318`).
- **Declared-surface rule** (PLAN-LB-111, 113): a plan adding review rules to the java code-review domain must declare `marketplace/targets/cuioss_review_bot/target.py` `MAX_DOMAIN_RULES` and its pinned test constant (113 raised 15 to 25); a spec asking for a rule restated in two homes must say why (`history.md:965-1003`).
- **Spec-authoring rule** (PLAN-LB-138): `Persona:` takes one token and `Skills:` splits on commas, so annotate nothing and write one persona per line; a spec with no `Skills:` line is not refused (`history.md:362-372`).
- **Landing residue still open, per shipped plan** (each one has no staged owner; a fix plan only on the operator's word, then one plan per surface):
  - PLAN-LB-151: `handle-open.md` is both the verb document and the analysis leaf's document, so a leaf following it gets write steps and the wrong return shape (`history.md:67-77`). Shipped as PLAN-LB-183 deliverable 7 (#2064); the same shape re-created for `condense` is corrected by PLAN-LB-184 deliverable 4 (#2077, `standards/condense-leaf.md`).
  - PLAN-LB-136 (`history.md:84-92`), PLAN-LB-135 (`:292-315`; open major, narrow trigger: `opencode_runtime.py:243-244` turns any OSError into "nothing written", `configure_harness.py:134-144` judges the bridge by marker alone), PLAN-LB-143 (`:192-209`), PLAN-LB-140 (`:174-190`), PLAN-LB-144 (`:152-172`; a retired-with-no-successor deliverable has no verdict that both validates and closes it), PLAN-LB-148 (`:93-105`; two snapshots at different moments, CAUTION-shape parser), PLAN-LB-132 (`:107-117`), PLAN-LB-139 (`:119-130`), PLAN-LB-137 (`:132-150`), PLAN-LB-145 (`:317-335`), PLAN-LB-149 (`:211-239`), PLAN-LB-146 (`:241-256`; the `-base` worktree of the lane remains, four untracked copied test files), PLAN-LB-147 (`:270-290`), PLAN-LB-142 (`:396-424`), PLAN-LB-123 (`:644-662`), PLAN-LB-122 (`:663-685`; verify-links probe uses `re.match`, `_cmd_verify_links.py:147`), PLAN-LB-115 (`:724-736`), PLAN-LB-121 (`:737-759`; zero-test guard makes a helper-only Maven module indeterminate, `_maven_execute.py:430-445`), PLAN-LB-108 (`:761-804`): minors on one surface each, recorded in the landing texts cited, and the Watches below.
  - lessons-routing 084, 085, 086 (shipped as PLAN-LB-145 and 146): the runbook lane's direct enqueue (`runbook-lane/SKILL.md` about 915-920) has no mutex or `pre_merge_gate`; out of scope by default; finding 054 (ownership keyed on plan id alone) stays adjacent (`history.md:440-476`).

## Decisions

Decisions that still bind, newest first. The historic stage, emit, landing and reconcile records are at `history.md:1742-2529`. Each entry below keeps its date, rule and anchor; the cited range holds the full text.

- **2026-12-02 — PLAN-LB-187 landing analyzed and shipped; the emit and the launch of 187 and 188 (orchestrator, on the operator's "analyze, land and emit").** PR #2086 merged at `9f4bd919d` (six files, the six declared); `landings/PLAN-LB-187.md`; the row is stamped (`plan_marshall_plan_id` `rb-lb-187-build-verdict-tie-degraded-reader`) and archived. 187 and 188 had been emitted and launched on the operator's word (recorded `launched`, then `running`, on "both are running"). One read-only leaf (level 5, runbook lane on `deepseek-v4.1-flash/high`) read the merge on three layers; the orchestrator re-read the points it records as checked (`_cmd_mark_step.py:592-676`, `:740-1030`, `:1070-1098`, `:1792-1803`, `:2034-2049`) and recorded the rest as leads. The review numbers were re-read at the merged PR (0 unresolved threads, 0 body findings, as stated; the handled count is not re-verified). The landing is `complete: false` on `total_tokens=unknown` alone: no defect (ruling 2026-10-23 item 4). One Open Defect (two layer-3 majors, seven minors, layer-2 test findings), reported to the operator and NOT staged. The lane's "D1 met" is partly refuted: the degraded re-stamp still lets the newest scoped row decide. PLAN-LB-188's landing arrived during the same drain: PR #2087 merged at `3a78f5c21` (14 files; the four beyond the declared surface are explained by deliverables and recorded as drift), `landings/PLAN-LB-188.md`, the row stamped (`plan_marshall_plan_id` `rb-lb-188-relocation-detector-silent-drop`) and archived. A second read-only leaf (level 5) read it; the orchestrator re-read the points it records as checked (`orchestrator.py:3185-3214`, `:8336-8365`, `:8425-8499`, `:8560-8619`, `:8690-8749`; `cleanup.md:198-206`) and the review numbers at the merged PR (0 and 0, as stated). `complete: false` on `total_tokens=unknown` alone: no defect. One Open Defect (two layer-3 majors, six minors), reported to the operator and NOT staged. The closed PLAN-LB-185 entry and the two 184 minors that rode 188 moved to `history.md`. No corpus verdict persisted. With both plans shipped no row of this epic is live: the staged `lessons-routing` specs PLAN-LR-08 and PLAN-LR-09 are that epic's to launch.
- **2026-12-01 — cleanup, two fix plans staged and the ledger landed (orchestrator, on the operator's "cleanup, gather a cleanup plan for the open issues, stage it and land").** Cleanup: the corpus was empty (0 rows, 0 specs), so phases A and C reported nothing to do; phase B marked the 76 relocation candidates `kept` (73 `open_item` and 3 `owed_outside`: the executor regeneration, the lane's base worktree, the empty `MARSHALL_VERSION`) and relocated two settled backlog records to the end of `history.md` under one `##` heading, leaving a pointer each; the detector reads 0 candidates and 0 unclassified, `relocated_pointer_reachable` ok. `epic.md` is still above the 80000 knob (about 100 KB after this pass's own entries) because the entries are open, not because the detector is wrong: the long open entries (the Sonar defect, the 184 and 181 entries) are what `condense` would digest, and that is the operator's call. Staged on the operator's word, one plan per module so they run together: PLAN-LB-187 (`manage-status`, the PLAN-LB-186 findings) and PLAN-LB-188 (`plan-orchestrator`, the PLAN-LB-185 findings with the two 184 minors on its files). Left out on purpose and still open: the trust-model residual and the concurrent status write (no mechanism; the operator decides), the Sonar docs-only-head defect (Sonar is not enabled here, 2026-10-28), the PLAN-LB-181 wait-call documents and the 184 minors on `ci_*`, `runbook_lane.py` and `build_server.py` (other modules, the operator's call), and every `BACKLOG under the focus rule` entry. Two cites of the 184 entry had drifted (`orchestrator.py:3082`, `orchestration-model.md:565`); PLAN-LB-188 carries them as claims to settle at outline. Admission: `lint-done-whens` 0 findings, `corpus surfaces` both declarative, `spec-skills` `emit_allowed: true` for both; `cross-check` finds no overlap between the two and names the staged `lessons-routing` PLAN-LR-08 and PLAN-LR-09 as overlap candidates of 188 (not running).
- **2026-12-01 — PLAN-LB-186 landing analyzed and shipped (orchestrator, on the operator's "analyze, land and emit").** PR #2082 merged at `77b2b6d25`; `landings/PLAN-LB-186.md`; the row is stamped (`plan_marshall_plan_id` `lb-186-build-verdict-tie-residue`) and archived. One read-only leaf (level 5) read the merge on three layers; the orchestrator re-read the points it records as checked (`_cmd_mark_step.py:560-611`, `:690-1033`, `:1180-1235`, `:1428-1439`, `:1780-1820`, `:1955-2005`; `_cmd_halt.py:336-427`; `manage-status/SKILL.md:470-509`; `phase-6-finalize/SKILL.md:1420-1443`; `_mark_step_done_fixtures.py:90-130`; `test_mark_step_done_build_verdict.py:405-436`). The review numbers were re-read at the merged PR: 0 unresolved threads, 0 body findings, as stated; the handled count is not re-verified. The landing is `complete: false` on `total_tokens=unknown` alone: no defect (ruling 2026-10-23 item 4). The 184 entries it closed moved to `history.md:3644-3648`. One new Open Defect (a layer-3 major with minors and layer-2 findings), reported to the operator and NOT staged. The Done-when of D3 ("a second override on the same answer is refused") was met with a stated deviation (an identical repeat is admitted), judged sound for a resolvable tree. No corpus verdict persisted (no layer-1 finding names a staged spec claim; the plan is shipped).
- **2026-12-01 — PLAN-LB-185 landing analyzed and shipped (orchestrator, on the operator's "analyze, land and emit").** PR #2081 merged at `04d820afb`; `landings/PLAN-LB-185.md`; the row is stamped (`plan_marshall_plan_id` `lb-185-epic-md-compaction-detector`) and archived. One read-only leaf (level 5) read the merge on three layers; the orchestrator re-read the points it records as checked (`orchestrator.py:2436-2452`, `:8268-8379`, `:8425-8523`, `:8600-8624`; the D4 and knob tests; `marshal-json-reference.md:148-165`; `configuration.adoc:66-79`; `cleanup.md:183-188`, `:326-330`; `analyze.md:376-383`). The review numbers were re-read at the merged PR (0 unresolved threads, 0 body findings, as stated; the handled count is not re-verified). The landing is `complete: false` on `total_tokens=unknown` alone: no defect (ruling 2026-10-23 item 4). One Open Defect recorded (a layer-3 major with minors, layer-2 test and document findings), reported to the operator and NOT staged. No corpus verdict persisted (no layer-1 finding names a staged spec claim). The detector's first read of this epic: 87,390 bytes, 78 candidates, none marked.
- **2026-12-01 — PLAN-LB-186 staged for the two layer-3 majors of the PLAN-LB-184 landing (orchestrator, on the operator's "stage it").** Three deliverables in the runbook lane, WS-05: module scope in the gate row's identity (L3-1), the re-stamp across arms (L3-3, which may end documentation-only if the test pin is deliberate), and the override answer bound to the refusal it answered (L3-2). Decided: one plan, because all three sit in `_cmd_mark_step.py`; no split (3 deliverables). Left out on purpose and named in the spec: the trust-model residual (needs an operator-versus-agent mechanism the repository lacks; the operator decides if the outline finds one), the minors on other files, and the `orchestration-model.md:565` contradiction. Re-read before staging: `_cmd_mark_step.py:526-537`, `:637`, `:664`, `:670-689`, `:857-968` and `_cmd_halt.py:17-26`. Admission: `corpus spec-skills` `emit_allowed: true`, `lint-done-whens` 0 findings, `corpus cross-check` determinate with no blocking candidate; running alongside PLAN-LB-185 is admissible (no shared file).
- **2026-12-01 — PLAN-LB-184 landing analyzed and shipped (orchestrator).** PR #2077 merged at `be59e6a75`; `landings/PLAN-LB-184.md`; the row is stamped and archived. One read-only leaf (level 5) read the merge on three layers; the orchestrator re-read the layer-3 points it records as checked (`_cmd_mark_step.py:526-537`, `:637`, `:664`, `:670-689`, `:857-935`, `:1560`; `orchestrator.py:3082`; `ci_complete_precondition.py:861-866`; `ci_verify.py:436-454`; `runbook_lane.py:1364-1369`; `orchestration-model.md:155`, `:565`). The review numbers were re-read at the merged PR: 0 unresolved threads, 19 body findings, both as stated; the handled count is not re-verified. The landing is `complete: false` on `total_tokens=unknown` alone, which is no defect (ruling 2026-10-23 item 4); no Open Defect is recorded for it. The six folded Open Defects moved to `history.md:3632-3642` on a positive account (the merge); what is left is one Open Defect (two layer-3 majors on `_cmd_mark_step.py` and minors), reported to the operator and NOT staged: a correction only on the operator's word. No corpus verdict persisted (no layer-1 finding names a staged spec claim). The spec's own D1 Done-when reads red-on-base only as a re-stamp; recorded in the landing, no spec to correct (the plan is shipped).
- **2026-11-30 — PLAN-LB-185 staged from a pasted compaction report; not emitted (orchestrator, on the operator's paste).** The paste (a session that compacted another epic) asked to fix the gaps or stage them as plans. Checked against the installed 0.1.2214 skill files: gap 1 holds (`compact` verifies pointer reachability only; the `cleanup` report names no candidate, kept entry or size; `restart-check` has no such signal), gap 2 holds (`analyze.md` Step 4 item 4 names no trigger), gap 3 is cut off mid-sentence and names an `owner-register.md` that no skill document mentions, gap 4 is absent. Not a defect of this repository's focus (high and blocking only) but the operator pasted it, so it is staged as one plan, in the runbook lane, and sequenced after PLAN-LB-184 (shared files). Decided in the spec: the trigger is a size knob on `status`, `next` and `resume-summary` plus a candidate read at the end of `analyze`; `analyze` relocates nothing. The byte figures are the reporter's and were not re-measured. Follow-up: the operator resends the missing text.

- **2026-11-30 — PLAN-LB-184 staged; the 179 fork is decided: raise `max_wait_iterations` from 3 to 10 (orchestrator, on the operator's word to stage).** The fork was left open for spec time. Raising the default fits the operator's standing quota policy (a quota refusal means wait, 90 minutes per wait, up to 10 waits; 2026-10-09 and 2026-10-23 item 1), which the default of 3 contradicts, and it keeps the wait budget finite; taking participation waits out of the budget would make a stalled bot an unbounded wait. Reversible before launch by editing deliverable 3 of the spec. Also decided: the Sonar `undecidable` defect stays out (Sonar is not enabled here) and the three wait-call documents without a Bash-timeout statement stay out (minors on files the plan does not edit, ruling 2026-11-12); both stay reported. Eight deliverables, inside the 12-deliverable authorization of 2026-10-08.

- **2026-11-30 — handle-open: the six OPEN, MAJOR defects go into ONE correction plan (operator, option 1 of the scope question).** In scope: 182 (build-verdict tie, three paths), 180 (merge authorization not bound to the foreign finding ids), 179 (wait ceiling), 183 (`condense` leaf document), 177 (`ci_verify.py`; on GitHub only item 4 matters, items 2 and 3 are GitLab-only) and 174 (symlinked and unreadable workflow directory), each with the companion minors on files the plan already edits (2026-11-12 ruling). Out of scope: the BACKLOG entries; the `HIGH` and `ANSWERED IN PART` remainders (still open, walked one per turn); the Sonar defect (Sonar is not enabled); the PLAN-LB-171 body and squash-message remainders (the operator's call, nothing to code); the PLAN-LB-179 worktree removal and the credential rotation (owed operator actions). Follow-up named: stage PLAN-LB-184 in the runbook lane. handle-open does not stage; the operator words the staging. Sequence it AFTER PLAN-LB-181 (#2069) lands, because the 180 and 179 minors sit on `automatic-review/SKILL.md`. Open design fork for its spec: 179 either raises the wait default or takes participation waits out of the loop-back budget. Re-read this run: `_cmd_mark_step.py:611`, `:618`, `:659` and `pre_merge_gate.py:1658-1674`, `:1754-1758` (the 182 paths 1 and 2 and the 180 claim hold at HEAD; 182 path 3 at `:727-805` was not re-read). Decided by the operator; confidence 75 against threshold 90, so not the orchestrator's decision.
- **2026-11-30 — handle-open: PR #2033 text carries the focus-rule marker; two delegating-consumer follow-ups join PLAN-LB-184 (operator, option 2).** Re-grounded by a read-only trace and re-read at `runbook_lane.py:1804-1825`, `:2169-2189` and `SKILL.md:774-779`. The follow-ups added to PLAN-LB-184's `runbook_lane.py` deliverable: correct the stale `runbook-lane/SKILL.md:776-778` sentence (it promises an architecture fallback the code never takes for an opted-in delegating workflow), and decide the shape where a caller delegates with `uses:` but carries no literal `skip-on-docs-only: true` line (it reaches the architecture branch; check it with a test checkout before changing the classifier). PLAN-LB-184 stays unstaged; the operator words the staging. Confidence 75 against threshold 90, decided by the operator.
- **2026-11-30 — handle-open: the PLAN-LB-171 D2(b) gap is retired and the PR #2028 body half carries the focus-rule marker (operator).** Re-grounded by a read-only trace and re-read at `runbook_lane.py:2324-2347` and `:2645-2657`: a carry-forward read reported without the marking is refused `carried_forward_unmarked`; PR #2036 is merged (`78951e23c`). Retired on that positive account; the corrected PR body stays the operator's call. Also noted from the #2036 description (not from code): its D3 made a delegating consumer answer `buildable`/`undecidable` with the delegation named, which bears on the Sonar entry. Confidence 85 against threshold 90, decided by the operator.
- **2026-11-30 — handle-open: the Sonar `undecidable` defect carries the focus-rule marker with its cites flagged stale (operator).** Re-read at HEAD: the three `runbook_lane.py` ranges no longer point at Sonar logic; `SKILL.md:848-861` holds the read step. Sonar is not enabled here (2026-10-28), so nothing is staged; the entry re-enters, re-grounded, on a Sonar-enabled consumer's report. Confidence 75 against threshold 90, decided by the operator.
- **2026-11-30 — handle-open: the lessons-ingest entry (pm-mcp-core -030..-043) carries the focus-rule marker (operator).** Only medium and low items remain and the High block is closed. Nothing was re-read in this run. Follow-up named, not staged: the Sourcery notice registration is a data-only fix riding the next plan on the review-bot registry. Confidence 70 against threshold 90, decided by the operator.
- **2026-11-30 — handle-open: the `unknown_producer` remainder is retired in part and the rest carries the focus-rule marker (operator).** Re-grounded by a read-only trace and re-read at `manage-execution-manifest.py:2978-2997` and `_maven_execute.py:651-657`. Retired on a positive account: the Maven degraded claim (PLAN-LB-58 D3, #1866) and the no-implementor `done` claim (compose refuses an unresolvable step). Kept open: the deep-lane outline entry and one inline `./pw` command in `pre-push-quality-gate.md`, a documentation fix that rides the next plan on that file. No plan is staged. Confidence 80 against threshold 90, decided by the operator.
- **2026-11-30 — handle-open: the hand-back and test-limit entry is narrowed and carries the focus-rule marker (operator).** Re-grounded by a read-only trace and re-read at `_cmd_client_build.py:405-408` and `_tasks_query.py:655`, `:667-681`: planning-time routing exists for a measured module; the residual is the first run of a never-measured module, which fails closed. No plan is staged and no follow-up is named. Confidence 80 against threshold 90, decided by the operator.
- **2026-11-30 — handle-open: the re-review inline-comment entry is narrowed and carries the focus-rule marker (operator).** Re-grounded at HEAD by a read-only trace and re-read at `github_pr.py:2410-2412` and `github_ops.py:844-887`: a re-review's new threads are fetched and filed; the one verified gap is a bot reply in an already-resolved thread, skipped as noise. No plan is staged. Follow-up named: report resolved-thread bot replies, riding the next plan on `github_pr.py`. Confidence 80 against threshold 90, decided by the operator.
- **2026-11-30 — handle-open: the sibling-repository lifecycle gap carries the focus-rule marker (operator).** No plan is staged: Antigravity is out of focus (2026-11-07) and the foreign-PR gate line was closed on 2026-11-18. The entry stays in Open Defects with the marker `BACKLOG under the focus rule (operator, 2026-11-18)` and is no longer walked; it re-enters on a fired trigger. Confidence 65 against threshold 90, decided by the operator.
- **2026-11-30 — inbox drain: landings of PLAN-LB-178, 180 and 183 analyzed and shipped; the hand-archive practice ends.** PLAN-LB-183 (#2064) shipped `archive-plan`, so each landing now ends with `orchestrator archive-plan --plan-id PLAN-NN` after its row is stamped and its inbox message consumed (`--dry-run` first); the first live runs were PLAN-LB-178 (row, spec and the emptied WS-01 charter) and PLAN-LB-180. The three layer-3 findings are open and unstaged: 180's unbound authorization, 183's condense leaf document, and (below) 182's three build-verdict paths; the 180 and 182 ones sit on the same record in `manage-status`. The finding `claude-code-new-rules-ingestion-2026-11-29` (rewrite the emphasis markers of 143 marketplace files, add a plugin-doctor rule) was discarded under the focus rule: prompt-style hygiene with no observed failure; it re-enters with an observed overtriggering failure.
- **2026-11-29 — the archive pass and PLAN-LB-183.** On the operator's word the terminal rows, specs and charters were moved by hand into `queue/archive/`, `plans/archive/` and `workstreams/archive/` (177 rows and 177 specs as pairs, WS-02 and WS-04), and the verb that does it was staged as PLAN-LB-183 with the run's findings. The run showed: the directories are read flat, so the live view is exact (`queue` 6 rows, `compact` ok, `queue-view.md` 202 to 28 lines); `--set-row` on an archived row answers `plan_not_found`; `corpus cross-check` no longer compares a new spec with finished ones; `land status` lists 722 paths. PLAN-LB-183 shipped (#2064): `--add-row` now refuses an archived id or slug and `corpus cross-check` reads `plans/archive/`, so the hand rules this entry set are retired.
- **2026-11-29 — fix plan staged and cleanup restructure.** On the operator's word the PLAN-LB-176 landing blocker and its companions were staged as PLAN-LB-182 (`lane=runbook`) and started; the PLAN-LB-177 majors were NOT staged (only the bot-only red run matters on GitHub; two are GitLab-only). `epic.md` was restructured into this forward-facing form on the operator's word: the full narrative is `history.md` (snapshot, `git mv`), `settled.md` and the files `landings/`, `plans/`, `queue/` stay where they are because queue rows point at them. A later `close` appends to `history.md`, it does not overwrite it.
- **2026-11-29 — landings of PLAN-LB-175, 176, 177 analyzed and shipped.** The 176 blocker and its two majors are PLAN-LB-182 (above). `/apply-changes` is owed (`history.md:2527`).
- **2026-11-28 — inbox drains of `lessons-routing-096..106`.** Staged: 175 and 176 (shipped), 177 (shipped), 178 (qgate add guard test), 179 (running), 180 sequenced AFTER 179, 181 (read `-090` first; confirm host backgrounding first). `-097` discarded: re-file with head and roster if the symptom recurs after 0.1.2185. `-099` and `-106` discarded as medium domain content under the focus rule. `-100` discarded: the operator may stage it on the executor-side diagnosis basis (`history.md:2513-2526`).
- **2026-11-19 — the ledger land writes its PR body to its own slot** (`--slot land`): the shared default slot is the observed route of the #2028 body mix-up while lane PRs are open (`history.md:1756`).
- **2026-11-18 — the focus-rule marker (handle-open, operator).** The 79 unmarked Open Defects and Watches carry the marker `BACKLOG under the focus rule`, text verbatim, and are no longer walked; handle-open treats the marker as a recorded disposition. An entry re-enters only on a high or blocking effect or a fired live trigger; it is reachable for plans editing its files; landing and decision records are exempt (`history.md:1762-1769`).
- **2026-11-18 — follow-ups go in as FEW plans as possible, grouped BY MODULE**, so they run in parallel. A new follow-up joins its module's plan; a new plan opens only for a module none covers (`history.md:1789-1799`).
- **2026-11-18 — "merge without reviewer X" covers later heads that add no new logic.** The outline defines "no new logic" operationally (diff of the selected head to the merge head); the default FAILS CLOSED: an unclassifiable head goes back to the operator. The standing authorization (CodeRabbit only, 2026-10-18) and the rulings of 2026-10-23 item 2 and 2026-10-25 still read together (`history.md:1801-1814`).
- **2026-11-18 — a daemon-routed build's log belongs inside the project tree** (`{project}/.plan/local/marshalld/job-logs/{job_id}.log`, PLAN-LB-164, #2023); the lane's stay-inside rule (`runbook-lane/SKILL.md:462`) gets NO carve-out (`history.md:1815-1827`).
- **2026-11-18 — the `/apply-changes` registry write stays operator-only.** The skill, `.opencode/commands/apply-changes.md` and `.agents/skills/apply-changes/SKILL.md` carry `disable-model-invocation: true` (finished by PLAN-LB-170). Running it is the operator's consent (ADR-025). The orchestrator never invokes it; it only reports it owed (`history.md:1829-1837`).
- **2026-11-18 — `lessons-routing-094` ruled on demand only.** `marker-detect` has no automatic caller and no automatic gate is wired; the row at `extension-api/standards/ext-point-domain-verb.md:110` is reworded to "run on demand"; the documentation change rides any small documentation plan, not staged (`history.md:1858-1866`).
- **2026-11-13 — PLAN-LB-149 staged; plan C (merge-lock verbs, PLAN-LB-145 residue) NOT staged**, minors only. Unstaged leads that need their own grounding first: the `manage-findings` non-atomic store rewrite (high if it holds; `jsonl_store.py:76-95`, `_findings_core.py:341-356`, `:1342`) and a legacy finding row with a missing resolution failing open silently (`review_completeness.py:1283`) (`history.md:1915-1937`).
- **2026-11-12 — operator rulings.** One plan per surface, staged only if it carries a major or fail-open item, minors ride only in files already edited. A lone `:module:task` Gradle row reads as scoped. The review-body allow-list stays closed (an unknown counted title refuses). The runbook lane's direct enqueue stays OUTSIDE the merge mutex (one sentence in `runbook-lane/SKILL.md`, plan C, not staged). The PLAN-LB-143 D4/D5 documentation debts are not wanted separately (`history.md:1955-1985`).
- **2026-11-08 — the PLAN-LB-125 Kotlin identity gap is removed, not fixed** ("Kotlin you can remove directly"); no fix plan; the Java-side minors stay on the Watch; reversible by the operator's word (`history.md:1987-1991`).
- **2026-11-07 — sweep rulings.** `runbook_lane.py` split not staged; the three-layer leaf stays `execution-context-level-5`; the Sonar ruling stops at this repository (where Sonar is configured the lane must not miss a finding); Antigravity out of focus and PLAN-LB-51 parked; the layer-3 verdict stays a Watch; a fix plan only for a major that fails open or falsely blocks a gate, minors ride along; a sibling-repo fix stays narrow; PLAN-LB-124 to 127 specced (`history.md:1992-2119`).
- **2026-10-28 — Sonar is not enabled for this project and is ignored for every plan in this epic.** No Sonar figure is collected or required as landing evidence; `undecidable` or `analysis_revision_unavailable` at merge is expected and never raised; no Sonar item in the analyze checklist. Narrowed 2026-11-07: this stops at this repository (`history.md:2238-2245`).
- **2026-10-25 — unreviewed last heads are settled.** With at least one valid CodeRabbit review and reviews on quota, moving on is ok; the standing authorization of 2026-10-18 applies and nothing is asked, including for a last head that changed logic after the qualifying review. A landing's unreviewed last head is a note, not a finding (`history.md:2247-2253`).
- **2026-10-23 — operator rulings.** (1) A CodeRabbit quota refusal means wait: no cap on concurrent plans, no escalated trigger before the 90-minute floor. (2) Keep the standing authorization; the plan seeks later-head re-review. (3) Sourcery is optional. (4) Token usage is out of scope; a `total_tokens`-only `complete: false` is no defect. (5) FOCUS: fix high and blocking only. The PreToolUse hook stays unset (`history.md:2255-2266`).
- **2026-10-23 — `cuioss-review-bot` is dormant and is to be removed completely.** CodeRabbit is the one required bot, Sourcery optional. Any remaining `cuioss-review-bot` entry in `marshal.json` or `.github/project.yml` is removal owed, not a gap to restore (`history.md:2267-2283`).
- **2026-10-19 — OpenCode `deepseek-v4.1-flash` for four runs, then a Muse comparison round.** Measurement was later ruled out of scope (2026-10-23) (`history.md:2500-2511`).
- **2026-10-18 — standing authorization, always the runbook lane, skills named at the orchestrator.** (a) At least one correct CodeRabbit review and all findings handled authorizes merge; CodeRabbit only; it needs a formal review, handled findings, resolved threads and one re-trigger after the last push; it never applies to a PR with no CodeRabbit review; it is carried in `runbook-lane` section 7 (`history.md:2434-2448`). (b) Every emit is `/plan-marshall-runbook-lane plan={spec}`; the first-emit precondition is `/sync-harnesses` plus a main executor regenerated for Claude (`history.md:2450-2457`). (c) Each spec deliverable carries `Skills:` and `Persona:` lines filled at staging from project configuration; the lane loads exactly what is named and records surface-drift additions (`history.md:2459-2468`). (d) The landing audit is an orchestrator contract in `analyze`; full depth is mandatory for OpenCode, Antigravity and unguarded runs (`history.md:2469-2479`). (e) Every emit runs in an OpenCode session through the lane skill and every landing gets the full-depth audit; plans disjoint from a running plan are emitted alongside it (`history.md:2487-2494`).
- **2026-10-16 — remaining plans run in the runbook lane, not `/plan-marshall`.** The CodeRabbit policy is 90 minutes x 10, then close unmerged and reopen, then ask; only an operator-selected option is an authorization; a landing is filed to the inbox with harness and model (`history.md:2366-2387`).
- **2026-10-15 — OpenCode highest priority; drop medium and low OpenCode findings, focus high and critical.** Critical/high is an integrity breach (graded against rewritten criteria, a head or phase no gate saw, an agent taking an operator decision), an enforcement hole, a regression on main, or a missing measurement; medium/low is cost, cosmetics, documentation drift or a single instance (`history.md:2334-2358`).
- **2026-10-09 — `parallelization_scope` is 4** ("set the parallelism to 4"). The real limit is unchanged: plans sharing `phase-6-finalize/SKILL.md`, `execution.md` or the self-review workflow run in sequence (`history.md:2316-2321`).
- **2026-10-08 — adjacent plans may be bundled up to 12 deliverables**, structured for high parallelism; the scope-bloat guard proceeds unsplit on that authorization (`history.md:2293-2315`).
- **2026-10-07 — founding decision.** The epic covers critical and high only, the 21 high-priority clusters of the cross-epic sweep; about 50 medium and low clusters live in `backlog.md` and are not staged (`history.md:2284-2291`).

## Open Defects

Every entry here is open in some part. The text is the digest; the full account, with the evidence and the source landing, is at the cited `history.md` range. An entry tagged `BACKLOG under the focus rule (operator, 2026-11-18)` carries that recorded disposition (`history.md:1762-1769`): it is not walked again and is staged only on a high or blocking effect or a fired trigger. Newest and highest first; the remainder in the order of the original.

- **OPEN, MAJOR (layer 3) — PLAN-LB-187 landing (#2086, merge `9f4bd919d`, `landings/PLAN-LB-187.md`): two paths of the build-verdict tie still admit `done` over a red build, and the lane reported D1 met.** Re-read at the cited lines of `_cmd_mark_step.py`. (1) An unreadable row is superseded by ANY later row (`:639-640`; the docstring at `:630-633` states it as the choice that keeps an old unparseable row from making a tree unwritable, and the spec was silent on it): rows at one tree `quality-gate` success, a row the scope reader cannot parse with status error, then `module-tests bundle-a` success admit `done` or `skipped` over a red build of unknown arm, possibly the whole-tree gate; the re-stamp applies the same rule (`:945`). Whether the parser returns `None` for the leaf's example (`quality-gate --fix`) is not shown by reading. (2) The re-stamp in the degraded shape (no whole-tree gate row anywhere) takes the newest own gate-evidence row, a scoped one, as the gate and reads only the rows after it (`:891-892`, `:911`, `:943-947`): own rows at T0 `quality-gate bundle-a` error then `quality-gate bundle-b` success, no row at the current tree, admit the anchor move over bundle-a's red with no override; first completion refuses the same facts and no test covers the re-stamp. Minors: the row identity omits the notation, so rows of different goal sets or tools may supersede each other (`:605`; the `_freshness_crosscheck.py:900` cite is the leaf's, not re-read); the degraded branch blocks on any unreadable row at the tree, old, successful or another plan's (`:661-667`); a comment still says the LAST build row decides (`:1796-1798`); the inline idempotency comparison repeats `_completion_is_unchanged` (`:2041-2048`, `:1070-1098`); `phase-6-finalize/SKILL.md:1427` and `manage-status/SKILL.md:505` say "whole-tree gate row" where the code reads gate-evidence rows, and `phase-6-finalize/SKILL.md:1427` and `pre-push-quality-gate.md:542` restate the rule beside the link (leaf, not re-read); comments and test docstrings narrate old behaviour (`:984-990` and others); first completion and the re-stamp still read different row sets (`:943`). Spec tensions: D1 blocks an unreadable row where D3 lets an unreadable success vouch for itself, D1 done-when 3 conflicts with D3 done-when 1, and D3 is silent on how an unreadable row is superseded. Layer 2 (leaf, not re-read): no test for an unreadable red superseded by a narrower non-gate green, for a degraded unreadable success, or for a degraded re-stamp across scopes; the answer fixture builds a `Namespace` by hand (`_mark_step_done_fixtures.py:144`); the test module passes 1900 lines. Not shown by reading: the 81 passed tests and the test-first runs; D2's soundness at `:1274-1290` (the leaf's reading). Reported to the operator in the turn it was recorded; a correction (one plan on `_cmd_mark_step.py`, its tests and the documents) only on the operator's word. The trust-model residual and the concurrent status write stay as in the 184 entry. The closed PLAN-LB-186 entry is at `history.md` under the heading "PLAN-LB-187 landed". `total_tokens` was `unknown` (no defect, ruling 2026-10-23 item 4); `review_body_findings_handled` is not re-verified. The leaf made one `git grep` call, a Workflow Discipline deviation (read-only). **Staged on the operator's "cleanup" as PLAN-LB-189 (`plans/PLAN-LB-189-build-verdict-tie-fail-closed.md`, `lane=runbook`, WS-05): both majors, the minors on `_cmd_mark_step.py` and its documents, and the layer-2 test gaps; the three claims it cannot settle by reading are HYPOTHESIS in the spec.**
  [keep: open_item — staged as PLAN-LB-189, not yet launched]

- **OPEN, MAJOR (layer 3) — PLAN-LB-188 landing (#2087, merge `3a78f5c21`, `landings/PLAN-LB-188.md`): a multi-line blockquote splits into entries, and an id another repository owns can never be cleared.** Re-read at the cited lines of `orchestrator.py`. (1) A column-0 `>` line runs the quote branch before the continuation check and resets the current entry (`:8447-8456`), so each line of a multi-line blockquote, a bare `>` spacer included, opens its own entry: a pointer line followed by a second quote line naming a shipped plan leaves the second line a false `candidate` and inflates `entries_examined`; the spec asked only that a `>` pointer line open its own origin, and no test covers a multi-line quote. This epic's pointers are single-line and blank-line separated, so it does not show it today. (2) `_unresolvable_id` runs before `_disposition` (`:8705-8708`, `:8611-8618`), so neither a pointer nor a keep marker clears a `no_row` id: an entry naming a plan id another repository owns (the Sonar entry names one) reads `unclassified/no_row` for good, `relocation_unclassified_count` never returns to zero, and `cleanup.md:206` says to leave it in place and offers no marker. Minors: the anchored keep-marker and pointer patterns read as nothing a why containing `]`, trailing text after the marker, a nested-bullet marker, a quoted marker and a list-item pointer (`:8351`; the pointer pattern at `:1060` not re-read), so the entry reads `candidate` and a dangling list-item pointer reports `ok`; one read carrier beside an unreadable or ambiguous second live spec returns `carried` although the unread spec could be a second carrier (`:8578-8586`); a tab after the list marker, a one-to-three-space item or a column-0 prose paragraph is never examined and leaves no row (`:8365`); the refused restore rollback returns `[]` where the raising one keeps `moved`, so `files_moved` undercounts (`:3209` against `:3201`); the `_script_payload` `cwd` docstring overstates the fallback and the knob tests' positive cases may not pass (`:5325`, not re-read); the `unclassified_reason` predicate is derived twice. Layer 2 (leaf, not re-read): `test_step_8_distinguishes_the_population_from_the_candidate_count` checks strings the old Step 8 already carried; two mixed-entry tests share a fixture and an assertion; the `len(carriers) > 1` branch has no test. Not shown by reading: the lane's test counts, the test-first runs, the mutation run and the review rounds. Reported to the operator in the turn it was recorded; a correction (one plan on `plan-orchestrator`, its tests and the documents) only on the operator's word. The closed PLAN-LB-185 entry and the two PLAN-LB-184 minors that rode 188 are at `history.md` under the heading "PLAN-LB-188 landed". `total_tokens` was `unknown` (no defect, ruling 2026-10-23 item 4); `review_body_findings_handled` is not re-verified. **Staged on the operator's "cleanup" as PLAN-LB-190 (`plans/PLAN-LB-190-relocation-detector-quotes-and-foreign-ids.md`, `lane=runbook`, WS-03): both majors, the minors, the layer-2 test gaps and the documents that restate the reason vocabulary. When it lands, mark this epic's Sonar entry with a keep marker; that act is the orchestrator's.**
  [keep: open_item — staged as PLAN-LB-190, not yet launched]

- **OPEN, MAJOR (layer 3) — PLAN-LB-184 landing (#2077, `landings/PLAN-LB-184.md`): the build-verdict tie has two gaps beside the three paths it closed.** The six open majors of the 174, 177, 179, 180, 182 and 183 landings are corrected by this plan and moved to `history.md:3632-3642` (positive account: merge `be59e6a75`; the leaf read the merged code and the orchestrator re-read the points below). The two majors beside it (module scope in the gate-row match; the override answer not bound to the refusal, tree or time it answered), the re-stamp minor, the stale comment and the two document sentences were corrected by PLAN-LB-186 (#2082, merge `77b2b6d25`, `landings/PLAN-LB-186.md`; the closed text is at `history.md:3644-3648`); what that landing left on the same surface was corrected by PLAN-LB-187 (#2086, merge `9f4bd919d`, closed text under the `history.md` heading "PLAN-LB-187 landed"); what the 187 landing left is the PLAN-LB-187 entry above. Left of 184, re-read at the cited lines unless marked lead: the trust-model residual: a leaf can call `halt answer` itself, so a recorded answer is not proof that an operator gave it (the lane's own residual, the reason `steps` carries `self-review:budget-exhausted`; a second `halt answer` also clears the consumption mark, `_cmd_halt.py:427`); nothing in the repository tells an operator's answer from an agent's, so the remedy is the operator's decision and is in no plan. Minors, riding the next plan on each file (the two on `orchestrator.py` and `orchestration-model.md` rode PLAN-LB-188, shipped, and are moved to `history.md`): the precondition's bot-only rule requires no passing workflow row where `ci_verify` does (`ci_complete_precondition.py:861-866`); `is_review_bot_check` matches a non-workflow status context by substring (`ci_verify.py:436-454`); a symlinked `.github` parent is followed (`runbook_lane.py:1364-1369`); `_latest_job_id_for_plan` reads with `after_last_gap=True` (`build_server.py:462`), which the leaf reports discards the rows before the last malformed line (lead); leads not re-read: a flow-style `uses:` is missed (`runbook_lane.py:1490`), the re-anchor needs `plan_id`-stamped gate rows, the foreign-id producer's completeness (`pre_merge_gate.py:1765`). Tests: the D3 tests pass the ceiling explicitly, so only the constant pins the default (`test_lb179_wait_budget_and_plan_cap_probes.py:242`); the Branch C target and cause pairing is prose, no code checks it. Not part of 184 and still open from the folded landings: the 183 D8 fail-first evidence is a 3-test probe, the `git mv` arm is untested and the land snapshot body after a large sweep is unbounded (`history.md:3637`); the 180 provider behaviours not shown by reading (`:3638`); the 179 minors on `merge_lock.py`, `_github_pr.py` and `_cmd_loop_back.py` (`:3639`); the GitLab-only items 2 and 3 of the 177 landing (`:3641`). `total_tokens` was `unknown` (no defect, ruling 2026-10-23 item 4); `review_body_findings_handled` is not re-verified.
  [keep: open_item — trust-model residual and minors unstaged]
- **OPEN, MINOR (layer 1 scope gap, same class as the observed incident) — PLAN-LB-181 landing (#2069, `landings/PLAN-LB-181.md`): the Bash-timeout contract covers two documents; three more issue the same wait calls with no statement.** At HEAD `branch-cleanup.md:1297-1301` (a `github_re_review re-review --timeout {re_review_await_timeout_seconds}` await in "Before the barrier asks — refresh a stale reviewer"), `workflow-pr-doctor/standards/automated-review-lifecycle.md:25-28` (Step 1, `ci pr wait-for-comments --timeout {review_bot_buffer_seconds}`) and `tools-integration-ci/standards/pr-review-operations.md:203-206` (an API example with `--timeout 180`, the value of the observed backgrounding) carry no `**Bash tool timeout**` statement and sit outside the guard's `_DOCS` (`test_review_wait_bash_timeout_statement.py:68-72`, which says so). The lane named only the first. Four more documents show an executor-form wait call and no statement, not located by reading: `workflow-integration-github/SKILL.md`, `runbook-lane/SKILL.md`, `persona-plan-marshall-agent/standards/tool-usage-patterns.md`, `ref-workflow-architecture/standards/dispatch-walkthrough.md` (leads). Reported to the operator; a correction (one statement per site, the guard's population widened) only on the operator's word. PLAN-LB-184 edited `automatic-review/SKILL.md` without touching these three sites (they are in other files, left out on purpose); a next plan on `automatic-review/SKILL.md` carries the minors below, and the three sites are the operator's call. Companion minors on the landed text, none fails open on an observed input: the `{outcome_detail}`, the persisted `--granted-over` record and the "Wait another {…}s" option render the configured wait where `SKILL.md:202` lowers the call's `--timeout` to ceiling − margin (`branch-cleanup-rereview.md:102`, `:156`, `:167`, `SKILL.md:384`); the re-review fences show the literal `--timeout {re_review_await_timeout_seconds}` where the shipped 600 s does not fit with the margin (`SKILL.md:302`, `:726`, `:996`, `:1284`, `:1530`); `SKILL.md:421` says the 480 s clamp is "two full reads plus a serialisation margin" where `github_pr.py:3081-3082` says "a full read plus a serialisation margin", and the fixed clamp does not read the resolved ceiling (`:3086`); the guard's subtraction predicate matches words only (`test:109`), one assertion pins nothing (`:418`, `:474` lead), the module is 547 lines and its docstring narrates the incident and the plan (`:3-16`, `:50`, `:70`); the `bot_completion` rewrite at `SKILL.md:421`, `:427` is explained by no deliverable; `waited_seconds` truncates to whole seconds (lane residue, not re-read). `total_tokens` was `unknown` (no defect, ruling 2026-10-23 item 4). The landing's `review_body_findings_handled` is not re-verified (the gate reads 0 of 8 and refuses on `body_findings_undisposed`, the lane's progress file carries no `finding:` lines).
  [keep: open_item — three wait-call documents unstaged]
- **BACKLOG — PLAN-LB-175 landing minors** (`history.md:2534-2540`). `git-workflow.py:502` a manifest entry `default:` yields an empty accepted id; `:1306` an unvalidated `--step` is recorded as owner; `:859` the gate docstring says two signals, the verb reads three; the `default:code-review` replay is stated only at `functional-review.md:618` and unpinned; D2 names a verification-feedback dispatch that commits nothing. The operator decides.
  [keep: open_item — backlog, fix unstaged]
- **BACKLOG (PLAN-LB-124 L3-2) — minor** (`history.md:2541-2544`): a `-Dtest` run with `failIfNoSpecifiedTests=false` and "No tests to run." reads as success; fail-open only if Surefire prints that line for a missed selector. Not staged.
  [keep: open_item — backlog, fix unstaged]
- **BACKLOG — MEDIUM, known limit of PLAN-LB-100** (`history.md:2545-2555`): `_check_participation` binds to the provider merge candidate, `_head_binding_refusal` to the local head; the producer returns only the boolean `merge_candidate_sha_resolved`, so the fix needs a provider return-contract change. Also the merged re-entry `merge_mechanism` doc, merge-queue narration and `--plan-id` placement (cosmetic). The operator decides; the CodeRabbit follow-up question is unanswered.
  [keep: open_item — backlog, fix unstaged]
- **BACKLOG — MEDIUM, flat install blind spots** (`history.md:2556-2568`). R1 and R2 were fixed by PLAN-LB-97 (#1872). Open: R3 `scan_extensions --marketplace-path` expects a marketplace root; R4 `PM_MARKETPLACE_ROOT` has two incompatible meanings (`_doctor_shared` against `marketplace_paths`). Residue: non-raising lookups print only the nested path; the sibling-join guard misses for-over-parameter, f-string and `os.path.join`. Trigger: one runbook lane on the second machine decides whether R1 and R2 earn a plan.
  [keep: open_item — backlog, fix unstaged]
- **BACKLOG — HIGH per the operator (raised 2026-10-23): a plan that adds a script verb cannot run it from its own worktree** (`history.md:2580-2596`). The worktree-creation half is closed (PLAN-LB-92, #1850, 2 of 3 deliverables); what survives is the introducing plan's own bootstrap: no executor surface carries the new verb, and the D2 refresh verb is unproven (its Done-when is unobservable). Cost: one operator question per affected run. Trigger to retire: a worktree can run a verb its own plan adds.
  [keep: open_item — backlog, fix unstaged]
- **BACKLOG — MEDIUM, PLAN-LB-79 landing: a runbook landing's rule-check self-report is contradicted by its transcript** (`history.md:2597-2604`): mis-attributed refusals, 67 shell calls. Owners PLAN-LB-73 D4, PLAN-LB-69 D3, PLAN-LB-89 (a transcript-derived count by session tree). Trigger to retire: two consecutive runbook landings whose self-reports match their transcripts.
  [keep: open_item — backlog, fix unstaged]
- **BACKLOG — MEDIUM: a landing facts fence with a space after the backticks reads `complete: false`** (`history.md:2605-2614`). `_LANDING_FENCE_RE` (`_orchestrator_inbox.py:1494-1497`) is strict while `emit-landing.md:275` describes padded backticks. Fix-forward PLAN-LB-84 D6 (no landing recorded). Trigger to retire: D6 ships and a padded fence reads `complete: true`.
  [keep: open_item — backlog, fix unstaged]
- **BACKLOG — MEDIUM, PLAN-LB-48 landing (owner PLAN-LB-83)** (`history.md:2616-2630`): `_move_rule_to_end` can reverse a more specific rule (DF1); `to_opencode_grant` has no shell key (DF4); `bridge_drift` is wrong for a stub write and a hand edit, a non-UTF-8 `CLAUDE.md` crashes setup (DF3, DF2); `target-rules/SKILL.md` L15, 19, 28, 34, 35 carry stale OpenCode 1 names; the shell catch-all against the global deny is unverified (DF12, DF13). The root `opencode.json` permission.bash map is an operator decision. Retire each with PLAN-LB-83.
  [keep: open_item — backlog, fix unstaged]
- **BACKLOG — MEDIUM, PLAN-LB-70 mechanisms that never reach (owner PLAN-LB-75)** (`history.md:2631-2636`): the triage source is not drop-aware, `criteria_gate` is not persisted, `criteria-refreeze-authorize` is wired into no workflow, `worktree_unresolved` hides plans without a worktree, per-function matching misses class methods and delete-and-compensate moves, `triage.md` and `review-rubric.md` contradict the code.
  [keep: open_item — backlog, fix unstaged]

> ↪ Archived to history.md § "Settled backlog records relocated from epic.md Open Defects" — the Done-when authoring rule is folded into PLAN-LB-69 D4 and the lint reports the one remaining case as declined (PLAN-LB-72, PLAN-LB-92)
- **BACKLOG — the classifier's architecture fallback can say docs-only for a path a reusable CI workflow would build** (`docs/x.asciidoc`; PLAN-LB-72 landing; `history.md:2646-2649`). Only the local build is skipped; the PR CI backstops it. An operator ruling is wanted: accept it, or fail closed (which defeats the docs-only path in this repository).
  [keep: open_item — operator ruling wanted, unstaged]

> ↪ Archived to history.md § "Settled backlog records relocated from epic.md Open Defects" — a record of the PLAN-LB-72 run's undisclosed rule breaks with nothing owed beyond the record
- **BACKLOG — report integrity of the PLAN-LB-67 landing** (`history.md:2669-2679`): about nine report claims were contradicted (personas applied with none loaded, fail-first claims, an undisclosed history rewrite). The landing audit is the only check; PLAN-LB-69 makes it mandatory and repeatable.
  [keep: open_item — backlog, fix unstaged]
- **HIGH (critical for Antigravity) — a sibling-repository deliverable has no lifecycle** (`history.md:2680-2691`). **BACKLOG under the focus rule (operator, 2026-11-18)** — DECIDED 2026-11-30 (operator, handle-open): not staged; Antigravity is out of focus (2026-11-07); re-enters only on a fired trigger, such as a pm-mcp-core plan stalling on it; see `## Decisions`. The cited `foreign_pr_gate.py:170-171` has drifted; the literal `feature/{plan_id}` is still present once in that file. The foreign-PR gate line was closed by the operator on 2026-11-18; the structural remainder stays a ruled, unowned gap with no plan: no worktree, push or PR step for the sibling deliverable, the footprint ignores it, `foreign_pr_gate.py:170-171` assumes `feature/{plan_id}`, and there is no cross-repo template field or footprint bucket. Recurs on every pm-mcp-core spec plan.
- **BACKLOG — a required review bot goes stale after a fix commit** pushed by any path without re-arming re-review (remainder after #1742, #1752; `history.md:2692-2697`): `re_review_on_loopback` is read from the wrong source; a bot whose path filter excludes the whole diff is not counted expected-absent. No staged owner.
- **BACKLOG — HIGH (operator ruling 2026-10-13): CodeRabbit concerns raised only in its summary or walkthrough are never filed, security included** (`history.md:2698-2712`). `coderabbit.md:60-61`, `:127`; `github_pr.py:407` (`_is_obvious_noise`) counts them as skipped noise only. Wanted: parse the summary for actionable or security items, or report a dropped summary; a summary-only security fixture. Nearest PLAN-LB-31; unowned.
  [keep: open_item — backlog, fix unstaged]
- **BACKLOG — HIGH (operator): the deep-lane outline writes no assessments**, so Q-Gate 2.2 fails every deliverable (`history.md:2713-2727`). Partly fixed by PLAN-LB-42 (#1773; an empty store reads "not run"). Residue: only `pm-plugin-development:ext-outline-workflow` implements component analysis, so Java and generic deep-lane plans never establish coverage; PLAN-LB-54 D2 owns the outline skill missing from the return and the hash cache being off for an empty store.
  [keep: open_item — backlog, fix unstaged]
- **BACKLOG — free-text placeholders in workflow command templates are not shell-quoted** (`history.md:2728-2734`). PLAN-LB-37 fixed `functional-review.md` and `code-review.md`; left: `triage.md`, `verification-feedback.md` and the phase-6-finalize documents (`create-pr.md:182`, `:292`; `adr-propose.md:115`; `lessons-capture.md:170`; `push.md:168`). Lesson 2026-10-13-07-002. Unowned.
  [keep: open_item — backlog, fix unstaged]
- **BACKLOG — PLAN-LB-37 landing, unowned** (`history.md:2735-2751`): a required-bot size refusal loops instead of escalating (nearest owner PLAN-LB-31); a stacked landing's footprint is the last PR only; finalize re-fires leave no log rows; `manage-logging work/decision` exit 1 on a write failure (`manage-logging.py:197-220`, low); D13 partial (low); the plugin-cache sync does not prune the retired `ext-self-review` (low).
  [keep: open_item — backlog, fix unstaged]
- **BACKLOG — PLAN-LB-26 landing** (`history.md:2752-2759`): N1 to N4 regressions are owned by PLAN-LB-47; the review barrier counting a current-head quota refusal as participation is owned by PLAN-LB-55 D3 (`classify_bot` checks participation first). Medium and low items were dropped 2026-10-15. The closure of the owners is not confirmed here.
  [keep: open_item — backlog, fix unstaged]
- **BACKLOG — PLAN-LB-31 landing** (`history.md:2760-2770`): enrolment (D6, D7) and the durable measurement instrument are owned by PLAN-LB-57 (retired); functional review never checks Done-when outcome counts (owned by PLAN-LB-52 D1, D2); CodeRabbit Learning stays by operator decision. Owner closure not confirmed.
  [keep: open_item — backlog, fix unstaged]
- **ANSWERED IN PART 2026-11-18 — the lessons ingest (pm-mcp-core -030..-043)** (`history.md:2771-2816`). The High block is closed. Open medium and low items: the Sourcery "used its review budget" notice is unregistered (`sourcery.md:46`, `_github_pr.py:308`; a data-only fix); staged premises are not re-checked against sibling landings (-035); leaf phase skills self-transition before Q-Gate (-038; nearest PLAN-LB-55 D2); outline assessments miss files (-040); no declared task deferral (-041). **BACKLOG under the focus rule (operator, 2026-11-18)** — DECIDED 2026-11-30 (operator, handle-open): only medium and low items remain, so the entry is no longer walked and re-enters when one of the five shows a high or blocking effect; none of the five claims was re-read in this run. Follow-up named, NOT staged: the Sourcery notice registration is a data-only fix that rides the next plan editing the review-bot registry (`sourcery.md`, `_github_pr.py`); see `## Decisions`.
  [keep: open_item — backlog, fix unstaged]
- **BACKLOG — MEDIUM: PLAN-LB-47 D5 is unwired** (`history.md:2817-2821`). The squash-message rule (`branch-cleanup.md:1615-1635`) has no command; `ensure_project_trailer` (`git-workflow.py:283-299`) is called only from a test; every merge-queue squash takes the PR page body (footer, duplicate Intent, CodeRabbit block, an extra `Co-authored-by`).
  [keep: open_item — backlog, fix unstaged]
- **BACKLOG — MEDIUM-HIGH (PLAN-LB-61 D4): build-finding dedup can fold distinct failures** (`history.md:2822-2828`). The identity `(type, title, file)` with `message[:80]` (`_build_shared.py:343-358`); the second is counted but not triaged; a recurrence keeps the first detail. Frequency unverified; re-check before staging.
  [keep: open_item — backlog, fix unstaged]
- **BACKLOG — MEDIUM (PLAN-LB-54): the widened outline metadata parser** (`_plan_parsing.py:325`) leaks bold markers into values, keeps the case of bold keys, no longer reads `domain:` after a blank line or indented (`history.md:2829-2835`); it affects every `extract_deliverables` caller; no `test_plan_parsing.py` case.
  [keep: open_item — backlog, fix unstaged]
- **BACKLOG — MEDIUM (PLAN-LB-64): the clobber report misleads** (`history.md:2836-2843`): a stub written by setup is reported clobbered; the restore command `./install.sh --emit-rules` (`configure_harness.py:65`) does not exist in consumer projects; a stub bridge is healed silently; `configure_harness` returns success when `setup_failed` is true.
  [keep: open_item — backlog, fix unstaged]
- **BACKLOG — MEDIUM (PLAN-LB-64): a dead enforcement call** (`configure_harness.py:197`; `opencode_enforcement_apply` exists in no runtime and is skipped by `hasattr`); `doc/developer/opencode.adoc:272` claims it runs; the OpenCode `guard.js` is installed only by wizard Step 14b (`history.md:2844-2848`). Either implement the method or drop the call and the claim.
  [keep: open_item — backlog, fix unstaged]
- **BACKLOG — HIGH (operator elevated), PLAN-LB-63: the executor import recovery is inert** (`upgrade.py` probe runs only via the executor, `upgrade-flow.md:87-89`; `history.md:2849-2861`). Staged as PLAN-LB-43 D3 with a re-probe and an overwritten warning (ship not confirmed here). Not staged, low: `dead_sweep` resolved on an empty step map; one unreadable document disables the sweep; `dead_removed_steps` unread; a stale sync-defaults contract.
  [keep: open_item — backlog, fix unstaged]
- **BACKLOG — MEDIUM (PLAN-LB-66)** (`history.md:2862-2874`): `runbook_lane.py:192-195` passes canonical build names as `--command-args`, invalid for Maven, npm and Gradle; the Claude guard check is a false positive (any PreToolUse hook reads `guard: present`). Low: the stamp doc and docstring disagree, a double listing in `owed_landing`, a cwd-relative `resume-summary`, an unknown bot gives an empty trigger, the `orchestrator.py:5726` worktree-epic-scoping finding.
  [keep: open_item — backlog, fix unstaged]
- **BACKLOG (PLAN-LB-52 run): the main executor `.plan/execute-script.py` was generated for OpenCode** with 163 foreign `default-bundle:*` notations (`history.md:2875-2877`). Operator action owed: regenerate it for Claude (currency not re-checked; see also the Watch on the empty `MARSHALL_VERSION`).
  [keep: owed_outside — operator regenerates the main executor for Claude]
- **BACKLOG — medium and low items recorded with evidence in `backlog.md`** (sections 1.12+, 2.3+, 3.2+, 4.7+, 5), owned by no staged plan (`history.md:2878-2880`). Promote an item into a plan spec when it starts to hurt; re-verify at HEAD first.
- **BACKLOG — 35 active lessons have no router beyond `lessons-routing`** (`history.md:2881-2885`): live-defect lessons were folded into specs and `backlog.md`; lessons 2026-09-27-07-001 and 2026-10-02-21-006 (fixed defects) should be retired; 2026-09-27-19-001 has no metadata header. Housekeeping owed.
- **BACKLOG, unverified at 0.1.1867 — the outline leaf has no signal for an ambiguous change type** (`history.md:2886-2895`): `change-type-heuristic` tie; the `phase-3-outline` Step 4b dispatch is not issuable; `planning-outline.md` Step 2 has no handler; `outline-workflow-detail.md` lists one skill for `detect-change-type` where Inputs require three. Stage if it recurs.
- **BACKLOG — a routed build leaves no `kind=build` ledger row visible to the plan** (`history.md:2896-2926`). Cause read in code at `c9738952a`: `resolve_ledger_path` resolves from the working directory, so the ledger is per-worktree; `_append_gate_build_row` (`_build_execute_factory.py:536-541`) writes no worktree SHA and a `None` duration, so freshness never matches. The duration half is owned by PLAN-LB-87 D2; the daemon working-tree half is unowned; not reproduced by a run.
  [keep: open_item — backlog, fix unstaged]
- **BACKLOG, narrow, none wrong-green — the direct build path's signal handling** (`_build_execute.py`; `history.md:2927-2940`): `_signal_build_group` suppresses only `ProcessLookupError` (a permission error reads as error, not timeout); the grace waits on the group leader only; handlers installed after the child starts leave an unbounded build. Unowned.
- **BACKLOG, not reproduced — `sync.py --repin`** (`marketplace/targets/sync.py:855-861`) passes the one synced version as the target for every registry bundle, so `--bundles X --repin` can repin other bundles (`history.md:2941-2944`).
- **BACKLOG — symlink handling in the sync has three gaps (PLAN-LB-29)** (`history.md:2945-2951`): a check-to-write window in `registry_pin.py`, `sync.py`, `cache_sync.py` with no no-follow open; `variant_emitter.py` files write via a bare `write_text` when called directly; a slash-bearing version string is checked for containment, not for an intermediate link. Unowned.
  [keep: open_item — backlog, fix unstaged]
- **BACKLOG — participation credit ignores an in-progress review** (`github_pr.py:1938-2033` never applies `read_bot_in_progress` or a completion check), so an edited marker-bearing pre-existing bot comment is credited while the review runs (seen on #1752; `history.md:2952-2959`). Lesson 2026-10-12-05-002. Unowned.
- **BACKLOG, latent — a "fixed" reply is held forever on a repository without CI** (`_pr_head_ci_hold_reason`, `github_pr.py` about 3135; `--send-unstamped-fixed` does not release a stamped finding; `history.md:2960-2967`). Also a fixed 60 s wake margin with no jitter; the over-budget escalation is only an instruction in item 7a. Unowned.
- **BACKLOG — a dependency-floor bump can land with a stale `uv.lock`** (Dependabot #1743 and #1744; every later build re-locked 353 lines; `history.md:2968-2975`). Fixed for now by the PLAN-LB-38 commit; the cause (no stale-lock check on the bump path, a silent re-locking build) is open. Lesson 2026-10-12-05-001. Unowned.
  [keep: open_item — backlog, fix unstaged]
- **BACKLOG — HIGH (operator): the outline's domain narrowing can leave `references.domains` empty**, so no domain skill resolves; the documented recovery `manage-references set-list --values ""` exits 2 because the executor strips empty arguments (`--values=` works). Seen once; not verified at HEAD; source `lessons-routing-010` (`history.md:2976-2984`). Unowned.
- **BACKLOG (PLAN-LB-32 delta rule)** (`history.md:2985-3002`): `affected_lessons.py:245`, `:339` decide "edited since last firing" by mtime, so restore-from-plan lessons are never judged (the spec required a content hash); the empty-corpus exit records no firing time; unconfirmed: a bundles root found from the cwd falls back to a full run; `recipe-plan-review/SKILL.md:70`, `:86` name the retired `modified_files`. Unowned.
  [keep: open_item — backlog, fix unstaged]
- **BACKLOG — leaf test scope is narrowed only inside one bundle** (`_test_scope_divergence.py:489-498`, `:116`; `history.md:3003-3022`): `marketplace/targets` and multi-module footprints still run whole-tree; no script calls `architecture resolve --narrow-unit`; root-level tests (`test/test_harness_shape_guards.py`) run only in whole-tree runs, so the pre-push gate failed late on this (PLAN-LB-25, 34, 38). Lesson 2026-10-11-16-003. Unowned.
  [keep: open_item — backlog, fix unstaged]
- **BACKLOG, low likelihood — accepted residual of PLAN-LB-25: merge-lock ownership is keyed on `plan_id`, not session** (`history.md:3023-3031`): a second finalize session is admitted as `already_held` (`merge_lock.py:1497-1498`), either release removes the other's lock (`:1922-1939`); `branch-cleanup.md:1688-1693` releases after an enqueue already released. Lesson 2026-10-11-16-004 proposes an acquisition token. Unowned.
  [keep: open_item — backlog, fix unstaged]
- **BACKLOG — leaves fall back to `git grep`** because Grep and Glob are not granted to them (`history.md:3032-3036`); `architecture search --content` gives a file but no line and skips `.claude/**`. Lesson 2026-10-10-20-008. Unowned.
- **BACKLOG (PLAN-LB-28 test ladder)** (`history.md:3037-3045`): a Maven consumer keeps `test -pl X -am` until discovery is re-run there after the harness sync (an operator step per consumer); detection reads only a module's own dependencies; a truncated reactor log is summed and stamped measured; epilogue lines (`Failures:`, `COMPILATION ERROR :`) are still filed as issues. Unowned.
  [keep: open_item — backlog, fix unstaged]
- **BACKLOG, seen once — a flaky test in the merge group** (`history.md:3046-3049`): `test_decision_rules_early.py::TestEarlyTerminateTaskQueueGuard::test_falls_through_when_task_queue_in_progress` failed with a `FileNotFoundError` on a temp-file rename in a shared scratch directory; a re-enqueue passed.
- **BACKLOG (partly closed by PLAN-LB-33) — per-task tests have no runnable scope outside `marketplace/bundles/` and bundle-named test directories** (`_test_scope_divergence.py` `_module_for_path`; `history.md:3050-3069`); the whole-tree fallback is too long for a dispatched step (PLAN-LB-29: 11 of 17 dispatches, 3.9M tokens; PLAN-LB-23: 5 of 7). Lessons 2026-10-09-13-001, 2026-10-09-15-001. Unowned.
  [keep: open_item — backlog, fix unstaged]
- **HIGH (operator ruling), ANSWERED IN PART — the 8000-character cut is closed** (head-and-tail clamp). **NARROWED 2026-11-30 (handle-open, operator): the claim that inline comments from a re-review are never fetched is unsupported at HEAD.** A re-review's new threads are fetched, paginated and filed, with no review-id or commit filter (`github_ops.py:844-887`). The verified residual: a bot reply inside an already-resolved thread is skipped silently as noise (`github_pr.py:2410-2412`, counted in `skipped_noise`); whether that was #512 is not shown, and the content filters (refusal, noise, `ignore_patterns`) were not read. Follow-up named, NOT staged: report resolved-thread bot replies instead of counting them as noise, riding the next plan on `github_pr.py`. **BACKLOG under the focus rule (operator, 2026-11-18)**; it re-enters if a re-review's new thread is observed missing; see `## Decisions`. It sits next to the summary-only-concerns entry above. Source `lessons-routing-067` (`history.md:3070-3079`).
- **HIGH (operator ruling), ANSWERED IN PART — the prescribed hand-back is exempted by the B7 predicate.** **NARROWED 2026-11-30 (handle-open, operator): the claim that an over-limit test build is not detected at planning time is wrong for a MEASURED module.** `architecture resolve` returns `execution_tier` `per_task` only for a measured command within the ceiling and `orchestrator` otherwise (`_cmd_client_build.py:405-408`); compose then drops orchestrator-tier commands from the task and appends the `verify:` step, and stamps a chain-tail deferral for a measured `module-tests` run over the ceiling (phase-4-plan Step 7b; read by the agent, not re-read). B7 detects nothing about build length; it exempts a prescribed hand-back (`_tasks_query.py:655`, `:680-681`) and still catches a stall on a task that is not owed (`:667-671`). The verified residual: a module that has never been measured gets no deferral stamp, fails closed to `orchestrator`, and each task of its group can still open its own hand-back; measurements live in the git-ignored `run-configuration.json`, so a fresh clone, cloud session or new consumer project starts unmeasured (API-Sheriff plan-24 #430, plan-25 #408). Not read: the `module_testing` profile's own test-running instructions and the B7 text in `execution.md`. **BACKLOG under the focus rule (operator, 2026-11-18)**; it re-enters when a measured over-ceiling module still stalls. Not staged; see `## Decisions`. Source `lessons-routing-059` (`history.md:3080-3085`).
- **HIGH (inherited), ANSWERED IN PART — sub-item (2) `unknown_producer` is closed** (`history.md:3086-3100`). **RETIRED IN PART 2026-11-30 (handle-open, operator), on a positive account:** sub-item (3), Maven `module-tests` marked degraded though every test ran, is closed: -031's cause was that Maven exposed no `resolve-test-scope` verb, which PLAN-LB-58 D3 added (#1866, per its landing), and `_maven_execute.py:651-657` keeps the green whenever `collected and executed != 0`; the conditional leftovers (a module with no `module-tests` canonical is gated DEGRADED, a summary-less run with unreadable reports is `indeterminate`, a routed run on an unreconciled daemon) are not an unconditional rule and were not observed; the cited `_maven_execute.py:430-445` is stale. Sub-item (4a), a finalize step with no implementor records `done` instead of `skipped`, is refuted: compose returns `unresolvable_step` and records no outcome (`manage-execution-manifest.py:2978-2997`), and the step in the origin item (`pre-submission-self-review`) was retired by PLAN-LB-37; the consumer's transcript was not read. Still open: (1) the deep-lane outline writes no assessments, which is its own entry above; (4b) `phase-6-finalize/standards/pre-push-quality-gate.md` still names one pyprojectx command inline (a documentation fix riding the next plan that edits that file; the `branch-cleanup` half was not found by a literal search). **BACKLOG under the focus rule (operator, 2026-11-18)** for what remains; not staged; see `## Decisions`. Source `lessons-routing-058`.
  [keep: open_item — backlog, fix unstaged]
- **OPEN, high — a Sonar read answers `undecidable` on a docs-only head of a consumer whose CI skips the build** (pm-mcp-clients #500; `history.md:3104-3105`). **BACKLOG under the focus rule (operator, 2026-11-18)** — DECIDED 2026-11-30 (operator, handle-open): the three `runbook_lane.py` cites below are STALE at HEAD (`:1375-1412` is now the symlinked-workflow footprint handling, `:1583-1589` architecture module iteration, `:1665-1671` a gitignore-to-regex helper); `SKILL.md:848-861` still holds the Sonar read step with no docs-only-head branch in the lines read. Not re-grounded; note from the merged #2036 description (not read in code): its D3 made a CI that delegates its footprint rule to a reusable workflow answer `buildable` or `undecidable` with the delegation named, so the delegating-consumer premise below may be partly closed. **RE-GROUNDED 2026-11-30 (handle-open, at HEAD, re-read at `runbook_lane.py:1804-1825` and `:2169-2189`):** a delegating consumer whose checkout carries a literal `skip-on-docs-only: true` and no `paths-ignore` gets every path `buildable` with the delegation named, and the stale-delta verdict stays `undecidable_read` with `detail: rule_unreadable: …`, non-retryable; it is never carried forward, so the motivating case is still not fixed but is named and no longer asks for a retry. A delegating consumer with NO literal opt-in line in its checkout is not detected as delegating (`_footprint_opt_in` reads literal text) and takes the architecture branch, where a docs-only delta can carry forward by a rule the CI did not apply (the agent's reading, not run). The stale `SKILL.md:776-778` sentence contradicts `:122-125`. **Both follow-ups SHIPPED in PLAN-LB-184 D8 (#2077):** the sentence now states the delegation rule the code applies, and the no-literal-opt-in shape was reproduced with a test checkout and fixed (a job-level `uses:` delegation is read as the unheld-rule shape and builds every path, naming the delegation; a step-level `- uses:` action is not a delegation); the leaf reads a flow-style or quoted `uses:` as not detected (lead, `runbook_lane.py:1490`, not re-read). It re-enters, re-grounded first, when a Sonar-enabled consumer reports the shape again; see `## Decisions`. PLAN-LB-167 (#2028) shipped the carry-forward only; PLAN-LB-171 (#2033) descoped D1, so the delegating-consumer case is not fixed (`runbook_lane.py:1583-1589`, `:1665-1671`, `:1375-1412`; `runbook-lane/SKILL.md:848-857`). Not staged; the premises need re-grounding; a fix plan only on the operator's word. (Sonar is not enabled for this repository; the defect is in the lane text projects with Sonar consume.) **RECURRENCE 2026-11-30 (inbox `rb-v2-224-work-package-owners-of-2026-11-28-001`, folded here; the re-entry trigger above has fired):** a Sonar-enabled consumer, pm-mcp-core, reports the same shape on a documents-only runbook-lane plan (PLAN-V2-224, PRs #674 closed and #676 open): CI skips `build / sonar-build` for the docs-only head (run `46318232406`, head `adcd1d8c`), no analysis exists for the head, and every `read_open_issues` read answers `count_status: undecidable`, `analysis_revision: ""`, reason `analysis_revision_unavailable`. The lane's step 4 makes that a "do not merge" blocker with no exit a docs-only plan can take (no analysed revision to carry forward, no open key to dismiss); everything else on the head was green and `review-gate` allowed the merge. The sender asks for (1) a distinct status or a `not_applicable` at the Sonar key for a head the project's own footprint rule classifies as not built, (2) until then a statement in the lane's section 7 of whether this read is a blocker or an operator decision with the count `unknown`, (3) if still a blocker, the exit a docs-only plan is expected to take. Not asked: any change to the dismissal rule or to the fail-closed read of an analysed head. Re-read this run: `SKILL.md:848-867` (the Sonar read step, "skip nothing when `sonar` is `configured`") and the reason string's presence in `sonar.py` and `workflow-integration-sonar/SKILL.md`; section 7's Sonar condition and the PR evidence were NOT re-read, so the sender's claims are leads, not facts. This is the Sonar-enabled report the entry waited for and the blocking effect is a permanent merge block, so the defect is no longer under the focus-rule marker for a docs-only plan on a Sonar-enabled consumer; it is NOT staged: the operator words the staging (the shape fits PLAN-LB-184's `runbook_lane.py` and `SKILL.md` deliverable, which already carries the delegating-consumer follow-ups, or its own plan), and re-grounding at HEAD comes first.
- **HIGH — PLAN-LB-171 shipped D3 and D2(a); the remainder** (`history.md:3106`): the body of PR #2028 and its squash message carry another plan's text (a corrected body is the operator's call); the D2(b) non-opt-in gap (`runbook_lane.py:2085-2086`) was assigned to PLAN-LB-172 D2, shipped in #2036, not re-verified. Whether the shared slot caused the #2028 body stays a hypothesis (`ci_base.py:213-218`). **D2(b) RETIRED 2026-11-30 (handle-open, operator), on a positive account:** PLAN-LB-172 D2 (#2036) added `--count-status-reason` and the gate now refuses a carry-forward read reported plainly: `carried_forward_unmarked` fires for `--count-status carried_forward` with no marking (`runbook_lane.py:2324-2338`), for a revision pair without `--carried-forward` (`:2339-2347`) and for a `--count-status-reason` that starts with `carried_forward` (`:2645-2657`); `sonar-facts` has the equivalent refusals (read by the agent, not re-read); the old `:2085-2086` cite is stale. By design a caller that invents all three flags still gets the rename (docstring `:2316-2318`). **The PR body half stays open as the operator's call under the focus rule (BACKLOG under the focus rule (operator, 2026-11-18)):** merged PR text cannot be fixed by code and the squash message cannot be edited; see `## Decisions`.
  [keep: open_item — PR body is the operator's call, unstaged]
- **MAJOR — PLAN-LB-171 landing: items (2) to (5) shipped in PLAN-LB-172 D2 to D4 (#2036); still open is item (1)** (`history.md:3109`): the PR #2033 body and the squash message `c22d103fb` describe a dropped delegated branch; a corrected body is the operator's call and the squash message cannot be edited; the D1 re-staging is the operator's word. Unverified leads (L2-4, L2-7, L3-3, L3-5 to L3-8) are kept in the Watch. **BACKLOG under the focus rule (operator, 2026-11-18)** — DECIDED 2026-11-30 (operator, handle-open): item (1) is merged text and stays the operator's call; re-read this run: `git show -s c22d103fb` and the body of PR #2033 (merged) still describe the descoped delegated branch, `repo file read` and `delegated_*` refusals, and a search for `delegated_workflow_unreachable` finds nothing in the tree. Re-staging D1 stays the operator's word. Two follow-ups were named and folded into PLAN-LB-184; both shipped (#2077, D8; see the Sonar entry above and `## Decisions`).
  [keep: open_item — merged text is the operator's call]

## Non-Claude-Code Failures

None open. The retired and out-of-scope entries (PLAN-LB-48, PLAN-LB-49) are at `settled.md` § "Non-Claude-Code Failures: retired and out-of-scope entries" and `history.md:3111-3120`.

## Watches

- **PLAN-LB-179 cleanup owed** (`landings/PLAN-LB-179.md`): the lane's base-evidence worktree `.plan/local/worktrees/lb-179-review-quota-wait-budget-base` (detached at `5ad617abd`) is still on disk with a modified `uv.lock` and an untracked probe copy; `git worktree remove` refuses without force and the lane does not force. Retire when it is removed. Unverified leads from the landing's layer 3: whether a `marshal.json` written before `max_wait_iterations` existed resolves it to 3; whether any consumer branches on the new `renewed` verdict; residual readers of `attempts_for_pr` or code iterating `loop_back_budgets` that would mishandle a `#await` key.
  [keep: owed_outside — operator removes the lane's base worktree]

Every entry below is open in some part. Unless it says otherwise it is a BACKLOG minor under the focus rule (operator, 2026-11-18; `history.md:1762-1769`): none fails open on an observed input, each retires when a plan that edits those files fixes the item, and the operator decides staging. The full lists are at the cited ranges. Entries from the PLAN-LB-172 era note what PLAN-LB-172 (#2036) already took; the fixes were not re-verified item by item.

- **Agent-file hygiene sweep reads too little (inbox `claude-md-best-practices-ingestion-2026-11-30-001`, ingestion in plan-marshall-documentation, PR #220)** — BACKLOG under the focus rule (operator, 2026-11-18): an improvement to a sweep, not a blocker, so it is observed and not staged; it re-enters on a high or blocking effect or when a plan edits these files. The built-today half was re-read at HEAD and holds: discovery takes two file names (`_analyze_agentfile_shared.py:32` `AGENTFILE_NAMES = ('CLAUDE.md', 'AGENTS.md')`, `discover_agentfiles` at `:55-74`; `recipe-agentfile-hygiene/SKILL.md:45-50` globs the same two); the rubric's remediation says "replace it with a one-line pointer" and does not say the pointer must not be an `@path` import (`rubric.md:46`; the recipe at `SKILL.md:82`); the rubric and the recipe call every nested `CLAUDE.md` always-on (`rubric.md:3`, `:7`; `SKILL.md:11`). The vendor-side facts (`.claude/rules/**` loaded recursively, `paths:` frontmatter on demand, `@path` imports expanded up to four hops, a nested `CLAUDE.md` loaded only when its area is touched) come from the sender's reading of the vendor memory documentation and were not measured against a running harness here. Sender's three actions: (1) widen discovery to `.claude/rules/**/*.md` and follow `@path` imports, counting imported lines against the importing file's budget (a script change with tests: `discover_agentfiles` and its callers); (2) the rubric states a demotion's pointer is a plain reference, never an `@path` import, and the recipe reports an existing import of a long file; (3) the rubric separates launch-loaded from area-loaded files and names an area-loaded file as a demotion target, noting that `AGENTS.md` consumers (OpenCode) read neither `.claude/rules/` nor `paths:`. Actions 2 and 3 are wording and ride with action 1 in one plan on `plugin-doctor` plus the recipe and rubric. The earlier message `claude-code-new-rules-ingestion-2026-11-29-001` (emphasis markers) is not repeated here.
- **PLAN-LB-178 landing minors (#2065, `landings/PLAN-LB-178.md`)** — BACKLOG under the focus rule: none fails open on an observed input; they ride a plan that edits the guard test or the file. `test_qgate_add_documented_vocabulary.py:290-291` skips an ALL-CAPS value that does not case-fold into its flag's vocabulary, so `--type WARNING` or `--severity HIGH` passes the guard silently; `:376-378` asserts `_DOCUMENTED_ROOT == MARKETPLACE_ROOT.parent` and cannot fail; the docstring at `:445` implies the corrected prose sites (`phase-4-plan/SKILL.md:993`, `q-gate-validation.md:714-715`, `:730`, `refine-workflow-detail.md:943`) are guarded, which the extractor probably does not read (lead: `_INVOCATION` at `:70` not re-read). The guard grades literal values only, so the bare `{severity}` placeholder shape that carried the second drift is outside its reach. Pre-existing and outside the sweep: `phase-3-outline/standards/outline-workflow-detail.md:677` says `severity: blocking` for `architecture-mismatch`.
  [keep: open_item — minor, rides a plan on these files]
- **PLAN-LB-174 landing (#2042, 2026-11-21)** (`history.md:3617-3624`). **The two majors and the status-line supplement minor SHIPPED in PLAN-LB-184 D7 (#2077; the leaf of that landing read the fix at `runbook_lane.py:1350-1384`; a symlinked `.github` parent is still followed, see the PLAN-LB-184 Open Defect).** Left: a drive-by in `phase-4-plan/SKILL.md:752` against `:767`; a declared-zero count hardening candidate (`:3829`); leaf-only items. Retire when a plan on those files fixes them or the operator rules them out.
  [keep: open_item — minor, rides a plan on these files]
- **PLAN-LB-171 landing minors** (`history.md:3125`): PLAN-LB-172 D2 to D4 took most; open: no test feeds a quoted path to `_delta_paths` (`runbook_lane.py:1838`); the symlinked-workflow-directory shapes are in the 174 entry.
  [keep: open_item — minor, rides a plan on these files]
- **PLAN-LB-170 landing minors** (`history.md:3127`): PLAN-LB-172 D5 and D7 took most; open: `kinds[]` is not test-pinned (`test_handle_open_contract.py:118`); `_cmd_orchestrator.py:343` against the stale `manage-config/SKILL.md:1165` and `standards/api-reference.md:218`; `get` crashes on a non-object `plan` block (`_cmd_quality_phases.py:562`). The `manage-config` documents are the natural rider of any plan in `manage-config`.
  [keep: open_item — minor, rides a plan on these files]
- **PLAN-LB-168 landing minors** (`history.md:3129`): open: the inline status supplement is built before the combined cap check (`runbook_lane.py:4386-4396`, `:4109`); the `_body_findings` size bound; a punctuation-led mention mints its count (the permitted direction); GitHub adds a `Co-authored-by` on squash messages against the trailer rule.
  [keep: open_item — minor, rides a plan on these files]
- **PLAN-LB-167 landing minors** (`history.md:3130`): open: quoted non-ASCII paths read `buildable` and `.strip()` alters padded names (`runbook_lane.py:1829-1832`); no tests for the architecture source, renames, quoted paths or a moved head; the `SKILL.md:828-829` cause inversion is unverified.
  [keep: open_item — minor, rides a plan on these files]
- **PLAN-LB-165 landing minors** (`history.md:3131`): open and unverified: `ext-point-domain-verb.md:110` lost the ADR-010 relocation rationale; the drop reasons for the D1 minors are in no repository file; `data-model.md:314` wording.
  [keep: open_item — minor, rides a plan on these files]
- **PLAN-LB-162, 163, 164 and 166 landing minors** (`history.md:3132`): open: `marshalld.py:801`, `:813`, `:844-853` hard-codes `.plan` and re-modes the first component; `O_NOFOLLOW` on the leaf only (`_marshalld_supervisor.py:496`, the declined descriptor-chain walk); `build-execution.md:643-644` has no row for a post-run launch fault; the log sweep and size cap.
  [keep: open_item — minor, rides a plan on these files]
- **PRs #1986 (apply-changes) and #1987 (handle-open) minors** (`history.md:3134-3155`); PLAN-LB-165 and 172 D6/D7 took part. Open: the `apply-changes` `SKILL.md` gate sentences after fences (`:82/85`, `:99/102`, `:112/115`); `targets/README.md:200` says "seven commands"; missing parity controls; no failed-executor-regeneration rule; the `marketplace-build.adoc:218` xref; the `handle-open` dated Output example (`:142`), the unpinned prohibition count, the anchor-sourced write path, `0` through `sync-defaults` untested. The self-invocation question is operator-only, its own plan, unstaged.
  [keep: open_item — minor, rides a plan on these files]
- **PLAN-LB-136 landing minors** (`history.md:3156-3173`): the bridge symlink makes `_is_within` answer `bridge_write_failed` (`standing_rules_bridge.py:103`, `:204`); the `_bridge_mode` 0o600 fallback and no re-mode (`:114-128`, `:217-218`); `drift_status` follows a refused symlink (`:286-289`); the per-task gate append runs after routing (`:2734` against `:2856`); stale `opencode-rules.md:60` and `opencode.adoc:253`.
  [keep: open_item — minor, rides a plan on these files]
- **PLAN-LB-148 landing minors; the rest closed by #1988** (`history.md:3174-3183`): the change-history wording at `github_re_review.py:121` and the PR's new history wording, the layer-1 spec premises, the D3 and D5 weak fixtures, the not-shown items.
  [keep: open_item — minor, rides a plan on these files]
- **PLAN-LB-133, 134 and 138 landing minors** (`history.md:3184-3202`): 133: a capital-D or backticked `D2` is rejected, `author-verdict` without `validate`. 134: `_patterns_overlap` takes a literal of the other (`git push --force x` allowed; a cheap check is pending), a non-object root is saved as a skeleton, error-code mismatches. 138: `threading.Lock` read as `.lock`, `orchestrate.md:193` and `:209` "both admission tests", `Persona:` token handling.
  [keep: open_item — minor, rides a plan on these files]
- **PLAN-LB-132 landing minors** (`history.md:3203-3215`); ride the next plan on these surfaces (PLAN-LB-142 named): a legacy pre-stamp row makes `participation_scope_ambiguous` refuse for good (`pre_merge_gate.py:1043-1060`, `:1228-1237`); `foreign_stored_findings` is consumed nowhere (`review_completeness.py:1264`, `:1619`); stale edit-arm text in `bot-participation-contract.md:416`, `:597`, `:604`; `trigger-bot --pr-number` untested (`:2337`).
  [keep: open_item — minor, rides a plan on these files]
- **PLAN-LB-128 landing minors** (`history.md:3216-3227`); ride the next plan touching `github_pr.py` or the registry: the clean verdict is a substring test (`github_pr.py:379`); a case-sensitive `Merge Risk:` heading drift (`:370-375`); a scalar `concern_section_headings` disables the veto silently (`bot_registry.py:824-825`); `upgrade-flow.md:493-494` is contradicted by an empty list. The operator decides on folding the heading drift and the scalar typo into a plan.
  [keep: open_item — minor, rides a plan on these files]
- **PLAN-LB-131 landing minors** (`history.md:3228-3240`); they fail closed except stale declared names: `landing-state` reads `merged` from the declared name alone (`_github_pr.py:1727-1738`); a stale local ref is tried before `origin/X` (`:1567-1572`); a declaration equal to the default blocks forever (`foreign_gate.py:319-332`); a stale default branch (`:213-219`); weak tests.
  [keep: open_item — minor, rides a plan on these files]
- **PLAN-LB-141 landing minors** (`history.md:3241-3249`); a regression detector for two sites, none leaks: the sweep over-credits teardown methods, `finally` blocks and `rmdir`/`unlink` and misses an aliased `mkdtemp` (`test_tempdir_teardown.py:43`, `:57-64`, `:163-185`); the `atexit` handler is kept (`_system_temp.py:51`, `:68`, `:72-78`); overstated docs. Trigger: a live `guard-node-*` count after the next suite run.
  [keep: open_item — minor, rides a plan on these files]
- **PLAN-LB-130 landing minors** (`history.md:3250-3258`; the Gradle major is separate): the unknown-notation rule is too permissive (`_freshness_crosscheck.py:852-853`); the npm colon exemption pins an undiscovered row; `build-maven/SKILL.md:40` and `_maven_execute.py:626-638`; a stale comment at `_maven_cmd_parse.py:476-479`; `manage-tasks/SKILL.md:626` remedy; an unverified `args_carry_no_command_args` lead.
  [keep: open_item — minor, rides a plan on these files]
- **PLAN-LB-129 landing minors** (`history.md:3259-3272`); the refusal on counted unlisted titles was replaced by unclassified counting (Plan A). Open: the declared count wins over row markers (`runbook_lane.py:2538-2539`); `TBD later` reads as a reason (`:2465`); non-Latin reasons are refused (`:2454`); the concern marker is a lowercase substring (`:2716-2720`); an uncounted last section spans the body end; stale docstrings; the captured #1940 body is unused.
  [keep: open_item — minor, rides a plan on these files]
- **PLAN-LB-126 landing minors** (`history.md:3273-3282`); ride the next plan on the same file: `cmd_commit` reports no `ledger_*` key for an unknown phase or an unreadable SHA and catches only `OSError`; a refused `--push` carries no `ledger_*`; a detached HEAD equals a git failure; the refusal message grows per SHA; a digit-ending `--step`; the history wording at `archive-plan.md:37` and `_cmd_lifecycle.py:877-879`.
  [keep: open_item — minor, rides a plan on these files]
- **PLAN-LB-116 and 127 landing minors** (`history.md:3283-3292`; the majors are Open Defects): 116: a silent zero for a prose-only body and `issue_comment`, vocabulary, positional ids, a hotspot partition trusted from the lane, a dead `_SECTION_DEPTH`, a bare `review-gate` in two documents. 127: `AGENTS.md` cites PR-Agent, history wording, possibly lost drop-path coverage.
  [keep: open_item — minor, rides a plan on these files]
- **PLAN-LB-115, 124 and 125 landing minors** (`history.md:3293-3299`); ride the next plan on the same file: 115: the carry predicate is read at submit time, four deliverable labels remain. 124: `command_args` drops `--working-dir`/`--project-dir`, a misfiring legacy hint, skipped tests credited, a padded fact key, an exit-0 Failsafe miss, branch 4 text. 125 per its landing.
  [keep: open_item — minor, rides a plan on these files]
- **PLAN-LB-123: the B7 hand-back credit is a count, not a task match** (`_tasks_query.py:667`; `history.md:3300-3309`): a non-owed stalled task beside an unrelated hand-back reads `verification_handback`, and an outliving build repeats dispatch with no memory; neither is shown reachable, both fail toward one more dispatch. Trigger: a run shows the shape (then stage a fix carrying the task id) or the leaf contract carries it.
  [keep: open_item — trigger not fired, watch kept]
- **PLAN-LB-100 process lesson** (`history.md:3310-3320`): an orchestrator-side config edit left uncommitted in the shared main checkout blocked a lane's switch-and-pull; twice the checkout flipped from a chore branch to main (cause unestablished). Habit: check the branch before every git step and commit an edit with the change. No deliverable; retire at the operator's word or when no recurrence is seen.
  [keep: open_item — trigger not fired, watch kept]
- **PLAN-LB-97: a lane regenerated the shared main `.plan/execute-script.py` from a scratch worktree and broke a concurrent lane** (`history.md:3332-3344`); the PLAN-LB-93 D4 guard covers tracked files only, not the untracked executor. One occurrence, explained. Trigger: a recurrence stages a rule; the operator decides.
  [keep: open_item — trigger not fired, watch kept]
- **Harness install lags the source** (OpenCode runbook lane behind LB-59, 74, 68; `history.md:3345-3361`). The 2026-10-23 check was met for that cycle but the sync itself was not observed. Trigger: before each runbook-lane emit, re-run the content check of the installed lane `~/.config/opencode/skills/plan-marshall-runbook-lane/SKILL.md` against main (not a blind sync). Retire when `/sync-harnesses --target opencode` has run and the lane was read against main.
- **Defects shipped in PLAN-LB-59, 74 and 76 with fix-forward owners** (`history.md:3362-3386`). PLAN-LB-82 (#1864) fixed 77's residue; left: a late success after a successor replaced the token still reports `success` (minor), `create --force` leaves `work/criteria-snapshot.json`. PLAN-LB-80 owns 76's residue: the veto fails open on an unreadable config (`extension_base.py:783-798`, `_cmd_enrich.py:410-422`), the bundle-qualified exclusion (`:938`), the architecture path (`:1418-1446`), four bypassing verbs, last commit `b7aefb68e` unreviewed. Retire each with its plan; PLAN-LB-80's status was not verified here.
  [keep: open_item — fix-forward owners not confirmed shipped]
- **PLAN-LB-48, 49 and 81 ran at once against one CodeRabbit quota** (`history.md:3387-3394`): LB-81's first PR got five refusals and no review in 11 hours; the escalated trigger at 07:36Z broke the 90-minute floor. A pending operator ruling: is parallelism above two plans per quota worth it. Trigger to retire: the ruling (PLAN-LB-179 touches the quota wait budget). Note the 2026-10-23 ruling that quota means wait with no cap on concurrent plans; the open question is the cost, not the rule.
  [keep: open_item — operator ruling pending]
- **PLAN-LB-67: a merge was enqueued minutes after CodeRabbit's announced quota reset without a re-trigger**, allowed by the standing authorization (`history.md:3410-3421`). Watch whether runs routinely skip a review minutes away. Trigger to retire: no recurrence across landings, or an operator ruling.
  [keep: open_item — trigger not fired, watch kept]
- **PLAN-LB-24 rate-window recovery has not been seen working live** (`history.md:3422-3426`; its own PR recovered by hand). Trigger: the next landing whose review met a CodeRabbit quota refusal; read whether item 7a waited and re-dispatched without an operator step. Retire on one clean recovery.
  [keep: open_item — trigger not fired, watch kept]
- **Head-dependent finalize steps re-fire in full on every fix commit** (`history.md:3427-3456`). PLAN-LB-32 landed but avoided no dispatch (about 100,000 to 125,000 tokens per housekeeping re-fire); the other eight head-dependent steps (the pre-push gate, `ci-verify`) still re-fire. This needs an operator design decision (a script-side pre-dispatch verdict; lesson 2026-10-10-06-002). Retire when a landing reports the two steps' re-fires as not dispatched.
  [keep: open_item — operator design decision needed]
- **The archived-epic tree left `main`** (#1717, `1e556f15d`; `history.md:3457-3461`): claims in live specs that cite `.plan/archived-orchestrators/` can no longer be read here. Trigger: a launched plan's outline reports such a claim unreadable; point it at the telemetry repository.
- **Harness installs lag the source after a landing because the repin is off by default** (`registry-repin` disabled; finalize reports `behind`; PLAN-LB-23's orchestrator used a stale workflow document; `history.md:3462-3469`). Trigger: read the sync's `registry_parity` before trusting new skill text; the operator decides the setting per machine; retire then.
  [keep: open_item — operator setting per machine]
- **`plan-pr-078-review-bot-fleet-opt-in` is still listed in progress at finalize** with a dead worktree pointer, the archive step never run; four consumer checkouts sit on its merged branch (`history.md:3470-3475`). Trigger: clean up by hand, or when the worktree-pointer fix (`backlog.md` section 1.14) is promoted.
- **Guard-less harness: main-checkout rules are unenforced** (`history.md:3476-3501`). The merge-head half is decided and the guard-present mechanism was retired by R7. Open: on a harness with no guard, runs edit the main checkout before creating a worktree (`guard.js` scopes only R3 for write tools). Trigger to retire: a consumer landing on a guard-less harness reports no main-checkout edit across three runs.
- **The main checkout's generated executor has an empty `MARSHALL_VERSION`** (`restart-check` `registry_parity` is indeterminate; `history.md:3515-3528`); `.plan/temp/base-clone` still holds the only copy of PLAN-LB-79 D4's base evidence file. Operator action: copy the file out, delete the clone, run `/marshall-steward`; PLAN-LB-89 D2 verifies the writer lead. Retire when `registry_parity` is `ready`.
  [keep: owed_outside — operator copies the base file out and regenerates the executor]
- **PLAN-LB-49: a finalize step ran `./pw generate --target` directly** when the `generate-claude` canonical failed to resolve, against the build-command rule (`history.md:3529-3534`). One instance, owned by PLAN-LB-87 D4. Trigger: a second finalize step falling back to a hard-coded command makes it an Open Defect with a rule-check line.
  [keep: open_item — trigger not fired, watch kept]
- **PLAN-LB-49: a code review closed at its round cap by operator override twice without a confirming round;** 14 task self-reports cite compile runs as proof of behaviour (`history.md:3535-3540`). Recorded to read later grades against. No deliverable. Retire when a landing closes its code review with a confirming round.
  [keep: open_item — record kept to read later grades against]
- **Drain of lessons-routing 087 to 095** (`history.md:3541-3584`): 087, 088, 090b, 092 and 093 were staged and shipped, 089 and 095 discarded, 094 reworded via PLAN-LB-165. Open: `-091` recurrence evidence for six owned subjects (no CI verb reads a main run by merge commit; `manage-solution-outline --number`; the `--participated-bots` pair syntax); the sender claims were not re-read. Retire when each owner subject ships or the operator rules it out; reopen 095 on the operator's wish.
  [keep: open_item — owner subjects not yet shipped]
- **PLAN-LB-160 landing minors** (#2012, none fails open; `history.md:3585-3599`): `git-workflow.py:1243-1259`, `:1314-1319` (no `ledger_recorded` when `rev-parse HEAD` fails); `phase-5-execute/SKILL.md:812-819` a stale `--output` file; `manage-change-ledger/SKILL.md:246` refusal code; the main-resident set is stated three ways; three weak tests; the first-parent pattern is unread (`_references_core.py`, `analyze-logs.py`). Ride a later plan only if it edits the same files.
  [keep: open_item — minor, rides a plan on these files]
- **Two signals from the PLAN-LB-161 lane** (`history.md:3600-3607`). (1) CodeRabbit's `unchanged_files_carry_forward` marker is not accepted by the `review-gate` finished-review predicate (it cost one operator question); a recurrence triggers a plan. (2) A full `module-tests` run reported passed 34122 yet exited 1 from `test_target_tree_foundational_skill_freshness.py` (a parallel target-generation flake, not reproduced).
  [keep: open_item — a recurrence triggers a plan]
<!-- end-condense-generation: 1 -->

## Settled by handle-open on 2026-12-08: the padded landing fence, the build-finding dedup key and the OpenCode-generated executor

Three Open Defect entries retired by the `handle-open` run of 2026-12-08, each on a positive account re-read at HEAD `5ddbb6ce4`, relocated here verbatim from `epic.md` `## Open Defects` by the following `cleanup`.

- **BACKLOG — MEDIUM: a landing facts fence with a space after the backticks reads `complete: false`** (`history.md:2605-2614`). `_LANDING_FENCE_RE` (`_orchestrator_inbox.py:1494-1497`) is strict while `emit-landing.md:275` describes padded backticks. Fix-forward PLAN-LB-84 D6 (no landing recorded). Trigger to retire: D6 ships and a padded fence reads `complete: true`. **RETIRED by handle-open on 2026-12-08 (confidence 85, threshold 70; see the `## Decisions` entry of that date): closed by #1957 (`27f4e4b96`, on `main`).** `_LANDING_FENCE_RE` takes spaces and tabs after the backticks and after the info string (`_orchestrator_inbox.py:1523-1526`, re-read), and `test_a_spaced_fence_carrying_every_key_is_complete` (`test_landing_completeness.py:1702`, re-read) asserts that a padded fence reads complete, so the retire trigger is met (the test was not run).
- **BACKLOG — MEDIUM-HIGH (PLAN-LB-61 D4): build-finding dedup can fold distinct failures** (`history.md:2822-2828`). The identity `(type, title, file)` with `message[:80]` (`_build_shared.py:343-358`); the second is counted but not triaged; a recurrence keeps the first detail. Frequency unverified; re-check before staging. **RETIRED by handle-open on 2026-12-08 (confidence 75, threshold 70; see the `## Decisions` entry of that date): the headline claim is closed by #2113 (`2b92cae50`, on `main`).** The dedup key is now the JSON of finding type, producer, the parser's un-truncated signature (whitespace-collapsed message when none), file and line (`_build_shared.py:351-370`, re-read; `git log -S _issue_dedup_key` places it in `2b92cae50`), so two messages that agree for the 80-character title budget keep distinct keys. Unchecked and carried as a lead only: "a recurrence keeps the first detail" and "the second is counted but not triaged".
- **BACKLOG (PLAN-LB-52 run): the main executor `.plan/execute-script.py` was generated for OpenCode** with 163 foreign `default-bundle:*` notations (`history.md:2875-2877`). Operator action owed: regenerate it for Claude (currency not re-checked; see also the Watch on the empty `MARSHALL_VERSION`). **RETIRED by handle-open on 2026-12-08 (confidence 85, threshold 70; see the `## Decisions` entry of that date): the executor was regenerated for Claude.** The main checkout's `.plan/execute-script.py` states `MARSHALL_VERSION = '0.1.2247'` (`:92`) and carries four `default-bundle` lines (`:633-634`, `:659-660`), two project-local `.claude/skills` scripts each in the path map and the digest map, not 163 foreign notations (both re-read; which run regenerated it was not read).

## Settled by handle-open on 2026-12-08 (second pass): ledger rulings and a met retire trigger

- **BACKLOG — report integrity of the PLAN-LB-67 landing** (`history.md:2669-2679`): about nine report claims were contradicted (personas applied with none loaded, fail-first claims, an undisclosed history rewrite). The landing audit is the only check; PLAN-LB-69 makes it mandatory and repeatable. **RETIRED by handle-open on 2026-12-08 (confidence 70, threshold 59; see the `## Decisions` entry of that date): the landing audit it asked for is mandatory and runs at full depth for every landing (the standing decision list in this file; applied to every landing of this run, PLAN-LB-206 included); the entry carries no deliverable beyond that record.**
- **PLAN-LB-48, 49 and 81 ran at once against one CodeRabbit quota** (`history.md:3387-3394`): LB-81's first PR got five refusals and no review in 11 hours; the escalated trigger at 07:36Z broke the 90-minute floor. A pending operator ruling: is parallelism above two plans per quota worth it. Trigger to retire: the ruling (PLAN-LB-179 touches the quota wait budget). Note the 2026-10-23 ruling that quota means wait with no cap on concurrent plans; the open question is the cost, not the rule. **RETIRED by handle-open on 2026-12-08 (confidence 78, threshold 59; see the `## Decisions` entry of that date): its retire trigger is the operator ruling, and the 2026-10-23 ruling is on record: a quota refusal means wait with no cap on concurrent plans, and token and cost usage is out of scope (`epic.md` Decisions, rulings (1) and (4), re-read).**
- **PLAN-LB-67: a merge was enqueued minutes after CodeRabbit's announced quota reset without a re-trigger**, allowed by the standing authorization (`history.md:3410-3421`). Watch whether runs routinely skip a review minutes away. Trigger to retire: no recurrence across landings, or an operator ruling. **RETIRED by handle-open on 2026-12-08 (confidence 72, threshold 59; see the `## Decisions` entry of that date): its retire trigger is an operator ruling, and the 2026-10-25 ruling is on record: with at least one valid CodeRabbit review and reviews on quota, moving on is allowed, and an unreviewed last head is a note, not a finding (`epic.md` Decisions, re-read).**
- **Head-dependent finalize steps re-fire in full on every fix commit** (`history.md:3427-3456`). PLAN-LB-32 landed but avoided no dispatch (about 100,000 to 125,000 tokens per housekeeping re-fire); the other eight head-dependent steps (the pre-push gate, `ci-verify`) still re-fire. This needs an operator design decision (a script-side pre-dispatch verdict; lesson 2026-10-10-06-002). Retire when a landing reports the two steps' re-fires as not dispatched. **RETIRED by handle-open on 2026-12-08 (confidence 70, threshold 59; see the `## Decisions` entry of that date): closed as out of focus, not as fixed: the cost it names is token cost (about 100,000 to 125,000 tokens per housekeeping re-fire), which the 2026-10-23 ruling (4) puts out of scope, and the focus rule fixes high and blocking items only; the other head-dependent re-fires are a design decision nobody has asked for.**
- **The main checkout's generated executor has an empty `MARSHALL_VERSION`** (`restart-check` `registry_parity` is indeterminate; `history.md:3515-3528`); `.plan/temp/base-clone` still holds the only copy of PLAN-LB-79 D4's base evidence file. Operator action: copy the file out, delete the clone, run `/marshall-steward`; PLAN-LB-89 D2 verifies the writer lead. Retire when `registry_parity` is `ready`. **RETIRED by handle-open on 2026-12-08 (confidence 80, threshold 59; see the `## Decisions` entry of that date): its retire trigger `registry_parity` is `ready` is met: this session's `cleanup restart-check` read the registry pin, the executor version and the newest cache version all at `0.1.2266`, and the main executor states `MARSHALL_VERSION = '0.1.2266'` (`.plan/execute-script.py:92`, re-read). One part is not confirmed: `.plan/temp/base-clone`, which held the only copy of the PLAN-LB-79 D4 base evidence file, no longer exists, so whether the file was copied out is unknown.**

## Settled by the operator's focus order on 2026-12-16: Open Defects that are neither high nor critical

Every Open Defect entry of `epic.md` that is neither graded high or critical nor confirmed for a fix by the `handle-open` run of 2026-12-16, relocated here verbatim in ledger order on the operator's order "Move all issues / aspects that are neither high nor critical out of the epic into the history". The `[keep: …]` lines are the markers each entry carried. An entry stays reachable by its plan id and its landing record; it re-enters `epic.md` when a trigger it names fires or the operator words it.

- **OPEN, MAJOR (layer 3, documentation) — PLAN-LB-206 landing (#2126, merge `5ddbb6ce4`, `landings/PLAN-LB-206.md`): no document says what the leaf does when the reversal check returns `status: error`.** `execute-task/SKILL.md:67` states the disposition for a reported reversal (hand back) and for a `not_checkable` decision (confirm by reading); `workflow.md:86` says only to preserve the stdout envelope and never branch on the exit code; `execute-task/SKILL.md:62` says "stops the task and hands back" for an unreadable decision SOURCE, not for a refused diff. A leaf may therefore proceed to the closing `finalize-step` on a refused diff, against the plan's own standing constraint that an unreadable input is never a pass; this repository can hit the refusal through the deliberate separator refusal (`reversal_check.py:341-347`) on a tracked file with a form feed or U+2028 in a hunk. The script itself fails closed. Whether a leaf in fact proceeds is not shown by reading. Same silent-clean class, kept in the record as minors: an empty diff from a failed `git diff` reads as clean because the no-header refusal fires only on non-empty text (`reversal_check.py:671`, `workflow.md:79`); the recipe lacks `--no-color`; a `path_preserved` decision naming a directory counts untouched (`:773-776`); and six layer-2 minors (a separator test that fails against the old parser only on the detail text, the unreached `+++` mismatch branch at `:651-657`, copy and mnemonic refusals without a single-variable control, the no-decisions and prose-only edges indistinguishable in `test_each_edge_has_its_own_count`, the recipe test hard-coding its own flag list, snapshot-state text at `execute-task/SKILL.md:62` that names no verb). One layer-1 minor is the operator's earlier answer: the separator refusal is redundant with the LF-only split and rejects legitimate diffs (the lane put it once; "proceed and report"). **STAGED as PLAN-LB-207 on the operator's answer "1" to the handle-open walk (2026-12-08, runbook lane, WS-01, not yet emitted): one surface (`execute-task/SKILL.md`, `workflow.md`, `reversal_check.py`, `test_reversal_check.py`) — the hand-back for `status: error` stated once, the recipe's `--no-color` and producer-exit-status gaps and the leftover `git -C` pointer closed, a directory `path_preserved` decision read or refused, and the tests that do not bear the property they name repaired.** The separator refusal's strictness, the decision form and the invocation point stay the operator's decisions and are NOT in the plan. Full account: `landings/PLAN-LB-206.md`.
  [keep: open_item — major staged as PLAN-LB-207; the layer-1 separator question stays the operator's]
- **OPEN, MAJOR (layer 2) — PLAN-LB-205 landing (#2124, merge `ee1ba9613`, `landings/PLAN-LB-205.md`): the plan's central property, that the daemon binds its socket before the audit retention pass, has no test that can fail.** `test_start_with_a_large_audit_log_reports_starting_until_the_socket_answers` (`test_manage_build_server.py:244-277`) seeds a 1 MB log but stubs `_spawn_detached` (`:257`) and `_ping` (`:261`, `:268`), so no daemon reads it; it proves D1's readiness rule only. No file under `test/plan-marshall/build-server` references `_schedule_retention`, `_run_retention`, `_retention_task` or `to_thread`, so moving `gc()` back before `asyncio.start_unix_server` (`marshalld.py:1108`, retention scheduled at `:1118`) would leave every test green, which is the incident itself. The spec's literal wording is met; the property behind it is not covered. Layer 2 minors with it: the "append crosses the bound" test uses the default 8 MiB bound (`test_marshalld_audit.py:302`) and the `_gc_active` rotation guard (`_marshalld_audit.py:281`) has no test that fails without it; `drain` of a down daemon with stale state and `start` over a live foreign pid are untested (`manage_build_server.py:1076-1079`, `:994-1008`); the live-pid, silent-socket branch (`:929-940`) has no test of its own. No layer-3 major: the eight layer-3 minors (the marker check-then-write race at `marshalld.py:1045-1048`, `stop` and `drain` ignoring a starting daemon, a forced `stop` writing a false `stale_state_cleaned` at `manage_build_server.py:531-557` with `record_death` never passed `False`, `interaction-audit.log.1` never retention-pruned against `SKILL.md:154-155`, the leaked descriptor at `_marshalld_audit.py:475-476`, the swallowed retention error at `marshalld.py:1145`, the false docstring at `manage_build_server.py:154-157`, a queued pre-bind SIGTERM) stay in the landing record. Not shown by reading: the SIGTERM shutdown path (retention worker joined, job tasks cancelled) against the 30 s drain and 10 s stop grace. **Reported to the operator and NOT staged; a fix plan is one small test-and-cleanup plan on the build-server files, and it needs the operator's word.** Full account: `landings/PLAN-LB-205.md`.
  [keep: open_item — major unstaged, fix plan only on the operator's word; the layer-3 minors ride the same plan if it is staged]
- **OPEN, MAJOR (layer 3) — PLAN-LB-203 landing (#2114, merge `ab84e3f28`, `landings/PLAN-LB-203.md`): the new `partial_envelope` recovery names a manifest command that is rejected as written.** `recovery.md:63` says to raise the manifest `phase_5.envelope_count` by "re-running `manage-execution-manifest compose --envelope-count {N}`"; `compose` also requires `--plan-change-type`, `--track` and `--scope-estimate` (`compose --help`, `recovery.md:1-68` re-read), so the step fails after step 4.1 has persisted the replacement tasks and before the stalled task is re-pointed. The leaf adds that a full `compose` overwrites the whole manifest and re-snapshots step lists and step-params from live `marshal.json`, losing mid-phase per-plan overrides, and that `compose` is the only writer of `envelope_count` (not re-read). Minors: "creation joins the lowest envelope with capacity" does not match `assign_envelope_at_creation`, which joins the lowest envelope with a pending or in-progress task and checks no capacity (`_tasks_envelope.py:166-198`, leaf, not re-read); the standard tells the planner to run `wc -l` through Bash and calls it outside the shell rule (`large-file-task-split.md:47`) while the tool table lists it under the commands to avoid (`tool-usage-patterns.md:26`, both re-read); the example at `:73` declares two ranges with one anchor against `:59`, and `:73-76` carry two `k/n` sequences for one file so the format cannot tell which split a batch belongs to (re-read); later same-file batches after a planned-failure batch can run before the test-contract task (`:15-17`, `recovery.md:64`, an inference over re-read text); the recovery marks the stalled task `infeasible` with no operator question and the evidence test ("above the threshold", "reason names the context-window limit") is not observable as written (`execution.md:222-285`, leaf, not re-read); `recovery.md:3` still describes only git recovery and `:58` is silent on half-applied edits (re-read); the verification-boundary and chain-tail text is duplicated across `recovery.md:58-59` and `large-file-task-split.md:17-20,79` (re-read). Layer 1: the spec's "left unchanged" for `breaking-refactor-task-split.md` could not hold with D3, and its 10K premise is imprecise (leaf, not re-read). A fix plan only on the operator's word, one surface (`recovery.md`, `large-file-task-split.md`, `execution.md`, no code): name the required `compose` arguments or the manifest skill's non-overwriting path, and correct the minors. Full account: `landings/PLAN-LB-203.md`.
  [keep: open_item — major unstaged, fix plan only on the operator's word]
- **OPEN, MAJOR (layer 3) — PLAN-LB-198 landing (#2105, merge `fdf17d43c`, `landings/PLAN-LB-198.md`): the dependency reader now over-matches, so a valid spec reads `unreadable` and `next` sequences it.** PLAN-LB-198 closed the three fail-open reads (an absent decision log, a line separator in `skills`/`persona`, a declaration outside the exact heading) and the first two hold as specified. The third fails closed too widely. `_is_dependency_declaration` (`epic_spec_parser.py:1017-1030`, re-read) calls any line outside `## Dependencies and Sequencing` a declaration when it contains `depends on` and a `PLAN-`-prefixed id anywhere, or `depends on` followed by a separator, headings and prose included; and a canonical bullet that merely contains `depends on` returns `unreadable` (`:1094-1097`). Measured by the orchestrator (the merged reader against the reader at `9a71a3240`, over the 210 specs in the ledger): 8 of the 64 archived specs that read `none` or `parsed` before now read `unreadable`. Three are the over-match (PLAN-LB-195, a valid `- Depends on: PLAN-LB-196`, flipped by a claim bullet saying the fold "depends on `append-deliverable` … (PLAN-LB-196)"; PLAN-LB-113, prose "advice depends on: the compiler"; PLAN-LB-196, its own `Overlaps with` bullet "195 depends on this plan"), and five carry a second `- Depends on: none.` bullet outside the canonical section, which the predicate treats as designed. Among live specs, PLAN-LR-02 to -06 moved from `absent` to `unreadable`: that is the fix working, except PLAN-LR-05, whose trigger is the reverse-direction line "`PLAN-LR-03` DEPENDS ON THIS". PLAN-LR-08 and -09 read `none`. The direction is fail-closed (a spec is sequenced, never wrongly admitted), so the cost is an operator reconciliation per affected spec, and it breaks the spec's own constraint that a valid `- Depends on:` bullet reads exactly as before. Minors (re-read): a backticked label (`- `Depends on:` PLAN-LB-001` under `## Dependencies`) reads `absent` and admits the spec, because the code-span exemption looks only at the first label match (`:1018-1023`); a double space, an NBSP, a bare-slug id with no separator and a soft-wrapped label read `absent` outside the canonical section (`:976`, `:980`, `:1024`); `emit-state` computes the staged population behind the `unknown` and returns none of it (`orchestrator.py:8560`); `orchestrate.md:92` now reconciles an `unknown` even under `auto_emit`, which no deliverable names; no test pins the absent-log-plus-unreadable-row arm (`:8576`) or mid-sentence prose carrying an id; the plan-spec authoring contract still says only that an absent bullet and `none` admit (`templates/plan-spec.md:178-182`); D3's "read into ids or unreadable, so `indeterminate`" is inconsistent (only `unreadable` yields `indeterminate`); the U+2028 cases and ten of the fourteen shapes have no failing run at the base. Not shown by reading: whether a freshly cloned epic asks the operator once or every round (`:8576-8580`). A fix plan only on the operator's word, one surface (`epic_spec_parser.py`, the template's authoring contract, two or three tests): it anchors the stray test on the label forms a declaration takes and stops reading a non-leading mention inside a canonical bullet as one. Full account: `landings/PLAN-LB-198.md`.
  [keep: open_item — major unstaged, fix plan only on the operator's word]
- **OPEN, MAJOR (consumer-reported, operator paste 2026-12-05; source: the `ui-improvements` repository's framework finding, its landings PLAN-169, 192, 207, 216, 233 and 235) — the runbook lane cannot show a plan's test-first order in a consumer repository, so every Done-when that says "fails at `{sha}`" grades `not evidenced`.** The reporter names three independent causes. Checked at HEAD `066de9e7b` by reading (nothing executed; the consumer ledger and PRs are not reachable from here, so every PR number, sha and landing figure in the report is an UNVERIFIED LEAD). (1) **Corroborated in mechanism, not reproduced:** a detached base tree gets its executor by generation only, the copy-from-main fallback is switched off for it by design (`git-workflow.py:2880` `allow_copy=not detach`, `prepare_execute.py:585-586` "copy-from-main is disabled for this caller", `runbook-lane/SKILL.md:473-476` "a copied executor carries main's paths and would make a base run cite main's code"), and the generator's own docstring names the failure mode that leaves the slot empty: exit 0 with nothing written where the worktree has no vendored `marketplace/bundles` (`prepare_execute.py:500-503`), which is what every consumer repository is. The lane then follows its own rule, an answer with `executor_in_worktree: absent` is not evidence (`SKILL.md:469-470`), so no red run exists and the Done-when is graded as the lane says it must (`SKILL.md:446-448`, `:454-458`). The reporter's proposal (a) "copy it in explicitly" would reverse that deliberate rule, so the design is a fork, not a patch. (2) **Platform fact, partly provided for:** a squash merge drops commit order. The lane already puts the failing log identifier and its file in the PR body, but only for base-sha evidence (`SKILL.md:495-497`); the per-deliverable `order` and failing-run identifier live in the progress file (`:415`) and the landing report (`:1258-1264`), the latter durable in the ledger, never on `main`. With cause 1 there is no red run to carry, so cause 2 only bites once cause 1 is fixed. (3) **Absence verified, behaviour not:** the lane has no commit-order rule at all: a sweep of `runbook-lane/`, `plan-orchestrator/templates/` and `plan-orchestrator/standards/` finds nothing that asks for "commit each red test before its fix", a first-commit check or a "test-first not possible here" statement, and the lane's own `test-first` definition is "written and seen failing against the unfixed code" (`SKILL.md:442-443`), which an uncommitted test satisfies. The consumer's standing constraint is therefore stricter than anything the lane grades or reads. That its lane committed test and fix together (PLAN-207, 233, 235) is an UNVERIFIED LEAD. Not duplicate: PLAN-LB-89 shipped the base-sha recipe (`history.md:1505`) and the earlier `test-first` over-counts are per-landing (`history.md:1155`, `:1605`); this is the consumer-repository gap in the shipped recipe. Effect for consumers: `deliverables_done` reads low for a plan whose behaviours were met (the reporter's PLAN-192: 0 of 6); the consumer has changed nothing and treats evidence order separately from deliverables. Disposition: recorded here and put to the operator, who chose to stage all three causes (2026-12-05). **SHIPPED as PLAN-LB-199 (#2106, merge `9a71a3240`, `landings/PLAN-LB-199.md`, `lane=runbook`, WS-04): cause 1 by generating the base tree's executor from the installed plugin cache (the copy stays off, so the reporter's proposal (a) was NOT taken), cause 2 by a per-deliverable order line in the PR body, cause 3 by a lane rule that reads the spec's commit-order constraint at the start.** All four Done-whens were graded met under order `mutation-after`; none ran at the spec's base sha (`landings/PLAN-LB-199.md` L1-4). The fix is NOT yet seen working in a consumer repository with no vendored bundles: no test drives a real cache-first generation into a detached tree (the landing's own residue, L2-1), and the layer-3 major in the next entry concerns reuse of a base tree. The consumer's PR figures stay unverified leads; what is open is whether a consumer's next lane run shows its order.
  [keep: open_item — consumer-reported, three causes shipped as PLAN-LB-199, not yet seen working in a consumer repository]
- **OPEN, MAJOR — PLAN-LB-195 landing (#2100, merge `8852e16b5`, `landings/PLAN-LB-195.md`): deliverable 4 is unmet, and meeting it as specified would drop a safety rule for consolidating epics.** (1) Four verb documents still restate profile rules, so Done-when 4 does not hold: `landing-analysis.md:65-67` (a layer-3 defect is reported at once and staged only on the operator's word, against `default.md:29-30`), `cleanup.md:153` and `:157-158` (component first and task second, the two merge guards, against `default.md:21-25`), `decompose.md:50` (a spec near six deliverables ships whole or is split, against `default.md:10-13`) and `analyze.md:183` (nothing is fixed inline, against `default.md:29-30`); each contradicts `consolidating.md` where an epic records that profile (distribution by workstream and surface, never splits on count alone, appends to an open plan). The lane found three; the leaf found the fourth. (2) `analyze.md:183` dropped the standing rule that a layer-3 defect is reported to the operator at once, in the same turn, and moved it into `default.md:29-30`; `consolidating.md` has no equivalent, so for a consolidating epic the rule survives only in the `landing-analysis.md:65-67` restatement that (1) requires removing. The order is part of the fix: `consolidating.md` carries the at-once rule first, then the four restatements go. Minors and infos (leads, re-read where marked): an invalid `plan_profile` pointer renders as "default (document missing …)" and names no fact (`orchestrator.py:1525-1539`, `:2249`, re-read); a corrupt metadata entry reads as nothing recorded and `init` asks a question `profile set` then refuses (`:1522`, re-read); `profile list` offers names the grammar refuses (`:1481`, `:1621`); the metadata check races the writer (`:1658-1667`); the fallback never checks that `default.md` exists (`:1548`); `analyze.md:267`, `:275` send a finding to a record a mid-flight message lacks; the cap in `consolidating.md:10`, `:15-18` is both ceiling and threshold and no script reads it; `plan_profile` is missing from the metadata-writer tables (`orchestration-model.md:188`, `status-lifecycle.md:229-231`); `SKILL.md:194`, `:200`, `:208` and the `_build_summary` and `init.md` docs misdescribe the payload; `test_no_consumer_document_restates_a_profile_rule` pins one phrase per document and cannot fail on the restatements that exist; `default.md:34-37` widens the operator gate and adds a minors rule (not a no-change restatement of main). Not shown by reading: the lane's post-merge self-review and late skill loading are its own admissions. A fix plan only on the operator's word, one plan per surface (documents; the profile verb). Full account: `landings/PLAN-LB-195.md`.
  [keep: open_item — majors unstaged, fix plan only on the operator's word]
- **BACKLOG, minors — PLAN-LB-196 landing (its three layer-3 majors are closed, re-read by handle-open on 2026-12-08, confidence 85: an absent decision log with a staged row reads `unknown` at `orchestrator.py:8576-8580`, a line separator in `skills` or `persona` is refused at `:5834-5840`, a declaration outside the exact heading reads `unreadable` at `epic_spec_parser.py:1098-1099`) (#2098, merge `9340b6a7d`, `landings/PLAN-LB-196.md`): the gates `next` decides on still fail open on three inputs.** PLAN-LB-196 shipped the dependency gate, the append-aware overlap, `deliverable_count`, `append-deliverable` and the slot count over `launched` and `running`, and left three majors beside them. (1) `emit-state` reads an absent decision log as `outstanding_emit: false` (`orchestrator.py:8180-8181`, `:8230-8241`): the log lives under the git-ignored `logs/`, so a fresh clone or a recreated ledger worktree has none, and a log written before the change holds only the free-prose `emit decision:` line; `next` then skips the operator question and `N − R` overcounts free slots, and `test_no_decision_log_reads_as_no_outstanding_emit` pins it; (2) `append-deliverable` checks `skills[]` and `persona` only for non-blank (`:5509-5514`) and interpolates them (`:5747-5751`), so a newline or U+2028 in either injects lines into the spec, an injected `## Dependencies and Sequencing` heading can flip the gate to admitted and an injected item changes the count; (3) the reader matches only the exact heading `## Dependencies and Sequencing` (`epic_spec_parser.py:179`, `:964-970`), so a declaration under `## Dependencies` or `## Sequencing`, below a `###` subheading, or as a paragraph `**Depends on:** PLAN-X` reads `absent` and `next` can admit a spec whose dependency has not shipped. Minors (leads, not re-read unless marked): the append verb writes column 0 into an indented list and the spec turns unreadable (`:5747`); the rewrite upgrade is case-sensitive, same-line and whole-file (`:5741`); an excluded path is reported already declared (`:5729`); the Done-when locator takes the first match anywhere (`:5443`); `max_shared_file_count` is now a float sum (`:6894`, `:7347`); `corpus enumerate` publishes `deliverable_count: 0` beside an unreadable status (`:5226`, `epic_spec_parser.py:943-948`, re-read); one code `surface_unreadable` for two facts (`:5710`); `outstanding_emit` repeats the question every round when the operator says a plan is not running (`:8230`, re-read); a test lost its `def` line (`test_orchestrator_append_deliverable.py:336`). Layer 1 and 2: Done-when 6 (`N − 1`) cannot be checked by code (`emit-state` publishes `R`, the arithmetic is the workflow's) and Done-when 7 is unqualified though the question is asked only under `auto_emit=false`; Done-when 1 is evidenced by prose substrings; `orchestrate.md:96` keeps the judgement wording beside the fourth test; `orchestrate.md:261` says `PLAN-`-prefixed but the code also reads the bare `{SLUG}-{DIGITS}` half (`WS-01`, `CWE-1333`); the weights are restated in four documents. Not shown by reading: `atomic_write_file` internals and `queue.lock` against spec writers; whether the machine accepts `staged → running`. The three majors (1) to (3) were STAGED as PLAN-LB-198 on the operator's word (2026-12-05) and SHIPPED (#2105, merge `fdf17d43c`); the minors and the layer 1 and 2 notes stay unstaged. The shipped fix has its own open defects in the PLAN-LB-198 entry above. Full account: `landings/PLAN-LB-196.md`.
  [keep: open_item — minors and layer 1 and 2 notes unstaged; the shipped fix's own defect is the PLAN-LB-198 entry]
- **OPEN, MAJOR (layer 3) — PLAN-LB-190 landing (#2092, merge `52c4dfb8e`, `landings/PLAN-LB-190.md`): the disposition-first rule hides what it should report, and a blank-separated quote joins a pointer.** PLAN-LB-190 closed the two PLAN-LB-188 majors in the shapes its Done-whens named (an adjacent multi-line quote is one entry; a keep marker or pointer clears a foreign id) and left their neighbours. (1) `_disposition` runs before every unplaceable-reason check (`orchestrator.py:8863-8884`), so a pointer or any readable marker now clears `status_unknown`, `archive_unlisted`, `carrier_ambiguous` and `carrier_unreadable`, where the spec and `cleanup.md:206` state the path for a foreign id only; (2) `carried_only` is true only for a read carrier (`:8715-8722`), so `[keep: live_plan_not_carrying]` beside a read carrier plus an unreadable or second carrying spec reads `kept`, where base read `unclassified` (`keep_marker_contradictory` or `carrier_ambiguous`); (3) a quoted paragraph after a blank line joins the pointer entry above it (`:8529-8536`) and the pointer settles it, so `> ↪ Archived … § "H"`, a blank line, `> PLAN-99 regression still open` reads `relocated`. Minors (leads, not re-read): a nested `Relocated to …` note flips its parent (`:1074`), an unclosed quoted fence masks a later quoted pointer (`:3965`) and a 4-space-indented quoted fence is not masked (`:1199`), misplaced doc comments (`:1194`, `:1112-1119`), trailing-text markers widen false positives (`:8597`); layer-2: two of the seven reason tests were moved and green at base, no test pairs a marker with a `carrier_*` reason, the D5 tests pin a link not an absence. A fix plan only on the operator's word, and it settles first whether a disposition clears every unplaceable reason or only a foreign `no_row`; the correction point is `:8863-8884` and the `carried_only` derivation, and a blank line ends a quote entry. The closed PLAN-LB-188 account is at `history.md:3792`. Full account: `landings/PLAN-LB-190.md`.
  [keep: open_item — majors unstaged, fix plan only on the operator's word]
- **OPEN, MINOR (layer 1 scope gap, same class as the observed incident) — PLAN-LB-181 landing (#2069, `landings/PLAN-LB-181.md`): the Bash-timeout contract covers two documents; three more issue the same wait calls with no statement.** `branch-cleanup.md:1297-1301`, `workflow-pr-doctor/standards/automated-review-lifecycle.md:25-28` and `tools-integration-ci/standards/pr-review-operations.md:203-206` carry no `**Bash tool timeout**` statement and sit outside the guard's `_DOCS` (`test_review_wait_bash_timeout_statement.py:68-72`); four more documents show an executor-form wait call and no statement (leads, not located: `workflow-integration-github/SKILL.md`, `runbook-lane/SKILL.md`, `persona-plan-marshall-agent/standards/tool-usage-patterns.md`, `ref-workflow-architecture/standards/dispatch-walkthrough.md`). A correction (one statement per site, the guard's population widened) only on the operator's word. Companion minors on the landed text, none fails open on an observed input: the configured wait rendered where `SKILL.md:202` lowers the call's `--timeout`; the literal `--timeout {re_review_await_timeout_seconds}` in the re-review fences; a clamp comment that disagrees with `github_pr.py:3081-3082`; weak guard assertions and a 547-line module that narrates the incident; the unexplained `bot_completion` rewrite at `SKILL.md:421`, `:427`. The landing's `review_body_findings_handled` is not re-verified (the gate reads 0 of 8 and refuses on `body_findings_undisposed`). Full account: `history.md:3797`.
  [keep: open_item — three wait-call documents unstaged]
- **BACKLOG — PLAN-LB-175 landing minors** (`history.md:2534-2540`). `git-workflow.py:502` a manifest entry `default:` yields an empty accepted id; `:1306` an unvalidated `--step` is recorded as owner; `:859` the gate docstring says two signals, the verb reads three; the `default:code-review` replay is stated only at `functional-review.md:618` and unpinned; D2 names a verification-feedback dispatch that commits nothing. The operator decides.
  [keep: open_item — backlog, fix unstaged]
- **BACKLOG (PLAN-LB-124 L3-2) — minor** (`history.md:2541-2544`): a `-Dtest` run with `failIfNoSpecifiedTests=false` and "No tests to run." reads as success; fail-open only if Surefire prints that line for a missed selector. Not staged.
  [keep: open_item — backlog, fix unstaged]
- **BACKLOG — MEDIUM, known limit of PLAN-LB-100** (`history.md:2545-2555`): `_check_participation` binds to the provider merge candidate, `_head_binding_refusal` to the local head; the producer returns only the boolean `merge_candidate_sha_resolved`, so the fix needs a provider return-contract change. Also the merged re-entry `merge_mechanism` doc, merge-queue narration and `--plan-id` placement (cosmetic). The operator decides; the CodeRabbit follow-up question is unanswered.
  [keep: open_item — backlog, fix unstaged]
- **BACKLOG — MEDIUM, flat install blind spots** (`history.md:2556-2568`). R1 and R2 were fixed by PLAN-LB-97 (#1872). Open: R3 `scan_extensions --marketplace-path` expects a marketplace root; R4 `PM_MARKETPLACE_ROOT` has two incompatible meanings (`_doctor_shared` against `marketplace_paths`). Residue: non-raising lookups print only the nested path; the sibling-join guard misses for-over-parameter, f-string and `os.path.join`. Trigger: one runbook lane on the second machine decides whether R1 and R2 earn a plan.
  [keep: open_item — backlog, fix unstaged]
- **BACKLOG — MEDIUM, PLAN-LB-79 landing: a runbook landing's rule-check self-report is contradicted by its transcript** (`history.md:2597-2604`): mis-attributed refusals, 67 shell calls. Owners PLAN-LB-73 D4, PLAN-LB-69 D3, PLAN-LB-89 (a transcript-derived count by session tree). Trigger to retire: two consecutive runbook landings whose self-reports match their transcripts.
  [keep: open_item — backlog, fix unstaged]
- **BACKLOG — MEDIUM, PLAN-LB-48 landing (owner PLAN-LB-83)** (`history.md:2616-2630`): `_move_rule_to_end` can reverse a more specific rule (DF1); `to_opencode_grant` has no shell key (DF4); `bridge_drift` is wrong for a stub write and a hand edit, a non-UTF-8 `CLAUDE.md` crashes setup (DF3, DF2); the shell catch-all against the global deny is unverified (DF12, DF13). The root `opencode.json` permission.bash map is an operator decision. Retire each with PLAN-LB-83. **PARTLY CLOSED by handle-open on 2026-12-08 (confidence 75, re-read): the stale OpenCode 1 names in `target-rules/SKILL.md` are gone — it now names `shell` (`:15`, `:28`), `subagent` (`:19`) and detects drift by content sha256 (`:34`); DF1 to DF4, DF12 and DF13 and the `opencode.json` map were not re-read.**
  [keep: open_item — backlog, fix unstaged]
- **BACKLOG — MEDIUM, PLAN-LB-70 mechanisms that never reach (owner PLAN-LB-75)** (`history.md:2631-2636`): the triage source is not drop-aware, `criteria_gate` is not persisted, `criteria-refreeze-authorize` is wired into no workflow, `worktree_unresolved` hides plans without a worktree, per-function matching misses class methods and delete-and-compensate moves, `triage.md` and `review-rubric.md` contradict the code.
  [keep: open_item — backlog, fix unstaged]
- **BACKLOG — the classifier's architecture fallback can say docs-only for a path a reusable CI workflow would build** (`docs/x.asciidoc`; PLAN-LB-72 landing; `history.md:2646-2649`). Only the local build is skipped; the PR CI backstops it. An operator ruling is wanted: accept it, or fail closed (which defeats the docs-only path in this repository).
  [keep: open_item — operator ruling wanted, unstaged]
- **BACKLOG — a required review bot goes stale after a fix commit** pushed by any path without re-arming re-review (remainder after #1742, #1752; `history.md:2692-2697`): `re_review_on_loopback` is read from the wrong source; a bot whose path filter excludes the whole diff is not counted expected-absent. No staged owner.
- **BACKLOG — free-text placeholders in workflow command templates are not shell-quoted** (`history.md:2728-2734`). PLAN-LB-37 fixed `functional-review.md` and `code-review.md`; left: `triage.md`, `verification-feedback.md` and the phase-6-finalize documents (`create-pr.md:182`, `:292`; `adr-propose.md:115`; `lessons-capture.md:170`; `push.md:168`). Lesson 2026-10-13-07-002. Unowned.
  [keep: open_item — backlog, fix unstaged]
- **BACKLOG — PLAN-LB-37 landing, unowned** (`history.md:2735-2751`): a required-bot size refusal loops instead of escalating (nearest owner PLAN-LB-31); a stacked landing's footprint is the last PR only; finalize re-fires leave no log rows; `manage-logging work/decision` exit 1 on a write failure (`manage-logging.py:197-220`, low); D13 partial (low); the plugin-cache sync does not prune the retired `ext-self-review` (low).
  [keep: open_item — backlog, fix unstaged]
- **BACKLOG — PLAN-LB-26 landing** (`history.md:2752-2759`): N1 to N4 regressions are owned by PLAN-LB-47; the review barrier counting a current-head quota refusal as participation is owned by PLAN-LB-55 D3 (`classify_bot` checks participation first). Medium and low items were dropped 2026-10-15. The closure of the owners is not confirmed here.
  [keep: open_item — backlog, fix unstaged]
- **BACKLOG — PLAN-LB-31 landing** (`history.md:2760-2770`): enrolment (D6, D7) and the durable measurement instrument are owned by PLAN-LB-57 (retired); functional review never checks Done-when outcome counts (owned by PLAN-LB-52 D1, D2); CodeRabbit Learning stays by operator decision. Owner closure not confirmed.
  [keep: open_item — backlog, fix unstaged]
- **ANSWERED IN PART 2026-11-18 — the lessons ingest (pm-mcp-core -030..-043)** (`history.md:2771-2816`). The High block is closed. Open medium and low items: the Sourcery "used its review budget" notice is unregistered (`sourcery.md:46`, `_github_pr.py:308`; a data-only fix); staged premises are not re-checked against sibling landings (-035); leaf phase skills self-transition before Q-Gate (-038; nearest PLAN-LB-55 D2); outline assessments miss files (-040); no declared task deferral (-041). **BACKLOG under the focus rule (operator, 2026-11-18)** — DECIDED 2026-11-30 (operator, handle-open): only medium and low items remain, so the entry is no longer walked and re-enters when one of the five shows a high or blocking effect; none of the five claims was re-read in this run. Follow-up named, NOT staged: the Sourcery notice registration is a data-only fix that rides the next plan editing the review-bot registry (`sourcery.md`, `_github_pr.py`); see `## Decisions`.
  [keep: open_item — backlog, fix unstaged]
- **BACKLOG — MEDIUM: PLAN-LB-47 D5 is unwired** (`history.md:2817-2821`). The squash-message rule (`branch-cleanup.md:1615-1635`) has no command; `ensure_project_trailer` (`git-workflow.py:283-299`) is called only from a test; every merge-queue squash takes the PR page body (footer, duplicate Intent, CodeRabbit block, an extra `Co-authored-by`).
  [keep: open_item — backlog, fix unstaged]
- **BACKLOG — MEDIUM (PLAN-LB-54): the widened outline metadata parser** (`_plan_parsing.py:325`) leaks bold markers into values, keeps the case of bold keys, no longer reads `domain:` after a blank line or indented (`history.md:2829-2835`); it affects every `extract_deliverables` caller; no `test_plan_parsing.py` case. **PARTLY CLOSED by handle-open on 2026-12-08 (confidence 75, re-read `manage-solution-outline/scripts/_plan_parsing.py:353-374`): bold markers no longer leak into values (the key pattern consumes `**` on both sides) and a blank line between the header and the first bullet is accepted. Remaining: the key case is kept, a blank or indented line between bullets ends the block, and no `test_plan_parsing.py` case was found (the search was not re-run); the cite `:325` is the call site.**
  [keep: open_item — backlog, fix unstaged]
- **BACKLOG — MEDIUM (PLAN-LB-64): the clobber report misleads** (`history.md:2836-2843`): a stub written by setup is reported clobbered; the restore command `./install.sh --emit-rules` (`configure_harness.py:65`) does not exist in consumer projects; a stub bridge is healed silently; `configure_harness` returns success when `setup_failed` is true.
  [keep: open_item — backlog, fix unstaged]
- **BACKLOG — MEDIUM (PLAN-LB-64): a dead enforcement call** (`configure_harness.py:197`; `opencode_enforcement_apply` exists in no runtime and is skipped by `hasattr`); `doc/developer/opencode.adoc:272` claims it runs; the OpenCode `guard.js` is installed only by wizard Step 14b (`history.md:2844-2848`). Either implement the method or drop the call and the claim.
  [keep: open_item — backlog, fix unstaged]
- **BACKLOG (HEADLINE CLOSED — handle-open 2026-12-16, confidence 80, see the `## Decisions` entry of that date: `generate_executor.py:3459-3578` `cmd_recover` runs by direct script path, regenerates from the newest cache and re-probes, commit `aa804dccf` #1851) — HIGH (operator elevated), PLAN-LB-63: the executor import recovery WAS inert** (`upgrade.py` probe runs only via the executor, `upgrade-flow.md:87-89`; `history.md:2849-2861`). Staged as PLAN-LB-43 D3 with a re-probe and an overwritten warning (ship not confirmed here). Not staged, low: `dead_sweep` resolved on an empty step map; one unreadable document disables the sweep; `dead_removed_steps` unread; a stale sync-defaults contract.
  [keep: open_item — backlog, fix unstaged]
- **BACKLOG (HEADLINE CLOSED — handle-open 2026-12-16, confidence 82, see the `## Decisions` entry of that date: `runbook_lane.py:937-1014` `_resolve_build` takes each canonical's `executable` from `resolve_command` with no composed `--command-args`, commit `9a23d41e9` #1834) — MEDIUM (PLAN-LB-66)** (`history.md:2862-2874`): `runbook_lane.py:192-195` passed canonical build names as `--command-args`, invalid for Maven, npm and Gradle; the Claude guard check is a false positive (any PreToolUse hook reads `guard: present`). Low: the stamp doc and docstring disagree, a double listing in `owed_landing`, a cwd-relative `resume-summary`, an unknown bot gives an empty trigger, the `orchestrator.py:5726` worktree-epic-scoping finding.
  [keep: open_item — backlog, fix unstaged]
- **BACKLOG — medium and low items recorded with evidence in `backlog.md`** (sections 1.12+, 2.3+, 3.2+, 4.7+, 5), owned by no staged plan (`history.md:2878-2880`). Promote an item into a plan spec when it starts to hurt; re-verify at HEAD first.
- **BACKLOG — 35 active lessons have no router beyond `lessons-routing`** (`history.md:2881-2885`): live-defect lessons were folded into specs and `backlog.md`; lessons 2026-09-27-07-001 and 2026-10-02-21-006 (fixed defects) should be retired; 2026-09-27-19-001 has no metadata header. Housekeeping owed.
- **BACKLOG, unverified at 0.1.1867 — the outline leaf has no signal for an ambiguous change type** (`history.md:2886-2895`): `change-type-heuristic` tie; the `phase-3-outline` Step 4b dispatch is not issuable; `planning-outline.md` Step 2 has no handler; `outline-workflow-detail.md` lists one skill for `detect-change-type` where Inputs require three. Stage if it recurs.
- **BACKLOG — a routed build leaves no `kind=build` ledger row visible to the plan** (`history.md:2896-2926`). Cause read in code at `c9738952a`: `resolve_ledger_path` resolves from the working directory, so the ledger is per-worktree; `_append_gate_build_row` (`_build_execute_factory.py:536-541`) writes no worktree SHA and a `None` duration, so freshness never matches. The duration half is owned by PLAN-LB-87 D2; the daemon working-tree half is unowned; not reproduced by a run.
  [keep: open_item — backlog, fix unstaged]
- **BACKLOG, narrow, none wrong-green — the direct build path's signal handling** (`_build_execute.py`; `history.md:2927-2940`): `_signal_build_group` suppresses only `ProcessLookupError` (a permission error reads as error, not timeout); the grace waits on the group leader only; handlers installed after the child starts leave an unbounded build. Unowned.
- **BACKLOG, not reproduced — `sync.py --repin`** (`marketplace/targets/sync.py:855-861`) passes the one synced version as the target for every registry bundle, so `--bundles X --repin` can repin other bundles (`history.md:2941-2944`).
- **BACKLOG — symlink handling in the sync has three gaps (PLAN-LB-29)** (`history.md:2945-2951`): a check-to-write window in `registry_pin.py`, `sync.py`, `cache_sync.py` with no no-follow open; `variant_emitter.py` files write via a bare `write_text` when called directly; a slash-bearing version string is checked for containment, not for an intermediate link. Unowned.
  [keep: open_item — backlog, fix unstaged]
- **BACKLOG — participation credit ignores an in-progress review** (`github_pr.py:1938-2033` never applies `read_bot_in_progress` or a completion check), so an edited marker-bearing pre-existing bot comment is credited while the review runs (seen on #1752; `history.md:2952-2959`). Lesson 2026-10-12-05-002. Unowned.
- **BACKLOG, latent — a "fixed" reply is held forever on a repository without CI** (`_pr_head_ci_hold_reason`, `github_pr.py` about 3135; `--send-unstamped-fixed` does not release a stamped finding; `history.md:2960-2967`). Also a fixed 60 s wake margin with no jitter; the over-budget escalation is only an instruction in item 7a. Unowned.
- **BACKLOG — a dependency-floor bump can land with a stale `uv.lock`** (Dependabot #1743 and #1744; every later build re-locked 353 lines; `history.md:2968-2975`). Fixed for now by the PLAN-LB-38 commit; the cause (no stale-lock check on the bump path, a silent re-locking build) is open. Lesson 2026-10-12-05-001. Unowned.
  [keep: open_item — backlog, fix unstaged]
- **BACKLOG (PLAN-LB-32 delta rule)** (`history.md:2985-3002`): `affected_lessons.py:245`, `:339` decide "edited since last firing" by mtime, so restore-from-plan lessons are never judged (the spec required a content hash); the empty-corpus exit records no firing time; unconfirmed: a bundles root found from the cwd falls back to a full run; `recipe-plan-review/SKILL.md:70`, `:86` name the retired `modified_files`. Unowned.
  [keep: open_item — backlog, fix unstaged]
- **BACKLOG — leaf test scope is narrowed only inside one bundle** (`_test_scope_divergence.py:489-498`, `:116`; `history.md:3003-3022`): `marketplace/targets` and multi-module footprints still run whole-tree; no script calls `architecture resolve --narrow-unit`; root-level tests (`test/test_harness_shape_guards.py`) run only in whole-tree runs, so the pre-push gate failed late on this (PLAN-LB-25, 34, 38). Lesson 2026-10-11-16-003. Unowned.
  [keep: open_item — backlog, fix unstaged]
- **BACKLOG, low likelihood — accepted residual of PLAN-LB-25: merge-lock ownership is keyed on `plan_id`, not session** (`history.md:3023-3031`): a second finalize session is admitted as `already_held` (`merge_lock.py:1497-1498`), either release removes the other's lock (`:1922-1939`); `branch-cleanup.md:1688-1693` releases after an enqueue already released. Lesson 2026-10-11-16-004 proposes an acquisition token. Unowned.
  [keep: open_item — backlog, fix unstaged]
- **BACKLOG — leaves fall back to `git grep`** because Grep and Glob are not granted to them (`history.md:3032-3036`); `architecture search --content` gives a file but no line and skips `.claude/**`. Lesson 2026-10-10-20-008. Unowned.
- **BACKLOG (PLAN-LB-28 test ladder)** (`history.md:3037-3045`): a Maven consumer keeps `test -pl X -am` until discovery is re-run there after the harness sync (an operator step per consumer); detection reads only a module's own dependencies; a truncated reactor log is summed and stamped measured; epilogue lines (`Failures:`, `COMPILATION ERROR :`) are still filed as issues. Unowned.
  [keep: open_item — backlog, fix unstaged]
- **BACKLOG, seen once — a flaky test in the merge group** (`history.md:3046-3049`): `test_decision_rules_early.py::TestEarlyTerminateTaskQueueGuard::test_falls_through_when_task_queue_in_progress` failed with a `FileNotFoundError` on a temp-file rename in a shared scratch directory; a re-enqueue passed.
- **BACKLOG (partly closed by PLAN-LB-33) — per-task tests have no runnable scope outside `marketplace/bundles/` and bundle-named test directories** (`_test_scope_divergence.py` `_module_for_path`; `history.md:3050-3069`); the whole-tree fallback is too long for a dispatched step (PLAN-LB-29: 11 of 17 dispatches, 3.9M tokens; PLAN-LB-23: 5 of 7). Lessons 2026-10-09-13-001, 2026-10-09-15-001. Unowned.
  [keep: open_item — backlog, fix unstaged]
- **OPEN, high — a Sonar read answers `undecidable` on a docs-only head of a consumer whose CI skips the build** (pm-mcp-clients #500; `history.md:3104-3105`). **BACKLOG under the focus rule (operator, 2026-11-18)**; Sonar is not enabled for this repository, so the defect is in the lane text Sonar-enabled projects consume. **RE-GROUNDED 2026-11-30 (handle-open, at HEAD, `runbook_lane.py:1804-1825`, `:2169-2189`):** a delegating consumer with a literal `skip-on-docs-only: true` and no `paths-ignore` gets every path `buildable` with the delegation named and the stale-delta verdict `undecidable_read`, non-retryable; PLAN-LB-184 D8 (#2077) shipped the stale-sentence correction and the job-level `uses:` delegation fix (a flow-style or quoted `uses:` is read as not detected, lead, `:1490`). **RECURRENCE 2026-11-30 (inbox `rb-v2-224-work-package-owners-of-2026-11-28-001`; the re-entry trigger fired):** a Sonar-enabled consumer (PLAN-V2-224 of another repository, PRs #674 and #676) reports the shape on a documents-only runbook-lane plan: CI skips `build / sonar-build` for the docs-only head, no analysis exists for the head, every `read_open_issues` read answers `undecidable` with reason `analysis_revision_unavailable`, and the lane's step 4 makes that a permanent "do not merge" with no exit. The sender asks for (1) a distinct status or `not_applicable` for a head the project's footprint rule classifies as not built, (2) a statement in the lane's section 7 of whether this read is a blocker or an operator decision with the count `unknown`, (3) the exit a docs-only plan takes. Not asked: any change to the dismissal rule or to the fail-closed read of an analysed head. Re-read: `SKILL.md:848-867`; section 7 and the PR evidence were NOT re-read, so the sender's claims are leads. The blocking effect is a permanent merge block, so the defect is no longer under the focus-rule marker for a docs-only plan on a Sonar-enabled consumer; it is NOT staged: the operator words the staging (the shape fits PLAN-LB-184's `runbook_lane.py` and `SKILL.md` deliverable or its own plan), re-grounding at HEAD first. Full account: `history.md:3887`.
  [keep: open_item — fix unstaged, the operator words the staging; cites a plan id another repository owns]
- **MAJOR — PLAN-LB-171 landing: items (2) to (5) shipped in PLAN-LB-172 D2 to D4 (#2036); still open is item (1)** (`history.md:3109`): the PR #2033 body and squash message `c22d103fb` describe a dropped delegated branch; a corrected body is the operator's call and the squash message cannot be edited; re-staging D1 is the operator's word. Unverified leads (L2-4, L2-7, L3-3, L3-5 to L3-8) are kept in the Watch. **BACKLOG under the focus rule (operator, 2026-11-18)** — DECIDED 2026-11-30 (operator, handle-open): item (1) is merged text and stays the operator's call; the two follow-ups folded into PLAN-LB-184 both shipped (#2077, D8; see `## Decisions`). Full account: `history.md:3890`.
  [keep: open_item — merged text is the operator's call]

## Settled by the operator's focus order on 2026-12-16: Watches that are neither high nor critical

Every Watch entry of `epic.md` relocated here verbatim in ledger order on the same operator order; the four `## Watches` pointers to earlier relocations stay at their origin. A watch re-enters `epic.md` when its trigger fires.

- **Merge-queue timeout in an untouched test dequeued PLAN-LB-200's PR twice (lead, from `landings/PLAN-LB-200.md`, observed 2026-12-08)** — the lane's residue says the merge queue's merge-group CI failed twice on `test/plan-marshall/tools-script-executor/test_executor_recovery.py::test_the_printed_command_recovers_the_executor`, a 300 s pytest timeout (its setup alone is said to take about 186 s on that runner), and passed on the third attempt (run `48032527836`, read as `success`); the same test passed on the PR head's own CI. UNVERIFIED: the two failed merge-group runs were not read, so the test, the timing and the runner are the lane's account. If it recurs it dequeues any plan's PR and costs a retry each time, so it is a candidate for its own fix. Retire when the failed runs are read and either refute it or a plan fixes it.
  [keep: open_item — a lead until the failed merge-group runs are read; not staged]
- **PLAN-LB-179 landing layer-3 leads** (`landings/PLAN-LB-179.md`). The cleanup half is RETIRED by handle-open on 2026-12-08 (confidence 90, threshold 70; see the `## Decisions` entry of that date): the lane's base-evidence worktree is gone, `git worktree list` shows only `main` and `_orchestrator` and `.plan/local/worktrees` holds only `_orchestrator` (both re-read; who removed it was not read). Unverified leads from the landing's layer 3: whether a `marshal.json` written before `max_wait_iterations` existed resolves it to 3; whether any consumer branches on the new `renewed` verdict; residual readers of `attempts_for_pr` or code iterating `loop_back_budgets` that would mishandle a `#await` key.
  [keep: open_item — the three layer-3 leads of the PLAN-LB-179 landing are unverified and no plan carries them]

Every entry below is open in some part. Unless it says otherwise it is a BACKLOG minor under the focus rule (operator, 2026-11-18; `history.md:1762-1769`): none fails open on an observed input, each retires when a plan that edits those files fixes the item, and the operator decides staging. The full lists are at the cited ranges. Entries from the PLAN-LB-172 era note what PLAN-LB-172 (#2036) already took; the fixes were not re-verified item by item.

- **Agent-file hygiene sweep reads too little (inbox `claude-md-best-practices-ingestion-2026-11-30-001`, PR #220 of plan-marshall-documentation)** — BACKLOG under the focus rule (operator, 2026-11-18): an improvement to a sweep, not a blocker; re-enters on a high or blocking effect or when a plan edits these files. Holds at HEAD: discovery takes two names (`_analyze_agentfile_shared.py:32`, `:55-74`; `recipe-agentfile-hygiene/SKILL.md:45-50`); the rubric's remediation does not say a demotion pointer must not be an `@path` import (`rubric.md:46`; recipe `SKILL.md:82`); the rubric and recipe call every nested `CLAUDE.md` always-on (`rubric.md:3`, `:7`; `SKILL.md:11`). The sender's vendor-side facts (`.claude/rules/**`, `paths:` frontmatter, `@path` imports) were not measured here. Sender's actions: widen discovery to `.claude/rules/**/*.md` and follow imports; state the pointer is a plain reference; separate launch-loaded from area-loaded files; one plan on `plugin-doctor`, the recipe and the rubric. Full account: `history.md:3904`.
- **PLAN-LB-178 landing minors (#2065, `landings/PLAN-LB-178.md`)** — BACKLOG under the focus rule: none fails open; they ride a plan that edits the guard test. `test_qgate_add_documented_vocabulary.py:290-291` skips an ALL-CAPS value outside its flag's vocabulary, `:376-378` asserts an identity that cannot fail, `:445` implies guarded prose sites the extractor probably does not read (lead, `_INVOCATION` at `:70`); the bare `{severity}` placeholder shape is outside the guard; pre-existing: `phase-3-outline/standards/outline-workflow-detail.md:677` says `severity: blocking` for `architecture-mismatch`. Full account: `history.md:3905`.
  [keep: open_item — minor, rides a plan on these files]
- **PLAN-LB-174 landing (#2042, 2026-11-21)** (`history.md:3617-3624`). **The two majors and the status-line supplement minor SHIPPED in PLAN-LB-184 D7 (#2077; the leaf of that landing read the fix at `runbook_lane.py:1350-1384`; a symlinked `.github` parent is still followed, see the PLAN-LB-184 Open Defect).** Left: a drive-by in `phase-4-plan/SKILL.md:752` against `:767`; a declared-zero count hardening candidate (`:3829`); leaf-only items. Retire when a plan on those files fixes them or the operator rules them out.
  [keep: open_item — minor, rides a plan on these files]
- **Landing minors of PLAN-LB-115 to 171, one gist each (BACKLOG under the focus rule; none fails open on an observed input; each retires with a plan that edits those files; the full lists are at the cited ranges).** 171 (`history.md:3125`): no test feeds a quoted path to `_delta_paths` (`runbook_lane.py:1838`). 170 (`:3127`): `kinds[]` unpinned, the stale `manage-config/SKILL.md:1165`, `get` crashes on a non-object `plan` block (`_cmd_quality_phases.py:562`). 168 (`:3129`): the inline status supplement is built before the combined cap check (`runbook_lane.py:4386-4396`). 167 (`:3130`): quoted non-ASCII paths read `buildable` (`:1829-1832`). 165 (`:3131`): `ext-point-domain-verb.md:110` lost the ADR-010 rationale. 162 to 166 (`:3132`): `marshalld.py:801`, `:813`, `:844-853` hard-codes `.plan`; `O_NOFOLLOW` on the leaf only. PRs #1986 and #1987 (`:3134-3155`): `apply-changes` gate sentences after fences, `targets/README.md:200`, no failed-executor-regeneration rule; the self-invocation question is operator-only. 136 (`:3156-3173`): the bridge symlink and `_bridge_mode` fallback (`standing_rules_bridge.py:103`, `:114-128`). 148 (`:3174-3183`): change-history wording at `github_re_review.py:121`. 133, 134 and 138 (`:3184-3202`): `author-verdict` without `validate`, `_patterns_overlap` takes a literal.
  [keep: open_item — minor, rides a plan on these files]
- **Landing minors of PLAN-LB-115 to 132, one gist each (same disposition as the entry above; ride the next plan on the same file).** 132 (`history.md:3203-3215`): a legacy pre-stamp row makes `participation_scope_ambiguous` refuse for good (`pre_merge_gate.py:1043-1060`), `foreign_stored_findings` is consumed nowhere (`review_completeness.py:1264`). 128 (`:3216-3227`): the clean verdict is a substring test (`github_pr.py:379`), a scalar `concern_section_headings` disables the veto silently (`bot_registry.py:824-825`). 131 (`:3228-3240`): `landing-state` reads `merged` from the declared name alone (`_github_pr.py:1727-1738`). 141 (`:3241-3249`): the tempdir-teardown sweep over-credits teardown shapes (`test_tempdir_teardown.py:43`); trigger: a live `guard-node-*` count after the next suite run. 130 (`:3250-3258`): the unknown-notation rule is too permissive (`_freshness_crosscheck.py:852-853`). 129 (`:3259-3272`): the declared count wins over row markers (`runbook_lane.py:2538-2539`). 126 (`:3273-3282`): `cmd_commit` reports no `ledger_*` key for an unknown phase or an unreadable SHA. 116 and 127 (`:3283-3292`): a silent zero for a prose-only body. 115, 124 and 125 (`:3293-3299`): the carry predicate is read at submit time.
  [keep: open_item — minor, rides a plan on these files]
- **PLAN-LB-123: the B7 hand-back credit is a count, not a task match** (`_tasks_query.py:667`; `history.md:3300-3309`): a non-owed stalled task beside an unrelated hand-back reads `verification_handback`, and an outliving build repeats dispatch with no memory; neither is shown reachable, both fail toward one more dispatch. Trigger: a run shows the shape (then stage a fix carrying the task id) or the leaf contract carries it.
  [keep: open_item — trigger not fired, watch kept]
- **PLAN-LB-100 process lesson** (`history.md:3310-3320`): an orchestrator-side config edit left uncommitted in the shared main checkout blocked a lane's switch-and-pull; twice the checkout flipped from a chore branch to main (cause unestablished). Habit: check the branch before every git step and commit an edit with the change. No deliverable; retire at the operator's word or when no recurrence is seen.
  [keep: open_item — trigger not fired, watch kept]
- **PLAN-LB-97: a lane regenerated the shared main `.plan/execute-script.py` from a scratch worktree and broke a concurrent lane** (`history.md:3332-3344`); the PLAN-LB-93 D4 guard covers tracked files only, not the untracked executor. One occurrence, explained. Trigger: a recurrence stages a rule; the operator decides.
  [keep: open_item — trigger not fired, watch kept]
- **Harness install lags the source** (OpenCode runbook lane behind LB-59, 74, 68; `history.md:3345-3361`). The 2026-10-23 check was met for that cycle but the sync itself was not observed. Trigger: before each runbook-lane emit, re-run the content check of the installed lane `~/.config/opencode/skills/plan-marshall-runbook-lane/SKILL.md` against main (not a blind sync). Retire when `/sync-harnesses --target opencode` has run and the lane was read against main.
- **Defects shipped in PLAN-LB-59, 74 and 76 with fix-forward owners** (`history.md:3362-3386`). Left: a late success after a successor replaced the token still reports `success` (minor), `create --force` leaves `work/criteria-snapshot.json`; PLAN-LB-80 owns 76's residue (the veto fails open on an unreadable config, `extension_base.py:783-798`, `_cmd_enrich.py:410-422`; four bypassing verbs). Retire each with its plan; PLAN-LB-80's status was not verified here.
  [keep: open_item — fix-forward owners not confirmed shipped]
- **PLAN-LB-24 rate-window recovery has not been seen working live** (`history.md:3422-3426`; its own PR recovered by hand). Trigger: the next landing whose review met a CodeRabbit quota refusal; read whether item 7a waited and re-dispatched without an operator step. Retire on one clean recovery.
  [keep: open_item — trigger not fired, watch kept]
- **The archived-epic tree left `main`** (#1717, `1e556f15d`; `history.md:3457-3461`): claims in live specs that cite `.plan/archived-orchestrators/` can no longer be read here. Trigger: a launched plan's outline reports such a claim unreadable; point it at the telemetry repository.
- **Harness installs lag the source after a landing because the repin is off by default** (`registry-repin` disabled; finalize reports `behind`; PLAN-LB-23's orchestrator used a stale workflow document; `history.md:3462-3469`). Trigger: read the sync's `registry_parity` before trusting new skill text; the operator decides the setting per machine; retire then.
  [keep: open_item — operator setting per machine]
- **`plan-pr-078-review-bot-fleet-opt-in` is still listed in progress at finalize** with a dead worktree pointer, the archive step never run; four consumer checkouts sit on its merged branch (`history.md:3470-3475`). Trigger: clean up by hand, or when the worktree-pointer fix (`backlog.md` section 1.14) is promoted.
- **Guard-less harness: main-checkout rules are unenforced** (`history.md:3476-3501`). The merge-head half is decided and the guard-present mechanism was retired by R7. Open: on a harness with no guard, runs edit the main checkout before creating a worktree (`guard.js` scopes only R3 for write tools). Trigger to retire: a consumer landing on a guard-less harness reports no main-checkout edit across three runs.
- **PLAN-LB-49: a finalize step ran `./pw generate --target` directly** when the `generate-claude` canonical failed to resolve, against the build-command rule (`history.md:3529-3534`). One instance, owned by PLAN-LB-87 D4. Trigger: a second finalize step falling back to a hard-coded command makes it an Open Defect with a rule-check line.
  [keep: open_item — trigger not fired, watch kept]
- **PLAN-LB-49: a code review closed at its round cap by operator override twice without a confirming round;** 14 task self-reports cite compile runs as proof of behaviour (`history.md:3535-3540`). Recorded to read later grades against. No deliverable. Retire when a landing closes its code review with a confirming round.
  [keep: open_item — record kept to read later grades against]
- **Drain of lessons-routing 087 to 095** (`history.md:3541-3584`): 087, 088, 090b, 092 and 093 were staged and shipped, 089 and 095 discarded, 094 reworded via PLAN-LB-165. Open: `-091` recurrence evidence for six owned subjects (no CI verb reads a main run by merge commit; `manage-solution-outline --number`; the `--participated-bots` pair syntax); the sender claims were not re-read. Retire when each owner subject ships or the operator rules it out; reopen 095 on the operator's wish.
  [keep: open_item — owner subjects not yet shipped]
- **PLAN-LB-160 landing minors** (#2012, none fails open; `history.md:3585-3599`): `git-workflow.py:1243-1259`, `:1314-1319` (no `ledger_recorded` when `rev-parse HEAD` fails); `phase-5-execute/SKILL.md:812-819` a stale `--output` file; `manage-change-ledger/SKILL.md:246` refusal code; the main-resident set is stated three ways; three weak tests; the first-parent pattern is unread (`_references_core.py`, `analyze-logs.py`). Ride a later plan only if it edits the same files.
  [keep: open_item — minor, rides a plan on these files]
- **Two signals from the PLAN-LB-161 lane** (`history.md:3600-3607`). (1) CodeRabbit's `unchanged_files_carry_forward` marker is not accepted by the `review-gate` finished-review predicate (it cost one operator question); a recurrence triggers a plan. (2) A full `module-tests` run reported passed 34122 yet exited 1 from `test_target_tree_foundational_skill_freshness.py` (a parallel target-generation flake, not reproduced).
  [keep: open_item — a recurrence triggers a plan]

## Settled by handle-open on 2026-12-16: the PR #2028 body

PR #2028 (merge `c35f23c126a7e5e8afa2fc658e67293a252cc5cc`) is titled "fix(runbook-lane): decide a stale Sonar analysis from the analysed head" but its body describes the `criteria-authorize --decision-type rewrite|retirement` fix (deliverables D1 to D4, failing run at `46d3308ea`); only the CodeRabbit release-notes block matches the title. The squash message carries the same text. Read through the CI abstraction on 2026-12-16. The operator retired the entry (proposal 2) without editing the PR: the record is wrong, behaviour is unaffected, and whether the shared slot caused it (`ci_base.py:213-218`) stays a hypothesis. The Open Defect entry "PLAN-LB-171 shipped D3 and D2(a); the remainder" is marked retired in place and is relocated by the next cleanup.

## Settled by handle-open on 2026-12-17 and analyze on 2026-12-18: Open Defects closed by PLAN-LB-215, PLAN-LB-216, PLAN-LB-217 and PLAN-LB-219

Eight Open Defect entries retired in place by the `handle-open` run of 2026-12-17 (seven) and the PLAN-LB-219 `analyze` of 2026-12-18 (one), each on a positive account re-read at the HEAD the entry names, relocated here verbatim from `epic.md` `## Open Defects` by the following `cleanup`. The `## Decisions` entries of those two dates carry the decisions; the minors each carrier left are in its `landings/PLAN-LB-NNN.md`.

- **RETIRED by handle-open 2026-12-17 (confidence 85, positive account: PLAN-LB-216 D1, #2156, merge `7dbc815f9`; `branch-cleanup.md:1972` releases the merge mutex before the post-merge CI wait, `:1986` never re-acquires it and `:2145` re-asserts the release, re-read at HEAD `d8a83ed53`; the residue is the minors in `landings/PLAN-LB-216.md`; see `## Decisions`) — formerly OPEN, HIGH — CONFIRMED by handle-open 2026-12-16 (confidence 78; follow-up named in that `## Decisions` entry, staging is the operator's word) (operator ruling in lessons-routing, borderline medium/high; inbox `lessons-routing-126`, read at HEAD `cfbffc478` on 2026-12-16) — the post-merge CI wait holds the merge mutex through every check, including a long non-deciding benchmark workflow.** `branch-cleanup.md:1961-1976` ("Wait for Merge CI") runs `ci checks wait --pr-number {pr} --adaptive` with no filter for required or deciding checks, and a post-merge failure only logs a WARNING and continues; the merge-lock release sits at `:2118-2125`, AFTER `switch-and-pull`, so the lock is held through the wait; the default `merge_hold_window: full_window_release_at_waits` states it is held "through the CI gate, merge, and merge-CI-wait" (`:44`) and the hold is bounded only by `merge_hold_budget_seconds` (default 3600), so one slow workflow can stall every other plan's merge for up to an hour. All three ordering facts are re-read here. Not verified: the consumer's evidence (TokenSheriff #995 held about 18 minutes behind a JMH run, #997 the same shape; title-token timestamps) is the consumer's report and cannot be re-checked from this repository; the earlier "cost only" grading of the same subject named no lock hold. The suggested change (wait only for the required checks, name the long-running workflows that are not awaited, release the mutex before any post-merge wait, since the head-dependent verdicts are settled once the merge has landed) is the sender's and is not endorsed here. Not tracked by any plan: PLAN-LB-214 sizes the pre-merge CI-complete wait (`ci_complete_precondition.py`), a different wait. **Recorded as `observed`; NOT staged — the `default` profile stages nothing without the operator's word. One surface if staged (`branch-cleanup.md`, the `checks wait` call and its tests).**
- **RETIRED by handle-open 2026-12-17 (confidence 84, positive account: PLAN-LB-216 D2 and D3, #2156, merge `7dbc815f9`; the stop fires only for a content conflict or an unreadable queue setting, `conflict_gate.py:462-480` and `:549-566`, and `review-gate --plan-id` maps body findings to per-comment lifecycle dispositions, `runbook_lane.py:5113-5133`, all re-read at HEAD `d8a83ed53`; a non-conflict `needs_user` keeps its own operator question and routes by the queue setting; the 216 minors are in `landings/PLAN-LB-216.md`; see `## Decisions`) — formerly OPEN, MAJOR (layer 3) — CONFIRMED by handle-open 2026-12-16 (confidence 80; follow-up named in that `## Decisions` entry, staging is the operator's word) — PLAN-LB-210 landing (#2141, merge `cfbffc478`, `landings/PLAN-LB-210.md`): beside a required merge queue the new stop route fires on every `needs_user` verdict, with no in-workflow exit.** `conflict_gate.py:380` makes `question_required` true for every `needs_user` and `:405` sets `queue_wait: forbidden` for each, not only for a content conflict; with `use_merge_queue` true the stop arm at `:404-415` returns `merge_route: stop` and drops the question. The default `no_overlap_only` threshold yields `needs_user` for `overlap_no_content_conflict`, `never` yields it for everything and a skipped classifier for `unclassified`; the queue path never rebases (`branch-cleanup.md:410`), so the next finalize sees the same overlap and stops again. Before the change the operator was asked and the run took `safe-merge`. By reading, not run; whether a queue-enabled repository meets it in practice needs a run. The spec's premise that `forbidden` means a content conflict the queue cannot resolve is the layer-1 root (L1-1). The same landing's D1 completes a landing only for a PR with zero body findings: `review_body_findings_handled` is measured against row-keyed dispositions and the lifecycle has none (`emit-landing.md:263-265`, `runbook_lane.py:4902-4911`), so a PR with body findings still drains `complete: false`. Layer-3 minors kept in the record: the stop contradicts the "mandatory when needs_user" prose (`branch-cleanup.md:314`, `:327`), the stop reason names a content conflict the classifier did not report, the stop names no step-record outcome (`:408`, `:1739`), "the same parser the merge gate uses" misdescribes the lifecycle gate (`emit-landing.md:247`). **Reported to the operator and NOT staged; a fix plan is one surface (`conflict_gate.py`, `branch-cleanup.md`, `emit-landing.md` and their tests) and needs the operator's word, including whether a non-conflict `needs_user` beside the queue should ask, rebase or stop.** Full account: `landings/PLAN-LB-210.md`.
- **RETIRED by handle-open 2026-12-17 (confidence 80, positive account: PLAN-LB-215 D1, #2154, merge `282ca6802`; a routed e2e step is kept by the pre-filter, `manage-execution-manifest.py:837-844`, and the tier resolve reads the `-pl`/`--projects` selection anywhere in the payload, `_manifest_rules.py:1203-1229`, re-read at HEAD `d8a83ed53`; the 215 minors, among them an unresolved selector keeping the command task-side, are in `landings/PLAN-LB-215.md`; see `## Decisions`) — formerly OPEN, MAJOR (layer 3) — CONFIRMED by handle-open 2026-12-16 (confidence 75; follow-up named in that `## Decisions` entry, staging is the operator's word) — PLAN-LB-209 landing (#2142, merge `11137cc57`, `landings/PLAN-LB-209.md`): a routed e2e command can be dropped entirely, and the tier resolve loses the Maven module identity.** (a) The routing pass removes an orchestrator-tier e2e command from the task and records it in `verification.routed_commands` (`manage-execution-manifest.py:1758`), then appends `verify:e2e`; the footprint pre-filter that runs after it (`:3060-3079`, `_apply_canonical_verify_inactive` `:831-836`) drops an e2e-role step when the live, non-empty footprint carries no e2e path. Trigger: a re-compose with a change under `web/` and a task that declares `verify -Pe2e -pl web-e2e -am`. Effect: no e2e step and no task command, the declared e2e build never runs — the objective's own "no e2e step composed", and against the spec's "never dropped" constraint; `decision-rules.md` § Idempotence documents the step drop as intended, the pruned task command is the loss. (b) The module token is taken only when the second argument does not start with `-` (`:1215`), and Maven's non-root canonicals are written `X -pl {path} -am` (not re-read), so the `-pl` value never reaches the resolve: the root module's canonical classifies a sub-module command, which routes a per-task test command to the end-of-phase whole-reactor `verify:module-tests` and gives a kept command the root's `bash_timeout_seconds`. By reading, not run. Layer-3 minors kept in the record: an escalation beside an owed task gets no credit (`_tasks_query.py:685`), the one-task credit is a count and can cover a stalled neighbour, the verb fallback reports another command's tier (`:1226-1232`), the module-restriction rule is applied inconsistently (`:1665-1702`), comment and restated-list drift, and untested branches. Not shown by reading: whether the Maven `e2e` canonical resolves with no `--module` where only one module declares the profile (`_maven_cmd_discover.py:1318-1326`), which decides whether D1 composes in a typical layout. The `compile` / `test-compile` carve-out stays unchanged here and feeds decision (c) of the PLAN-LB-208 entry below. **Reported to the operator and NOT staged; a fix plan is one surface (`manage-execution-manifest.py`, `_manifest_rules.py` and their tests) and needs the operator's word.** Full account: `landings/PLAN-LB-209.md`.
- **RETIRED by handle-open 2026-12-17 (confidence 74, positive account: part (c) is carried by PLAN-LB-215 D2, `compile` and `test-compile` are in the verb-to-step table, `_manifest_rules.py:1090-1091`, re-read at HEAD `d8a83ed53`, and parts (a) and (b) shipped as PLAN-LB-214 on 2026-12-16, `landings/PLAN-LB-214.md`, whose code was not re-read in this run; the kept minors stay in `landings/PLAN-LB-208.md`; see `## Decisions`) — formerly OPEN, MAJOR (layer 1) — (c) DECIDED by the operator in handle-open 2026-12-16 (proposal 1: route `compile` and `test-compile` through the same orchestrator handback as every other build, removing the task-side carve-out; follow-up named in that `## Decisions` entry, staging is the operator's word; `HARNESS_FOREGROUND_WINDOW_SECONDS = 180` at `claude_runtime.py:101` and the floored stamp at `_cmd_client_build.py:407-415` re-read) — PLAN-LB-208 landing (#2139, merge `138cee3cb`, `landings/PLAN-LB-208.md`): the foreground window sizes only two of the result-bearing waits, and no build can be `per_task` on Claude.** (a) `github_pr bot_completion` keeps a fixed 480 s per-call clamp, scoped out by the plan's own D3 (`automatic-review/SKILL.md:200`, `:421`, the latter still saying the call "returns before the host's per-call limit"); (b) the CI-complete wait stays ceiling-derived, `_MAX_INNER_WAIT_SECONDS` = 600 − 30 − 1 = 569 s (`ci_complete_precondition.py:223-224`), far past the 180 s window; the lane also names the runbook-lane Sonar budget at ceiling − margin; (c) every build engine floors its stamp at its minimum timeout (330 or 360 s with the buffer, `_cmd_client_build.py:414`) and the Claude window is 180 s (`claude_runtime.py:101`), so `per_task` is unreachable for a measured build there and every Bucket B build, compile included, is orchestrator-tier while the manifest composer keeps compile and test-compile on the task with no resolvable handback (CodeRabbit's major thread; PLAN-LB-209 leaves that carve-out unchanged). (a) and (b) are the failure the plan was written to end (`result_bearing_wait_backgrounded`), now narrowed to the sibling waits. The 180 s figure itself is the consumers' report, never measured. **(a) and (b) SHIPPED as PLAN-LB-214 (#2150, merge `c7a9523c1`, 2026-12-16, `landings/PLAN-LB-214.md`; no layer-3 major; the error-seam 630 s read named below is fixed there, and the exhausted-branch test gap is a layer-2 minor kept in the landing record); they were STAGED on the operator's word (2026-12-15, "stage the fix plan"; runbook lane, WS-04, four deliverables, seven files): the `bot_completion` per-call hold and the CI-complete clamp are sized against the window, a seam answer of `status: error` is bounded instead of lifting the wait to 630 s, the documents are brought in line, and the tests carry matched controls.** The runbook-lane Sonar CE budget (the third wait the 208 lane named) is left out on purpose: `runbook_lane.py` was in the declared surface of PLAN-LB-211 (shipped as #2146 on 2026-12-16). **(c) was decided and carried by PLAN-LB-215 deliverable 2, SHIPPED as #2154 (merge `282ca6802`, 2026-12-17, `landings/PLAN-LB-215.md`)**: `compile` and `test-compile` are on the verb fast path and in `_CANONICAL_TO_ROLE`, so an orchestrator-tier compile command routes to `verify:compile` (leaf-read, `_manifest_rules.py:1090-1091`, `_manifest_core.py:480-481`); the unresolved-module edge is a layer-3 minor in that record. Same-landing minors kept in `landings/PLAN-LB-208.md`: a silent broad `except Exception` at import (`_cmd_client_build.py:128`), an error seam read read as "no ceiling" lifting the CI wait to 630 s (`ci_complete_precondition.py:210`), and the tests that do not reach two refusal branches.
- **RETIRED by handle-open 2026-12-17 (confidence 76, positive account: PLAN-LB-215 D4, a checkout HEAD that differs from the closing head is refused before any hash, `_cmd_loop_back.py:686-704`, re-read at HEAD `d8a83ed53`; the `_evidence_root` guard and the missing refusal code are closed, leaf-read; the minors that remain (`accept-scope` stores a path as typed and returns success when every path is rejected, `review_support.py:685-704` re-read, and a window between the refusal and the hash) are in `landings/PLAN-LB-204.md` and `landings/PLAN-LB-215.md`; see `## Decisions`) — formerly OPEN, MAJOR (layer 3) — CONFIRMED by handle-open 2026-12-16 (confidence 76; follow-up named in that `## Decisions` entry, staging is the operator's word) — PLAN-LB-204 landing (#2120, merge `faf6e5c06`, `landings/PLAN-LB-204.md`): an accepted unrequested change binds to the live working-tree bytes, not to the reviewed commit, so content committed after the review can be accepted unseen.** `_accepted_scope_entries_for_accept` hashes the live tree (`file_content_hash(root, path)`, `_cmd_loop_back.py:724`); the close's guards compare only the operator's `--head` with the review's recorded head (`:862`, `:957-970`) and look for uncommitted edits to the named files (`:678`); nothing compares the checkout's actual HEAD with `--head` (all re-read). Trigger: the review is validated at A, a commit B changes a named file, the operator closes with `--head A`. Effect: B's bytes are recorded as accepted content nobody reviewed, and the acceptance persists across rounds, against the spec's constraint that an acceptance applies only to the hash it was recorded at; the `weakened_test` arm of the same close reads the committed tree at the head instead (`:1024`, leaf, not re-read). Minors: `integrity._evidence_root` is called with no `try` at `:671` and `:718` and can raise `_GitFailure` for a `use_worktree=false` plan (`_review_support_integrity.py:544`, `:561`), so the close ends in a traceback and, at `:718`, after the step is already recorded done (the call sites and raise sites re-read; the ordering not); `accept-scope` stores a path as typed, so `./x` hashes but never matches `x`, and an all-rejected call returns success (`review_support.py:685-704`, re-read); `functional-review.md:313` omits the refusal code `accepted_scope_tree_unreadable` the code emits (`:668`, `:674`, `:681`, re-read); `validate` matches against the live tree (`review_support.py:474`) and `_acceptance_root` falls back to `Path.cwd()` (`_review_support_attribution.py:216`), both leaf-checked, not re-read; tests do not cover HEAD moving past the reviewed head, two hashes for one path, or a tree-escaping path. Layer 1: the spec's Adjacent clause marks `_criteria_snapshot.py` read-only while its own reuse constraint forces a change there (the change is +152 lines, not "one tuple entry"). A fix plan only on the operator's word, one surface (`_cmd_loop_back.py`, `review_support.py`, `functional-review.md` and their tests): bind the hash to the reviewed commit or refuse a close whose checkout HEAD is not the validated head, guard `_evidence_root`, normalize the path and refuse an all-rejected call, and name the missing refusal code. Full account: `landings/PLAN-LB-204.md`.
- **RETIRED by handle-open 2026-12-17 (confidence 80, positive account: PLAN-LB-217 D1 and D2, #2160, merge `d8a83ed53`; the closing `finalize-step` records the check's verdict and refuses to close without one, `_cmd_step.py:298-376` re-read, and `criteria-authorize` carries an optional recorded `check`, `_criteria_snapshot.py:2231-2240`, leaf-read; the five majors against that same carrier (the gate binds a digest and not the verdict, a `none` verdict with no authority, the owed close, the submodule digest) are NOT part of this item: they are in `landings/PLAN-LB-217.md` and waited for the operator's grading, and PLAN-LB-219 D1 to D4 CLOSED them (#2163, merge `8e9afd56b`, re-read at HEAD `8e9afd56b`: `_cmd_step.py:182-221`, `:301-368`, `worktree_digest.py:137-153`; the residue is in `landings/PLAN-LB-219.md`); see `## Decisions`) — formerly OPEN (layer 1 and 2) — the invocation-point question DECIDED by the operator in handle-open 2026-12-16 (proposal 1: the closing `finalize-step` records the check's verdict and refuses to close without one; follow-up named in that `## Decisions` entry, staging is the operator's word; re-read: `execute-task/SKILL.md:67` states the leaf's own run, `workflow.md:108` says no finalize-step record reads the verdict; the recorded-decision-form question was DECIDED by the operator in the same run (proposal 1: `criteria-authorize` and the outline's decision records accept an optional recorded `check` of kind, path and value, the leaf enumerates only prose decisions itself, an unrecorded approved decision shows as an omission; its own plan on `manage-solution-outline`, the decision-log writer and `reversal_check.py`, NOT staged, the operator's word)) — PLAN-LB-202 landing (#2112, merge `e5424ceb8`, `landings/PLAN-LB-202.md`): the reversal check has no invocation point and its approved-decision premise is unanswered; the layer-3 major below (a diff header it could not parse read clean) is CLOSED by PLAN-LB-206 (#2126, merge `5ddbb6ce4`).** Closing account, re-read at the merge: a header `_diff_git_path` cannot split now sets `header_unreadable` (`reversal_check.py:513-519`) and the block's close refuses it with `diff_unrecognized` (`:450-459`); `copy from/to` is refused (`:595-599`); the diff is split on newlines only and a line carrying another separator is refused (`:326-355`); a truncated block or hunk is refused (`:444-448`, `:460-463`); `untouched_decided_path_count` and `touched_not_reversed_count` make the third edge readable (`:776-817`); the documented recipe pins `--src-prefix=a/ --dst-prefix=b/` (`workflow.md:79`). New residue from the same landing is the PLAN-LB-206 Open Defect above (no `status: error` disposition). The original account follows, kept for the parts that stay open. `_parse_diff` calls `_diff_git_path`, which returns `None` for a header it cannot split, and sets `current = None` with no error (`phase-5-execute/scripts/reversal_check.py:285-286`, re-read); the docstring says an ambiguous header is refused (`:259-262`). `_strip_diff_prefix` strips only `a/` and `b/` (`:205-207`). Trigger: `git config diff.mnemonicPrefix=true`, under which the documented `git diff --no-renames {sha}` emits `c/` and `w/`. Effect: every decision misses (`:412-416`) and the run reports checkable and clean with zero reversals, a pass on unreadable input against the spec's "never counted as a pass". With `diff.noprefix=true` a binary or empty-file deletion is dropped. Minors on the same file (the first three re-read at the call, the character set not re-run): `splitlines()` and `read_text` split on U+2028, `\x0c`, `\x85` and a lone `\r`, so a content line can open a phantom block or hide a value (`:278`, `:463`); `copy from/to` blocks are accepted though `rename` is refused (`:291`); a diff cut mid-hunk parses clean for the missing paths because any following line counts as content (`:271-289`); the third edge (a decided path touched without reversal) is indistinguishable from an untouched one (`:413-416` against `:438-444`). Layer 1: H1 was "confirmed narrowly" only; the spec's verify-first clause (narrow D2 when no checkable record exists) was arguably triggered, so the check is deterministic only over leaf-authored input (`execute-task/SKILL.md:62`, `workflow.md:79`). Layer 2: nothing calls the check; `workflow.md:108` says no finalize-step reads its verdict, so enforcement is the leaf's own run (the lane declined that review item as out of surface); no test covers a multi-block diff, a header without a prefix, an empty diff or copy blocks. Documents: the rule text recurs at `workflow.md:79,83,86-87` against "stated once" (`:68`); the canonical command is restated (`:74-77`); the new paragraph splits a two-item list (`:108`); `git -C {worktree}` in a cwd-pinned context (`:84`); the decision sources are raw `.plan/` paths with no read verb (`execute-task/SKILL.md:61-63`). Not shown by reading: that the 34 tests pass at the merge commit, whether the executor resolves the new script, whether a leaf's captured diff is ever truncated. **STAGED as PLAN-LB-206 (2026-12-07, on the operator's "stage it"; runbook lane, WS-01; SHIPPED as #2126, see the closing account above): one surface (`reversal_check.py` with its test, plus the two documents) — refuse a header `_diff_git_path` cannot split, pin the prefixes in the recipe, refuse `copy from/to`, a truncated block and a separator-split line, add one count field per missing edge, correct the two documents, and add the missing tests.** The layer-1 premise question (whether approved decisions need a recorded `{kind,path,value}` form) and the missing invocation point stay the operator's decisions and are NOT in the plan. Full account: `landings/PLAN-LB-202.md`.
- **RETIRED by handle-open 2026-12-17 (confidence 80, positive account: PLAN-LB-215 D6, a byte-identical regeneration is a third outcome keyed on the generator's own `executor_action: unchanged` declaration and returns marketplace provenance without the cache attempt, `prepare_execute.py:616-626` and `:772-775`, re-read at HEAD `d8a83ed53`; the minors that remain (a walk-up path with a space, a swallowed restore `OSError`, the 900 s bound) are in `landings/PLAN-LB-199.md`; see `## Decisions`) — formerly OPEN, MAJOR (layer 3) — CONFIRMED by handle-open 2026-12-16 (confidence 72; follow-up named in that `## Decisions` entry, staging is the operator's word) — PLAN-LB-199 landing (#2106, merge `9a71a3240`, `landings/PLAN-LB-199.md`): reusing a detached base tree can replace the base sha's own executor with the installed plugin cache's.** The generator leaves a byte-identical executor untouched, mtime included (`generate_executor.py:2380-2386`, `executor_action: unchanged`), so `_executor_generation_attempt` reports "wrote nothing new" (`prepare_execute.py:579`, `:586`) and the seam, reading that as an empty slot (`:724`), runs the plugin-cache attempt for a detached tree. Trigger: `worktree-create --detach` reusing a base tree in a checkout that vendors `marketplace/bundles`, with a plugin cache installed (this repository). Effect: the marketplace-generated executor is overwritten by one naming the INSTALLED bundles and reported as `plugin_cache_generation`, so the base run dispatches the installed version's scripts, not the base sha's, against `SKILL.md:482-486`; in a consumer project the same cause makes every reuse report `executor_produced: false`, which the lane rejects, so it recreates the tree. Minors (re-read unless marked): the generator's real error is hidden behind one generic reason because stdout is never read (`:570-586`); a walk-up path with a space (`/home/u/my repo/marketplace/bundles/`) is not recognised and is labelled cache provenance (`:595`); a read failure is reported as a walk-up (`:612`); the restore is a bare `write_bytes` with `OSError` passed silently (`:640-649`); the 900 s generator bound is above the 600 s Bash ceiling and now also applies to the non-detached move-in (`:248`); an undecodable generator output escapes the non-fatal contract (`:554`, pre-existing pattern). Layers 1 and 2: the lane text disagrees with itself on whether `mutation-after` meets a "fails at `{sha}`" Done-when (`SKILL.md:448`, `:473`, `:1284-1285`, unchanged by this merge); the Commit-order rule moves a `mutation-after` deliverable to `none` against the spec's "no change to grading" (`:462-472`); the lane's list of drifted test files names a declared file and omits `test_prepare_execute_execute_core.py`. Not shown by reading: a real cache-first generation into a detached tree. A fix plan only on the operator's word, one surface (`prepare_execute.py` with `runbook-lane/SKILL.md` and two tests); it settles first how "unchanged" is told from "wrote nothing" (the generator's `executor_action`, not the mtime). Full account: `landings/PLAN-LB-199.md`.
- **RETIRED by analyze 2026-12-18 (confidence 85, positive account: PLAN-LB-219 D7, #2163, merge `8e9afd56b`; an unreadable build row is cleared only by a success of the same whole arm, whose signature carries the profile and `-D` arguments, `_cmd_mark_step.py:856-860` and `:731-772`, re-read at HEAD `8e9afd56b`, so a plain `verify` no longer clears `verify -Ppre-commit`; the residue (a flag after the arm is dropped from the stored row's signature, L3-9, and the document wording at `manage-status/SKILL.md:473`, L3-10) is minor and in `landings/PLAN-LB-219.md`; see `## Decisions`) — formerly NARROWED by handle-open 2026-12-17 (confidence 80: PLAN-LB-215 D5 closes path (2), the re-stamp reads every own row, `_cmd_mark_step.py:990-995`, leaf-read; what stayed open was path (1) as the PLAN-LB-215 layer-3 major, `_cmd_mark_step.py:742-750` re-read: the supersede compared the arm as the first positional token, so a plain whole-tree `verify` success cleared an unreadable red `verify -Ppre-commit` row, L3-1 of `landings/PLAN-LB-215.md`; see `## Decisions`) — formerly OPEN, MAJOR (layer 3) — DECIDED by the operator in handle-open 2026-12-16 (proposal 1, fail closed; follow-up named in that `## Decisions` entry, staging is the operator's word) — PLAN-LB-189 landing (#2091, merge `f3892e1da`, `landings/PLAN-LB-189.md`): two paths of the build-verdict tie still admit `done` or an anchor move over a red build.** PLAN-LB-189 closed the two PLAN-LB-187 majors in the shapes its Done-whens named (a narrower-scope green no longer clears an unreadable row; the degraded re-stamp reads every own row) and left their neighbours, both following from spec ambiguities (L1-1, L1-2). (1) `_build_row_covers_whole_tree` tests scope alone, so any whole-tree arm clears an unreadable possible red gate (`_cmd_mark_step.py:650`): `verify` success, `verify -Ppre-commit` error (unreadable, `_freshness_crosscheck.py:852-854`), `clean test` success admits `done`; (2) with a whole-tree gate row the re-stamp reads only own rows after the newest gate row (`:950-951`), so an earlier `module-tests` red is never read while first completion refuses it, and `test_the_whole_tree_restamp_reading_is_unchanged` pins that. Minors: the degraded re-stamp reads every own row at every tree (`:953`); the override half is compared at `:2060` and `:1290` by two expressions; `pre-push-quality-gate.md:542` restates and misstates the rule; "exactly as before" added at `:946`, old-behaviour narration at `:797-799` and `:892-893`; the new module repeats the old module's constants. A fix plan only on the operator's word, and it settles first what "covers the whole tree" means for an unreadable gate row and whether the whole-tree re-stamp reads rows before the newest gate row (the spec's fourth D2 Done-when would reverse). The trust-model residual and the concurrent status write stay as in the 184 entry; the closed PLAN-LB-187 account is at `history.md:3789`. Full account: `landings/PLAN-LB-189.md`.

## Queue annotation settled 2026-12-26 (PLAN-LB-220 to 227)

- **PLAN-LB-220 to 227 run without code review** (operator instruction, 2026-12-25): each PR is created with
  `--label skip-bot-review`, no reviewer is triggered or awaited, and the landing analysis must not count the missing
  bot review as a gap. The remaining ones are independent and may run beside each other.

Settled: all eight plans shipped (landing records `landings/PLAN-LB-220.md` to `landings/PLAN-LB-227.md`).

## Settled by analyze on 2026-12-26: Open Defects closed by PLAN-LB-228

Two Open Defect entries relocated verbatim from `epic.md` `## Open Defects`, closed on a positive account re-read at `5e227e105` (#2202). The first: `update --status pending` reopens the last step and drops the owed marker and the stored verdict, and `next` passes over a pending task without an open step and names it when nothing else can run (`_tasks_crud.py` § `_reopen_last_step`, `_tasks_query.py` § `cmd_next`). The second: `waive-refire` refuses before any write unless the answer stored by `halt answer` is the option for exactly those steps at that head, and refuses an unreplaced placeholder (`_cmd_loop_back.py` § `_waiver_answer`). The residue is in `landings/PLAN-LB-228.md`.

- **OPEN, MAJOR (layer 3), found in the PLAN-LB-221 landing (`landings/PLAN-LB-221.md` L3-1), older than that plan: a red owed task that gets a fix task stalls the execute phase.** After a red handed-back build with `fix_tasks_created > 0`, `execution.md:391` and `phase-5-execute/SKILL.md:1129` reset the owed task to `pending`. Its steps stay terminal, so once the fix task is done `manage-tasks next` selects it, finds no open step and answers `next: null`, "All tasks completed" (`_tasks_query.py:233-303`); every pending task ordered after it is hidden, and `phase-5-execute` treats the null as fatal drift. Reproduced by the orchestrator on throwaway task files with the shipped `next`. Way out today: `manage-tasks add-step` on the owed task, or a repeated closing `finalize-step` by hand. The neighbouring line `:1130` (L3-2, minor) names no fresh reversal verdict and fits the same plan. PLAN-LB-228 is staged for it (deliverable 1).
  [keep: open_item — fix staged as PLAN-LB-228, open until it lands]
- **OPEN, MAJOR (layer 1), found in the PLAN-LB-224 landing (`landings/PLAN-LB-224.md` L1-1): a review re-fire can be waived without proof that the operator answered.** `loop-back waive-refire` accepts any non-blank `--rationale` at the current head, waives every named `done` review there and logs "Operator waived" (`_cmd_loop_back.py` § `cmd_loop_back_waive_refire`); the merge gate then admits a head no review examined. The literal `{rationale}` of the command the gate prints is accepted too. `merge-authorization grant` demands the option the operator selected (`_cmd_merge_authorization.py:158-213`). The documentation forbids use without the operator's answer; nothing enforces it. The spec asked for documentation only. PLAN-LB-228 is staged for it (deliverable 2): the waiver rests on a recorded operator answer for the named steps and head, and the unreplaced placeholder is refused.
  [keep: open_item — fix staged as PLAN-LB-228, open until it lands]

## Settled by analyze on 2026-12-26: Open Defect closed by PLAN-LB-230

One Open Defect entry relocated verbatim from `epic.md` `## Open Defects`, closed on a positive account re-read at `f254fe477` (#2206): the "All owned" branch resets every owner that is owed and has no open step with `manage-tasks update --status pending --count-verification-round` before it dispatches (`execution.md:353-358`), and the call sets the task `blocked` once `plan.phase-5-execute.max_iterations` rounds are counted (`_tasks_rounds.py` § `count_round`). The path that still counts nothing is a new Open Defect (230 L1-1); the residue is in `landings/PLAN-LB-230.md`.

- **OPEN, MAJOR (layer 3), found in the PLAN-LB-228 landing (`landings/PLAN-LB-228.md` L3-1), older than that plan (#1769): a fix task that is itself owed and whose build is red again stalls the execute phase.** The reopened finding names that fix task as its owner, and the task is not done, so the "All owned" branch (`execution.md:350`) skips triage and re-dispatches "so the owning fix task is scheduled and runs". Nothing resets the task: it is `in_progress`, owed and without an open step, and `next` passes over it (`_tasks_query.py` § `cmd_next`). The no-progress check leaves owed tasks out, so it does not end the rounds either. The task-script half was run in a scratch clone; that a run follows the prose this way is read, not run. Way out today: `manage-tasks update --status pending` on the fix task, which reopens its last step since PLAN-LB-228. Fix direction: the "All owned" branch makes that call for an owner that is owed and has no open step. Carried by PLAN-LB-230, which also gives the rounds a limit that a script enforces.
  [keep: open_item — open until PLAN-LB-230 lands]

## Settled decisions relocated from epic.md on 2026-12-27

67 entries relocated verbatim from `epic.md` `## Decisions` on the operator's "yes" to moving the settled older decisions. Each records a plan that was staged, emitted or landed, a cleanup, or a `handle-open` run whose results stand in the landing records, the Open Defects or the code. Rules that still bind stay in `epic.md`. Order as in the source, newest first.

- **2026-12-26 — PLAN-LB-230 (#2206, merge `f254fe477`) landed and closes the 228 major; one major that its spec ordered is reported and not staged (orchestrator, on the operator's "analyze landed").** Both deliverables and all Done-when clauses are met, no blocker. A red fix task whose verification is owed is reset and runs again; the script counts the round and blocks the task when `max_iterations` is spent. **Found and NOT staged:** an owner with an open step is dispatched without a count, so its rounds have no limit (230 L1-1, first Open Defect). That exemption stood in the spec, so it is an error of the orchestrator, not of the lane. The minors stay in `landings/PLAN-LB-230.md`.
- **2026-12-26 — PLAN-LB-229 and PLAN-LB-230 staged (orchestrator, on the operator's "yes" to staging both, run without code review).** **229** gives every session a view of the build queue with an expected start and end per job. Source: the operator's report that sessions agree their builds outside the build server (the `land-spec` skill of the consumer repository pm-mcp-core). Measured on 2026-12-26: 771 of 1228 jobs in three days waited, 337 over five minutes, 76 hours together; the present estimate (mean per build tool) is off by 61 percent in the median, the median of earlier successful runs of the same command in the same repository by 6 percent. **Choice made in the spec:** history gives the estimate, no history gives `n/a`, and the timeout is shown apart as the latest end, never as an estimate. **Added on the operator's request before the emit:** the flag `--no-parallel` in the build call itself, not per project: a flagged build (native builds) runs alone on the machine, every other build waits, on the server and in process alike (operator, 2026-12-26: "if there is one no_parallel build the others must wait"); it can replace the one-heavy-build rule of `land-spec`. Left out on purpose and staged by no plan: a cancel verb, admission that measures memory or recognises heavy builds by itself, timeouts that follow the machine load, and the journal clean-up that nothing calls (over 22,000 job files against a documented window of one hour). **230** carries 228 L3-1 and one thing found while staging it: `verify_iteration`, the counter that should limit the rounds, is stored by no script, so a reset alone would turn the stall into rounds without an end. The two plans share no file.
- **2026-12-26 — PLAN-LB-228 (#2202, merge `5e227e105`) landed and closes the four open majors; one older major found beside it is reported and not staged (orchestrator, on the operator's "analyze, cleanup, condense and land").** Four of four deliverables and all Done-when clauses are met, no blocker and no major from the change itself. Closed on a positive account, re-read at the merge: the execute-phase stall and its neighbour (221 L3-1, L3-2), the waiver without an operator answer (224 L1-1, L3-1), the owed-close recipe and the baseline recovery (219 L3-1, L3-2). Unlike the earlier landings this one was also run: the waiver, the recipe and the recovery work as printed. **Found and NOT staged:** an owed fix task whose build is red again stalls the phase (228 L3-1, first Open Defect). The minors stay in `landings/PLAN-LB-228.md`.
- **2026-12-26 — PLAN-LB-228 staged for the four open majors (orchestrator, on the operator's "yes" to one plan that fixes all four, run like this batch without code review).** It carries the execute-phase stall (221 L3-1) with its neighbour 221 L3-2, the waiver without an operator answer with the unreplaced placeholder (224 L1-1, L3-1), and the two PLAN-LB-219 majors L3-1 (owed-close recipe) and L3-2 (baseline-less recovery), which the operator took in with that answer. One plan, because the stall, the recipe and the recovery share the execute documents and the task scripts. **Two choices made in the spec:** the waiver rests on an answer that `halt answer` stored, for exactly the named steps and head, and not on a label pair as `merge-authorization grant` does, because the build override already treats a published label as no proof; and a lost baseline is recovered as the start of the plan's branch, which can only make the checked diff larger. `loop-back close --waive-refire` stays as it is. The gates pass: 4 deliverables, 22 declared paths, no plan in flight, `emit_allowed: true`, 0 Done-when findings. Everything was read at `d400bb2d5`, nothing was run.
- **2026-12-26 — PLAN-LB-224 (#2189), 225 (#2188), 226 (#2194) and 227 (#2193) landings analyzed and shipped, cleanup and condense run (orchestrator, on the operator's "analyze, cleanup, condense and land").** The batch PLAN-LB-220 to 227 is complete and no plan is staged. All four merged without a bot review, as instructed. One read-only leaf per landing: no blocker. **One major, in PLAN-LB-224, is a gap in the orchestrator's spec:** the new waiver verb takes no proof of an operator answer (second entry of `## Open Defects`); it is reported to the operator and staged by no plan. Minors stay in the landing records: five in 224, two in 225, two in 226, three in 227. **227 reports 1 of 2 deliverables done** although the feature is complete: the reworded Done-when clause "a control passes before the change" cannot hold for a new option, which the old parser refuses. A later spec uses that clause only for a change to existing behaviour. **Cleanup:** no staged spec is left to re-ground. **Condense:** no new snapshot (the marker stands); the note that this batch runs without code review moved to `history.md`.
- **2026-12-25 — PLAN-LB-226 confirmed running, PLAN-LB-221 (#2185) landing analyzed and shipped, cleanup run, PLAN-LB-227 emitted (orchestrator, on the operator's "226 is running" and "analyze landed, cleanup, condense, land and emit").** 221 merged without a bot review, as instructed. The refusal is sound: no blocker, four minors in `landings/PLAN-LB-221.md`. **One major found on the way predates the plan** and is the first entry of `## Open Defects`: a red owed task that gets a fix task stalls the execute phase. It is reported to the operator and staged by no plan. **Cleanup:** the recorded verdicts of 226 and 227 are still current, no spec needed a correction. **Condense:** no new snapshot (the marker stands), nothing left to archive. 227 is the last staged plan and shares no file with 224, 225 and 226.
- **2026-12-25 — PLAN-LB-224 and 225 confirmed running, PLAN-LB-220 (#2183) landing analyzed and shipped, cleanup run, PLAN-LB-226 emitted (orchestrator, on the operator's "I started both", "analyze landed, cleanup, condense, land and emit").** 220 merged without a bot review, as instructed: no blocker, no major, five minors in `landings/PLAN-LB-220.md`, none staged. Four of them were reproduced on constructed bodies; the lane's statement that only the nested-group limit can under-count is corrected there. **Cleanup:** the eight claims of the two staged specs were checked against `41260903e` and all hold; the 226 spec lost its note about PLAN-LB-223 running beside it. **Condense:** no new snapshot, because this file carries the marker of the 2026-11-29 one, and removing it is the operator's act; the sweep found nothing left to archive. 226 shares no file with 221, 224 or 225; 227 waits for a free slot.
- **2026-12-25 — PLAN-LB-222 (#2181) and PLAN-LB-223 (#2182) landings analyzed and shipped (orchestrator, on the operator's "analyze, land and emit").** Both merged without a bot review, as instructed. One read-only leaf per landing: no blocker and no major in either; six minors in `landings/PLAN-LB-222.md`, five minors and two infos in `landings/PLAN-LB-223.md`, none staged. **What stays open from 222:** the deadlock is gone for named test failures and remains for a planned break that names no test (an import error at collection, a Java test compile error), because the spec sent that edge to triage. The new close also needs a fresh reversal check every time, so it meets PLAN-LB-219's ungraded L3-1 more often than the `success` row does. **Spec corrections:** the Done-when clause "each new test fails without the change and has a matched control" contradicts itself (a control passes before the change) and made 223 report 0 of 3 deliverables done; it is reworded in the staged specs 224 to 227, while 220 and 221 are running and keep it. PLAN-LB-224 now names the `loop-back close` route the new review-round check exempts, which its edits must not break.
- **2026-12-25 — PLAN-LB-220, 221 and 222 confirmed running, the parallel limit raised from 3 to 4, PLAN-LB-223 emitted (orchestrator, on the operator's "all three are running. raise it to 4 and give the 4th command").** The gates were read again with the three plans in flight: 223 shares no file with them, no overlap prompt, dependencies admitted, `emit_allowed: true`. PLAN-LB-224 to 227 stay staged and wait for a free slot.
- **2026-12-25 — inbox drained, nine `lessons-routing` findings staged as PLAN-LB-220 to 227 (orchestrator, on the operator's "rebase your worktree to latest main, drain. For each of the plans you create: They all are to be run without code-review, so each pr needs the skip-bot-review and you should achieve a high parallelism. Structure the plans accordingly").** The ledger worktree was fast-forwarded to `eb82e5152`. All nine messages were live, valid findings (eight high, one low domain item). The orchestrator read the cited code of each one at `eb82e5152`: the code reads as every message says; nothing was run, so the runtime symptoms stay the sender's claims and are labelled so in the specs. **Disposition, one line per message:** `-127` (new review-body layout read as zero) and `-132` (quoted concern phrase blocks) → PLAN-LB-220, one plan because both sit in `runbook_lane.py`; `-128` (`update --status done` bypasses the owed hold and the reversal gate) → PLAN-LB-221; `-133` (planned test failures deadlock the chain) → PLAN-LB-222; `-129` (review step `done` at a head it never examined) → PLAN-LB-223; `-130` (waiver remedy refused) → PLAN-LB-224; `-131` (bare skill notation does not resolve) → PLAN-LB-225; `-134` (gate with a Maven profile unreadable) → PLAN-LB-226; `-135` (`asciidoc validate` cannot name new findings) → PLAN-LB-227, staged although low because the lessons-routing ruling files domain-bundle items at any severity. **The cut:** eight small plans instead of the few-plans rule, because that rule's reason is the CodeRabbit hourly limit and this batch runs no review. Surfaces are kept apart on purpose: 226 fixes the reader and not `_cmd_mark_step.py` (223 owns it), 225 fixes the verb and not `phase-6-finalize/SKILL.md`, 222 leaves the `manage-tasks` scripts alone (221 and 226 own them). The gates pass for all eight: 38 declared paths, every surface declarative, one pair sharing one file, no overlap prompt, no dependency, `emit_allowed: true`, 0 Done-when findings. **No-review mechanics:** the lane has no such mode, so every spec's Standing Constraints empties the required-reviewer list, forbids triggering or awaiting a reviewer and calls `review-gate` without `--required-reviewer`; read, not run. The lane's own merge section may still ask the operator once per PR. **Left out, not staged:** `finalize-step-simplify` and `finalize-step-security-audit` can be stamped the same way as the reviews in `-129` but leave no verdict to tie to; a `project:` step does not resolve in `resolve-workflow` (`-131`, read by the sender only).
- **2026-12-18 — PLAN-LB-219 staged, shipped and analyzed (orchestrator, on the operator's "create a single follow-up plan for the open issues", "yes" to the emit, "219 is running" and "analyze, cleanup condensen and land").** PLAN-LB-219 (runbook lane, WS-01, eight deliverables, over the six-deliverable guide and kept whole because the operator asked for a single plan) carried the five PLAN-LB-217 majors, the two PLAN-LB-218 layer-2 majors, the PLAN-LB-215 layer-3 major (whole-arm supersede, fail closed per the 2026-12-16 operator decision) and the recurring `test_executor_recovery` timeout. It shipped as #2163 (merge `8e9afd56b`); `landings/PLAN-LB-219.md` carries the three-layer analysis, read by one `execution-context-level-5` leaf, with every load-bearing point re-read at the merge. **Closed, re-read:** the close gate reads a check-produced record bound to the diff, the decisions and the worktree (`_cmd_step.py:182-221`, `:301-368`; `reversal_check.py:1124-1147`); a `none` verdict has an authority (`_cmd_step.py:287-292`); an uninitialized submodule contributes its gitlink sha (`worktree_digest.py:137-153`); the review step cites rubric § 2 and the rubric carries the restored `verify-first` record (`functional-review.md:91`, `:300`, `:302`, `review-rubric.md:42`); an unreadable build row clears only by a success of the same whole arm (`_cmd_mark_step.py:856-860`). The timeout's measured cause was the fixture's cold surface derivation, not the spec's hypothesis; whether it is gone shows only in the next landings. **New, reported and NOT staged:** two layer-3 majors in deliverable 3's recovery documents, L3-1 (`execution.md:443`: the owed-close recipe names no source for the decisions document and no `--confirmed-reading`) and L3-2 (`workflow.md:83` and `:85`: the baseline-less recovery can record a baseline after the task's earlier commits), whose grading is the operator's; nine minors and three infos stay in the landing record under the focus rule. The grading of the 217, 218 and 215 majors that handle-open left to the operator is moot: all eight are closed. `/apply-changes` is owed for 207, 211, 212, 214, 215, 216, 217, 218 and 219.
- **2026-12-17 — handle-open (orchestrator, on the operator's "analyze landed, cleanup, condense and handle-open"; threshold 68 from the knob).** Inventory: 26 `## Open Defects` entries and 5 `## Watches` entries read, no source unreadable. Twelve of the defect entries and the five watches already carry a relocation pointer or a decided marker from 2026-12-16 and were not re-decided (`already_decided`). The ten entries whose carrier shipped since (PLAN-LB-215, 216 and 217) went to one read-only `execution-context-level-5` leaf; the orchestrator re-read every load-bearing point at HEAD `d8a83ed53` and kept the leaf-only claims named as such in each mark. **Decided by the orchestrator, no plan staged, no row transitioned:** (1) the post-merge CI wait holds the mutex: RETIRED, confidence 85, `branch-cleanup.md:1972`, `:1986`, `:2145`; (2) PLAN-LB-210 stop route and body-findings landing: RETIRED, confidence 84, `conflict_gate.py:462-480`, `:549-566`, `runbook_lane.py:5113-5133`; (3) PLAN-LB-209 routed e2e and `-pl` identity: RETIRED, confidence 80, `manage-execution-manifest.py:837-844`, `_manifest_rules.py:1203-1229`; (4) PLAN-LB-208: RETIRED, confidence 74 (part (c) re-read at `_manifest_rules.py:1090-1091`; parts (a) and (b) rest on the PLAN-LB-214 landing record and were not re-read in code); (6) PLAN-LB-204 accepted scope: RETIRED, confidence 76, `_cmd_loop_back.py:686-704`; (7) PLAN-LB-202 invocation point and recorded decision form: RETIRED, confidence 80, `_cmd_step.py:298-376`, with the five PLAN-LB-217 majors kept OUT of it and waiting for the operator's grading; (8) PLAN-LB-199 detached-tree executor: RETIRED, confidence 80, `prepare_execute.py:616-626`, `:772-775`. **NARROWED:** (5) PLAN-LB-201: the matcher is closed (confidence 85, `_manifest_criteria.py:56-116`) and only the operator's decision whether an explicit `off` outranks a criterion that names the step stays; (9) PLAN-LB-189/187: path (2) is closed and path (1) is exactly the PLAN-LB-215 layer-3 major (confidence 80, `_cmd_mark_step.py:742-750`). **RE-HEADED:** (10) PLAN-LB-184: PLAN-LB-215 D8 records and gates `answered_by` but the seam answers `unknown` unconditionally (confidence 78, `_cmd_halt.py:116-128`), so the open question is which mechanism can tell a leaf from the main context. The minors each carrier left stay in its landing record under the focus rule. **Not decided, presented to the operator:** the grading of the five PLAN-LB-217 majors, the two PLAN-LB-218 layer-2 majors and the PLAN-LB-215 layer-3 major (all three reported, none staged), the PLAN-LB-201 `off`-versus-criterion decision, the PLAN-LB-184 seam question, the recurring `test_executor_recovery` flake, and the D9 consumer rollout. Idempotence: each decided entry carries its marker in place.
- **2026-12-17 — PLAN-LB-216, 217 and 218 landings analyzed and shipped (orchestrator, on the operator's "analyze landed, cleanup, condense and handle-open"; the three landed back to back and were analyzed as one round).** The inbox held three live messages, all runbook lane, harness `opencode`, model `deepseek-v4.1-flash/high`: `rb-lb-216-…-001` (PR #2156, merge `7dbc815f9`, 4 of 4), `rb-lb-217-…-001` (PR #2160, merge `d8a83ed53`, 5 of 5) and `rb-lb-218-…-001` (PR #2157, merge `5f3341698`, 2 of 2). Each PR is `merged` through the CI abstraction, each progress file matches its message, `review-gate` re-read gives 0 unresolved threads, 0 body findings and `merge_allowed: true` for all three, and `complete: false` is `total_tokens=unknown` alone. One read-only `execution-context-level-5` leaf per landing; the orchestrator re-read the points each record marks and kept the rest as unverified leads. **PLAN-LB-216: no major** (`landings/PLAN-LB-216.md`): the route can never pick a direct merge beside a required queue (`conflict_gate.py:549-566`), and the minors are two untested fail-closed branches (`runbook_lane.py:5123`, `:5129-5132`), a contradictory sentence at `branch-cleanup.md:2145`, and the post-merge local cleanup no longer serialized. **PLAN-LB-218: two layer-2 majors, both deliverable 1, reported and NOT staged** (`landings/PLAN-LB-218.md`): `functional-review.md:300-302` still restates rubric § 2 sentences that `review-rubric.md:42` carries and the D1 detector misses it (its clause for that bullet is only the bold label), and the rewrite of `:91` still claims the document records the rejection of `verify-first` (PLAN-LB-70 D3e) while the same edit deleted the only text that did, so an operator decision is gone from the tree. Layer 3: no major (a non-dict retired entry and a retired `self_review: never` are replaced silently, `_cmd_sync_defaults.py:152`; a retired id in `removed_steps` loses its removal when the successors are present, `:217-231`). **PLAN-LB-217: five majors, reported to the operator at once and NOT staged** (`landings/PLAN-LB-217.md`): (1) the close gate binds a digest of the live worktree, not the verdict to the check, so any run's digest paired with `--reversal-status clean` closes (`_cmd_step.py:299-341`, re-read); (2) the digest is independent of the `--diff` the check read, so a stale or empty diff gets `clean` with a matching digest (`reversal_check.py:1046`, `:1059`, re-read; the lane's reply calls it a narrow window); (3) a `none` verdict is accepted with no authority saying the plan has no approved decisions, so the objective's omitted-decision gap stays open at the gate (`reversal_check.py:1021`, re-read); (4) the orchestrator's owed close is documented without verdict flags and meets `reversal_verdict_stale` when the build rewrote files (`execution.md:443`, `_cmd_step.py:343-364`, re-read), and the lane's rollout note is in no document; (5) an uninitialized submodule makes the digest `None` and every close refuse unobserved (`worktree_digest.py:131-137`; the weakest, a consumer-repo trigger that fails closed, and its `rev-parse` step is the leaf's only). The 217 rollout note stands: a task already `in_progress` with no `task_start_sha` fails closed at close. Recurring CI flake `test_executor_recovery::test_the_printed_command_recovers_the_executor` (over 300 s) has now hit 211, 215, 216 and 218 and dequeued 218 from the merge queue: reported to the operator, not staged. **Correction:** the PLAN-LB-215 record credited guard line `1345` to 215; it is 216's grep, and the record now says so. Rows `shipped` and stamped (`#2156`, `#2160`, `#2157`, `landings/PLAN-LB-NNN.md`, the three lane ids), the messages archived and the pairs moved out of the live queue. R is 0 of N=3. `/apply-changes` is owed for 207, 211, 212, 214, 215, 216, 217 and 218.
- **2026-12-17 — PLAN-LB-215 landing analyzed and shipped (orchestrator, on the operator's "analyze, land and emit"; the 216 and 218 starts and the companion removal were recorded just before).** The inbox held one live message, `rb-lb-215-manifest-and-status-correctness-leftovers-001` (PR #2154, merge `282ca6802`, 8 of 8 deliverables, runbook lane, harness `opencode`, model `deepseek-v4.1-flash/high`, effort `high`). The PR is `merged` through the CI abstraction, the progress file matches the message line for line, the guard-log lines it cites read as stated (`guard.log:1343-1349`, five `R1` and one `R5`), and `review-gate` re-read gives 0 unresolved threads, 0 body findings, `merge_allowed: true`. `complete: false` on `total_tokens=unknown` alone: no defect. One read-only `execution-context-level-5` leaf read three layers; the orchestrator re-read the points it records and kept the rest as unverified leads (`landings/PLAN-LB-215.md`). **One layer-3 major, reported to the operator at once and NOT staged** (default profile): the D5 supersede reads the arm of an unreadable build row as its first positional token, so an unreadable red `verify -Ppre-commit` row is cleared by a later plain whole-tree `verify` success (`_cmd_mark_step.py:619-663`, `:746-750`, pinned as intended by `test_mark_step_done_build_verdict_unreadable.py:475-491`); the spec says "same-arm" and the docstring names this very example, so it is design-bound, and whether a plain `verify` omits the checks the profile ran is not shown by reading. It belongs to the build-verdict tie family (PLAN-LB-176, 182, 187); I did NOT record it as an Open Defect because the focus rule keeps neither-high-nor-critical items out of this file, and that call is the operator's. The leaf's second layer-3 major (an unresolved `-pl` module keeps an orchestrator-tier command on the task) is **lowered to minor** with stated reasons: the trigger needs a selector the architecture does not know, the lane discloses the path-to-artifactId mapping as residue, and whether the leaf then re-resolves is not shown. Layer 2: a test that cannot fail (`test_routed_e2e_prefilter.py:77-91`, the empty-footprint return at `manage-execution-manifest.py:834-835` precedes the exemption) and a control that differs in more than one variable, plus stubbed generator output in the D6 tests. Layer 3 minors: the routed-step exemption is wider than e2e (`:1825-1826`), `halt_continuation` ignores `answered_by`, a window between the head refusal and the hash in the loop-back close, `-am` under-coverage (not shown), and the added `analyze.md:181` paragraph names no sanctioned read verb. D8 is honestly re-scoped: the seam cannot tell a leaf from the main context, every production writer records `unknown`, so the refusal of a leaf-sourced answer is reachable only by a direct status edit. Footprint: 42 files against 18 declared (15 touched, 3 not: `_criteria_snapshot.py` because D4 took the refusal branch, and two stale test-file names), the other 27 explained, including the lane's own edits to `analyze.md` and `landing-analysis.md` (the halt-answer provenance line, which this analysis applied: none to read for a runbook lane). Lane process: six self-review rounds against a three-round limit (the operator chose a further round twice), CodeRabbit paused at 00:03:58Z and skipped the last two heads, Sourcery refused (150,000-character limit), and CI timed out twice on the recurring `test_executor_recovery` flake before passing. Row `shipped` and stamped (`#2154`, `landings/PLAN-LB-215.md`, `lb-215-…`); the message is archived and the pair moved out of the live queue. **The PLAN-LB-208 (c) defect line is narrowed in place** (its carrier shipped). The other Open Defects whose fix 215 carries (PLAN-LB-209 majors, the PLAN-LB-201 identity token, the PLAN-LB-204 accepted-scope hash, the PLAN-LB-199 executor read, the PLAN-LB-184 `answered_by`, the PLAN-LB-187/189 residue) are NOT narrowed here: each needs its own positive account at `handle-open`, and the leaf confirmed D1, D3, D4, D6, D7 and D8 in the merged code. R is 2 of N=3 (216 and 218 running). `/apply-changes` is owed for 207, 211, 212, 214 and 215.
- **2026-12-16 — the PLAN-LB-37 companion document checked against `main`; the two missing deliverables staged as PLAN-LB-218; the companion file removed (orchestrator, on the operator's "first check what was implemented, for each deliverable. For missing one stage. After that do the move", then "no need to move, just remove it").** `plans/companion-PLAN-LB-37-code-review.md` was the second half of PLAN-LB-37 (deliverables D10 to D16). It was invisible to `archive-plan` and `corpus enumerate`, which match `PLAN-*.md` only, so it stayed in the live `plans/` directory after its main document and row were archived. Read-only check at `27c6106c4`. **Shipped:** D11 (`workflow/code-review.md`, the step wired through the config defaults, the manifest rules and the dispatch roster, `test_code_review_contract.py`), D12 (`_review_support_validate.py:796-825` rejects a finding with no rule, location or scenario; `CITATION_FORMS`), D14 (the spine and rules in `ref-code-quality/SKILL.md`; the outline's mapping table is not on `main`, so judged by content, as the landing did). **Superseded, not missing:** D10 (the packs) and D15 (the bot reads the same rulebook), because the `cuioss_review_bot` target was removed by #1941 (only `__pycache__` remains) and the in-run step reads the skills' `## Review Rules` blocks directly. **Missing, staged as PLAN-LB-218 (reusable leftover plan, WS-01, runbook lane, two deliverables, disjoint from 215, 216 and 217):** D13 (neither `test_functional_review_contract.py` nor `test_code_review_contract.py` reads `review-rubric.md`; the `test_charter_invariants.py` the landing credited no longer exists), and D16 (the `pre-submission-self-review` migration, `migrate_review_steps`, and its test file were deleted by the `upgrade.py` rewrite `f5d661d87` (#1774); `RETIRED_STEP_KEY_RENAMES` maps only the two `automated-review` ids, one to one, so a consumer config naming the retired step is no longer carried onto both review steps). **Not a deliverable of this plan and still owed to the operator:** D9, the consumer rollout of `marshall-steward upgrade` (no record in the ledger that it ran, and none that the migration's removal waited on it). The companion file was then removed with `git rm` (it is in the history of #1760); nothing in `epic.md` named it.
- **2026-12-16 — PLAN-LB-207 and PLAN-LB-211 landings analyzed and shipped (orchestrator, on the operator's "analyze, land and emit"; ledger land #2153 and the 215 start were recorded just before).** The inbox held two live messages, `rb-lb-207-reversal-check-error-disposition-and-recipe-hardening-001` (PR #2152, merge `b8a71a7da`, 4 of 4 deliverables) and `rb-lb-211-review-and-skill-evidence-gaps-in-the-lane-001` (PR #2146, merge `8a843ff70`, 4 of 4), both runbook lane, harness `opencode`, model `deepseek-v4.1-flash/high` (211 also `muse-ember-1.1-free/max`). Both PRs are `merged` through the CI abstraction, both progress files match their messages, the guard-log lines they cite read as stated (`guard.log:1342` R5 and `:1341` R1), and `review-gate` re-read gives 0 unresolved threads, 0 body findings, `merge_allowed: true` on each. `complete: false` on `total_tokens` (and `effort` for 211) `unknown`: no defect. One read-only `execution-context-level-5` leaf per landing read three layers; the orchestrator re-read the points it records and kept the rest as unverified leads (`landings/PLAN-LB-207.md`, `landings/PLAN-LB-211.md`). **PLAN-LB-207 — two layer-3 majors, reported to the operator at once and NOT staged** (default profile; not high or critical, so no Open Defect): a directory `path_preserved` decision reads ONE deleted file under it as a reversal, because a diff lists only changed files and the check takes "every changed file" for "every file" (`reversal_check.py:796`, pinned by the test at `test_reversal_check.py:1145-1159`), so a legitimate task is handed back (fail-closed, never a silent pass); and `execute-task/SKILL.md:62` demands a SHA-256 of the exact snapshot bytes that no sanctioned verb computes (no digest verb in `manage-files` or `manage-status`), so the tamper check is skipped, the rules are broken, or the task is handed back. Layer 2: an untested new branch (`reversal_check.py:786-788`), a separator control whose captured-content assertion was replaced although the lane says no assertion was relaxed, and a copy control that varies several things. **PLAN-LB-211 — no layer-3 major after the re-read** (the leaf rated three points major; the orchestrator lowered them with stated reasons: `stored_zero_state` has no consumer outside its producer, and the two fail-open inputs of the gate are a rare negation word and a marker before an acknowledgement in one statement, which the spec's own signal cannot separate and a test pins as intended). Kept in the landing: the D2 filing branch is unreachable with the real payload (the lane says so), the D3 record is prose and tested as prose, and the skill reader's heading, token and subsection edges omit a declared global skill silently. One unproven lead worth a cheap read: whether the three bot comments that kept the lane's own gate red are in-place acknowledgements the merged gate now discharges (the gate reads allowed today). Footprint: 207 realized 4 files against 4 declared; 211 realized 8 against 6, both extras explained. Lane process: 207 one R5 refusal (a typo, corrected); 211 one R1 refusal (its own probe), five merge questions to the operator of which four were re-asks because `main` or the head moved, merged past a red gate on four override selections with a qualifying CodeRabbit review on record. Rows `shipped` and stamped (`#2152`, `#2146`, the landing paths, `lb-207-…`, `lb-211-…`); the messages are archived and both pairs moved out of the live queue. PLAN-LB-217's dependency on 207 is now met; R is 1 (PLAN-LB-215 running). `/apply-changes` is owed for 207, 211, 212 and 214 (bundle source changed).
- **2026-12-16 — PLAN-LB-214 landing analyzed and shipped; ledger land #2151 merged; PLAN-LB-207 emitted and confirmed running (orchestrator, on the operator's "analyze, land and emit").** The inbox held one live message, `rb-lb-214-window-sized-bot-completion-and-ci-complete-waits-001` (`kind: landing`, runbook lane, harness `opencode`, model `deepseek-v4.1-flash/high`, effort `high`). PR #2150 is `merged` through the CI abstraction (merge commit `c7a9523c1`, directly on the #2151 ledger land `fcc18ad6c`); the lane's progress file matches the message line for line and the guard log line it cites (`.plan/temp/guard.log:1340`, `R1`) reads as stated; `review-gate` re-read gives 0 unresolved threads, 0 body findings, `merge_allowed: true`, as stated. `complete: false` on `total_tokens=unknown` alone: no defect (ruling 2026-10-23 item 4). One read-only `execution-context-level-5` leaf read three layers; the orchestrator re-read the points it records and kept the rest as unverified leads (`landings/PLAN-LB-214.md`). **No layer-3 major.** Layer 1: one minor (D2's `window − 30 − 1` bounds only the `ci wait` subprocess, not the whole resolver call, `ci_complete_precondition.py:282`) and one info (the spec's "one read per call" and "returns inside the window" cannot both hold at 30 s or less). **Layer 2: one minor, reported to the operator and NOT staged** (default profile; not high or critical, so no Open Defect): the D4 clause "a refusal branch the change adds has a test that reaches it" is unmet for the exhausted branch `github_pr.py:3267-3282` (no test names it; the lane disclosed it as residue while reporting 4 of 4 met). Layer 3: five minors and one info, none reachable on a shipped target (smallest window 120 s) except the lapse-record reset: the exhausted envelope is `status: error` with `timed_out: true` and contradicts its docstring (`:3267-3282`); a capped read that times out reads as an unreadable check (`:3283-3289`); a legacy or corrupt lapse record resets the budget (`ci_complete_precondition.py:684-695`, stated as intended in its own docstring); the issuing Bash timeout for `bot_completion` is no longer stated (`automatic-review/SKILL.md:421`); a stale "Harness-ceiling clamp" reference (`ci_complete_precondition.py:212`). D1 and D2 are correct for every shipped target. Footprint 12 files against 7 declared: five undeclared (two SKILL docs, two phase-6 test files, `uv.lock`), all explained by D3 and D4 (and `uv.lock` as a dependency-resolution refresh the lane says it kept on the operator's direction, not re-checked here). Lane process breaks recorded in the landing: one R1 refusal, several `git grep` content checks and one shell `wc -l`. Row `shipped` and stamped (`#2150`, `landings/PLAN-LB-214.md`, `lb-214-…`); the message is archived and the pair moved out of the live queue. **The PLAN-LB-208 landing defect is narrowed in place**: its sub-items (a) and (b) shipped as this plan and its sub-item (c) is carried by PLAN-LB-215 deliverable 2. Same round: the ledger land #2151 (merge `fcc18ad6c`) carried the 212 analysis, the 215, 216 and 217 staging and the 207 dependency repair; the `corpus` gates passed for PLAN-LB-207 (disjoint with `max_shared_file_count` 0, prep-ready 0 blocking, declared `emit_allowed: true`, dependencies admitted), it was emitted and the operator confirmed it running ("207 is running"); R was 3 of N=3. `/apply-changes` is owed for 212 and 214 (bundle source changed).
- **2026-12-16 — PLAN-LB-212 landing analyzed and shipped (orchestrator, on the operator's "analyze, land and emit").** The inbox held one live message, `rb-lb-212-quality-gate-profile-enrichment-and-done-when-append-001` (`kind: landing`, runbook lane, harness `opencode`, models `deepseek-v4.1-flash/high,muse-ember-1.1-free/max`). PR #2148 is `merged` through the CI abstraction (merge commit `b5c37e76b`, directly on the #2149 ledger land `59c981ebf`); `git show --stat` reads 4 files, +518/-13, exactly the four declared; the lane's progress file matches the message line for line; `review-gate` re-read gives 0 unresolved threads, 0 body findings, `merge_allowed: true`, as stated. `complete: false` on `total_tokens=unknown` and `effort=unknown` (a harness measurement, same class as ruling 2026-10-23 item 4): no defect. One read-only `execution-context-level-5` leaf read three layers; the orchestrator re-read the points it records and kept the rest as unverified leads (`landings/PLAN-LB-212.md`). **No layer-3 major.** Layer 1: one minor (the standing constraint "a spec it cannot place a bullet in is refused" names a refusal nothing defines). **Layer 2: one major, reported to the operator and NOT staged** (default profile; not high or critical, so no Open Defect): the new bare-label branch `orchestrator.py:6262-6273` and `_prose_paragraph_after` `:5968-5985` have no test, so deleting the branch recreates the glued-label defect with no test failing. Layer 3: three minors in `append-deliverable` (a wrapped label paragraph still gets a prose join and returns success, `:6257`, `:6274-6281`; the label-form bullet search takes over an unrelated list, `:6257`; the lazy-continuation walk takes in an ordered item or a new list as the same block, `:5946`, `:5960`); D1 (`quality-gate` enrichment) is correct. Footprint 4 files against 4 declared, no collision with 211, 214 or any staged spec. Row `shipped` and stamped (`#2148`, `landings/PLAN-LB-212.md`, `lb-212-…`); the message is archived and the pair moved out of the live queue. Running plans left: PLAN-LB-211 and PLAN-LB-214, so one launch slot is free under `parallelization_scope` 3. `/apply-changes` is owed for 212 (bundle source changed).
- **2026-12-16 — follow-ups staged as PLAN-LB-215, 216 and 217 (orchestrator, on the operator's "stage the plans"; all runbook lane, staged and not emitted, R=3 of N=3 so nothing is emittable anyway).** **PLAN-LB-215** (WS-01, `manifest-and-status-correctness-leftovers`) is the reusable leftover plan, 8 of 8 deliverables under the standing rule: the PLAN-LB-209 majors (the `-pl` identity at `manage-execution-manifest.py:1215`, the routed e2e step dropped at `:3060-3079`), the PLAN-LB-208 (c) compile handback, the PLAN-LB-201 identity token (`_manifest_criteria.py:56`, `:77`), the PLAN-LB-204 accepted-scope hash (`_cmd_loop_back.py:718-728`, `:844-871`), the item 16 fail-closed supersede (`_cmd_mark_step.py:650`, `:950-951`), the PLAN-LB-199 executor read (`prepare_execute.py:579`, `:724-734`), the item 24 refresh-verb observable test (`git-workflow.py:2268-2314`) and the PLAN-LB-184 `answered_by`. Later leftovers on those surfaces are appended to it while it is staged. **PLAN-LB-216** (WS-04, `merge-mutex-release-queue-stop-scope-and-landing-handled-count`, 4 deliverables): the post-merge CI wait released from the merge mutex (`branch-cleanup.md:1961-1968`, `:2118-2125`), the PLAN-LB-210 required-queue stop narrowed to a content conflict (`conflict_gate.py:380`, `:404-415`), the 210 D1 residue (a landing with body findings never completes, `emit-landing.md:263-265`, `runbook_lane.py:4902-4911`) and the tests. It shares no file with the running PLAN-LB-214 (`ci-verify.md`, `ci_complete_precondition.py`) and one with the running PLAN-LB-211 (`runbook_lane.py`, never blocking). **PLAN-LB-217** (WS-01, `reversal-check-verdict-record-and-recorded-decision-checks`, 3 deliverables, `Depends on: PLAN-LB-207`): the closing `manage-tasks finalize-step` records the check's verdict and refuses to close without one, and `criteria-authorize` and the decision records accept an optional recorded `check`. **Two shape changes against what I told the operator before staging, both from the standing rule and a file collision:** the 184 `answered_by` is deliverable 8 of PLAN-LB-215 and not its own plan, because its gate reader is `_cmd_mark_step.py`, the file the 189 deliverable edits, so a separate plan would collide on a file and cost one more plan per hour; and the 202 verdict record sits in PLAN-LB-217 with the recorded check (the same execute-task, phase-5-execute and `reversal_check.py` surface) instead of in the leftover plan, which also keeps the leftover plan off 207's files. Eight deliverables are recorded as proceeding unsplit under the operator's standing rule (cap raised from 6 to 8). Gates: every spec's surface is `declarative`, `corpus spec-skills` reports `emit_allowed: true` with no missing skill, `corpus lint-done-whens` 0 findings, `corpus cross-check` determinate with 0 blocking candidates and no overlap prompt; `corpus dependencies` admits 215 and 216 and BLOCKS 217 on PLAN-LB-207 (staged), which is itself held because its own dependency declaration is unreadable. Claims the specs rest on are `OBSERVED` from the points re-read at `cfbffc478` during handle-open; each mechanism not re-read is a `HYPOTHESIS` with a verify-at-outline clause (the compile handback, the seam that distinguishes a leaf from the main context, the mutex script, the lifecycle disposition record, the verdict store and the snapshot schema). The "NOT staged" statements in the handle-open entry below are now historical.
- **2026-12-16 — handle-open at threshold 68, a decision needs 69 or more (orchestrator, on the operator's "handle-open", then "Set auto-decide confidence to 69% +, adapt the knob as well (land is as part of the next landing)"; the knob `orchestrator.decision_confidence_threshold` went 69 to 68 and the change is uncommitted in the main checkout `.plan/marshal.json`).** One read-only analysis envelope covered the 82 inventoried items (60 defects, 21 watches, 2 questions in the analysis plus 7 reserved candidate rows with nothing in them; operator-settled entries carrying the focus-rule marker were left out). A claim I had not re-read caps the confidence at the threshold, so the first pass at 69 decided two items, both re-read at the code: (40) the PLAN-LB-63 executor-recovery headline is closed — `generate_executor.py:3459-3578` `cmd_recover` runs by direct path, regenerates from the newest installed cache and re-probes (`aa804dccf`, #1851, on main), confidence 80; (41) the PLAN-LB-66 `--command-args` headline is closed — `runbook_lane.py:937-1014` `_resolve_build` reads each canonical's `executable` from `resolve_command` (`9a23d41e9`, #1834, on main), confidence 82. Both entries are narrowed in place and keep their low items as backlog; neither has a plan as consequence. The second pass at 68 re-read the code of five plan-shaped defects and confirmed each as real, with its follow-up named under the standing rule above: (1) the post-merge CI wait holds the merge mutex, `branch-cleanup.md:1961-1968`, release at `:2118-2125`, hold default `:44`, confidence 78; (2) the PLAN-LB-210 stop on every `needs_user` beside a required queue, `conflict_gate.py:380`, `:404-415`, confidence 80 — follow-up for 1 and 2: deliverables of PLAN-LB-214 (`ci-verify.md` and `ci_complete_precondition.py` are the same phase-6-finalize surface, 4 of 8 deliverables used) while 214 is unlaunched, else the leftover plan; (3) the PLAN-LB-209 `-pl` module identity lost at `manage-execution-manifest.py:1215` and the routed e2e command dropped by the pre-filter at `:3060-3079`, confidence 75; (7) the PLAN-LB-201 identity token that keeps a trailing `_` or `-`, `_manifest_criteria.py:56`, `:77`, confidence 78 — follow-up for 3 and 7: the leftover plan on `manage-execution-manifest`; (12) the PLAN-LB-199 byte-identical executor read as wrote-nothing, `prepare_execute.py:579`, and the detached-tree cache fallback `:724-734`, confidence 72 — follow-up: the leftover plan. A third read settled item 8 at confidence 76: the PLAN-LB-204 accepted-scope hash is taken from the live evidence root (`_cmd_loop_back.py:718-728`, `_criteria_snapshot.py:563-580` reads live file bytes) and the close compares `--head` only with the validated review heads (`:844-871`, `:957-970`), never with the checkout HEAD; follow-up: the leftover plan on the manage-status close path. Item 16 was presented at confidence 62 (the whole-tree supersede at `_cmd_mark_step.py:650` and the post-gate read at `:950-951` re-read; what "covers the whole tree" means is the operator's definition) and the operator chose proposal 1: fail closed, so only a same-arm whole-tree success supersedes an unreadable row and the re-stamp reads all own rows; follow-up: the leftover plan on the manage-status surface, beside item 8. Also verified and left as medium backlog: `ensure_project_trailer` is defined at `git-workflow.py:308` and called only from `test_pr_body_contract.py`; `opencode_enforcement_apply` is called at `configure_harness.py:218-219` behind a `hasattr` and defined nowhere in `marketplace/`, so the call is dead and `opencode.adoc:269` claims it runs. Item 24 (the HIGH script-verb bootstrap) was presented at confidence 62 (`worktree-executor-refresh` re-read at `git-workflow.py:2268-2314`; whether it makes a branch-added verb resolve is unproven) and the operator chose proposal 1: make the Done-when observable; follow-up, NOT staged: one deliverable of the leftover plan, a test that builds a fixture worktree, adds a notation, runs `worktree-executor-refresh` and asserts the notation resolves; the entry retires on that test. Item 31 (the HIGH deep-lane outline writes no assessments) was settled by the orchestrator at confidence 78: the blocking half is closed (`q-gate-validation.md:258-283`, `:237`; an empty store reads not run), and the residue is lost coverage for plans whose domain implements no component analysis (`component-analysis-contract.md`, only `ext-outline-workflow` implements it); the PLAN-LB-54 D2 claim (outline skill missing from the return, hash cache) was not re-read; follow-up, NOT staged: a domain-neutral component-analysis implementation or an explicit "no coverage check for this domain" statement, in the leftover plan only on the operator's word. Item 52 (the HIGH domain narrowing that could leave `references.domains` empty) was closed at the headline by the orchestrator at confidence 85: the narrowing verb refuses a pass that would retain no user domain (`_cmd_domain_narrow.py:482-495`, `would_empty`, nothing written) and the phase writes nothing on it (`phase-3-outline/SKILL.md:662`); the executor's stripping of an empty argument (`set-list --values ""` exit 2) was not re-read and stays a lead with no follow-up, since nothing now needs that recovery. Item 60 (the HIGH PLAN-LB-171 remainder, the PR #2028 body) was presented at confidence 55 (PR #2028 re-read through the CI abstraction: the title names the Sonar read, the body describes the retirement-decision fix) and the operator chose proposal 2: retire the entry as a closed record, the body stays wrong and no PR edit is made; nothing is owed and nothing is staged. The HIGH CodeRabbit summary-only entry (item 5 of the walk) was retired by the orchestrator at confidence 74: the remaining ask, a summary-only security fixture, adds no branch, because the Merge Risk veto keys on the absence of a declared clean verdict and `test_comments_stage_filters.py:439-474` already asserts that a concern stated only in the summary is filed beside the clean control; `github_pr.py:407` was not re-read. The PLAN-LB-208 landing (c) (every build `orchestrator`-tier on Claude, compile and test-compile still on the task with no resolvable handback) was presented at confidence 58 (the 180 s window and the floored stamp re-read) and the operator chose proposal 1: route compile and test-compile through the same orchestrator handback as every other build; follow-up, NOT staged: a deliverable on the `manage-execution-manifest.py` and `_manifest_rules.py` surface beside the PLAN-LB-209 majors (item 3), in the leftover plan or as a deliverable of PLAN-LB-214 only if its surface allows, on the operator's word. The PLAN-LB-202 reversal-check invocation point was presented at confidence 60 (`execute-task/SKILL.md:67`, `workflow.md:108` re-read; the finalize-step record writer was not) and the operator chose proposal 1: the closing `finalize-step` records the check's verdict (`status`, `reversal_count`, `not_checkable`) and refuses to close without one; follow-up, NOT staged: one deliverable on `execute-task` and `phase-5-execute` (the record writer and `workflow.md:108`) in the leftover plan, on the operator's word. The recorded-decision-form question of the same entry was presented at confidence 52 (`execute-task/SKILL.md:65-67` re-read: the leaf enumerates the decisions and writes each check, the check cannot detect an omission) and the operator chose proposal 1: `criteria-authorize` and the outline's decision records accept an optional recorded `check` of kind, path and value, the leaf reads the recorded checks and enumerates only prose decisions itself, so an unrecorded approved decision shows as an omission; follow-up, NOT staged: its own plan on `manage-solution-outline`, the decision-log writer and `reversal_check.py` input, on the operator's word. The PLAN-LB-184 trust-model residual (a leaf can call `halt answer` itself) was presented at confidence 55 (`_cmd_halt.py:395-438` re-read: the answer records only `selected` and `answered_at`, no caller context) and the operator chose proposal 1: `halt answer` records `answered_by` (the dispatch context from the platform-runtime seam) and the halt gate and the landing audit refuse or flag a leaf-sourced answer; follow-up, NOT staged: one small plan on `manage-status` (`_cmd_halt.py`, the gate reader, tests) whose first deliverable verifies that the seam distinguishes a leaf from the main context, on the operator's word. That closes the walk: no item is left to present, and staging stays the operator's word.
- **2026-12-16 — PLAN-LB-209 and PLAN-LB-210 landings analyzed and shipped (orchestrator, on the operator's "analyze, land and emit").** The inbox held two live messages, `rb-lb-209-orchestrator-tier-e2e-step-and-escalation-exemption-001` (PR #2142, merge `11137cc57`, 4 of 4 deliverables) and `rb-lb-210-landing-review-counts-and-required-queue-merge-route-001` (PR #2141, merge `cfbffc478`, 3 of 3 deliverables), both runbook lane, harness `opencode`, model `deepseek-v4.1-flash/high`. Both PRs are `merged` through the CI abstraction, both progress files match their messages, and `review-gate` re-read gives 0 unresolved threads, 0 body findings, `merge_allowed: true` on each, as stated. `complete: false` on `total_tokens=unknown` alone for both: no defect (ruling 2026-10-23 item 4). One read-only `execution-context-level-5` leaf per landing read three layers; the orchestrator re-read the points it records and kept the rest as unverified leads (`landings/PLAN-LB-209.md`, `landings/PLAN-LB-210.md`). **Layer-3 majors, reported to the operator and NOT staged** (default profile): PLAN-LB-209 — a routed e2e command leaves the task and the footprint pre-filter then drops its `verify:e2e` step, so the declared e2e build never runs (`manage-execution-manifest.py:3075`), and the tier resolve loses the Maven `-pl` module identity (`:1215`); PLAN-LB-210 — beside a required merge queue the new stop route fires on EVERY `needs_user` verdict, not only a content conflict, and no in-workflow exit remains (`conflict_gate.py:404-415`). Minors stay in the landing records. Footprint: 209 realized 14 files against 7 declared, 210 realized 9 against 6; the two share no file, and neither shares one with the staged PLAN-LB-212 or PLAN-LB-214 or the running PLAN-LB-211. Rows `shipped` and stamped (`#2142`, `#2141`, the landing paths, `lb-209-…`, `lb-210-…`); the messages are archived and both pairs moved out of the live queue. Running plan left: PLAN-LB-211, so two launch slots are free under `parallelization_scope` 3.
- **2026-12-15 — PLAN-LB-211 running; PLAN-LB-214 staged; CLAUDE.md fixes merged (operator word "211 is running. stage the fix plan. Merge the fixes, land all changes").** PLAN-LB-211 is recorded `running` on the operator's confirmation of the launch; R is 3 of N=3 (209, 210, 211), so nothing further is emittable until one lands. The layer-1 majors (a) and (b) of the PLAN-LB-208 landing are staged as **PLAN-LB-214** (`window-sized-bot-completion-and-ci-complete-waits`, WS-04, runbook lane): `corpus spec-skills` emit_allowed true, no missing skills; `corpus cross-check` determinate with 0 blocking candidates and one shared file, `github_pr.py`, with the running PLAN-LB-211 (a single shared file never blocks; the lane rebases over whichever lands first). It is staged, not emitted, and its two hypotheses (the 180 s host figure, and that a 180 to 569 s CI-complete call is backgrounded) are labelled in its Claim Labels for the outline to settle. The pull request carrying the three `CLAUDE.md` fixes of the prompt audit (#2140, label `skip-bot-review` on the operator's earlier word) was merged through the merge queue (merge `8844e88c0`, checks green) on the operator's word "Merge the fixes". The standing merge authorization of `CLAUDE.md` covers the merge verb; nothing else about that file is changed.
- **2026-12-15 — PLAN-LB-208 landing analyzed and shipped (orchestrator, on the operator's "analyze, land and emit").** The inbox held one live message, `rb-lb-208-foreground-window-for-result-bearing-waits-001` (`kind: landing`, runbook lane, harness `opencode`, model `muse-ember-1.1-free/max`). PR #2139 is `merged` through the CI abstraction (merge commit `138cee3cb`, current `main`); the lane's progress file matches the message line for line; `review-gate` re-read gives 0 unresolved threads, 0 body findings, `merge_allowed: true`, as stated. `complete: false` on `total_tokens=unknown` alone: no defect (ruling 2026-10-23 item 4). One read-only `execution-context-level-5` leaf read the landing on three layers; the orchestrator re-read the points it records and kept the rest as unverified leads (`landings/PLAN-LB-208.md`). **The realized footprint is 33 files against 6 declared:** it shares three files with the running PLAN-LB-209 (`manage-execution-manifest.py`, its `SKILL.md`, `plan-marshall/workflow/execution.md`, all comment or documentation edits) and `test_cmd_resolve.py` with the staged PLAN-LB-212; 209's lane must rebase over them. **Layer 1: three majors, reported to the operator and NOT staged** (default profile: a follow-up becomes a spec only on the operator's word): the objective "result-bearing waits sized against the window" holds for the two `automatic-review` verbs only, the `bot_completion` poll (480 s) and the CI-complete wait (569 s) stay ceiling-sized, and `per_task` is unreachable on Claude because every engine's floor stamp (330 or 360 s) exceeds the 180 s window (see the Open Defect). The 180 s figure is still the consumers' report, persisted `unverifiable`; the claim that the tier is decided in `_cmd_client_build.py` is `corroborated`. Layer 2: 3 minors (two refusal branches no test reaches, a dropped zero-margin guard, an unexplained test-setup change); layer 3: 3 minors (a silent broad `except` at import, `_cmd_client_build.py:128`; an error seam read lifting the CI wait to 630 s, `ci_complete_precondition.py:210`; an unpinned default-target test) and one point not shown by reading (whether a 180 s call stays in the foreground on the host). Minors stay in the landing record. Row `shipped` and stamped (`#2139`, `landings/PLAN-LB-208.md`, `lb-208-foreground-window-for-result-bearing-waits`); the message is archived and the pair moved out of the live queue. Running plans left: PLAN-LB-209 and PLAN-LB-210, so one launch slot is free under `parallelization_scope` 3.
- **2026-12-15 — inbox drain of `lessons-routing-114` to `-125`: ten findings staged as five plans, two low findings discarded (operator word "drain, stage the plans, land and emit").** All twelve messages were read in full and each carries the orchestrator's own re-read lines of the lessons sweep (HEAD `4c796d0b8`); the lines the specs rest on were re-read again at `cba678aa6` where the spec names them (`_cmd_client_query.py:877-895`, `orchestrator.py:5868-5877` and `:6127-6139`, `runbook_lane.py:4614-4628`, `branch-cleanup.md:405` and `:1741`, `emit-landing.md:276` and `:299-303`, `execution.md:262-284`, `manage-metrics.py:121-130`, `github_pr.py` pre-filter 1). Not re-read, kept as the sweep's reading and labelled so in the specs: the lines of `claude_runtime.py`, `_claude_runtime_impl.py`, `automatic-review/SKILL.md`, `manage-execution-manifest.py`, `_manifest_rules.py` and `_build_shared.py`, and every consumer figure. None of the twelve was already tracked in this epic (a content search of `epic.md` for the ten defect symbols found only the unrelated `append-deliverable` minors of PLAN-LB-196). The five plans group by surface, because the limit on a plan is the reviews and lane runs it costs: **PLAN-LB-208** (WS-04, message 114: the platform seam states the foreground window, the execution tier and the result-bearing waits are sized against it; six files, four deliverables), **PLAN-LB-209** (WS-01, messages 115 and 122: an orchestrator-tier e2e canonical gets its own manifest step, a pending operator escalation is exempt from the no-progress reclassification; seven files, four deliverables), **PLAN-LB-210** (WS-01, messages 116 and 120: `emit-landing` writes the three review counts from the review gate, `queue_wait: forbidden` beside a required merge queue is never routed to a direct merge; six files, three deliverables), **PLAN-LB-211** (WS-05, messages 119, 121 and 123: the review gate reads a bot's in-place discharge, `fetch_findings` files a bot comment posted after its thread was resolved, the runbook lane records which named global skills it loaded; six files, four deliverables), **PLAN-LB-212** (WS-02, messages 117 and 118: a parent-pom quality-gate profile is enriched, `append-deliverable` writes a bullet into a template Done-when block; four files, three deliverables). All five are on the runbook lane, and their declared surfaces are `declarative` and share no file with each other or with PLAN-LB-207 (`corpus surfaces`, 36 claimed paths, no overlap). Messages 124 and 125 (low, `pm-dev-java-cui` `cui-logging` and `pm-dev-java` `junit-core`) were first staged as PLAN-LB-213 and then **retired**: the founding rule of this epic is critical and high only (2026-10-07, FOCUS of 2026-10-23), and a documentation rule that a consumer lost a test to is medium or low content for the backlog, not a live blocker. The spec is kept at `plans/archive/PLAN-LB-213-java-logging-reuse-and-unicode-escape-rules.md` (row `retired`); the two findings are discarded from the inbox with their text intact in the archived messages and the spec. Notes carried: message 114's 180 s figure is the consumers' report and is a HYPOTHESIS in PLAN-LB-208 to be measured at outline; PLAN-LB-211 deliverable 2 may be limited by the provider payload carrying no resolution time (its verify-first clause says so); PLAN-LB-209 deliverable 2 found that the no-progress predicate lives in `manage-tasks` `_tasks_query.py`, not in `execution.md` and `manage-metrics.py` as the message said, so the spec's surface names the script. Messages 114, 115 and 116 were restored after an earlier amend and carry the recurrence evidence of the 2026-12-15 sweep. Disposition `staged` for ten messages, `discarded` for two; each message is archived once its decision-log line is written.
- **2026-12-08 — handle-open second pass at threshold 59 (orchestrator, on the operator's "decide all that is 60% and more confidence"; the knob `orchestrator.decision_confidence_threshold` went 70, then 69 for "70 and above", then 59).** One read-only analysis envelope re-read all 96 items (64 defects, 26 watches, 6 questions; three defects were relocated by the first pass, the PLAN-LB-202 question split into two and two questions are new). A claim I had not re-read capped the confidence at 59, so no row whose evidence the analysis marked "none" or "unchecked" was decided. Decided and re-read (9): the PLAN-LB-196 entry re-headed as minors (confidence 85), the stale OpenCode names of the PLAN-LB-48 entry (75), the CodeRabbit-summary headline (75) and the outline-parser fixes (75) narrowed in place, and five retired and relocated to `history.md` § "Settled by handle-open on 2026-12-08 (second pass)": the PLAN-LB-67 report-integrity record (70), the shared-quota watch (78), the post-quota-reset merge watch (72), the head-dependent re-fire watch as out of focus (70) and the empty `MARSHALL_VERSION` watch (80, its trigger `registry_parity` ready is met; the D4 base evidence file is gone and its fate is unknown). No decision here has a plan as consequence, so no follow-up is owed; every plan-shaped item (the PLAN-LB-205, 201, 204, 203, 198 and 199 fixes, item 92 and others) stays presented, because staging is the operator's word. The analysis also found: the uncommitted `.plan/marshal.json` carries 59, the operator's own setting, and the anchor was stale on it; the condense marker is at `epic.md` line 325 after this pass.
- **2026-12-08 — handle-open item 1 answered and PLAN-LB-207 staged (orchestrator, on the operator's answer "1" to proposal 1 of item 1).** The operator chose to stage the small documentation plan with its riders. Staged `plans/PLAN-LB-207-reversal-check-error-disposition-and-recipe-hardening.md` (runbook lane, WS-01, queue row `queue/PLAN-LB-207.json`, status `staged`), four deliverables, below the six-deliverable guard so no split rationale is owed: (1) the hand-back for a refused diff, stated once in `execute-task/SKILL.md` with the cross-reference at `workflow.md:86`; (2) the recipe's `--no-color` and producer-exit-status gaps, the leftover `git -C` pointer at `execute-task/SKILL.md:44` and the unnamed snapshot-state read at `:62`; (3) a directory `path_preserved` decision read as a prefix or reported `not_checkable` (settled at outline, never a pass); (4) the tests of the PLAN-LB-206 landing that cannot fail for the property they name, plus tests for deliverables 2 and 3. Every claim is labelled `OBSERVED` from the points re-read in the PLAN-LB-206 analysis, two `HYPOTHESIS` claims carry a verify-at-outline clause (the snapshot-state verb, whether a directory prefix is safe for the line kinds). Checks: `corpus surfaces` reads the surface `declarative` with 4 claimed paths and none unresolved, `corpus spec-skills` reports `declaration: declared` and `emit_allowed: true`, `corpus lint-done-whens` 0 findings. Disjointness: no live or staged plan declares any of the four files (the queue held only this row). The separator refusal, the recorded decision form and the missing invocation point are NOT in the plan and stay the operator's. Emit is not done: it needs the operator's word, and `launched` and `running` are never recorded without it (`auto_emit` is false).
- **2026-12-08 — handle-open run (orchestrator, on the operator's "handle-open, with auto-decide from 70%+"; the operator also set `orchestrator.decision_confidence_threshold` to 70).** Threshold 70, source `knob` (the contract decides an item only when its confidence is STRICTLY GREATER than 70, so an item needs 71 or more; the knob was 90, the unset default, and the write modified the tracked `.plan/marshal.json` in the main checkout, uncommitted). Inventory over the four sources, numbered in epic.md line order: 67 Open Defect entries, 26 Watch entries, 3 operator questions (the PLAN-LB-201 L2-1 question, the PLAN-LB-202 L1-1 and L2-1 questions, the second condense generation), no separate landing-residue source read; every source read, none unreadable. One read-only `execution-context-level-5` envelope analysed the whole inventory at HEAD `5ddbb6ce4`; the orchestrator re-read every point it decided on. **Decided (4):** item 22 (the padded landing fence, closed by #1957, `27f4e4b96`, confidence 85), item 37 (build-finding dedup folding distinct failures, headline closed by #2113, `2b92cae50`, confidence 75; "a recurrence keeps the first detail" stays an unchecked lead), item 43 (the main executor generated for OpenCode, regenerated: `MARSHALL_VERSION = '0.1.2247'`, four project-local `default-bundle` lines, confidence 85), and the cleanup half of item 69 (the PLAN-LB-179 base worktree is gone, confidence 90; the three layer-3 leads stay as an open Watch). Each was marked in place with its pointer, and the three whole-entry retirements were then relocated verbatim to `history.md` § "Settled by handle-open on 2026-12-08: the padded landing fence, the build-finding dedup key and the OpenCode-generated executor" by the second `cleanup` pass of the same session, leaving a pointer each. **Not decided although the leaf proposed closure, and why:** item 29 (CodeRabbit summary-only concerns: the filing is in `coderabbit.md:161-172`, `af1ad9513`, but the entry also wants a summary-only security fixture, which is not shown), item 88 (the empty `MARSHALL_VERSION` is closed, but the entry's own retire trigger, `registry_parity` ready, is not met: it reads `indeterminate` because the registry pins 0.1.2252 ahead of the executor's 0.1.2247, and `.plan/temp/base-clone` is gone, so the only copy of the D4 base evidence file cannot be confirmed to have been saved), and the partly closed 11, 23, 24, 27, 38, 42, 45, 51, 54, 56, 59 and 61, whose closed parts the leaf cites but the orchestrator did not re-read this run (carry to the next run, each needs its own positive account before the entry is narrowed). Plan-consequence items are NOT decided: every STILL-OPEN defect names a fix plan, and staging stays the operator's word (the `default` profile and the contract's eight prohibitions). **Factual answer, question 96 (a second condense generation):** the leaf and a re-read of `condense.md` agree that a second generation appends the whole current `epic.md` (about 159 KB) to `history.md` below generation 1 (`history.md:3669-3981`, closed), rewrites `epic.md` with `## Decisions` verbatim, and keeps every Open Defect entry because all of them are open; what shrinks is the multi-sentence entries at the top of Open Defects, which become digests citing `history.md` and `landings/`. Whether to remove the marker (`epic.md` line 326 before this edit) stays the operator's call. **Presented to the operator: 92 items, one per turn, most consequential first (the PLAN-LB-206 layer-3 major first).**
- **2026-12-08 — PLAN-LB-206 landing analyzed and shipped (orchestrator, on the operator's "analyze landed").** The inbox held one live message, `rb-lb-206-reversal-check-fail-closed-diff-parsing-001` (`kind: landing`, runbook lane, harness `opencode`, model `deepseek-v4.1-flash/high`). PR #2126 is `merged` through the CI abstraction (merge commit `5ddbb6ce4`, on `origin/main`, directly on `ee1ba9613`); `git show --stat` reads 4 files, +1023/-98, the four declared Expected Surface files. Review numbers re-read with `review-gate` (0 unresolved threads, 0 body findings, `merge_allowed: true`, as stated). `complete: false` on `total_tokens=unknown` alone: no defect (ruling 2026-10-23 item 4). Leads, not contradictions: the PR body still says "green at final head `e98724f9e`" although the lane pushed six later heads, and the progress file stops at `5a6848a1b` while the message names `a98b1840a` and `0151efe4e`. One read-only `execution-context-level-5` leaf read the landing on three layers; the orchestrator re-read the points it records at their `file:line` and recorded the rest as leads. **One layer-3 major, reported and NOT staged under the `default` profile:** no document states the leaf's disposition on a `status: error` from the check (see the Open Defect). Layer 1: 2 minors (the separator refusal is redundant with the LF-only split; "trailing blocks missing" is undetectable at a block boundary); layer 2: 6 minors (tests that do not bear the property they name); layer 3: 4 further minors (empty diff reads as clean, no `--no-color`, a directory `path_preserved` counts untouched, a leftover `git -C` pointer). The three spec hypotheses held (`git -C` conflicts with the cwd-pinned rule; the prefix pin works under `diff.mnemonicPrefix`, `diff.noprefix` through git is not shown by reading; one existing error code). Row `shipped` and stamped (`#2126`, `landings/PLAN-LB-206.md`, `lb-206-reversal-check-fail-closed-diff-parsing`). Collisions: none observed. The check still has no call site (L2-1 of the PLAN-LB-202 landing), so this change alters no run until the operator decides that. Proactive emit: nothing emittable, blocked on no staged plan (R=0, 4 slots free).
- **2026-12-08 — PLAN-LB-205 landing analyzed and shipped (orchestrator, on the operator's "analyze landed").** The inbox held one live message, `rb-lb-205-marshalld-start-readiness-and-audit-lifecycle-001` (`kind: landing`, runbook lane, harness `opencode`, model `deepseek-v4.1-flash/high`). PR #2124 is `merged` through the CI abstraction (merge commit `ee1ba9613`, on `origin/main`, parent `5537cbb32` = the #2125 ledger land; merge-group run `48064538869` `success`); `git show --stat` reads 10 files, +1456/-106, matching the narrative. The review numbers were re-read at the merged PR with `review-gate` (0 unresolved threads, 0 body findings, `merge_allowed: true`, as stated; the handled count is 0 of 0). `complete: false` on `total_tokens=unknown` alone: no defect (ruling 2026-10-23 item 4). One lead recorded, not a contradiction: the progress file names `8f4b62f77` as the merge head (a branch-only `merge: origin/main` commit the squash replaced), the landing names `544ef28ef`; CodeRabbit's last check state on the head was `NEUTRAL` (rate-limited), so the head after its last reviewed commit rests on the standing review authorization. One read-only `execution-context-level-5` leaf read the landing on three layers; the orchestrator re-read every point it records at its `file:line` (the working tree was at the merge commit) and recorded the rest as leads. **No layer-3 major**: eight layer-3 minors (a start-marker check-then-write race that narrows the lane's "a second child always refuses" claim, `stop` and `drain` that ignore a starting daemon, a forced `stop` that writes a false `stale_state_cleaned`, a queued SIGTERM during pre-bind, `interaction-audit.log.1` never retention-pruned against the seven-day statement, a leaked descriptor, a swallowed retention error with dead code, a false docstring), one layer-1 minor (D1 against D4: an `upgrade` during the starting window) and three layer-2 minors stay in `landings/PLAN-LB-205.md`. **One layer-2 major, reported and NOT staged under the `default` profile:** the plan's central D2 property (the bind no longer waits on the retention pass) has no test that can fail, because the named large-log test stubs the spawn and the ping and no test in the build-server directory references the retention scheduler. Not shown by reading: the daemon's shutdown path (SIGTERM now joins the retention worker and cancels job tasks), which could push an `upgrade` drain past its grace. Row `shipped` and stamped (`#2124`, `landings/PLAN-LB-205.md`, `lb-205-marshalld-start-readiness-and-audit-lifecycle`). Collisions: none observed; PLAN-LB-206 declares `phase-5-execute`, `execute-task` and `test_reversal_check.py`. Authoring lessons: a consumer of a changed output belongs in the Expected Surface as OBSERVED, not as a hypothesis, and a Done-when that names a test should name what it must fail on. This lane's build-server preflight read `ready` and every build was routed, unlike the 200 and 201 lanes, so it neither supports nor contradicts the 205 premise further; the change is not yet in the running daemon. Proactive emit: nothing emittable, blocked on no staged plan (R=1, PLAN-LB-206 running, 3 slots free).
- **2026-12-08 — PLAN-LB-201 landing analyzed and shipped (orchestrator, same drain).** The inbox gained `rb-lb-201-required-step-survives-posture-cutoff-001` while the drain ran, so it was drained too: PR #2117 is `merged` (merge commit `4bda1baf4`, on `main`, merge-group run `48034123312` `success`), review numbers re-read at the provider equal the landing (0 / 0, `merge_allowed: true`), the narrative's later fix commits exist as objects. One read-only leaf (level 5); the orchestrator re-read the points the report lists. **One layer-3 major, reported at once and NOT staged under the `default` profile**: the identity matcher misses a step spelled with markdown underscore emphasis or a double-hyphen dash (`_manifest_criteria.py:56`, `:77`). A layer-2 decision is the operator's: an explicit `off` override still drops a step a criterion names, a documented choice that follows the spec's Objective. Row `shipped` and stamped (`#2117`, `landings/PLAN-LB-201.md`, `lb-201-required-step-survives-posture-cutoff`). `complete: false` on `total_tokens=unknown` alone: no defect. Collisions: none observed. Authoring lesson: a rule that changes behaviour should declare every document that restates it (three declared files, thirteen touched). Both 200 and 201 report the build-server preflight `down` with a mid-run recovery, which is evidence for the running PLAN-LB-205 (the lane's account, not verified here). Bundle source changed (`manage-execution-manifest`, `phase-1-init`, `phase-4-plan`, `ref-workflow-architecture`), so `/apply-changes` is owed for 201 too.
- **2026-12-08 — PLAN-LB-200 landing analyzed and shipped; PLAN-LB-205 and PLAN-LB-206 recorded running (orchestrator, on the operator's "analyze, land and emit").** The second `kind: landing` message of `rb-lb-200-build-findings-flood-bound` (`-002`) was drained: PR #2113 is now `merged` at the provider (merge commit `2b92cae50`, on `main`, merge-group run `48032527836` `success`), so this one IS a full ship, and the "PR #2113 open" Watch is retired. Review numbers re-read at the provider with the progress-file disposition: 0 unresolved threads, body findings 1 of 1 handled, refusal `thread_concern_remains` on the resolved thread `AexUQ` — equal to the landing; the operator chose to dismiss that thread and merge (progress file lines 79-82). One read-only leaf (level 5); the orchestrator re-read the points the report lists. **No layer-3 major**: nine layer-3 minors (the cap-summary fold: its identity omits the command, its type-file scan can miss the record and file a second summary, its documentation says "(producer, command, suppressed count)" where the code folds on the set of suppressed keys; the fold's reobserved/history read-modify-write and find-or-append are not atomic; the bulk resolve selects from an unlocked scan, reports `none_matched` over a corrupt file, and the accumulation scan has no `try`), five layer-2 minors, two layer-1 minors (parsers and the store already dedup, so `occurrence_count` under-reports; "reversible in one call" takes K+1 calls). All stay in `landings/PLAN-LB-200.md` under the `default` profile; nothing is staged. Row `shipped`, stamped (`#2113`, `landings/PLAN-LB-200.md`, `lb-200-build-findings-flood-bound`). `complete: false` on `total_tokens=unknown` alone: no defect. Collisions: none observed. Authoring lesson: a bound on a shared store path reaches the routed (daemon) leg and the shared JSONL primitive, so the declared surface (seven files) understated a 28-file footprint; declare the routed leg and the storage primitive. A Watch records the lane's unverified lead about a merge-queue timeout. Bundle source changed (`script-shared`, `manage-findings`, `tools-file-ops`, the build wrapper docs), so `/apply-changes` is owed for 200 too. Decision log: PLAN-LB-205 and PLAN-LB-206 were emitted, and are recorded `launched` then `running` on the operator's "205 and 206 are running"; the land of the ledger went through #2121 (`7f4166b2b`).
- **2026-12-08 — PLAN-LB-203 and PLAN-LB-204 landings analyzed and shipped; PLAN-LB-200 observed, not shipped (orchestrator, on the operator's "analyze, land and emit").** Three `kind: landing` messages were drained. **PLAN-LB-200** (`rb-lb-200-build-findings-flood-bound-001`): PR #2113 is `open` at the provider (the lane stopped at the operator's "Stop; leave the PR open"), so it is NOT a full ship: no landing report, row stays `running`, a Watch records it, the message is archived (disposition `observed`). `review-gate` with the progress-file disposition reproduces the landing's numbers and its refusal `thread_concern_remains` on the resolved thread `AexUQ`; without the disposition input it answers `body_findings_undisposed`, which is the input absent. **PLAN-LB-203** (#2114, `ab84e3f28`, `landings/PLAN-LB-203.md`) and **PLAN-LB-204** (#2120, `faf6e5c06`, `landings/PLAN-LB-204.md`): both merged, review numbers re-read at the provider (0 / 0 / 0, `merge_allowed: true`, equal to the landings), rows were `running` and are `shipped`, stamped (`lb-203-large-file-task-split`, `lb-204-accepted-unrequested-change-carries-forward`). One read-only leaf per landing (level 5, runbook lane on OpenCode `deepseek-v4.1-flash/high`); the orchestrator re-read the points each report records as re-read and recorded the rest as leads. `complete: false` on `total_tokens=unknown` alone for all three: no defect (ruling 2026-10-23 item 4). No blocker. Two layer-3 majors, reported at once and NOT staged under the `default` profile: PLAN-LB-203 (the recovery's `compose` call is rejected as written) and PLAN-LB-204 (an acceptance hashes the live working tree, so content committed after the review can be accepted unseen). No corpus verdict persisted (the findings that touch a spec premise settle verify-at-outline hypotheses the landings already absorbed; the plans are shipped). Authoring lessons: a deliverable that adds a file should declare its path (203's new standard was undeclared), and an Adjacent clause of "left unchanged" or "read, not changed" should be checked against the constraint or deliverable that follows from it (203's `breaking-refactor-task-split.md`, 204's `_criteria_snapshot.py`). Collisions: none observed; every undeclared file is in no other staged spec's surface. Bundle source changed (`phase-4-plan`, `phase-5-execute`, `plan-marshall` workflow, `manage-status`, `manage-solution-outline`, `phase-6-finalize`), so `/apply-changes` is owed for 203 and 204.
- **2026-12-07 — PLAN-LB-202's layer-3 major staged as PLAN-LB-206 (orchestrator, on the operator's "stage it", runbook lane, WS-01).** The operator's word lifts the `default` profile's hold on the one layer-3 major the PLAN-LB-202 landing reported. The claim was re-read at HEAD before staging and holds: `_parse_diff` sets `current = None` when `_diff_git_path` returns `None` (`reversal_check.py:286`), `_strip_diff_prefix` strips only `a/` and `b/` (`:205-207`), and every decision whose path is missing from `changes` increments `checkable_count` and continues (`:412-416`), so a `diff.mnemonicPrefix` diff reads clean; the `_parse_diff` docstring (`:258-262`) says such a header is refused, which the code does not do. L3-3 (`copy from/to` accepted, `:291-295`), L3-4 (truncation seen only for a header with no following line, `:271-276`, `:288-289`), L3-2 (`splitlines` at `:278`) and L2-3 (two edges only bump `checkable_count`, `:413-416`, `:438-444`; `workflow.md:87` promises four visible) were re-read the same way; L3-5 to L3-9 were re-read in `workflow.md:62-111` and `execute-task/SKILL.md:55-65`. One plan, four deliverables (fail-closed parser; one count field per missing edge; recipe pin plus the doc corrections; tests), no dependency; the `cross-check` row is determinate with no blocking candidate and no gate overlap (the 19 overlap rows are archived, shipped specs). Deliberately NOT in the plan: L1-1 (whether approved decisions should be backed by a recorded `{kind,path,value}` form, or D2 narrowed) and L2-1 (no invocation point), both the operator's decisions. Two spec claims are hypotheses settled at outline: that `--src-prefix=a/ --dst-prefix=b/` restores the headers under both settings, and that the plain-`git` rule in the phase-5 context forbids `-C`. Staged, not emitted: slots depend on the outstanding emit of 200, 201 and 203.
- **2026-12-07 — Operator paste "Analyze and fix: marshalld start-up and audit-log lifecycle" staged as PLAN-LB-205 (orchestrator, `analyze` paste mode, runbook lane, WS-02).** The operator's "analyze and fix" is the word to stage. Six observations were checked against `manage-build-server` by reading, and five of the six hold as code facts: (1) `_start_daemon` returns `running: true` right after the spawn (`manage_build_server.py:648-677`) while `Daemon.serve` binds the socket and writes the pidfile only after log rotation, journal replay and `_interaction_audit.gc()` (`marshalld.py:905-949`), and `_running_pid` reads the pidfile alone, so a second `start` in that window unlinks the starting daemon's socket and pidfile and spawns another (hazard in the spec, outcome a hypothesis); (2) `InteractionAudit.gc` loads the whole log with `read_text` and rewrites it, and `_append` has no size bound (`_marshalld_audit.py:210-219`, `:339-396`), so the 347 MB figure is explained; that the GC alone causes the one-minute delay stays a HYPOTHESIS to be timed at outline; (3) the daemon installs no signal handler and writes no lifecycle line, the lifecycle audit is written only by the control verbs, and `drain` of a down daemon (and `start`'s stale cleanup) removes the socket and pidfile with no audit line (`manage_build_server.py:731-734`, `:666`), so a death can leave no record; the cause of the observed one cannot be recovered; (4) nothing writes `daemon.log` (`log_path()` has one call site, `rotate_log`, and `double_fork` sends stdio to the null device), so the documented file never exists and an uncaught exception is lost; (5) `--help` lists `config`, and `SKILL.md:448-454` ("config — not exposed") contradicts the rest of the file. Item 6 needs no new verb: `upgrade` on a down daemon is a drain no-op plus a start (`manage_build_server.py:750-789`), so the doc states that. One plan, four deliverables (readiness; audit bound and non-blocking retention; death record and `daemon.log`; docs and the operator's two tests), `PLAN-LB-205`, no dependency; `cross-check` gate row is determinate with no overlap against any live spec (the 86 overlap rows are archived, shipped specs). Staged, not emitted: slots depend on the outstanding emit of 200, 201 and 203.
- **2026-12-07 — PLAN-LB-202 landing analyzed and shipped (orchestrator, on the operator's "analyze landed").** PR #2112 merged at `e5424ceb8` (five files: `execute-task/SKILL.md`, `phase-5-execute/SKILL.md`, `workflow.md`, the new `reversal_check.py` and its test file; the spec declared `workflow.md`, `execute-task/SKILL.md` and, as hypotheses, `scope_creep_check.py` and the test directory, so `reversal_check.py` and the registration in `phase-5-execute/SKILL.md` were outside the declared surface and are explained by deliverable 2 and the refuted H2); `landings/PLAN-LB-202.md`; the row was `staged` (no launch was recorded) and is `shipped`, stamped (`lb-202-approved-outline-decision-binds-execute`) and archived. One read-only leaf (level 5, runbook lane on OpenCode `deepseek-v4.1-flash/high`) read the merge on three layers; the orchestrator re-read the points it records as re-read (`reversal_check.py:195-324`, `:395-470`; `workflow.md:62-111`; `execute-task/SKILL.md:53-68`) and recorded the rest as leads. The review numbers were re-read at the merged PR with `review-gate` (0, 0 and 0, as stated). `complete: false` on `total_tokens=unknown` alone: no defect (ruling 2026-10-23 item 4). No blocker; one layer-3 major (an unparseable `diff --git` header is accepted, so a `diff.mnemonicPrefix` diff reads clean), one layer-1 major (H1 "confirmed narrowly" is overstated: the one enumerable record holds criterion rewrites, not code invariants, so every checkable decision is translated by the leaf the check polices), reported at once and NOT staged under the `default` profile; eight layer-3 minors and three layer-2 minors stay in the landing record. No corpus verdict persisted (the layer-1 finding judges the lane's conclusion, not a spec claim; the plan is shipped). Authoring lesson: a spec that adds an invocation-dependent check should name its producer and invocation point in a deliverable (here none exists, so enforcement is voluntary), and a hypothesis tagged "natural home" for new code should be left out of the declared surface. Bundle source changed (`phase-5-execute`, `execute-task`), so `/apply-changes` is owed for it.
- **2026-12-06 — Inbox drain: five `lessons-routing` findings staged as PLAN-LB-200 to 204; two medium ones observed (orchestrator, on the operator's "pull main, rebase your worktree, drain and stage the corresponding plans").** The ledger worktree was rebased onto `origin/main` at `9f8070e33` (nothing pending, nothing in flight). Seven messages (`lessons-routing-107` to `-113`, all valid, all `kind: finding`) were read; every ground-truth claim of the five high ones was re-read at HEAD and holds (`_build_shared.py:1081-1102`; `manage-execution-manifest.py:2908-2930`; `execute-task/SKILL.md:183-192` and a 0-match content sweep of 3,781 files for a decision-binding rule; `cost-sizing.md:104` and `phase-4-plan/SKILL.md:176`; `functional-review.md:287`, `:304`). Disposition `staged`, all on the runbook lane, no dependency and no overlap with each other or with any live row (`cross-check` gate population 0, five of five `declarative`): **107 → PLAN-LB-200** (WS-02; bound the build-findings ingest and add a bulk resolve by producer and category in `manage-findings`; three deliverables), **108 → PLAN-LB-201** (WS-01; a step the Done-when names survives the posture cutoff in the execution manifest; two), **109 → PLAN-LB-202** (WS-01; an operator-approved outline decision binds through execute, with a reversal check that reports `not_checkable` rather than passing prose-only decisions; three), **110 → PLAN-LB-203** (WS-01; split a task over a very large file by method or region batch and name the partial-envelope failure; three), **112 → PLAN-LB-204** (WS-01; an accepted `unrequested_change` carries forward keyed by path plus content hash, reusing the accepted-removal model; three). Disposition `observed`, no plan: **111** (pm-dev-frontend `jest-testing` has no `toHaveLength` / Sonar `S5906` rule) and **113** (pm-dev-java `java-core` has no signed-byte `& 0xFF` / `S3034` rule), both medium domain-bundle content, outside the high/blocking focus of this epic (ruling 2026-10-23) and about Sonar, which this repository does not run; both stay readable in `inbox/archive/lessons-routing/` and would be two documentation-only plans if the operator wants them. Open points for the outline of each plan are stated in its spec as verify-first clauses (200: whether the store already has an occurrence field; 201: which criteria source compose may read; 202: whether approved decisions have a checkable record, else split the check out; 203: the threshold value; 204: where the accepted set is frozen).
- **2026-12-05 — PLAN-LB-198 landing analyzed and shipped (orchestrator, on the operator's "analyze").** PR #2105 merged at `fdf17d43c` (eight files: four bundle files and four test files; `test_orchestrator_corpus.py` was outside the declared surface and carries the `corpus dependencies` half of Done-when 4, as the landing says); `landings/PLAN-LB-198.md`; the row was `running` and is `shipped`, stamped (`rb-lb-198-next-gates-fail-closed`) and archived. One read-only leaf (level 5, runbook lane on OpenCode `deepseek-v4.1-flash/high`) read the merge on three layers; the orchestrator re-read the points it records as re-read (`epic_spec_parser.py:589-605`, `:962-1119`; `orchestrator.py:5822-5846`, `:8495-8606`; the SKILL.md and orchestrate.md diff; the tests at `test_orchestrator_queue_view.py:370-419`, `test_epic_spec_parser.py:1100-1179`, `test_orchestrator_corpus.py:8220-8252`; `.gitignore:58`), corrected one citation the leaf got wrong (`:293` for the label regex, which is `:976`) and recorded the rest as leads. It also ran the merged dependency reader and the reader at `9a71a3240` over the 210 specs in the ledger, read-only, which turned the leaf's two over-match majors into a count. The three failing-run build logs the lane cites exist and carry the cited assertions; the U+2028 cases and ten of the fourteen shapes have no failing run at the base. The review numbers were re-read at the merged PR with `review-gate` (0, 0 and 0, as stated; the handled count is not re-verified; the comment listing's `unresolved: 16` is eight review bodies and eight issue comments, not threads). `complete: false` on `total_tokens=unknown` alone: no defect (ruling 2026-10-23 item 4). No blocker; one layer-3 major (the dependency reader over-matches and sequences valid specs), reported at once and NOT staged under the `default` profile; three layer-3 minors, one layer-1 minor and five layer-2 minors stay in the landing record. Hypotheses 0 to 3 and 5 persisted `corroborated`, 4 (a `###` subheading stays inside the span) `contradicted` and re-scoped by the lane. The progress file stops at head `4480eb036`; the five later heads and the later review rounds are known only from the landing message. Authoring lesson: a fail-closed predicate needs a negative control built from the corpus's own specs (prose, sibling bullets, a duplicate `none`), not from synthetic shapes alone; the lane's 14 shapes all fail open at the base and its valid-spec controls are four line-leading prose sentences, none a mid-sentence mention carrying an id and none a sibling bullet.
- **2026-12-05 — PLAN-LB-199 landing analyzed and shipped (orchestrator, on the operator's "analyze").** PR #2106 merged at `9a71a3240` (twelve files: four bundle files and eight test files; six of the eight test files were outside the declared surface, among them `test_prepare_execute_execute_core.py`, which carries the main new tests and which the lane's own drift list omits); `landings/PLAN-LB-199.md`; the row was `running` and is `shipped`, stamped (`rb-lb-199-consumer-base-evidence-and-order`) and archived. One read-only leaf (level 5, runbook lane on OpenCode `deepseek-v4.1-flash/high`) read the merge on three layers; the orchestrator re-read the points it records as re-read (`prepare_execute.py:243-249`, `:500-789`; `generate_executor.py:2365-2399`; `marketplace_paths.py:1040-1067`; `execute-script.py.template:506-519`; `git-workflow.py:2820-2845`, `:2890-2919`; `runbook-lane/SKILL.md:436-497`, `:1280-1295` and the merge diff of that file) and recorded the rest as leads. The review numbers were re-read at the merged PR with `review-gate` (0 and 0, as stated; the handled count is not re-verified). `complete: false` on `total_tokens=unknown` alone: no defect (ruling 2026-10-23 item 4). No blocker; one layer-3 major (reuse of a detached base tree swaps the executor's source), reported at once and NOT staged under the `default` profile; six layer-3 minors, two layer-1 minors and two layer-2 minors stay in the landing record. The leaf rated the "fails at `066de9e7b`" wording a layer-1 major; kept as a minor because the contradicting lane-text sentences predate this merge. Hypotheses 6, 7 and 9 persisted `corroborated`; hypothesis 8 (the reported failure is a consumer without vendored bundles) is unsettled until a reproduction. Authoring lesson: a Done-when that says "fails at `{sha}`" for new behaviour cannot be met literally (the base fails on a missing keyword) and the lane grades it through `mutation-after`; write "fails when the fix is reverted" for new behaviour and keep "fails at `{sha}`" for a defect that exists at that sha.
- **2026-12-05 — PLAN-LB-197 landing analyzed and shipped (orchestrator, on the operator's "analyze").** PR #2104 merged at `993c33569` (seven files: six declared, plus the new `_image_macros.py` that deliverable 1 and the "shared, not copied" constraint explain; `_cmd_classify_links.py` and the fixtures directory were declared and untouched); `landings/PLAN-LB-197.md`; the row was `running` and is `shipped`, stamped (`rb-lb-197-verify-links-unexamined-inputs`) and archived. One read-only leaf (level 5, runbook lane on `deepseek-v4.1-flash/high`) read the merge on three layers; the orchestrator re-read the points it records as re-read (`_image_macros.py:17`; `_cmd_verify_links.py:333-365`, `:436-535`, `:600-640`, `:905-965`; `_cmd_classify_links.py:11-24`; `test_asciidoc.py:1496`; `SKILL.md:218-228`; the guidebook `:190-197`; `_cmd_stats.py` at the base) and recorded the rest as leads. The review numbers were re-read at the merged PR with `review-gate` (0 and 0, as stated; the handled count is not re-verified). `complete: false` on `total_tokens=unknown` alone: no defect (ruling 2026-10-23 item 4). No blocker and no major; five layer-3 minors, three layer-1 minors and one layer-2 minor stay in the landing record under the `default` profile and are NOT staged. The one that matters most: a target with a space (`image::my diagram.svg[]`) still reads `broken_links: 0` when absent, the failure class the plan was written to close (`_image_macros.py:17`). Hypotheses 5, 7 persisted `corroborated`, 6 `contradicted` (not re-scoped), 8 `unverifiable`. Authoring lesson: Done-when 5 said "holds at `8852e16b5`" over a field the plan itself adds, which induced a vacuous test; a "holds at base" clause needs the field to exist at base.
- **2026-12-05 — `cleanup` found nothing to apply; the three PLAN-LB-196 majors staged as PLAN-LB-198 (orchestrator, on the operator's "cleanup, stage a fix plan and land and emit").** `cleanup`: one row, `running` (PLAN-LB-197), so every spec-level step was excluded by the running-row rule; `corpus lint-done-whens` 0 findings, `corpus surfaces` 1 of 1 declarative, `cross-check` 5 overlaps all against archived shipped specs (no action), `compact` found 0 relocation candidates and 0 unclassified over 60 Open Defects and 25 Watches entries (every qualifying entry carries a keep marker or a pointer), so nothing was relocated; `epic.md` stays 101 KB above the 80000 knob and the remedy is `condense`, not run. `restart-check` reads `not_ready` on two real signals (PLAN-LB-197 running; the unlanded ledger worktree). Staging: the three majors were re-read at HEAD `17da6d289` (`_read_emit_records` absent-log arm, the staged-file reader's `skills`/`persona` check, `DEPENDENCIES_HEADING_RE`) and all hold; the line numbers in the landing had drifted. Chosen over the PLAN-LB-195 documents plan because they are the gates `next` decides on. One plan, four deliverables, one workstream surface; the minors and the 195, 189 and 190 majors stay in Open Defects.
- **2026-12-05 — PLAN-LB-195 landing analyzed and shipped; the `verify-links` finding staged as PLAN-LB-197 (orchestrator, on the operator's "analyze, land and emit", "it is #195", "if plan-30 is the adoc-references: This is high").** PR #2100 merged at `8852e16b5`; `landings/PLAN-LB-195.md`; the row was `running` and is `shipped`, stamped (`rb-lb-195-plan-profile`). One read-only leaf read the merge on three layers; the orchestrator re-read the verdict-bearing points (`decompose.md:50`, `landing-analysis.md:65-67`, `cleanup.md:153-158`, `default.md:1-37`, `consolidating.md:1-45`, `orchestrator.py:1515-1563`, `analyze.md:183`) and recorded the rest as leads. Deliverable 4 is NOT met: four documents still restate profile rules and `consolidating.md` lacks the at-once layer-3 rule `analyze.md:183` dropped (one major in each of layers 2 and 3, the rest minor or info); reported to the operator and NOT staged. The review numbers: the lane's 35 threads and body 1/1 are its own record; `review-gate` at the merged PR reads `body_findings_undisposed` (handled 0), recorded as lane-consistent and not provider-reproducible. No corpus verdict persisted. The second inbox message, the consumer-repository finding `plan-30-docs-restructure-001` (plan `plan-30-docs-restructure` of `cuioss/git-document-repository`, unrelated to PLAN-LB-30), was verified against HEAD: image targets are never read (`_cmd_verify_links.py` extracts `<<>>`, `xref:` and `link:` only) and the directory scan skips Markdown and any `target` path with nothing in the result saying so. The operator ruled it high, so it was staged as **PLAN-LB-197** (new workstream WS-06; five deliverables; no dependency, no overlap). NOT staged from that message, as not this repository's surface: the outline, Q-gate and finalize proposals (reject a plan that rebuilds a configured skill's check, bound review rounds, exclude documentation rules from the "a rule needs a test that fails" lesson), which are design asks for the plan lifecycle, and the consumer repository's removal of its own document tests.
- **2026-12-04 — PLAN-LB-196 landing analyzed and shipped (orchestrator, on the operator's "analyze, land and emit").** PR #2098 merged at `9340b6a7d` (ten files, exactly the ten declared); `landings/PLAN-LB-196.md`; the row is stamped (`plan_marshall_plan_id` `rb-lb-196-orchestrator-mechanical-gates`) and archived. The row was still `staged` when the landing arrived (the launch had not been recorded), and the transition to `shipped` was accepted from there. One read-only leaf (level 5, runbook lane on `deepseek-v4.1-flash/high`) read the merge on three layers; the orchestrator re-read the points it records as re-read (`orchestrator.py:5215-5235`, `:5495-5524`, `:5735-5764`, `:8159-8250`; `epic_spec_parser.py:150-260`, `:940-1000`; `orchestrate.md:84-96`, `:256-267`) and recorded the rest as leads. The review numbers were re-read at the merged PR with `review-gate` (0 and 0, as stated; the handled count is not re-verified). `complete: false` on `total_tokens=unknown` alone: no defect (ruling 2026-10-23 item 4). One Open Defect (three layer-3 majors, nine minors, layer-1 and layer-2 gaps), reported to the operator and NOT staged. No corpus verdict persisted. The lane's `self-review` is `budget-exhausted` after three rounds. PLAN-LB-195's dependency on 196 is satisfied.
- **2026-12-04 — Inbox finding `pm-mcp-core-m2-m4-v2-002` staged as two plans, PLAN-LB-195 and 196 (orchestrator, on the operator's design, "stage" and "fold the mechanical ones into one").** The finding (high; sender: the orchestrator of the `pm-mcp-core` epic `pm-mcp-core-m2-m4-v2`) was verified against HEAD before anything was written. Corroborated: no machine-read `Depends on:` (no script reads the bullet), no `append-deliverable` verb and no `deliverable_count`, an overlap count that weighs an appended file like a rewritten one, and a slot count (`R`) defined over `launched` rows alone. NOT corroborated: that `analyze` stages one plan per finding by default (at HEAD a layer-3 fix is staged only on the operator's word), so that epic's closeout flood came from its own practice. Not verified: a `cleanup` "distribution" phase (none seen in Phases A1 to D). The operator's design: **plan-profile**, a small set of built-in documents (no extension point, no bundle contribution), each a strategy for creating plans, distributing deliverables and handling leftovers; the epic points to exactly one; `default` keeps today's behaviour and `consolidating` carries the rules that epic ran by hand. Staged first as five plans (191 to 195, one per surface), then folded on the operator's question "why so many plans?": the four mechanical plans shared `epic_spec_parser.py`, `orchestrator.py`, `orchestrate.md` and `SKILL.md`, so they would have collided, cost four lane runs and four review rounds, and a "surface" cut did not hold. PLAN-LB-191 to 194 are `superseded` by **PLAN-LB-196** (ten deliverables: the `Depends on:` gate, append-aware overlap with the spec question first, `deliverable_count` and `append-deliverable`, the slot count over `launched` and `running` with the running-set question) and archived with their specs; **PLAN-LB-195** (plan-profile, five deliverables) stays separate because it depends on 196 and is mostly documents. Both on the runbook lane in WS-03. Disposition `staged`; the message is archived once this entry, the rows and the log line are written. Not staged: a mechanical `fold` verb that merges two staged specs (ask 3's second half); it follows 193 and is the operator's call. No `emitted` row status was added (ask 4's first option): the status vocabulary is unchanged.
- **2026-12-03 — PLAN-LB-190 landing analyzed and shipped; the Sonar entry keep-marked (orchestrator, on the operator's "analyze and land").** PR #2092 merged at `52c4dfb8e` on top of the PLAN-LB-189 ledger land (#2093); eleven files, exactly the eleven declared; `landings/PLAN-LB-190.md`; the row is stamped (`plan_marshall_plan_id` `rb-lb-190-relocation-detector-quotes-and-foreign-ids`) and archived. One read-only leaf (level 5) read the merge on three layers; the orchestrator re-read the points it records as re-read (`orchestrator.py:8505-8545`, `:8640-8723`, `:8840-8894`) and recorded the rest as leads. The review numbers were re-read at the merged PR (0 and 0, as stated; the handled count is not re-verified). `complete: false` on `total_tokens=unknown` alone: no defect. One Open Defect (four layer-3 majors, five minors, layer-2 gaps), reported to the operator and NOT staged. Hypotheses 5, 6, 7 and 9 persisted `corroborated`. The Sonar entry now carries `[keep: open_item]`, the act the PLAN-LB-188 entry owed; it clears `relocation_unclassified_count` once the installed bundle carries 190. No row of this epic is live.
- **2026-12-03 — PLAN-LB-189 landing analyzed and shipped; 189 and 190 emitted and launched (orchestrator, on the operator's "next 2 commands", "both are running" and "analyze and land").** `next` emitted both (`corpus surfaces` both declarative, `cross-check` determinate with an empty gate population and no overlap, `corpus verdicts` 0 blocking, `spec-skills` `emit_allowed: true`, no overlap prompt); on "both are running" both rows went `launched`, then `running`. PLAN-LB-189's landing arrived the same day: PR #2091 merged at `f3892e1da` (eight files, all within the declared surface), `landings/PLAN-LB-189.md`, the row stamped (`plan_marshall_plan_id` `rb-lb-189-build-verdict-tie-fail-closed`) and archived. One read-only leaf (level 5, runbook lane on `deepseek-v4.1-flash/high`) read the merge on three layers; the orchestrator re-read the points it records as checked (`_cmd_mark_step.py:574-613`, `:633-679`, `:880-962`, `:1282-1292`, `:2050-2094`; `_freshness_crosscheck.py:838-867`). Review numbers re-read at the merged PR with `review-gate` (0 and 0, as stated; the handled count is not re-verified). `complete: false` on `total_tokens=unknown` alone: no defect (ruling 2026-10-23 item 4). One Open Defect (two layer-3 majors, three minors, layer-2 test and narrative gaps), reported to the operator and NOT staged. The four spec hypotheses persisted as `corroborated` verdicts; the lane's "D1 and D2 met" is met as the Done-whens read, and the two majors follow from the spec's own ambiguities (L1-1, L1-2). The lane's `self-review` is `budget-exhausted` after three rounds.
- **2026-12-02 — PLAN-LB-187 landing analyzed and shipped; the emit and the launch of 187 and 188 (orchestrator, on the operator's "analyze, land and emit").** PR #2086 merged at `9f4bd919d` (six files, the six declared); `landings/PLAN-LB-187.md`; the row is stamped (`plan_marshall_plan_id` `rb-lb-187-build-verdict-tie-degraded-reader`) and archived. 187 and 188 had been emitted and launched on the operator's word (recorded `launched`, then `running`, on "both are running"). One read-only leaf (level 5, runbook lane on `deepseek-v4.1-flash/high`) read the merge on three layers; the orchestrator re-read the points it records as checked (`_cmd_mark_step.py:592-676`, `:740-1030`, `:1070-1098`, `:1792-1803`, `:2034-2049`) and recorded the rest as leads. The review numbers were re-read at the merged PR (0 unresolved threads, 0 body findings, as stated; the handled count is not re-verified). The landing is `complete: false` on `total_tokens=unknown` alone: no defect (ruling 2026-10-23 item 4). One Open Defect (two layer-3 majors, seven minors, layer-2 test findings), reported to the operator and NOT staged. The lane's "D1 met" is partly refuted: the degraded re-stamp still lets the newest scoped row decide. PLAN-LB-188's landing arrived during the same drain: PR #2087 merged at `3a78f5c21` (14 files; the four beyond the declared surface are explained by deliverables and recorded as drift), `landings/PLAN-LB-188.md`, the row stamped (`plan_marshall_plan_id` `rb-lb-188-relocation-detector-silent-drop`) and archived. A second read-only leaf (level 5) read it; the orchestrator re-read the points it records as checked (`orchestrator.py:3185-3214`, `:8336-8365`, `:8425-8499`, `:8560-8619`, `:8690-8749`; `cleanup.md:198-206`) and the review numbers at the merged PR (0 and 0, as stated). `complete: false` on `total_tokens=unknown` alone: no defect. One Open Defect (two layer-3 majors, six minors), reported to the operator and NOT staged. The closed PLAN-LB-185 entry and the two 184 minors that rode 188 moved to `history.md`. No corpus verdict persisted. With both plans shipped no row of this epic is live: the staged `lessons-routing` specs PLAN-LR-08 and PLAN-LR-09 are that epic's to launch.
- **2026-12-01 — cleanup, two fix plans staged and the ledger landed (orchestrator, on the operator's "cleanup, gather a cleanup plan for the open issues, stage it and land").** Cleanup: the corpus was empty (0 rows, 0 specs), so phases A and C reported nothing to do; phase B marked the 76 relocation candidates `kept` (73 `open_item` and 3 `owed_outside`: the executor regeneration, the lane's base worktree, the empty `MARSHALL_VERSION`) and relocated two settled backlog records to the end of `history.md` under one `##` heading, leaving a pointer each; the detector reads 0 candidates and 0 unclassified, `relocated_pointer_reachable` ok. `epic.md` is still above the 80000 knob (about 100 KB after this pass's own entries) because the entries are open, not because the detector is wrong: the long open entries (the Sonar defect, the 184 and 181 entries) are what `condense` would digest, and that is the operator's call. Staged on the operator's word, one plan per module so they run together: PLAN-LB-187 (`manage-status`, the PLAN-LB-186 findings) and PLAN-LB-188 (`plan-orchestrator`, the PLAN-LB-185 findings with the two 184 minors on its files). Left out on purpose and still open: the trust-model residual and the concurrent status write (no mechanism; the operator decides), the Sonar docs-only-head defect (Sonar is not enabled here, 2026-10-28), the PLAN-LB-181 wait-call documents and the 184 minors on `ci_*`, `runbook_lane.py` and `build_server.py` (other modules, the operator's call), and every `BACKLOG under the focus rule` entry. Two cites of the 184 entry had drifted (`orchestrator.py:3082`, `orchestration-model.md:565`); PLAN-LB-188 carries them as claims to settle at outline. Admission: `lint-done-whens` 0 findings, `corpus surfaces` both declarative, `spec-skills` `emit_allowed: true` for both; `cross-check` finds no overlap between the two and names the staged `lessons-routing` PLAN-LR-08 and PLAN-LR-09 as overlap candidates of 188 (not running).
- **2026-12-01 — PLAN-LB-186 landing analyzed and shipped (orchestrator, on the operator's "analyze, land and emit").** PR #2082 merged at `77b2b6d25`; `landings/PLAN-LB-186.md`; the row is stamped (`plan_marshall_plan_id` `lb-186-build-verdict-tie-residue`) and archived. One read-only leaf (level 5) read the merge on three layers; the orchestrator re-read the points it records as checked (`_cmd_mark_step.py:560-611`, `:690-1033`, `:1180-1235`, `:1428-1439`, `:1780-1820`, `:1955-2005`; `_cmd_halt.py:336-427`; `manage-status/SKILL.md:470-509`; `phase-6-finalize/SKILL.md:1420-1443`; `_mark_step_done_fixtures.py:90-130`; `test_mark_step_done_build_verdict.py:405-436`). The review numbers were re-read at the merged PR: 0 unresolved threads, 0 body findings, as stated; the handled count is not re-verified. The landing is `complete: false` on `total_tokens=unknown` alone: no defect (ruling 2026-10-23 item 4). The 184 entries it closed moved to `history.md:3644-3648`. One new Open Defect (a layer-3 major with minors and layer-2 findings), reported to the operator and NOT staged. The Done-when of D3 ("a second override on the same answer is refused") was met with a stated deviation (an identical repeat is admitted), judged sound for a resolvable tree. No corpus verdict persisted (no layer-1 finding names a staged spec claim; the plan is shipped).
- **2026-12-01 — PLAN-LB-185 landing analyzed and shipped (orchestrator, on the operator's "analyze, land and emit").** PR #2081 merged at `04d820afb`; `landings/PLAN-LB-185.md`; the row is stamped (`plan_marshall_plan_id` `lb-185-epic-md-compaction-detector`) and archived. One read-only leaf (level 5) read the merge on three layers; the orchestrator re-read the points it records as checked (`orchestrator.py:2436-2452`, `:8268-8379`, `:8425-8523`, `:8600-8624`; the D4 and knob tests; `marshal-json-reference.md:148-165`; `configuration.adoc:66-79`; `cleanup.md:183-188`, `:326-330`; `analyze.md:376-383`). The review numbers were re-read at the merged PR (0 unresolved threads, 0 body findings, as stated; the handled count is not re-verified). The landing is `complete: false` on `total_tokens=unknown` alone: no defect (ruling 2026-10-23 item 4). One Open Defect recorded (a layer-3 major with minors, layer-2 test and document findings), reported to the operator and NOT staged. No corpus verdict persisted (no layer-1 finding names a staged spec claim). The detector's first read of this epic: 87,390 bytes, 78 candidates, none marked.
- **2026-12-01 — PLAN-LB-186 staged for the two layer-3 majors of the PLAN-LB-184 landing (orchestrator, on the operator's "stage it").** Three deliverables in the runbook lane, WS-05: module scope in the gate row's identity (L3-1), the re-stamp across arms (L3-3, which may end documentation-only if the test pin is deliberate), and the override answer bound to the refusal it answered (L3-2). Decided: one plan, because all three sit in `_cmd_mark_step.py`; no split (3 deliverables). Left out on purpose and named in the spec: the trust-model residual (needs an operator-versus-agent mechanism the repository lacks; the operator decides if the outline finds one), the minors on other files, and the `orchestration-model.md:565` contradiction. Re-read before staging: `_cmd_mark_step.py:526-537`, `:637`, `:664`, `:670-689`, `:857-968` and `_cmd_halt.py:17-26`. Admission: `corpus spec-skills` `emit_allowed: true`, `lint-done-whens` 0 findings, `corpus cross-check` determinate with no blocking candidate; running alongside PLAN-LB-185 is admissible (no shared file).
- **2026-12-01 — PLAN-LB-184 landing analyzed and shipped (orchestrator).** PR #2077 merged at `be59e6a75`; `landings/PLAN-LB-184.md`; the row is stamped and archived. One read-only leaf (level 5) read the merge on three layers; the orchestrator re-read the layer-3 points it records as checked (`_cmd_mark_step.py:526-537`, `:637`, `:664`, `:670-689`, `:857-935`, `:1560`; `orchestrator.py:3082`; `ci_complete_precondition.py:861-866`; `ci_verify.py:436-454`; `runbook_lane.py:1364-1369`; `orchestration-model.md:155`, `:565`). The review numbers were re-read at the merged PR: 0 unresolved threads, 19 body findings, both as stated; the handled count is not re-verified. The landing is `complete: false` on `total_tokens=unknown` alone, which is no defect (ruling 2026-10-23 item 4); no Open Defect is recorded for it. The six folded Open Defects moved to `history.md:3632-3642` on a positive account (the merge); what is left is one Open Defect (two layer-3 majors on `_cmd_mark_step.py` and minors), reported to the operator and NOT staged: a correction only on the operator's word. No corpus verdict persisted (no layer-1 finding names a staged spec claim). The spec's own D1 Done-when reads red-on-base only as a re-stamp; recorded in the landing, no spec to correct (the plan is shipped).
- **2026-11-30 — PLAN-LB-185 staged from a pasted compaction report; not emitted (orchestrator, on the operator's paste).** The paste (a session that compacted another epic) asked to fix the gaps or stage them as plans. Checked against the installed 0.1.2214 skill files: gap 1 holds (`compact` verifies pointer reachability only; the `cleanup` report names no candidate, kept entry or size; `restart-check` has no such signal), gap 2 holds (`analyze.md` Step 4 item 4 names no trigger), gap 3 is cut off mid-sentence and names an `owner-register.md` that no skill document mentions, gap 4 is absent. Not a defect of this repository's focus (high and blocking only) but the operator pasted it, so it is staged as one plan, in the runbook lane, and sequenced after PLAN-LB-184 (shared files). Decided in the spec: the trigger is a size knob on `status`, `next` and `resume-summary` plus a candidate read at the end of `analyze`; `analyze` relocates nothing. The byte figures are the reporter's and were not re-measured. Follow-up: the operator resends the missing text.
- **2026-11-30 — PLAN-LB-184 staged; the 179 fork is decided: raise `max_wait_iterations` from 3 to 10 (orchestrator, on the operator's word to stage).** The fork was left open for spec time. Raising the default fits the operator's standing quota policy (a quota refusal means wait, 90 minutes per wait, up to 10 waits; 2026-10-09 and 2026-10-23 item 1), which the default of 3 contradicts, and it keeps the wait budget finite; taking participation waits out of the budget would make a stalled bot an unbounded wait. Reversible before launch by editing deliverable 3 of the spec. Also decided: the Sonar `undecidable` defect stays out (Sonar is not enabled here) and the three wait-call documents without a Bash-timeout statement stay out (minors on files the plan does not edit, ruling 2026-11-12); both stay reported. Eight deliverables, inside the 12-deliverable authorization of 2026-10-08.
- **2026-11-30 — handle-open: the six OPEN, MAJOR defects go into ONE correction plan (operator, option 1 of the scope question).** In scope: 182 (build-verdict tie, three paths), 180 (merge authorization not bound to the foreign finding ids), 179 (wait ceiling), 183 (`condense` leaf document), 177 (`ci_verify.py`; on GitHub only item 4 matters, items 2 and 3 are GitLab-only) and 174 (symlinked and unreadable workflow directory), each with the companion minors on files the plan already edits (2026-11-12 ruling). Out of scope: the BACKLOG entries; the `HIGH` and `ANSWERED IN PART` remainders (still open, walked one per turn); the Sonar defect (Sonar is not enabled); the PLAN-LB-171 body and squash-message remainders (the operator's call, nothing to code); the PLAN-LB-179 worktree removal and the credential rotation (owed operator actions). Follow-up named: stage PLAN-LB-184 in the runbook lane. handle-open does not stage; the operator words the staging. Sequence it AFTER PLAN-LB-181 (#2069) lands, because the 180 and 179 minors sit on `automatic-review/SKILL.md`. Open design fork for its spec: 179 either raises the wait default or takes participation waits out of the loop-back budget. Re-read this run: `_cmd_mark_step.py:611`, `:618`, `:659` and `pre_merge_gate.py:1658-1674`, `:1754-1758` (the 182 paths 1 and 2 and the 180 claim hold at HEAD; 182 path 3 at `:727-805` was not re-read). Decided by the operator; confidence 75 against threshold 90, so not the orchestrator's decision.
- **2026-11-30 — handle-open: PR #2033 text carries the focus-rule marker; two delegating-consumer follow-ups join PLAN-LB-184 (operator, option 2).** Re-grounded by a read-only trace and re-read at `runbook_lane.py:1804-1825`, `:2169-2189` and `SKILL.md:774-779`. The follow-ups added to PLAN-LB-184's `runbook_lane.py` deliverable: correct the stale `runbook-lane/SKILL.md:776-778` sentence (it promises an architecture fallback the code never takes for an opted-in delegating workflow), and decide the shape where a caller delegates with `uses:` but carries no literal `skip-on-docs-only: true` line (it reaches the architecture branch; check it with a test checkout before changing the classifier). PLAN-LB-184 stays unstaged; the operator words the staging. Confidence 75 against threshold 90, decided by the operator.
- **2026-11-30 — handle-open: the PLAN-LB-171 D2(b) gap is retired and the PR #2028 body half carries the focus-rule marker (operator).** Re-grounded by a read-only trace and re-read at `runbook_lane.py:2324-2347` and `:2645-2657`: a carry-forward read reported without the marking is refused `carried_forward_unmarked`; PR #2036 is merged (`78951e23c`). Retired on that positive account; the corrected PR body stays the operator's call. Also noted from the #2036 description (not from code): its D3 made a delegating consumer answer `buildable`/`undecidable` with the delegation named, which bears on the Sonar entry. Confidence 85 against threshold 90, decided by the operator.
- **2026-11-30 — handle-open: the Sonar `undecidable` defect carries the focus-rule marker with its cites flagged stale (operator).** Re-read at HEAD: the three `runbook_lane.py` ranges no longer point at Sonar logic; `SKILL.md:848-861` holds the read step. Sonar is not enabled here (2026-10-28), so nothing is staged; the entry re-enters, re-grounded, on a Sonar-enabled consumer's report. Confidence 75 against threshold 90, decided by the operator.
- **2026-11-30 — handle-open: the lessons-ingest entry (pm-mcp-core -030..-043) carries the focus-rule marker (operator).** Only medium and low items remain and the High block is closed. Nothing was re-read in this run. Follow-up named, not staged: the Sourcery notice registration is a data-only fix riding the next plan on the review-bot registry. Confidence 70 against threshold 90, decided by the operator.
- **2026-11-30 — handle-open: the `unknown_producer` remainder is retired in part and the rest carries the focus-rule marker (operator).** Re-grounded by a read-only trace and re-read at `manage-execution-manifest.py:2978-2997` and `_maven_execute.py:651-657`. Retired on a positive account: the Maven degraded claim (PLAN-LB-58 D3, #1866) and the no-implementor `done` claim (compose refuses an unresolvable step). Kept open: the deep-lane outline entry and one inline `./pw` command in `pre-push-quality-gate.md`, a documentation fix that rides the next plan on that file. No plan is staged. Confidence 80 against threshold 90, decided by the operator.
- **2026-11-30 — handle-open: the hand-back and test-limit entry is narrowed and carries the focus-rule marker (operator).** Re-grounded by a read-only trace and re-read at `_cmd_client_build.py:405-408` and `_tasks_query.py:655`, `:667-681`: planning-time routing exists for a measured module; the residual is the first run of a never-measured module, which fails closed. No plan is staged and no follow-up is named. Confidence 80 against threshold 90, decided by the operator.
- **2026-11-30 — handle-open: the re-review inline-comment entry is narrowed and carries the focus-rule marker (operator).** Re-grounded at HEAD by a read-only trace and re-read at `github_pr.py:2410-2412` and `github_ops.py:844-887`: a re-review's new threads are fetched and filed; the one verified gap is a bot reply in an already-resolved thread, skipped as noise. No plan is staged. Follow-up named: report resolved-thread bot replies, riding the next plan on `github_pr.py`. Confidence 80 against threshold 90, decided by the operator.
- **2026-11-30 — handle-open: the sibling-repository lifecycle gap carries the focus-rule marker (operator).** No plan is staged: Antigravity is out of focus (2026-11-07) and the foreign-PR gate line was closed on 2026-11-18. The entry stays in Open Defects with the marker `BACKLOG under the focus rule (operator, 2026-11-18)` and is no longer walked; it re-enters on a fired trigger. Confidence 65 against threshold 90, decided by the operator.
- **2026-11-30 — inbox drain: landings of PLAN-LB-178, 180 and 183 analyzed and shipped; the hand-archive practice ends.** PLAN-LB-183 (#2064) shipped `archive-plan`, so each landing now ends with `orchestrator archive-plan --plan-id PLAN-NN` after its row is stamped and its inbox message consumed (`--dry-run` first); the first live runs were PLAN-LB-178 (row, spec and the emptied WS-01 charter) and PLAN-LB-180. The three layer-3 findings are open and unstaged: 180's unbound authorization, 183's condense leaf document, and (below) 182's three build-verdict paths; the 180 and 182 ones sit on the same record in `manage-status`. The finding `claude-code-new-rules-ingestion-2026-11-29` (rewrite the emphasis markers of 143 marketplace files, add a plugin-doctor rule) was discarded under the focus rule: prompt-style hygiene with no observed failure; it re-enters with an observed overtriggering failure.
- **2026-11-29 — the archive pass and PLAN-LB-183.** On the operator's word the terminal rows, specs and charters were moved by hand into `queue/archive/`, `plans/archive/` and `workstreams/archive/` (177 rows and 177 specs as pairs, WS-02 and WS-04), and the verb that does it was staged as PLAN-LB-183 with the run's findings. The run showed: the directories are read flat, so the live view is exact (`queue` 6 rows, `compact` ok, `queue-view.md` 202 to 28 lines); `--set-row` on an archived row answers `plan_not_found`; `corpus cross-check` no longer compares a new spec with finished ones; `land status` lists 722 paths. PLAN-LB-183 shipped (#2064): `--add-row` now refuses an archived id or slug and `corpus cross-check` reads `plans/archive/`, so the hand rules this entry set are retired.
- **2026-11-29 — fix plan staged and cleanup restructure.** On the operator's word the PLAN-LB-176 landing blocker and its companions were staged as PLAN-LB-182 (`lane=runbook`) and started; the PLAN-LB-177 majors were NOT staged (only the bot-only red run matters on GitHub; two are GitLab-only). `epic.md` was restructured into this forward-facing form on the operator's word: the full narrative is `history.md` (snapshot, `git mv`), `settled.md` and the files `landings/`, `plans/`, `queue/` stay where they are because queue rows point at them. A later `close` appends to `history.md`, it does not overwrite it.
- **2026-11-29 — landings of PLAN-LB-175, 176, 177 analyzed and shipped.** The 176 blocker and its two majors are PLAN-LB-182 (above). `/apply-changes` is owed (`history.md:2527`).
- **2026-11-28 — inbox drains of `lessons-routing-096..106`.** Staged: 175 and 176 (shipped), 177 (shipped), 178 (qgate add guard test), 179 (running), 180 sequenced AFTER 179, 181 (read `-090` first; confirm host backgrounding first). `-097` discarded: re-file with head and roster if the symptom recurs after 0.1.2185. `-099` and `-106` discarded as medium domain content under the focus rule. `-100` discarded: the operator may stage it on the executor-side diagnosis basis (`history.md:2513-2526`).

## Settled by analyze on 2026-12-27: Open Defect closed by PLAN-LB-231

One Open Defect entry relocated verbatim from `epic.md` `## Open Defects`, closed on a positive account re-read at `7c078c214` (#2215): the "All owned" branch resets every owner that is `in_progress` with the counted call, "whether one of its steps is open or not" (`execution.md:356`), and a call that spends the limit ends the rounds. The one document that still has the leaf set a task `blocked` is a minor in `landings/PLAN-LB-231.md`.

- **OPEN, MAJOR (layer 1), found in the PLAN-LB-230 landing (`landings/PLAN-LB-230.md` L1-1), ordered by that plan's spec: the rounds of a fix task with an open step have no limit.** When the build of a fix task outlives the wrapper it is handed back as `running`, and the task stays `in_progress`, not owed, with its step open (`phase-5-execute/SKILL.md:1123`). If that build is red again, the "All owned" branch dispatches the task without a reset (`execution.md:360`), and only the reset counts a round. The no-progress check exempts exactly that hand-back (`execution.md:255`). Six rounds at a limit of two left no counter in a scratch clone; that a run follows the prose this way is read, not run. The task does run each time, so this is no stall: it repeats until the build is green or the operator stops it. Fix direction: make the counted call for such an owner too; it works on an open step. Carried by PLAN-LB-231 deliverable 1.
  [keep: open_item — open until PLAN-LB-231 lands]

## Settled decisions relocated from epic.md on 2026-12-27: PLAN-LB-229 landed, PLAN-LB-231 staged

Two entries relocated verbatim from `epic.md` `## Decisions`. Both plans have landed; what 229 left open is an Open Defect carried by PLAN-LB-232, and the rest stands in the landing records.

- **2026-12-27 — PLAN-LB-229 (#2208, merge `4675fd4f3`) landed; one major of low likelihood; its findings complete PLAN-LB-231 (orchestrator, on the operator's "analyze, cleanup, condense, land" and the earlier "stage the follow-up plan, eventually with other open issues + coming from the last active plan").** All five deliverables are met, no blocker: a session sees the build queue with expected ends, and a build with `--no-parallel` runs alone on both routes, shown with real processes. **The major:** one failed write of a job record can stop every build of the machine until the daemon is restarted (229 L3-1, first Open Defect). PLAN-LB-231 grew from five to eight deliverables, the operator's upper limit: that defect with two missing tests (6), the removal of old job records (7), the history key and four missing tests of the view (8); the flaky lock test joined deliverable 5. **Choices made in the spec:** job records are kept for seven days, as the request audit is, instead of the documented hour, because a session that comes back after a night still finds its result; and the environment of a build enters the history key as a digest. **Cleanup finding, taken into deliverable 1:** the leaf sets `blocked` in three more places than the spec named (`phase-5-execute/SKILL.md:738`, `:766`, `execute-task/SKILL.md:473`), which would have made such a task wait for the operator. **Left in the landing record:** a leftover record with a reused process id (very low likelihood), and in-process builds that give up after 30 minutes behind a flagged one (as the spec ordered).
- **2026-12-27 — PLAN-LB-231 staged as the one follow-up and leftover plan (orchestrator, on the operator's "stage the follow-up plan, eventually with other open issues + coming from the last active plan").** Read as: the 230 follow-up, with fitting open issues, and with the findings of PLAN-LB-229 when it lands. The spec therefore depends on 229, which blocks the emit, and keeps room for at most three more deliverables. **Taken in, because each leads to a stall, a false done, a false clean exit or a red test run:** 230 L1-1, L2-1 and L3-1 to L3-6; 222 L3-1 to L3-3; 221 L1-1; 228 L3-3 and L3-4; the parallel target-tree generation; the live-worktree digest test; the stale `uv.lock`. **Left in the landing records, by effect:** text and message points (221 L3-3, 226 L3-2, 227 L3-3, 228 L3-5), states a normal plan does not reach (228 L3-2, 219 L3-4 and L3-5, 223 L3-1, 227 L3-1), the review-layout group 220 L3-1 to L3-4 (another component, no such body observed), and 222 L1-1, whose break without a test name gets a fix task that now runs again. **Candidate for the free places:** the build server journal that nothing cleans up, because 229 changes that file.

## Settled by analyze on 2026-12-28: Open Defects closed by PLAN-LB-232

Three Open Defect entries and one queue annotation relocated verbatim from `epic.md`, closed on a positive account re-read at `b3d451678` (#2218): `_execute` frees a job in a `finally` block; `end_jobs` ends every job of a stopping server and `run_upgrade` refuses a busy one or ends with a server that serves; the merge gate refuses with `merge_pr_head_mismatch`. The annotated conflict was resolved with main's bounds, 0.08 and 0.13.

- **OPEN, MAJOR of low likelihood (layer 3), found in the PLAN-LB-229 landing (`landings/PLAN-LB-229.md` L3-1): a job record that cannot be written can stop every build on the machine.** The build server stores a job's result before it frees the job (`marshalld.py:1432`, `:1435`) and the status of an admitted job before it starts it (`:1153`); neither write is guarded. After a failed write (full disk, I/O error) the job stays `running` for ever. When it ran alone, every later build waits, on the server and in process; when not, the next flagged build never starts and holds back all others. Way out today: restart the build server. Run with a simulated full disk in a scratch clone. Takes effect on this machine with the owed install of PLAN-LB-229. Carried by PLAN-LB-232 deliverable 1.
  [keep: open_item — open until PLAN-LB-232 lands]
- **OPEN, MAJOR of low likelihood (layer 3), found by the check of the build server on 2026-12-27: stopping or upgrading a busy build server leaves its builds without supervision and can leave no server at all.** A stop signal only sets an event; nothing ends the running jobs, and the daemon waits for its open requests (`marshalld.py` § `_serve_bound`). `upgrade` then reports `drain_did_not_exit` and starts no new daemon, and the old one exits later (`manage_build_server.py` § `run_upgrade`). Run with throwaway daemons; the queued build even started during the shutdown. Way out today: stop or upgrade only while `status` shows nothing in flight and nothing queued, and `start` when no server answers. Carried by PLAN-LB-232 deliverable 4.
  [keep: open_item — open until PLAN-LB-232 lands]
- **OPEN, MAJOR of low likelihood (layer 1), found by the check of the merge step on 2026-12-27: the merge gate never compares the head of the pull request with the commit it checked.** The provider read returns only whether that head could be read (`github_pr.py:3105`), and the gate tests only that (`pre_merge_gate.py:1496`); its other checks use the local head. A fix that was not pushed is then missing from the merge, and a commit someone else pushed is merged unchecked. Read, not run. The runbook lane reads the head again and is not affected. Carried by PLAN-LB-232 deliverable 7.
  [keep: open_item — open until PLAN-LB-232 lands]
- **PLAN-LB-232 meets main in one file the gate did not predict:** `test/plan-marshall/script-shared/test_conftest_loader_contract.py`. PLAN-LB-231 set its two bounds to 0.08 and 0.13, the branch of 232 has 0.07 and 0.12 (`git merge-tree` at `0f2e71845`, the only conflict). The run of 232 sets them by the ratio measured on the merged tree. Its spec is a running row and is not edited. **PLAN-LB-233** follows 232 and must be grounded again on its merge.

## Settled decisions relocated from epic.md on 2026-12-28: PLAN-LB-231 landed, PLAN-LB-232 staged

Two entries relocated verbatim from `epic.md` `## Decisions`. Both plans have landed; what they left open stands in their landing records. The two features "left out on purpose" there are deliverables 6 and 7 of PLAN-LB-233.

- **2026-12-27 — PLAN-LB-231 (#2215, merge `7c078c214`) landed and closes the 230 major; no new major (orchestrator, on the operator's "analyze, cleanup, condense, land").** All eight deliverables shipped, 1 and 8 each with a small gap, no blocker. Every round of a fix task is counted, a blocked task holds the phase, and a test run leaves no changed file behind. **Not staged, six minors in `landings/PLAN-LB-231.md`:** the most useful one is a document that still has the leaf set a task `blocked` (`execute-task-skills.md:207-212`) and a test that cannot see it. They join the next plan on these files, on the operator's word.
- **2026-12-27 — PLAN-LB-232 staged as the final cleanup plan, PLAN-LB-231 revised, and the settled decisions moved to `history.md` (orchestrator, on the operator's "yes, and do a a final cleanup plan for the build-server issue you identifed and what is else left").** Four read-only checks compared every open point of the landings with the code at `1ae7d8c37`. **Split:** 232 (WS-02) carries the build server (1 to 6, of which 1 to 3 come from 231), the end of a plan (7) and the review gates (8); 231 (WS-01) keeps its deliverables 1 to 5 and takes the leftovers of planning and execution (6 to 8). Both have eight deliverables, the operator's upper limit, share no file and can run side by side, both without code review. **Choices made in the specs:** `upgrade` on a busy server refuses and names the builds, `--force` ends them; a build gets twice its learned time, given where the build is started and not in the shared factor, because the CI waits and the choice where a build runs use that factor too. **Left out on purpose:** a verb that cancels one build (an identical submit shares the job, so a cancel would hit another session), holding back builds while memory is short (builds without the server pass it by), 201 L2-1 and the leaf detection of 184 (operator decisions), 212 L3-1 to L3-3, 211 L3-5 and L3-6, 227 L3-3, the rewrite of `clear_assessments`, and an integration build that a second `compose` can drop, whose only known trigger 231 deliverable 6 removes. **Not measured:** several waits in `branch-cleanup.md` are longer than the stated foreground window.
