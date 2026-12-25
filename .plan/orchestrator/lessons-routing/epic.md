# Epic: Lessons Routing — a finding has an audience, and the store has no concept of one

slug: lessons-routing

> Ledger document for one epic under `.plan/local/orchestrator/lessons-routing/`. The layout and
> authority contract live in the central standard — see
> `persona-plan-orchestrator/standards/orchestration-model.md`. `status.json` is the
> machine authority; any statement here that conflicts with it is stale prose.

## Vision

**Every finding plan-marshall produces lands in exactly one place — a git-ignored directory on the
machine that produced it — regardless of who can act on it.** In this repository that is tolerable: the
producer, the store, and the fixer are the same party. In a **consumer** repository it is not. A client
running plan-marshall accumulates findings about their own code (which they can fix) and findings about
plan-marshall itself (which they cannot) in one undifferentiated pile, invisible to their teammates and
invisible to plan-marshall's maintainers.

This epic gives a finding a **destination determined by who can act on it**: local findings stay
actionable for the client's team, upstream findings reach plan-marshall as issues, and neither depends
on one developer's untracked working directory to survive. **Done** looks like: no finding is stranded
by its own classification, no finding is lost by refusal, and no finding is visible to only one person.

⛔ It is more than one plan because it spans four independent surfaces — the classification predicate,
a new cross-repo transport, the durability substrate, and the already-stranded corpus — and because
the first of those must be re-derived before any of the others can be designed against it.

## Grounding — every claim below verified first-party at HEAD `77c9dc70a`, 2026-08-24

**1. The store is machine-local and cannot be shared.** `.gitignore:45` is `.plan/*` with exceptions
only for `marshal.json` and `project-architecture/`. `git ls-files .plan` returns **15 tracked files**,
none under `local/`. ⇒ `.plan/local/lessons-learned/` is untracked by construction, so a lesson exists
only on the machine that wrote it. **This is aspect 4's root cause and it is not a policy choice to be
argued with — it is the current design.**

**2. Consumer repos are already carrying stranded upstream findings.** Sampled two live consumer
checkouts:

| Repo | Lessons | Components |
|---|:--:|---|
| `cui-jsf-test-basic` | 4 | `cui-jsf-test-basic` · **`plan-marshall:recipe-refactor-to-profile-standards`** · **`plan-marshall:build-maven`** · **`plan-marshall:workflow-integration-sonar`** |
| `API-Sheriff` | 2 | `api-sheriff:maven-build` · `api-sheriff:ci-workflows` |

⛔⛔ **Three of the four lessons in `cui-jsf-test-basic` are about plan-marshall and that client can do
nothing with any of them.** They are not a hypothetical — they are on disk, in a git-ignored directory,
on one developer's machine, and plan-marshall's maintainers have never seen them. **This epic's first
deliverable is arguably to go and read them.**

**3. ⭐⭐ A discriminator EXISTS — and it discriminates the WRONG AXIS.** `manage-lessons add` carries a
cross-repo guard: a `--component` bearing a bundle prefix refuses with `error: wrong_store` when the
resolved main-anchored store repo *"does not own that bundle"*, and the ownership predicate is
**whether `marketplace/bundles/{prefix}` exists in that repo**. `--allow-foreign-store` bypasses it; a
prefix-less component (e.g. `integration-tests`) is treated as project-local and files freely.

⛔ **That predicate is plan-marshall-shaped.** Verified: `API-Sheriff` has **no `marketplace/bundles/`
directory at all**, so `api-sheriff:maven-build` — *the client's lesson about the client's own build* —
fails the ownership test exactly as `plan-marshall:build-maven` does. **In a consumer repo every
prefixed component is "foreign", including the client's own.** The guard answers *"is this bundle
mine?"* — a question only a marketplace repo can answer — where the question that matters is **"can the
reader of this store act on this?"**

**4. ⇒ The real defect is not that findings are mixed. It is that the upstream class has NO
DESTINATION.** The guard correctly notices that a `plan-marshall:*` lesson does not belong in a client
store, and then offers exactly two outcomes: **refuse** (the finding is lost) or **`--allow-foreign-store`**
(the finding is stranded in a store whose readers cannot act on it — the mixing the operator reports).
**Both are failures, and the second is how the three stranded lessons above got there.** A guard that
refuses without routing converts a finding into a dead end.

**5. The transport already exists.** `plan-marshall:tools-integration-ci:ci` exposes an `issue`
subcommand alongside `pr` / `checks` / `branch` / `repo`. ⇒ The issue-based approach the operator asks
for does not need a new integration — it needs a **route** that uses the one already there.

## Scope decisions taken at decomposition

Recorded so the run inherits them rather than re-deriving:

- **Issues are DECIDED as the upstream transport** (operator: *"We need an issue based approach here"*).
  Not re-opened.
- **Client-local sharing moves to issues LATER, not first.** The operator's *"eventually we should
  streamline here to issues anyway"* is read as a sequencing statement: WS-02 routes the upstream class
  to issues now; WS-03 addresses client-local durability, with the file store as the interim. ⚠ If that
  reading is wrong, WS-03's gate is where it surfaces cheaply — it is a gate precisely because this
  assumption is the one most worth testing early.
- **Per-component filing is a MEANS, not the goal.** The operator named it first among possible
  aspects, but grounding fact 3 shows component is already recorded and already load-bearing; what is
  missing is an *audience*, which component only proxies for. ⇒ WS-01 owns the axis question, and
  per-component directory layout is one candidate answer inside it, not a premise.

## Inbound routing — this epic is the FOURTH owner

Registered 2026-08-24 as a sibling of `truthful-signals`, `code-intelligence-substrate` and
`review-apparatus`. The canonical discriminator table lives in
[`truthful-signals/epic.md`](../truthful-signals/epic.md) § "Inbound routing rule" and was amended in
the same pass; `lessons` was removed from that epic's column and this one added.

**What routes HERE:** anything about **where a finding goes and whether it survives** — the lessons
corpus and its store resolution, audience/ownership classification, the upstream issue route out of a
consumer repo, lesson provenance (component, version), multi-developer durability, and the
consumer-repo corpus.

⭐ **The test is DESTINATION, not subject.** A defect *in* `manage-lessons`' behaviour that reads
confident while hiding a caveat is `truthful-signals`'. A question about *who should receive a finding
and whether it reaches them* is ours. ⚠ The two are easy to confuse on a keyword match — `PLAN-TRUTH-091`
carries a `lessons-housekeeping` deliverable that correctly stayed there, because its subject is verdict
currency over a mutable global store and lessons is merely the instance.

⛔ **What this epic does NOT own:** the plan-scoped findings store (`manage-findings` — Q-Gate and PR
findings, a different lifecycle), and the orchestrator inbox channel (`truthful-signals` owns it).
Cross-epic overlap is checked with `corpus cross-check` before any plan is emitted.

⚠ **Nothing was transferred at creation.** The `truthful-signals` corpus was searched first: of 17
staged rows, none carried a lessons subject, and the five historical lessons-subject plans are all
shipped. This epic starts from an empty inheritance, not from a migration.

## Standing Rule: Content Sweeps vs Router Infra

**(2026-09-21, operator directive — governs every future run over `.plan/local/lessons-learned/`, not
work already done.)** Operator's own words, recorded verbatim so a future run inherits the rule
rather than re-deriving it:

> Go through each lesson from `.plan/local/lessons-learned`. For each lesson, identify whether it is
> still valid (check ground truth). On first pass, do a consolidation/deduplication. You are
> authorized to use file-based access. Incorporate/ingest each lesson into this orchestrator (and move
> the lesson into the orchestrator's archive). Each handled lesson must be removed from the original
> location. You are explicitly allowed to use file-operations for this cleanup. If incorporated, group
> the extracted aspect into sensible deliverables/plans that suit together. The max number of
> deliverables is 12 per plan. Group them sensibly. **The orchestrator itself must not provide plans
> but act as a distribution point of the sibling orchestrators.**

⛔⛔ **The load-bearing sentence is the last one.** `lessons-routing` (this epic) is **permanent** and
owns only the routing/versioning **mechanism itself** — PLAN-LR-01..06 and any future infra plan about
*how* a finding gets classified, transported, or stamped. It never accumulates content-derived plans.

⛔⛔ **RULING 2026-09-22 (operator) — SUPERSEDES the "separate dated epic" model below. `lessons-routing`
is ALWAYS the orchestrator used for a lessons-corpus sweep, going forward. No new
`lessons-handling-YY-MM-DD-NN` epic is created.** A sweep runs AS this epic, not as a child of it: read
each lesson, check it against ground truth (still valid vs stale), deduplicate/consolidate, cluster,
and route each cluster via `orchestrator inbox write` to whichever sibling epic actually owns the
subject (or, when a cluster is a tooling defect in the routing/versioning mechanism itself rather than
lesson content, port it directly into `lessons-routing` as a new plan — see the `PLAN-LH2-18`/`PLAN-LR-06`
caution two paragraphs up: check both re-grounding AND the Inbound Routing rule before doing that,
never on the strength of "the sweep found it while reading lesson content" alone). Each handled lesson
is removed from `.plan/local/lessons-learned/` via a sanctioned `manage-lessons remove` call (never a
raw `rm`) once its routing message is queued. **The distribution discipline is unchanged — only the
epic wrapper is retired**: this epic still never accumulates content-derived plans from a sweep: every
cluster's disposition is a routing decision (`## Lesson Sweeps` below) or, rarely, a genuinely new
routing-mechanism infra plan, never a staged plan spec that just restates swept content.

Three epics ran the now-retired separate-epic pattern before this ruling and remain as closed history,
never reopened or reused as a template: `lessons-handling-26-08-08-01`, `lessons-handling-26-08-26-01`,
and the short-lived `lessons-handling-26-09-22-01` (opened and closed the same day this ruling landed —
its full record is inlined at `## Lesson Sweeps § 2026-09-22` below and its tree was removed, per the
operator, once inlined).

⛔⛔ **RULING 2026-10-09 (operator) — the `ingest` command. SUPERSEDES the outward routing of the
2026-09-22 ruling above and the "new lessons go to the PM-MCP carry-over" rule of 2026-09-26.** Context,
operator's words: *"We start creating a new version of plan-marshall, so we only fix either high or
critical issue (plan-marshall module itself) or content issues (domain-bundles)."* What is unchanged:
this epic is still the one orchestrator a lessons sweep runs as, and it still stages no content-derived
plan of its own.

`ingest` is an epic-local command of this epic (`/plan-orchestrator epic=lessons-routing ingest`). It is
defined HERE, not in the `plan-orchestrator` skill source — a new skill verb is itself neither a
high/critical fix nor domain-bundle content. It runs three steps, in order:

1. **Scan and consolidate.** Enumerate the whole corpus through `manage-lessons`, check each lesson
   against ground truth, and cluster duplicates and near-duplicates into ONE consolidated item per
   cluster. Every lesson gets a per-lesson disposition in the sweep record.
2. **File what is applicable into `live-blockers`.** A consolidated item is applicable when it is
   either (a) a defect in the `plan-marshall` bundle itself graded **high** or **critical**, or (b) a
   **content** issue in a domain bundle (every bundle under `marketplace/bundles/` other than
   `plan-marshall`), at any severity. Each applicable item is filed as ONE message:
   `orchestrator inbox write --slug live-blockers --sender-type orchestrator --sender-id lessons-routing
   --kind finding`, the body naming its severity, its bundle, and every source lesson id.
3. **Archive everything else here.** Every other lesson file is copied verbatim to
   `{epic_dir}/lessons-archive/{level}/{lesson-id}.md`, where `{level}` is the graded severity —
   `medium`, `low` — or `stale` for a lesson that is already fixed or that ground truth refutes. The
   files stay one per lesson id; `lessons-archive/INDEX.md` records each cluster, its level and the
   reason. A lesson filed at step 2 is also copied, to `lessons-archive/filed-live-blockers/`, so the
   inbox message can stay short and point at the full body.

A lesson is removed from the corpus only AFTER its inbox message or its archive file exists, and only
through `manage-lessons remove` (never a raw `rm`). Severity is the orchestrator's graded judgement,
recorded with a one-line reason per item; a lesson whose grade is genuinely borderline between `medium`
and `high` is put to the operator rather than guessed. Nothing is routed to any other sibling epic, and
nothing is added to the PM-MCP carry-over by this command.

⛔⛔ **RULING 2026-11-02 (operator) — the `gather` command.** `gather` is the cross-repo sibling of
`ingest`: it collects plan-marshall-relevant lessons from every sibling checkout's lessons store into this
epic. Like `ingest`, it is an epic-local command (`/plan-orchestrator epic=lessons-routing gather`), defined
HERE and not in the skill source. It uses the RULING 2026-10-09 grading and destinations unchanged. The
operator authorizes file operations (`mv`, `mkdir`) on the remote stores for this command. Steps, in order:

1. **Enumerate stores.** Probe every sibling checkout under the parent of this repository's main
   checkout (`/Users/oliver/git/*`), and each sibling's own `.plan/local/worktrees/*`. A store is found
   with `git -C {repo} status --porcelain --ignored --untracked-files=all -- .plan/local/lessons-learned`
   (the files are git-ignored, so a plain listing through the inventory misses them). An empty result is
   trusted only after the same probe has returned a known non-empty store in the same session. Record
   every repo probed and its count. A repo with no store is a recorded zero, not a skip.
2. **Relevance split.** A lesson is in scope when it is about the `plan-marshall` bundle, any
   `marketplace/bundles/*` domain bundle, or plan-marshall tooling as used by the consumer. Project-only
   lessons (about the consumer's own code, build or CI) **stay in their source store, untouched**.
3. **Pass 1, consolidate.** Dedup and cluster all in-scope lessons across every repo, and against
   earlier sweeps (`lessons-archive/INDEX.md`) and the undrained `live-blockers` inbox. A recurrence of an
   already-filed subject is either archived as already-covered or added to the open message with
   `inbox amend`, never refiled.
4. **Pass 2, ground truth.** Check each consolidated item against the base branch HEAD and grade it
   `critical` / `high` / `medium` / `low` / `stale`. A borderline medium/high item goes to the operator.
5. **File.** Applicable items (RULING 2026-10-09 (a) or (b)) become ONE `live-blockers` inbox message
   each (`--sender-type orchestrator --sender-id lessons-routing --kind finding`). The body names the
   severity, the bundle, the ground-truth evidence with `file:line` at the checked commit, and every
   source `{repo} {lesson-id}`.
6. **Move.** Every in-scope lesson is moved verbatim (`mv -n`) to
   `{epic_dir}/lessons-archive/{level}/{repo}/`, or to `filed-live-blockers/sweep-{date}/{repo}/` for filed
   ones. The move happens only after the item's inbox message exists. Every destination is then verified
   present (`git -C {store_checkout} status --porcelain --untracked-files=all -- …/lessons-archive`),
   because `mv -n` skips silently. No remote tombstone and no remote commit are made: the stores are
   git-ignored.
7. **Record.** Append a dated `## Lesson Sweeps` subsection here and a matching section to
   `lessons-archive/INDEX.md`, each with a per-lesson disposition. Name every probed repo, so a coverage
   gap is visible rather than implied. Then log a decision line, update the resume anchor and run
   `regenerate-view`. Land through the `land` verb only when the operator asks.

⛔⛔ **RULING 2026-11-02 (operator) — the action menu.** After every session start (`resume` or the first
verb of a session) and after every action finishes, the chat ends by displaying the defined actions of
this epic, each as **number, name, description**. The operator selects an action by its number. The menu
is this table, and it is the single source; add a row here when a new epic-local action is defined.

| # | Action | Description |
|:-:|--------|-------------|
| 1 | `drain` | Drain this epic's inbox (analyze inbox-scan mode) with the RULING 2026-10-09 grading: file applicable items to `live-blockers` and archive the rest. |
| 2 | `ingest` | Sweep this repo's own `.plan/local/lessons-learned` corpus: consolidate, ground-truth check, file or archive (RULING 2026-10-09). |
| 3 | `gather` | Sweep every sibling checkout's lessons store on THIS machine for plan-marshall-relevant lessons, and move them here, filed or archived (RULING 2026-11-02; machine-local, see Multi-Machine Operation). |
| 4 | `status` | Report the queue, the resume anchor and the undrained `live-blockers` filings. |
| 5 | `cleanup` | Remove session temp files, then compact and verify the ledger and regenerate the view. |
| 6 | `land` | Land the whole shared ledger worktree onto `main` through one PR and the merge queue, then resync. |

## Multi-Machine Operation

⛔⛔ **RULING 2026-11-15 (operator) — this epic runs on three machines, and every lessons store is local to the machine that wrote it.** `.plan/local/lessons-learned/` is git-ignored, so each machine holds a different population of lessons, and a sweep of one machine can never see the others. Divergence between machines is the normal state of this epic, not a defect. The ledger itself (this tree, the inboxes, the archive) is git-tracked and is the only thing the machines share, and it reaches them only through `land` and a fetch of `main`.

What follows from that, so a later run inherits it rather than re-deriving it:

1. **A lesson present on one machine and absent on another is not lost.** The earlier "Unreconciled" notes in `## Lesson Sweeps` (ids the 2026-11-02 runs left in place that a later run could not find; the 25 API-Sheriff lessons missing on macOS while Linux holds 25 tombstones) are explained by this and are CLOSED: they were different machines. Do not reopen them, and do not compare ids across machines to chase them.
2. **Every sweep record names its machine.** `gather` and `ingest` records state the operating system and the parent path probed (`/Users/oliver/git` or `/home/oliver/git`, and the third machine's own path), because a count means nothing without the store it was read from. `gather` probes only the running machine's checkouts; the other machines' stores are swept by a session running there.
3. **The ledger worktree is per machine, so two machines can work on a stale copy.** Before any verb that writes (`drain`, `ingest`, `gather`, and above all filing to `live-blockers`), fetch `origin/main` and check that the ledger worktree contains it; if a land landed in the meantime, the worktree must be replayed onto it first. A session that skips this repeats work another machine already did.
4. **Inbox messages are shared through git, so two machines can drain the same message.** The 2026-11-15 macOS and Linux sessions both drained `api-sheriff-api-sheriff-0-2-0-079`..`-085` and `api-sheriff-security-hardening-tier-1-001`..`-005`, graded them differently, and met in a merge conflict. The merge repaired it (same archive paths, identical bytes), but the gradings had to be reconciled by hand. Land before draining, and read `inbox list` on a fresh `main` first.
5. **`live-blockers` filing numbers are allocated against the local ledger, so two machines allocate the same number.** `lessons-routing-087` and `-088` were filed on two machines the same day. A genuine duplicate shows up as a git add/add conflict on the filename; the later filing is renumbered above the highest number on `main` and every reference to it is rewritten (the 2026-11-15 macOS filings became `-089`..`-091`). Fetch `main` and read the highest `lessons-routing-NNN` in `live-blockers/inbox/` and its `archive/lessons-routing/` before filing.
6. **Two operator rulings on one item can differ across machines.** When they do, the record names both and the later one is filed; the operator is told, never left to find it in a diff (`sh-004` and `sh-005` on 2026-11-15).
7. **Land often.** A short-lived ledger branch is the only protection against the conflicts above. Land at the end of every action, not at the end of a day.

## Lesson Sweeps

One dated subsection per sweep, append-only, newest last. This is where a sweep's disposition record
lives now that a sweep runs AS this epic rather than as a separate dated epic (see the Standing Rule
above) — never in the generated START-HERE/Ordered-Queue blocks, which stay reserved for this epic's
own PLAN-LR-NN queue.

> ↪ Relocated to `settled.md` § "Lesson Sweeps — 2026-09-22" — closed: the sweep completed, routed to
> its 6 destination epics, and retired all 44 lessons; no longer live working material. (Cleanup,
> 2026-09-24, operator-confirmed relocation.)

> ↪ Relocated to `settled.md` § "Lesson Sweeps — 2026-09-26" — closed: every swept lesson was retired (2026-09-27) and its content carried to PM-MCP.

### 2026-10-09 — first `ingest` run

Corpus at start: 34 lessons, all about the `plan-marshall` bundle or this repository's own tooling;
none was a domain-bundle content issue. Also graded: the six PLAN-09 carry-over rows held as a Watch.
Per-lesson dispositions, clusters and reasons: `lessons-archive/INDEX.md`.

| Disposition | Lessons | Where |
|---|---|---|
| high, filed to `live-blockers` | 9 (in 4 messages, `lessons-routing-001`..`-004`), plus carry-over row 3 | `live-blockers/inbox/`; bodies in `lessons-archive/filed-live-blockers/` |
| medium, archived | 16, plus carry-over rows 1, 2, 4 | `lessons-archive/medium/` |
| low, archived | 7, plus carry-over rows 5, 6 | `lessons-archive/low/` |
| stale, archived | 2 | `lessons-archive/stale/` |

All 34 were removed through `manage-lessons remove` after their copy existed (verdict `superseded` for
the filed ones, `obsolete` for the rest; `2026-09-27-19-001` needed `--allow-unreadable`). Corpus after
the run: 0.

Grading basis: `live-blockers` `backlog.md` had already graded this corpus when that epic was cut, so
its grade was used wherever it lists the subject. Every high lesson turned out to be owned by a
`live-blockers` plan already (PLAN-LB-22/32, -27, -24/25, -31), so each message asks that epic to check
for a residual rather than to open new work. Only the filed and stale lessons were checked against code
or ledger at this run; the medium and low grades rest on the lesson text and the backlog.

### 2026-10-09 — second `ingest` run

Corpus at start: 76 active lessons, none of them seen by the first run. 74 are about the
`plan-marshall` bundle or this repository's tooling; two are about a domain bundle
(`pm-plugin-development`) and both describe a defect already fixed. Per-lesson dispositions, clusters
and reasons: `lessons-archive/INDEX.md`.

| Disposition | Lessons | Where |
|---|---|---|
| high, filed to `live-blockers` | 12 (in 6 messages, `lessons-routing-005`..`-010`) | `live-blockers/inbox/`; bodies in `lessons-archive/filed-live-blockers/` |
| medium, archived | 29 | `lessons-archive/medium/` |
| low, archived | 27 | `lessons-archive/low/` |
| stale, archived | 8 | `lessons-archive/stale/` |

All 76 were removed through `manage-lessons remove` after their copy existed (verdict `superseded` for
the filed ones, `obsolete` for the rest; `2026-09-24-05-001` and `2026-09-24-10-001` needed
`--allow-unreadable`). Corpus after the run: 0 active.

Grading basis: the `live-blockers` `backlog.md` grade where it lists the subject, and that epic's
Open Defects for the two unowned ones. Two lessons were put to the operator as borderline
medium/high: `2026-10-05-17-002` was graded high and filed; `2026-10-09-13-003` stayed medium. 20 of
the 76 had been promoted to the corpus by `live-blockers` itself as "no owning plan here"; five of
those are filed back as high because their subject is a staged plan or an Open Defect there. Checked
against `main` at this run: the eight stale lessons' fixing PRs, and three "still live" notes in the
index. Nothing else was re-checked in code.

The `live-blockers` inbox now holds six undrained messages from this epic. Not landed by this run.

### 2026-10-12 — third `ingest` run (inbox, 143 messages)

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

### 2026-10-13 — fourth `ingest` run (inbox, 46 messages)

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

### 2026-10-13 — fifth `ingest` run (inbox, 13 messages)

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

### 2026-10-15 — sixth `ingest` run (inbox, 97 messages)

Corpus at start: 0. Input: 84 messages (`pm-mcp-core-m2-m4-203`..`-286`) from pm-mcp-core plans, plus 13 late arrivals from `api-sheriff-kidicap-gateway-requirements` (API-Sheriff plan `32-early-answer-it-timeouts`, PR cuioss/API-Sheriff#466) that landed mid-run and were graded in the same run. Per-message dispositions: `lessons-archive/INDEX.md` § Sweep 2026-10-15.

Operator rulings this run: all five `pm-mcp-core` borderlines graded **high** (224, 232 framework-skill over-attachment; 247 verification scope plus `.md` false-pass; 252 module ADR collisions; 267 pre-push DEGRADED on Maven); late-arrival 006 graded **medium**.

| Disposition | Messages | Where |
|---|---|---|
| high, filed to `live-blockers` | 40 in 15 filings (`lessons-routing-029`..`-043`) | `live-blockers/inbox/`; bodies in `lessons-archive/filed-live-blockers/` |
| medium, archived | 45 | `lessons-archive/medium/` |
| low, archived | 12 | `lessons-archive/low/` |
| stale | 0 | — |

Recurrences carried: deep-lane no-assessments (`-022`, filing `-032`), Q-Gate hash skip (`-023`, `-033`), fix-task deliverable 0 (`-020`, `-034`), sibling-repo lifecycle (`-018`, `-029`), ci-verify triage (`-019`, `-043` evidence only).

### 2026-10-23 — seventh `ingest` run (corpus + inbox)

Corpus at start: 31 active lessons. Inbox at start: 116 live messages
(`pm-mcp-core-m2-m4-287`..`-402`, all `candidate-lesson` from pm-mcp-core plans). Both refills
were ingested in one run on the operator's decision. Per-item dispositions:
`lessons-archive/INDEX.md` § Sweep 2026-10-23.

**Two constraints shaped the run, both recorded as decisions.**

1. `live-blockers`' FOCUS RULE (2026-10-23: high and blocking only; token usage and measurement
   out of scope) governs what may be filed there. One drafted filing — the head-dependent
   re-fire **cost** cluster (7 sources) — was withdrawn rather than routed, and its members were
   archived `medium`. No `PLAN-LR-NN` was staged: nothing in this run was a defect in the
   routing/versioning mechanism itself, so the narrow exception of RULING 2026-10-09 was not
   needed.
2. Message bodies are preserved verbatim in `inbox/archive/pm-mcp-core-m2-m4/` rather than
   copied a second time into `lessons-archive/{level}/` (prior sweeps made such copies). Filed
   clusters have one consolidated body each in `filed-live-blockers/`. Nothing was retyped, so
   nothing can drift; the level of every message is in the INDEX.

| Disposition | Items | Where |
|---|---|---|
| high, filed to `live-blockers` | 74 (14 corpus lessons, 60 messages) in 13 filings (`lessons-routing-044`..`-046`, `-048`..`-057`) | `live-blockers/inbox/`; bodies in `lessons-archive/filed-live-blockers/` |
| medium, archived | 67 (15 corpus lessons, 52 messages) | `lessons-archive/medium/` + `inbox/archive/` |
| low, archived | 2 (1 corpus lesson, pm 301) | `lessons-archive/low/` + `inbox/archive/` |
| already-covered | 5 (2 corpus lessons, 3 messages) | archived; no new filing — `-039`/`-024` and `-025` already own the subjects |

All 31 corpus lessons were retired through `manage-lessons remove` after their archive copy
existed (`superseded` for the 14 filed, `redundant` for the 2 already-covered, `obsolete` for
the other 15). Corpus after the run: 0 active. All 116 messages were consumed through
`inbox archive` after their filing or disposition; inbox after the run: 0 live, 0 invalid.

Dominant clusters this run: **script surface drift** (24 sources, one filing) — documented
verbs/flags the scripts do not declare, the `--parse-only` gap; **declared footprint
completeness** (8 sources); **review-bot registry** (8 sources, a recurrence of `-030`);
**search coverage for leaves denied Grep** (6); **executor version/target skew** (6); **history
rewrite vs change ledger** (7). Four clusters land on work already staged in `live-blockers`
(LB-43, LB-46, LB-58), so those filings read as recurrences rather than new work.

Nothing was re-verified in code: filed items rest on the senders' verification at the shas they
cite, and the medium/low grades rest on the message text and the lessons' own ground-truth
notes.

⚠ All 13 filings were delivered, and by the end of this run a **concurrent `live-blockers`
session** had already relocated them into `live-blockers/inbox/archive/lessons-routing/`
(`lifecycle: live`, `consumption: unconsumed` — relocation only). This run therefore cannot
attest that their content was dispositioned; the next session should confirm that with the
`live-blockers` session rather than re-draining them here.

### 2026-11-01 — eighth `ingest` run (cross-repo: API-Sheriff and TokenSheriff)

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

### 2026-11-02 — ninth `ingest` run (inbox, 116 messages)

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

### 2026-11-02 — tenth `ingest` run (cross-repo: five sibling checkouts)

At the operator's direction, every sibling checkout's lesson store was swept. Stores found: API-Sheriff (91), pm-mcp-core (60), nifi-extensions (13), TokenSheriff (10) and cui-jsf-test-basic (4), 178 lessons in all. 96 are about plan-marshall or its bundles and were moved into the archive, removing them from the source. The other 82 are project-specific and stay in their checkouts, on the operator's ruling. Grading took two passes, consolidation and dedup first and then a ground-truth check at `c431a8193`. Per-lesson dispositions: `lessons-archive/INDEX.md` § Sweep 2026-11-02 (second run).

| Disposition | Lessons | Where |
|---|---|---|
| high (operator), filed | 1 in `lessons-routing-069` (build daemon runs two builds in one worktree) | `live-blockers/inbox/` |
| domain content, filed | 9 in 5 filings, `-070`..`-074` (pm-dev-java, cui-logging, oci-security, ref-svg-diagrams, jest-testing) | same |
| already-covered | 33 | `lessons-archive/low/{repo}/` |
| medium | 18 | `lessons-archive/medium/{repo}/` |
| low | 30 | `lessons-archive/low/{repo}/` |
| stale | 5 | `lessons-archive/stale/{repo}/` |
| not applicable, left in source | 82 | — |

No new plan-marshall high or critical defect turned up apart from the operator-graded build-daemon item: every other high-grade subject is already owned by a `live-blockers` filing or plan. Lessons were moved with `mv -n`. All 96 destinations were verified present, and no source-repo tombstone or commit was made (same deviation as the 2026-11-01 run).

⚠ **Coverage gap:** the store set rests on probing sibling names by hand, because no wildcard listing was possible in this session. ⚠ **Unreconciled:** ids the 2026-11-01 run recorded as left in place, for example API `2026-10-12-07-002` and TokenSheriff `2026-10-31-12-001`, are no longer at those paths.

### 2026-11-02 — first `gather` run (cross-repo: four sibling checkouts)

The first run of the `gather` command. All 27 sibling checkouts and 7 sibling worktrees were probed. Stores found: cui-http (47, a store the earlier cross-repo run did not have), API-Sheriff (22), nifi-extensions (16) and pm-mcp-core (3), 88 lessons in all. Every other probed repository returned a zero, TokenSheriff and cui-jsf-test-basic among them. 68 lessons are about plan-marshall or its bundles and were moved into the archive, removing them from the source. The other 20 are project-specific and stay in their checkouts. Grading took two passes (consolidation and dedup, then a ground-truth check at `f6830b837`) by three read-only leaves; the orchestrator verified the evidence of every filed item. Per-lesson dispositions: `lessons-archive/INDEX.md` § Sweep 2026-11-02 (third run, `gather`).

| Disposition | Lessons | Where |
|---|---|---|
| high (operator), filed | 2 in `lessons-routing-075` (Sourcery footer markers drop the review body) and `-076` (routed build misreports a routing failure as `build_failed`) | `live-blockers/inbox/` |
| domain content, filed | 13 in 7 filings, `-077`..`-083` (pm-dev-java javadoc, junit-core, java-core, java-security; pm-dev-java-cui cui-http-testing; pm-documents ref-asciidoc) | same |
| already-covered | 33 | `lessons-archive/low/{repo}/` |
| medium | 7 | `lessons-archive/medium/{repo}/` |
| low | 3 | `lessons-archive/low/{repo}/` |
| stale | 10 | `lessons-archive/stale/{repo}/` |
| not applicable, left in source | 20 | — |

No new plan-marshall defect turned up at high or critical except the two the operator graded high from borderline medium/high. Lessons were moved with `mv -n`; all 68 destinations were verified present and no source-repo tombstone or commit was made (same deviation as the earlier cross-repo runs).

⚠ **Unreconciled:** the 2026-11-02 second run recorded 82 left in place with named ids (pm-mcp-core 49, API-Sheriff 25, nifi-extensions 6). Those stores now hold different populations (pm-mcp-core 3, API-Sheriff 22, nifi-extensions 16), and none of the named ids is at its recorded path. This run graded what it found and could not establish where the earlier ones went.

### 2026-11-10 — eleventh `ingest` run (inbox, 33 messages)

Corpus at start: 0. Inbox at start: 33 live, valid `candidate-lesson` messages, all about the `plan-marshall` bundle: 17 from two pm-mcp-core plans (`plan-v2-86-core-store-tests-b`, `plan-v2-89-runtime-tests-start-and-config`), 12 from the pm-mcp-core orchestrators (`pm-mcp-core-m2-m4` 403..407, `pm-mcp-core-m2-m4-v2` 001..007), and 4 relayed by the API-Sheriff epic `kidicap-gateway-requirements` (014..017). Per-message dispositions: `lessons-archive/INDEX.md` § Sweep 2026-11-10.

| Disposition | Messages | Where |
|---|---|---|
| high (operator), filed to `live-blockers` | 3 in 2 filings, `lessons-routing-084` (merge gate never proves the merge mutex is held; a not-live holder blocks admission) and `-085` (a rewriting quality gate's success never matches the committed tree) | `live-blockers/inbox/` |
| already-covered | 8 | archived; subjects owned by `-049`, `-050`, `-051`, `-060`, `-064`, `-065` and two medium clusters |
| stale | 3 | archived; `verification_handback` is accepted at HEAD, and the producer no longer writes `sonar_key` |
| medium | 16 | `inbox/archive/{sender}/` |
| low | 3 | same |

Operator rulings: both borderlines, the merge-lock cluster and the rewriting gate, were graded **high**. Checked at `e7033b83a`: `pre_merge_gate.py` has no merge-lock reference, `_cmd_pre_commit_verify_freshness.py:261-262` matches a build row only on the current tree, `sonar.py:886`, `manage-metrics.py:130`. The other grades rest on the message text and the earlier indexes. As in the 2026-10-23 and 2026-11-02 runs, bodies stay verbatim in `inbox/archive/` and no copy was made under `lessons-archive/{level}/`. `live-blockers` was open (`phase: orchestrating`) before routing, and its inbox held no undrained `lessons-routing` filing to amend, so no recurrence was added by `inbox amend`.

⚠ The R41 filings `lessons-routing-075`..`-083` are no longer in the `live-blockers` queue; they sit in its `inbox/archive/lessons-routing/`. This run did not establish whether that epic dispositioned them or only relocated them (the same caveat as the 2026-10-23 run).

### 2026-11-10 — second `gather` run (cross-repo: TokenSheriff)

At the operator's request, after the inbox drain above. This machine (Linux, `/home/oliver/git`) has nine sibling checkouts; two hold a lessons store: `API-Sheriff` (10) and `TokenSheriff` (36). The other seven are recorded zeros. The probe used `find`, not the ruling's `git status --ignored`. Per-lesson dispositions: `lessons-archive/INDEX.md` § Sweep 2026-11-10 (second run).

| Disposition | Lessons | Where |
|---|---|---|
| stale | 2 | `lessons-archive/stale/TokenSheriff/` |
| medium (operator) | 1 (`2026-11-09-16-012`, merge-queue enqueue with no already-queued check) | `lessons-archive/medium/TokenSheriff/` |
| already-covered or low | 19 | `lessons-archive/low/TokenSheriff/` |
| not applicable, left in source | 9 new, plus 15 graded 2026-11-01 and untouched (API-Sheriff 10, TokenSheriff 5) | — |

Nothing was filed to `live-blockers`. 31 TokenSheriff lessons were newer than the 2026-11-01 sweep and were graded by two read-only leaves, whose evidence was spot-checked only for the borderline item (`_github_pr.py:3094`). 22 were moved with `mv -n` and all 22 destinations verified present; no source-repo commit was made. One leaf miscounted its own batch (it reported 10 not applicable and 6 in scope; its per-lesson table gives 9 and 7), so the table was used.

⚠ **Likely cause of the earlier "unreconciled" ids, not verified:** the 2026-11-02 runs probed 27 sibling checkouts on a different machine (the ruling names `/Users/oliver/git/*`). This machine has nine, so those stores' populations differ by machine, not by loss. Whether the other machine still holds the ids was not checked.

### 2026-11-10 — twelfth `ingest` run (corpus)

Corpus at start: 29 active lessons (`2026-09-22-06-001` to `2026-10-02-13-007`), all about the `plan-marshall` bundle, none seen by an earlier sweep. Per-lesson dispositions: `lessons-archive/INDEX.md` § Sweep 2026-11-10 (third run).

| Disposition | Lessons | Where |
|---|---|---|
| high (operator), filed to `live-blockers` | 1 in `lessons-routing-086` (a build-server submit with no plan selector builds the main checkout and reports success) | `live-blockers/inbox/`; body in `lessons-archive/filed-live-blockers/` |
| stale, archived | 16 (fixed or retired at HEAD: #1559, #1685, #1718, #1750, #1758, #1866, #1941, PLAN-LB-42/44/54) | `lessons-archive/stale/` |
| medium, archived | 4 (daemon timeout tuning, baseline-reconcile probe, the `post_responses` cluster of two) | `lessons-archive/medium/` |
| already-covered, archived | 4 | `lessons-archive/low/` |
| low, archived | 4 | `lessons-archive/low/` |

All 29 were removed through `manage-lessons remove` after their archive copy existed (verdict `superseded` for the filed one, `redundant` for the four already covered, `obsolete` for the rest). Corpus after the run: 0 active. Operator rulings: the raw build-server submit was graded **high** from a borderline; the `post_responses` cluster and the baseline-reconcile probe were graded **medium**. Checked and re-read at `e7033b83a`: `github_pr.py:3648`, `build_server.py:436-452` and `:498-520`. The other grades rest on two read-only leaves' citations. `2026-09-24-05-001` collides with an archived lesson of the same id (a different lesson) and is stored as `medium/2026-09-24-05-001-post-responses.md`. `lessons-routing-054`, which three of the lessons relate to, was already drained in `live-blockers`, so the merge-lock recurrence was recorded here rather than amended.

### 2026-11-10 — thirteenth `ingest` run (`gather`, cross-repo: macOS sibling checkouts)

Run as the epic-local `gather` command (RULING 2026-11-02) on the macOS machine, in parallel with the Linux session's runs above; the two machines hold different store populations. All 36 entries under `/Users/oliver/git/` were probed. Two stores were new to the ledger: `plan-marshall-mcp` (19 lessons) and `cui-open-rewrite` (2). 21 lessons in all; 13 are about plan-marshall tooling and were moved into the archive, 8 are project-only and stay in their stores. Per-lesson dispositions and the full probe list: `lessons-archive/INDEX.md` § Sweep 2026-11-10 (fourth run).

| Disposition | Lessons | Where |
|---|---|---|
| filed to `live-blockers` | 0 | — (nothing high or critical) |
| already-covered | 3 | `lessons-archive/low/plan-marshall-mcp/` |
| medium | 8 | `lessons-archive/medium/plan-marshall-mcp/` |
| stale | 2 | `lessons-archive/stale/plan-marshall-mcp/` |
| not applicable, left in source | 8 | `plan-marshall-mcp` 6, `cui-open-rewrite` 2 |

Checked at `64907fa3b`: the `ci-verify` producer vocabulary is pinned by a contract test, `foreign_pr_gate.py:67-86` no longer assumes `feature/{plan_id}`, and `adr-propose.md:110` still prompts through `AskUserQuestion` from a dispatched leaf (a recurrence of the third run's dispatched-leaf medium cluster). No borderline grade, no operator ruling needed. Lessons were moved with `mv -n` and all 13 destinations verified; no source-repo tombstone or commit.

**Resolves part of the "Unreconciled" notes above.** The macOS stores hold pm-mcp-core 49, nifi-extensions 6, TokenSheriff 1 and cui-jsf-test-basic 1 lesson, the counts the 2026-11-02 second run left in place, so that run was on this machine and those lessons are not lost (ids not re-compared). The ids the 2026-11-02 third run and the TokenSheriff run found missing belong to the Linux machine. Still open: the 25 API-Sheriff lessons the second run left in place are gone from the macOS store (tombstones only, newest `2026-11-03-08-001`, none matched to those ids).

⚠ **Coverage gap:** `other-llm-projects` and `other-test-projects` are plain directories that may hold checkouts one level deeper, and were not listed.

⚠ **Land conflict.** This run's first land (PR #1956) was based on a ledger worktree that sat at #1905 while `main` had advanced to #1955 through the Linux session's lands, so its `epic.md`, `INDEX.md`, anchor and view conflicted. The branch was repaired by merging `origin/main` (no force-push), keeping `main`'s versions and re-adding this run's records.

### 2026-11-15 — fourteenth `ingest` run (`gather`, cross-repo: Linux sibling checkouts)

Run as the epic-local `gather` command (RULING 2026-11-02) on the Linux machine. All 27 sibling checkouts under `/home/oliver/git/` and the five `pm-mcp-core` worktrees were probed, after `pm-mcp-core` and `nifi-extensions` had answered with known non-empty stores. 28 lesson files were found in four stores: `pm-mcp-core` 11, `nifi-extensions` 7, `API-Sheriff` 6, `cui-http` 4. 20 of them are the lessons the 2026-11-02 third run already graded not applicable and left in place (the counts cui-http 4, API-Sheriff 6, nifi-extensions 7 and pm-mcp-core 3 are unchanged, and the ids are not among those that run graded). 8 are new, all in `pm-mcp-core` (`2026-11-06-11-001` to `-006`, `2026-11-06-17-001`, `2026-11-07-16-001`), and all 8 are project-only: the `pm-mcp-core` test-data migration conformance family (PLAN-V2-83 to PLAN-V2-108), a flaky `LspClientTest` timeout, and a test-JAR classpath rule. Per-lesson dispositions and the full probe list: `lessons-archive/INDEX.md` § Sweep 2026-11-15.

| Disposition | Lessons | Where |
|---|---|---|
| filed to `live-blockers` | 0 | — |
| low, moved into the archive | 1 | `lessons-archive/low/pm-mcp-core/` |
| not applicable, left in source | 27 | `pm-mcp-core` 10, `nifi-extensions` 7, `API-Sheriff` 6, `cui-http` 4 |

One lesson was borderline low and the operator ruled it in scope: `pm-mcp-core 2026-11-07-16-001` (bound a no-duplication criterion in a spec so the functional review can close; the failure it describes is a functional-review loop whose verdict depended on the round). It was moved with `mv -n` and the destination verified. The headers of the 20 already-graded lessons were re-read for the same question and none touches plan-marshall tooling. No ground-truth check ran, since a low-graded lesson is archived on its text. No source-repo tombstone or commit.

`API-Sheriff` holds 25 tombstones and 6 lessons on this machine. The count equals the 25 API-Sheriff lessons the macOS run could not find, but the ids were not compared, so the open item stays open.

⚠ **Coverage gap, unchanged:** `other-llm-projects` and `other-test-projects` do not exist under `/home/oliver/git/` on this machine. `cui-test-juli-logger` and two `pm-mcp-core` worktrees (`harness-icon-store`, `_orchestrator`) have no `.plan/local` directory and are recorded as zero.

### 2026-11-15 — fifteenth `ingest` run (this repository's own corpus)

The corpus held no active lesson and one superseded stub, `2026-09-05-14-002` (bot acknowledgment notices filed as findings), which points at `2026-08-25-09-013`. That canonical lesson is not in the corpus, and its subject is owned in `live-blockers` (`PLAN-LB-46`, `PLAN-LB-127`), so the stub was graded medium and archived, not filed. At HEAD, `Already reviewed the last commit` is handled as a refusal pattern; the stub's other phrasing (the full-review fallback notice) and its per-re-review cost point appear nowhere in code or `live-blockers`, and are kept in the archived stub. Copied byte-identical to `lessons-archive/medium/2026-09-05-14-002.md` and removed through `manage-lessons remove` (verdict `superseded`). Corpus after the run: 0. Per-lesson record: `lessons-archive/INDEX.md` § Sweep 2026-11-15 (second run).

### 2026-11-15 — inbox drain (38 messages, the `drain` action)

Drained this epic's own inbox: 7 messages from `api-sheriff-api-sheriff-0-2-0`, 5 from `api-sheriff-security-hardening-tier-1` and 26 from `pm-mcp-core-m2-m4-v2`. All 38 valid, live, none a landing (30 `candidate-lesson`, 8 `finding`). Graded under RULING 2026-10-09 in the orchestrator session, with ground-truth checks at `34b92e0ca`. Per-message record: `lessons-archive/INDEX.md` § Sweep 2026-11-15 (third run).

| Disposition | Messages | Where |
|---|---|---|
| filed to `live-blockers` | 4 | `lessons-routing-087` (high; pm2-009, -021, -023) and `lessons-routing-088` (high, operator; pm2-028) |
| already-covered | 2 | `-064`, `-078` |
| stale | 2 | refuted or outdated at HEAD |
| medium | 24 | message text stays in `inbox/archive/{sender}/` |
| low | 6 | the same |

Operator rulings: the baseline-drift recovery graded **high**; the `verdict_inputs` cluster and the branch-cleanup stall kept **medium**. The gate-rewrite commit cluster was graded high by the orchestrator: a false block of a normal phase-5 hand-back on three plans, the same shape `PLAN-LB-126` ruled blocking for the finalize half. Items that name Sonar were ignored (Sonar is not enabled). The three `live-blockers` filings of the 2026-11-10 drain (`-084` to `-086`) are archived there, so that follow-up is closed.

### 2026-11-15 — sixteenth `ingest` run (`gather`, cross-repo: macOS sibling checkouts)

Run as the epic-local `gather` command (RULING 2026-11-02) on the macOS machine, in parallel with the Linux session's runs above, which hold a different store population. Stores found: pm-mcp-core (49), plan-marshall-mcp (6), nifi-extensions (6), cui-open-rewrite (2), TokenSheriff (1), cui-jsf-test-basic (1) and pm-mcp-clients (1, new since the 2026-11-10 macOS run); API-Sheriff holds tombstones only. 66 lesson files in all. Nothing is in scope: the 65 already in the stores at the last macOS run are left-in-place project-only lessons, and the one new lesson is about the pm-mcp-clients web client and mock runtime. Nothing was filed, moved or removed. Per-lesson dispositions and the probe list: `lessons-archive/INDEX.md` § Sweep 2026-11-15 (fourth run).

| Disposition | Lessons | Where |
|---|---|---|
| filed to `live-blockers` | 0 | — |
| moved to the archive | 0 | — |
| not applicable, left in source | 66 | pm-mcp-core 49, plan-marshall-mcp 6, nifi-extensions 6, cui-open-rewrite 2, TokenSheriff 1, cui-jsf-test-basic 1, pm-mcp-clients 1 |

Ids were compared for `plan-marshall-mcp` (6) and `cui-open-rewrite` (2): they equal the ids the 2026-11-10 macOS run left in place. The other 57 (`pm-mcp-core` 49, `nifi-extensions` 6, `TokenSheriff` 1, `cui-jsf-test-basic` 1) were first compared by count only and then, at the operator's request the same day, **re-read in full and re-graded** (two read-only leaves given explicit file lists, because no listing tool was available to them): 52 are project-only, 5 were borderline and were re-read here and graded project-only; none is in scope. Per-lesson reasons: `lessons-archive/INDEX.md` § Sweep 2026-11-15 (fourth run), "Re-grade of the left-in-place lessons". Store discovery used `find` (the Glob tool was unavailable) and the ruling's `git status --ignored` for counts. The 2026-11-10 macOS coverage gap is closed: a depth-6 `find` over `/Users/oliver/git` reaches one level inside `other-llm-projects` and `other-test-projects` and returned no store beyond the seven repositories above, and a depth-9 `find` found no store in a sibling worktree. This repository's own corpus is `ingest` scope and was not touched by this run.

### 2026-11-15 — seventeenth `ingest` run (inbox, 13 messages; a second grading of messages the Linux drain also read)

⚠ **Duplicate drain.** 12 of these 13 messages (`api-sheriff-api-sheriff-0-2-0-079`..`-085`, `api-sheriff-security-hardening-tier-1-001`..`-005`) were also drained by the Linux session's 38-message drain above, which ran on a copy of the ledger this session had not seen. Both sessions graded them and archived them, to the same archive paths with identical bytes, so no message is lost; but this record and `lessons-archive/INDEX.md` § Sweep 2026-11-15 (third run) disagree in places. Only `-006` (arrived 2026-11-13) was read by this session alone. Per-message dispositions of this grading: `lessons-archive/INDEX.md` § Sweep 2026-11-15 (fifth run).

| Disposition | Messages | Where |
|---|---|---|
| high, filed to `live-blockers` | 3 messages in 2 filings: `lessons-routing-089` (review-gate `undecidable_read` and landing review-body counts), `-090` (branch-cleanup leaf stall, skipped `adr-propose`) | `live-blockers/inbox/` |
| high, recurrence evidence | 4 messages carry items folded into `-091` (six already-owned subjects) | `live-blockers/inbox/` |
| medium, archived | 5 whole messages, plus the medium items of the others | `inbox/archive/{sender}/` |

Where the two gradings differ: `sh-004` (branch-cleanup stall, skipped `adr-propose`) and `sh-005` (landing counts) were kept medium in the Linux drain and graded **high** here by the operator; the later ruling is the one filed, and `-089` carries no Sonar claim because Sonar is not enabled for `live-blockers`. `sh-002` items 1 and 2 (`review_completeness roster`, `manage-logging signal-scan` unregistered) are refuted at HEAD by the Linux drain's check and were corrected out of `-091` before it landed. Operator rulings this run: `-005` high, `-004` high, `a02-082` item 3 (300s default timeout for an unlearned command key) medium.

The filings of this grading are numbered `-089`..`-091` because the Linux drain filed `-087` and `-088` first; they were renumbered when the two ledger branches were merged.

### 2026-11-16 — third `gather` run (cross-repo: API-Sheriff and TokenSheriff)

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

### 2026-11-24 — inbox drain (123 messages, the `drain` action)

Machine: Linux (`/home/oliver/git`). The ledger worktree was rebased onto `origin/main` first (44 behind, 0 ahead, nothing pending), and `inbox list` was read on that tree, per Multi-Machine Operation rules 3 and 4. Input: 123 live, valid messages, none a landing: `api-sheriff-kidicap-gateway-requirements` 9 (`finding`), `client-framework-aspects` 12, `libraries-initial-implementation` 79 (76 `candidate-lesson`, 3 `finding`) and `pm-mcp-core-m2-m4-v2` 23. The resume summary had shown 23 queued; the other 100 are the `client-framework-aspects` and `libraries-initial-implementation` messages, written on 2026-11-24 by project epics that forward their plan-marshall lessons here by hand. One read-only drafting leaf proposed a disposition per message against `3da9e1f44`; the orchestrator adjudicated every row. Per-message record: `lessons-archive/INDEX.md` § Sweep 2026-11-24.

| Disposition | Messages | Where |
|---|---|---|
| high (operator), filed to `live-blockers` | 16 in 4 filings: `lessons-routing-096` (finalize commit sanction), `-097` (merge gate against an optional bot), `-098` (`pre-push-quality-gate` done on a red build), `-100` (script-surface drift, recurrence of `-044`) | `live-blockers/inbox/` |
| domain content, filed | 2 in `lessons-routing-099` (`pm-dev-java` S1130, S4144, S6539) | same |
| staged as plans (operator) | 2: `PLAN-LR-08` (forward framework-owned lessons), `PLAN-LR-09` (route landing leftovers by a standing rule) | `plans/`, queue rows `staged` |
| medium, archived | 25 | `inbox/archive/{sender}/` |
| low, archived | 18 | same |
| stale, archived | 4 | same |
| already covered, archived | 56 | same |

Operator rulings this run: the commit-sanction cluster, the merge-gate cluster and `libraries-initial-implementation-054` were graded **high** from borderline; `libraries-initial-implementation-048` was offered and not lifted, so it stays **medium**; `-078` and `-079` were **staged** where the drafting leaf had advised recording them as evidence and archiving. The `-096` grade of the commit gate overrides the 2026-11-12 low grade of TokenSheriff `2026-11-12-18-003`, which rested on the guard being deliberate: the guard is, and the new evidence is that the dispatches never obtain a sanction.

Open points this drain leaves: `PLAN-LR-09` carries an Inbound Routing check owed at outline (the request is mainly `plan-orchestrator` analyze behaviour), and both new specs declare `Skills: none` because `corpus spec-skills` was not run on them; run it before either is emitted. `PLAN-LR-08` overlaps the parked `PLAN-LR-02` / `PLAN-LR-03` and `PLAN-LR-09` on `analyze.md` and `orchestrator.py`. `pm-mcp-core-m2-m4-v2-034` and `libraries-initial-implementation-075` report the same `review-gate` picture-heading read on 0.1.2184 although the fixtures shipped in it; reproduce against `-089`. Two new low leads sit in the INDEX (`api-sheriff-kidicap-gateway-requirements-023`), and a manage-logging empty-output lead (`libraries-initial-implementation-075` item 5) was not verified because running it writes. Not landed by this run.

### 2026-11-28 — inbox drain (24 messages, the `drain` action)

Machine: Linux (`/home/oliver/git`). The ledger worktree was level with `origin/main` (0 behind, 0 ahead) first, per Multi-Machine Operation rules 3 and 4; `live-blockers` was open (`phase: orchestrating`) before routing. Input: 24 live, valid `candidate-lesson` messages from `pm-mcp-core-m2-m4-v2`, `-057` to `-080` (2026-11-22 to 2026-11-28), none a landing. Graded in the orchestrator session under RULING 2026-10-09 with ground-truth checks at `bb32dd156`; Sonar items were ignored (Sonar is not enabled). Per-message record: `lessons-archive/INDEX.md` § Sweep 2026-11-28.

| Disposition | Messages | Where |
|---|---|---|
| high, filed to `live-blockers` | 5 in 5 filings: `lessons-routing-101` (ci-verify false green on a DIRTY PR), `-102` (`phase-4-plan` Step 8 `--type warning`, reproduced; evidence for the discarded `-100`), `-103` (quota waits charged to the loop-back budget), `-104` (close-and-reopen orphans findings), `-105` (180 s waits auto-backgrounded) | `live-blockers/inbox/` |
| domain content, filed | 1: `-106` (`pm-documents` `asciidoc validate` misses stray tool-call markup), medium | same |
| medium, archived | 7 | `inbox/archive/pm-mcp-core-m2-m4-v2/` |
| low, archived | 7 | same |
| already covered, archived | 4 | same |

Operator rulings this run: `-074`, `-075` and `-076` were put as borderline medium/high and graded **high**. `-075` and `-076` are the two items whose subject `PLAN-LB-18` / `PLAN-LB-132` may already own; both filings ask the destination to read those first. `-102` carries a note that `lessons-routing-100` was discarded as not reproduced: this is a reproduction.

Not re-verified: `-074`, `-075`, `-076` rest on the sender's chat and status evidence; the budget increment and the respond-pass code were not re-read.

**Late arrivals.** 26 further messages from `pm-mcp-core-m2-m4-v2` (`-081` to `-106`, plans plan-v2-190 and plan-v2-199, written 2026-11-28T13:01Z) landed in the shared worktree while the drain ran, and were graded in the same run: covered 7, medium 11, low 7, and one (`-103`, the account-scoped CodeRabbit quota with three close-and-reopen cycles) added to the still-queued `live-blockers` message `lessons-routing-103` with `inbox amend` (revision 1) rather than refiled. Nothing else was filed. Checked at `bb32dd156`: the comma grammar for `-Dtest` is already at `build-maven/SKILL.md:82`, `get-deliverable ... --number` appears in no document (so the `lessons-routing-100` drift is not reproduced by `-095`), and `cmd_trigger_bot` has no top-level exception handler. The whole run consumed 50 messages: 6 filings, 1 amend, 43 archived without filing. Not landed by this run.

### 2026-12-06 — eighteenth `ingest` run (`gather`, cross-repo: macOS sibling checkouts)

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

### 2026-12-06 — inbox drain (113 messages, the `drain` action)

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

### 2026-12-15 — inbox drain (141 messages, the `drain` action)

Machine: Linux (`/home/oliver/git`). The ledger worktree was rebased onto `origin/main` first (11 behind, 0 ahead; the 18 pending `live-blockers` paths of another session were carried through by autostash and not touched), per Multi-Machine Operation rules 3 and 4; `live-blockers` was open (`phase: orchestrating`) and `lessons-routing-114`..`-116` were still queued, so the next filing number was `-117` (rule 5). Input: 141 live, valid messages, none a landing — `client-framework-aspects` 56, `libraries-initial-implementation` 20, `libraries-iteration-2` 12, `ui-extensibility` 52, `ui-improvements-orchestrator` 1. Four read-only `execution-context-level-5` leaves drafted the grading at `4c796d0b8`; the orchestrator adjudicated every row and re-read the code evidence of each filed item. Per-message record: `lessons-archive/INDEX.md` § Sweep 2026-12-15.

| Disposition | Messages | Where |
|---|---|---|
| high, filed to `live-blockers` | 9 in 7 filings: `lessons-routing-117` (`quality-gate` never gets a parent-pom profile, false-green gate), `-118` (`append-deliverable` corrupts the Done-when block), `-119` (resolved-thread bot follow-up never filed), `-120` (`queue_wait: forbidden` → `safe-merge` on a queue-required base), `-121` (runbook lane never checks standing-constraint skills), `-122` (3 messages: `escalate_ask` reclassified as no-progress error), `-123` (`review-gate` false red after an in-place bot edit) | `live-blockers/inbox/` |
| domain content, filed | 2 in `-124` (`pm-dev-java-cui:cui-logging`, low) and `-125` (`pm-dev-java`, javac `\uXXXX` in test literals, low) | same |
| amended into a queued filing | 7: six into `-114`, one into `-116` (revision 2) | same |
| medium, archived | 20 | `inbox/archive/{sender}/` |
| low, archived | 18 | same |
| stale, archived | 3 | same |
| project-only, archived | 3 | same |
| already covered, archived | 79 | same |

Operator rulings this run: six borderline medium/high items — `client-framework-aspects-017`, `-066`, `ui-extensibility-008`, `-017`, `-033`, `ui-improvements-orchestrator-001` — all graded **high**. The Sourcery monthly line-quota pair (`ui-extensibility-024`, `client-framework-aspects-028`) was adjudicated **medium** without a ruling: Sourcery is optional here and both runs failed closed.

**Repair of `-114`..`-116`.** The 2026-12-13 macOS run amended each of the three filings once with a correction, and `inbox amend` REPLACES the body, so all three queued messages had lost their defect statement and carried only the correction note. Revision 2 restores each body from the filed source lesson and the INDEX row, keeps the revision-1 correction verbatim, and adds this drain's recurrences. A correction to a filed message must be staged as the FULL body (original plus correction), never as the correction alone.

Open evidence the filings rest on: `-123`'s matching marker was not identified and the gate was not re-run; `-119`'s second half (whether CodeRabbit's one-comment review was also counted as a refusal) is unverified; `-124` and `-125` rest on the leaves' search of the domain bundles. Not landed by this run.

### 2026-12-16 — inbox drain (15 messages, the `drain` action)

Machine: Linux (`/home/oliver/git`). The ledger worktree was fast-forwarded onto `origin/main` (`cfbffc478`) first (2 behind, 0 ahead; two untracked `live-blockers` landing messages of another session left alone), per Multi-Machine Operation rules 3 and 4; `live-blockers` was open (`phase: orchestrating`), held no undrained `lessons-routing` filing, and its highest filing was `-125`, so the next number was `-126`. Input: 15 live, valid `candidate-lesson` messages from `client-framework-aspects` (`-073`..`-087`, from TokenSheriff PRs #995, #997 and #998), none a landing. Graded in the orchestrator session under RULING 2026-10-09, with no leaf dispatched. Per-message record: `lessons-archive/INDEX.md` § Sweep 2026-12-16.

| Disposition | Messages | Where |
|---|---|---|
| high (operator), filed to `live-blockers` | 2 in `lessons-routing-126` (`-075`, `-083`: the post-merge CI wait runs over every check while the merge mutex is still held) | `live-blockers/inbox/` |
| medium, archived | 2 (`-073`, `-085`) | `inbox/archive/client-framework-aspects/` |
| low, archived | 1 (`-076`) | the same |
| already covered, archived | 10 | the same |

Operator ruling: `-075` and `-083` were put as borderline medium/high and graded **high**. Checked at `cfbffc478`: `branch-cleanup.md:1961-1976` (the wait is `checks wait --adaptive` over all checks) and `:2118-2120` (the lock is released only after `switch-and-pull`), and `phase-6-finalize/SKILL.md:322` (the finalize entry reads `--phase 6-finalize` only). The other grades rest on the message text and the earlier indexes. Not landed by this run.

### 2026-12-22 — inbox drain (136 messages, the `drain` action)

Machine: Linux (`/home/oliver/git`). The ledger worktree was reset onto `origin/main` (`19597266b`) first, at the operator's request. Input: 136 live, valid `candidate-lesson` messages from `libraries-iteration-2` 117, `ui-extensibility` 16, `client-framework-aspects` 3, none a landing. Four read-only `execution-context-level-5` leaves drafted the grading; the orchestrator adjudicated. Per-message record: `lessons-archive/INDEX.md` § Sweep 2026-12-22.

| Disposition | Messages | Where |
|---|---|---|
| high, filed to `live-blockers` | 7 in 5 filings, `lessons-routing-127`..`-131` | `live-blockers/inbox/` |
| medium, archived | 13 | `inbox/archive/{sender}/` |
| low, archived | 11 | same |
| stale, archived | 13 | same |
| already covered, archived | 92 | same |

Operator ruling: the task-close bypass (`-128`), review steps recorded done unrun (`-129`), the refused waiver (`-130`) and the retrospective notation (`-131`) graded **high**; the uncounted mock `verify(...)` gap graded **medium**. `-127` (`review-gate` miss) is the orchestrator's grade. No domain-bundle item. Not landed by this run.

### 2026-12-25 — inbox drain (48 messages, the `drain` action)

Machine: macOS (`/Users/oliver/git`). The ledger worktree was fast-forwarded onto `origin/main` (`01f18ff13`) first. Input: 48 live, valid `candidate-lesson` messages from `ui-extensibility` 45, `configurable-content-implementation` 2, `ui-improvements-orchestrator` 1, none a landing. Graded in the orchestrator session, no leaf dispatched. Per-message record: `lessons-archive/INDEX.md` § Sweep 2026-12-25.

| Disposition | Messages | Where |
|---|---|---|
| filed to `live-blockers` | 6 in 4 filings, `lessons-routing-132`..`-135` (3 high, 1 low domain item) | `live-blockers/inbox/` |
| added to queued filings with `inbox amend` | 5, into `-127`, `-128` and `-131` | same |
| medium, archived | 2 | `inbox/archive/{sender}/` |
| low, archived | 1 | same |
| already covered, archived | 34 | same |

Operator ruling: the quoted concern phrase (`-132`), the planned-failure deadlock (`-133`) and the unreadable `verify -Ppre-commit` gate row (`-134`) graded **high**; `-134` lifts a subject earlier drains kept at medium. Not landed by this run.

## START HERE

### Annotations

<!-- ANNOTATION ZONE — hand-written, and deliberately OUTSIDE the generated markers.
     A regeneration replaces only what sits BETWEEN the markers, so everything written
     here survives it. -->

- PLAN-LR-01 — the gate. Nothing else in this epic is designed until its two populations land.

## Ordered Queue

### 2026-12-13 — nineteenth `ingest` run (`gather`, one store: `Audit-Notary`, operator-directed)

Run as the epic-local `gather` command (RULING 2026-11-02) on the operator's word to hand the plan-marshall lessons of the `Audit-Notary` store over to this repository; that repository had just removed its own `lessons-routing` epic and recorded the eight lessons `2026-12-06-19-001`..`-004` and `-008`..`-011` as owed. The ledger worktree was at `origin/main` (`443800fc1`), nothing pending, `live-blockers` open with an empty live inbox. **Probed: the `Audit-Notary` store only** (59 lesson files); no sibling checkout or worktree was probed, so the 2026-12-06 probe of the 40 siblings stands. The full record, with every lesson and its grade, is in `lessons-archive/INDEX.md`, section "Sweep 2026-12-13".

| Store | Active lessons | In scope | Project-only |
|---|---:|---:|---:|
| `Audit-Notary` | 59 | 42 (`plan-marshall:*`, 18 components) | 17 |

No in-scope lesson is about a domain bundle, so RULING 2026-10-09 (a) applied to all 42: only a high or critical `plan-marshall` defect is filed. Three read-only leaves graded 14 each at `443800fc1`; the orchestrator re-read the evidence of the three filed items and amended each message with what it read and one wrong figure it corrected. The other 39 grades rest on the leaves' reading, and nothing was run.

**Filed to `live-blockers` (3):** `lessons-routing-114` (high; the Bash-timeout ceiling reads 600 s while the host backgrounds at about 180 s, five plans), `-115` (high on the operator's word, read not run; the manifest router maps a build command by its verb alone, so `verify -Pe2e` becomes `verify:module-tests`), `-116` (high on the operator's word; `emit-landing` never sources the three review counts). Two of the three are borderline medium/high, and the operator decided them as high, per the borderline rule of the ruling.

**Archived:** medium 12, covered 9 (under `low/`), low 18; moved verbatim with `mv -n`, all 42 verified present, no tombstone and no commit in the source. **Left in the source (17):** `audit-notary-design` 8, `audit-notary-web-mock` 6, `audit-notary-web-app` 1, `audit-notary` 1, `audit-notary-web-e2e` 1.

Open evidence the filings rest on and a reader should know: `-115` is a code reading (the router lines `manage-execution-manifest.py:1565-1566` and `:1637-1641`) with no compose run; `-114`'s 180 s is the consumer's report and cannot be checked from this repository.

Landed on the operator's request through the `land` verb.

### Queue annotations

<!-- ANNOTATION ZONE — hand-written, and deliberately OUTSIDE the generated table markers. -->

- PLAN-LR-01 — blocks every other row. Its (b) population is a **cross-repo read** of live consumer
  checkouts, which no other plan in this epic performs.
- PLAN-LR-04 — deliberately last. Migrating the stranded corpus before the route exists would move
  findings from one dead end to another.

## Decisions

- 2026-08-24 — **Epic created** on operator direction combining four aspects (per-component filing, a
  separate structure for plan-marshall's own findings, an issue-based upstream channel, and
  multi-developer sharing). Alternative considered: fold into `truthful-signals` as a workstream —
  **rejected**, because that epic's theme is *a confident signal hiding a caveat* and this is a routing
  and durability problem, and because the surfaces (`manage-lessons`, `tools-integration-ci`) are
  disjoint from its live queue.
- 2026-08-24 — **The axis is AUDIENCE, not component.** Grounding fact 3 established that the existing
  guard already keys on component and still cannot answer the question that matters. Recorded so no
  plan re-proposes "add a component field" as the fix.
- 2026-08-24 — **`lessons-handling-26-08-08-01` is NOT the home.** That epic holds 24 staged plans
  drained *from* the lessons corpus — it consumes lessons as input. This epic owns the corpus's routing
  machinery. Different subjects; no merge.
- 2026-09-22 — **Operator-directed audit: are PLAN-LR-01..06 real work or an accident of
  over-decomposition?** Answer, verified against ground truth (all six spec bodies read, `corpus
  cross-check` run for the first time, and the two named plans' fate checked against `git log`): five
  of six are correctly homed here per this epic's own Inbound Routing rule above (no sibling owns
  audience/ownership classification, the upstream route, provenance, or corpus migration — that is
  *why* this epic exists) and were kept staged, untouched. **PLAN-LR-06 (`manage-lessons-corpus-integrity`,
  WS-05) was RETIRED**, not transferred: its subject (a `remove` call that destroys a lesson while
  reporting `not_found`, with no tombstone) is not a destination question at all — it is exactly the
  "confident signal hides a caveat" pattern this epic's own routing rule assigns to `truthful-signals` —
  and, independently, the fix had *already shipped* the same day the finding was ported in here
  (`truthful-signals-26-09-21/PLAN-TRUTH-144`, PR #1560, `05b5d1ac4`). Filing it as a new finding would
  have duplicated shipped work rather than routed a live one. WS-05 now has zero live plans.
- 2026-09-22 — **OPERATOR RULING: `lessons-routing` is ALWAYS the orchestrator used for a
  lessons-corpus sweep; the separate-dated-epic model is retired.** A sweep just ran as a fresh dated
  epic (`lessons-handling-26-09-22-01`, per the then-current Standing Rule) and completed — 44 lessons
  routed to 5 sibling epics, corpus emptied (full record: `## Lesson Sweeps § 2026-09-22` above). The
  operator then directed: inline that epic's full record into this one and remove its tree, and
  document that this epic is always used going forward. Alternative considered and rejected: keep
  opening a fresh dated epic per sweep — **rejected** by direct operator instruction, not by this
  epic's own reasoning; the Standing Rule section above is amended accordingly. The two PRIOR dated
  epics (`lessons-handling-26-08-08-01`, `26-08-26-01`) are NOT retroactively inlined — this ruling is
  prospective, and reopening closed history to backfill it would be pure churn with no reader benefit.
- 2026-09-23 — **PLAN-LR-07 SHIPPED (PR #1584, `179d4f7f3`), making R15's operator ruling structural in
  the `plan-orchestrator` skill source itself, not just this epic's prose.** Verified: the mode contract
  now states the Fixed-epic-sweep rule, `workflow/lessons-handling.md` routes clusters via `inbox write`
  instead of self-staging (one design refinement over the original spec: cluster routing uses
  `kind=finding`, not `candidate-lesson`, since a bundle isn't one lesson body), and the two stale
  `SKILL.md` cross-references are gone. Bundled an operator-directed `max_iterations: 20 → 5` fix (fully
  disclosed, confirmed as the sole undeclared-surface addition). The run itself cost ~8x its error
  anchor (10.46M tokens, 79% in `6-finalize`, 8 self-review loop-backs) — two off-subject
  candidate-lessons from it were PROMOTED to the global corpus (`2026-09-23-07-001/-002`) rather than
  staged here, since neither is this epic's own subject; the next sweep (now the shipped route-not-stage
  mechanism) carries them to `truthful-signals` and `process-compliance`. Full detail: `landings/PLAN-LR-07.md`.
- 2026-09-23 — **`cleanup` verb: full A1 re-grounding of all 30 claims across PLAN-LR-01..05 against
  HEAD `14d8f3ccd`** (dispatched to an `execution-context-level-5` leaf per the Dispatch Decision Rule —
  213,570 tokens, 103 tool uses). 18 corroborated, 8 contradicted, 4 unverifiable; every contradiction
  was absorbed into its spec (`rescoped: yes`) rather than left blocking. Four load-bearing findings:
  (1) **PLAN-LR-01 D2 is now SETTLED** — the `wrong_store` guard was introduced 2026-07-17, a month
  after the three `cui-jsf-test-basic` lessons were filed, so they predate it and were never routed
  through `--allow-foreign-store`; only `nifi-extensions`' own same-day-adjacent stranded lesson remains
  genuinely ambiguous. (2) **PLAN-LR-04's population claims were fully stale** — `API-Sheriff` moved
  2→16 live lessons (its two originally-named ones are both retired), and `nifi-extensions` (never
  sampled at staging) holds 2 more stranded `plan-marshall:*` findings; D0 must re-derive fresh at
  outline rather than inherit any count on record, including this one. (3) **PLAN-LR-05's cost model
  was INVERTED**, not merely imprecise — `MARSHALL_VERSION` cannot reach `manage-lessons` at all today
  across the executor's subprocess dispatch boundary, so D2's "rare degraded case" is the ONLY reachable
  branch until D1 adds real plumbing; **R11's version-SOURCE ruling is unchanged and was not re-opened**
  — only the effort estimate for reaching it was wrong. (4) **PLAN-LR-02's stale collision map and its
  `PLAN-TRUTH-091` ordering constraint are inert** (that epic closed, the constraint superseded), and
  its `#1050` CodeRabbit-findings caution is discharged (both findings resolved, re-review complete).
  A4 duplication reviewed 376 raw file-overlap rows across 24 active/archived sibling epics — all
  incidental broad-glob coincidences (LR-01's own `manage-lessons/**` recursive glob matching unrelated
  doc-sweep plans); nothing genuinely duplicates this epic's work, so nothing was superseded. A3
  (ambiguity) and A5 (distribution) were clean — no spec missing a required section, no redistribution
  needed. Settled-narrative relocation deferred this pass (no candidate confirmed with the operator) per
  the safe default. Ledger compacted, idempotent. `restart_verdict: not_ready` — 3 new inbox messages
  (sender `api-sheriff-deployment-configurability`) arrived mid-pass, unanalyzed, and this pass's own
  spec edits left 29 uncommitted paths; neither blocks, both are routine follow-ups.
- 2026-09-26 — **THE WHOLE STAGED QUEUE IS PARKED — superseded by PM-MCP** (operator decision relayed by
  `review-apparatus-001`, amended same day). `PLAN-LR-01`…`-05` → `parked`, each spec bannered "Do NOT emit".
  Extraction: 5 specs / 22 rows → 17 carried (12 gap / 5 partial / 0 covered), filed in PM-MCP as
  `doc/known-defects/lessons-routing-carry-over.md` (the one operator-authorized write; operator commits it).
  No emission exception applies (none is foreign-repo config, a PM-MIG enabler, or delivery-breaking). No
  emitted-but-not-launched command existed to void.
  **Is this epic still valid at all?** Its *queue* — no: every plan is Python/prose on `manage-lessons` and the
  lessons workflow, both replaced. Its *subject* — yes, and PM-MCP does not yet own it: PM-MCP covers lesson
  capture and consumption, but places no lesson store, defines no lesson schema, and has no audience /
  upstream route / version provenance / promotion provenance. Those are recorded as structural gaps in the
  carry-over, plus contradiction 1 (`manage-lessons` "Ported" under differential equivalence would port the
  `wrong_store` predicate this epic declared wrong). The lesson SWEEP is also no longer worth running as
  outward inbox routing: its destinations have parked their queues under the same ruling; new lessons belong
  in the PM-MCP carry-over directly. Open operator decisions: (a) retire the 36 carried + 1 stale lessons
  from the corpus; (b) fix the 5 legacy-blocking lessons in legacy under the narrow exception, or accept them;
  (c) the unreadable `2026-09-22-12-001`; (d) close this epic.
- 2026-09-27 — **Operator decisions (a)–(d) settled.** (a)+(c) all 43 swept lessons retired with tombstones;
  (b) the legacy-blocking defects fixed in #1636 (`075ffbb68`), `2026-09-23-23-001` re-verified stale;
  (d) epic stays OPEN — the `lessons` verb resolves to this fixed slug for future sweeps. Cleanup relocated
  the 2026-09-26 sweep record, Open Defects and Watches to `settled.md` (operator-confirmed).
- 2026-10-09 — **Operator ruling: the `ingest` command replaces outward sweep routing.** With a new
  plan-marshall version under way, only high/critical defects in the `plan-marshall` bundle and content
  issues in the domain bundles are still worth fixing; those go to the `live-blockers` inbox, and every
  other lesson is archived in this epic under `lessons-archive/{level}/`. Full rule: § Standing Rule,
  RULING 2026-10-09. Alternative considered: a real `ingest` verb in the `plan-orchestrator` skill —
  not taken, because it would be a feature change to a bundle now limited to high/critical fixes.
- 2026-10-09 — **Inbox drained (2 messages), queue re-parked.** `process-compliance-001` (observed):
  its claim that #1641 (`945e59287`) reverted this epic's PM-MCP-supersession state was verified against
  `88fcfc9ef` — the five `PLAN-LR-01..05` rows read `staged`, the five spec banners were stripped, and
  `inbox/archive/review-apparatus/review-apparatus-001.md` was deleted. Restored: rows transitioned back
  to `parked` (operator-confirmed), the five specs and the archived message checked out from `88fcfc9ef`
  (the only difference was the banner). `orchestrator-refactor-001` (observed): item 1, lesson
  `2026-09-27-07-001`, verified fixed by #1685 (`8aa33cfe1`, on `origin/main`) and retired with a
  tombstone; item 2, six PLAN-09 carry-over rows, held as a Watch below for the next `ingest`.

## Open Defects

> ↪ Relocated to `settled.md` § "Open Defects — superseded by PM-MCP" — every defect was owned by a now-parked plan and is carried to PM-MCP `lessons-routing-carry-over.md`.

## Watches

> ↪ Relocated to `settled.md` § "Watches — superseded by PM-MCP" — every watch re-checked on a now-parked plan; carried to PM-MCP.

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
