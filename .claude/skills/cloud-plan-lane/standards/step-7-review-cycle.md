## Step 7 — Branch, PR, review-comment cycle

The branch was published at Step 2 and kept current by Step 4's per-commit pushes, so this step
opens the PR on an already-pushed branch. Flush anything still unpushed first, then create it:

```bash
git push
```

```bash
gh pr create --fill
```

**Suppress bot review where the budget buys least.** Bot-review capacity is contended across this
repository and is regularly exhausted; every PR that draws a review spends budget another PR needs.
The label is a **spend** decision — never a claim that a diff has nothing a reviewer could act on.

#### The label decision, stated once

⛔ **This subsection is the only statement of the rule.** Every other passage that needs it —
merge-gate conditions 5 and 6, the review cycle, the recovery check, the closing self-check, the
report schema, the Step 9 table, and any site added later — **points here and restates nothing**.
That list is illustrative, not exhaustive: the obligation is on every passage, and a reader auditing
"every site" greps rather than trusting an enumeration here.

Compute the changed-path set from the same git evidence Step 5 uses (`git diff --name-only
origin/main...HEAD`), **re-derived at creation** — commits land between Step 5 and the PR. Classify
each path:

| Class | Paths | Reviewable? |
|---|---|---|
| **R1** | `*.py` | yes |
| **R2** | `marketplace/**` — bundle sources and the multi-target adapter configuration alike | yes |
| **R3** | **any** path under `doc/plans/` — every plan, every record, every lane doc, no exceptions | yes |
| **S** | `.claude/skills/**` — this repository's own project-level skills | no |
| **—** | everything else: `CLAUDE.md`, `AGENTS.md`, `.github/**`, `pyproject.toml`, and `doc/**` outside `doc/plans/` | no |

**A path may hold more than one class, and the reviewable class always decides** — row 1 below fires
on **any** R1/R2/R3 membership. Classification is never most-specific-wins. Most overlaps are
harmless because both classes are reviewable (`marketplace/**/*.py` is R1 and R2). The one that
matters is **`.claude/skills/**/scripts/*.py`, which is R1 and S** — opposite verdicts — and a run
that let S shadow R1 would build the Python at Step 5 and suppress its review, the inverse of every
reason stated below. Do not look for a rule that makes one class win by specificity; there is none.

Then take the **first** row that matches. Its **arm** is the token the report records:

| Order | Condition | Outcome | Arm |
|---|---|---|---|
| 1 | any R1, R2 or R3 path present | **no label** | `reviewable` |
| 2 | any S path present, **and** the operator asked for a bot review (recorded in the Contract check) | **no label** | `operator-override` |
| 3 | any S path present | **label** | `project-skill` |
| 4 | otherwise | **label** | `no-reviewable-footprint` |

Row 1 is why the label is **all-or-nothing**: a PR mixing a project-level skill change with any
reviewable class keeps its review — the reviewable part decides. Rows 2 and 3 are why `project-skill`
is the arm an operator can reverse and `no-reviewable-footprint` is not. Exactly one arm matches any diff, so
"which arm produced it" always has one answer.

Three classifications carry reasons, because a run will otherwise be tempted to reclassify them:

**R2 — the marketplace is the product, and is reviewed as code.** Any change under `marketplace/**`
— a `SKILL.md`, a workflow doc, a script, or a target adapter's `mapping.json` — keeps its review
exactly as a `*.py` change does. It is prose, but it is *behavioural* prose that governs how every consumer
project's runs act, which is precisely what a reviewer should see; do **not** treat it as
documentation.

**R3 — a plan is behavioural prose too, and the whole tree goes with it.** A plan is executed by a
later run that has no operator to ask, so a wrong path, an unobservable *done when*, a contradiction
between deliverables, or an invented rationale is a defect that run will act on.

⛔ **R3 is a bare location test, deliberately.** Every path under `doc/plans/` is R3 — plans,
records, epic READMEs, lane docs. **Do not carve out records, and do not ask whether content
changed.** Neither refinement works:

- **A records carve-out is dead text.** Carve the records out by name and a `report-NN.md` holds two
  classes — R3 by location, non-reviewable by name — with opposite verdicts. The tie-break above
  resolves that in favour of the reviewable class, so the carve-out never fires. Making it fire
  would need most-specific-wins, which is exactly the rule the R1∧S overlap forbids.
- **"Whose content changed" is not decidable from the evidence this subsection names.** `git diff
  --name-only` prints **one** path for a pure `git mv` and one for a `git mv` plus an edit — the two
  are indistinguishable, and § Step 5 forbids answering from recollection instead of from git.

**State the price plainly, because it is larger than it looks.** § Report puts `report-NN.md` in the
plan directory and condition 4 requires it as the last pre-merge commit, so **a plan run's own PR
carries an R3 path by the merge gate and cannot be labelled when it lands.** Say it about the gate,
not about creation: a plan whose deliverables are S-only, and whose plan file was already in
directory shape so Step 3 moved nothing, has **no** R3 path at creation and takes row 3 —
`project-skill`, labelled — correctly. The report commit then adds the R3 path, and the
re-evaluation rule below strips the label. That is the intended behaviour, not churn to be designed
away: a plan's prose is exactly what a reviewer should see, and the label is removed the moment the
diff acquires some.

**S — a project-level skill is not the product.** These are the operating instructions the
meta-project runs itself by. A reviewer could act on them; the budget simply buys more elsewhere.
This suppresses waste, not scrutiny — but say what the remaining scrutiny actually is, per PR, rather
than assuming an operator read it. A headless run has no operator at all (§ Rules that outrank convenience),
and the pre-PR verification sub-agent (§ Step 6) is the check that always runs. Note a plan
delivering `.claude/skills/**` changes reaches this arm only until its report lands (see R3's price
paragraph); the arm's durable case is a **standalone** skill PR, such as the contract change § Step 9
produces.

Note this is a different question from Step 5's build skip: an R2- or R3-only change **skips the
local build** (that gate is `*.py`-only) yet **still gets reviewed**. Apply the label **at creation**
— after create is too late for the PR-open trigger, which has already fired:

```bash
gh pr create --label skip-bot-review --fill
```

⛔ **The label is a creation-time decision, so it is disclosed before it is applied.** Adding it
after create is too late for the PR-open trigger, which has already fired. Where an operator is
reachable, say which way the rule comes out and why *before* creating the PR; a run that applies it
silently has made a scrutiny decision on the operator's behalf. If they ask for a review in
response: **re-take the table.** On an S-path diff that row 1 did not already claim, row 2 now
fires — record `operator-override`. On any other diff row 2 cannot fire. If the table already gave row 1 there is
nothing to do — the review was never suppressed. If it gave row 4, create the PR without the label
anyway, record arm `no-reviewable-footprint`, and say the label was withheld on the operator's
instruction against the table.

⛔ **On the MCP path, creation-time labelling needs the draft route.** `create_pull_request` takes no
`labels` argument (§ Cloud session affordances maps `--label` to a *separate* call after create), so
a run that creates open-and-unlabelled has already triggered the reviewers the label exists to
suppress. Create with `draft: true`, apply the label, then `update_pull_request` with `draft: false`.
This works only where the governing `.coderabbit.yaml` leaves `reviews.auto_review.drafts` off —
**read it**; where drafts are reviewed, the draft route buys nothing and the run says so instead of
assuming it worked — there, create the PR **open** and apply the label immediately, and record the
state as `applied-late`, since the open creation has already triggered the review. Where the
governing file is the organization's central one and **cannot be read from the clone** — the
observed case here, the refusal notice naming a config in a different repository — that is the third
outcome: take the draft route anyway (it cannot make things worse), record the state as
`applied-at-creation`, and record the suppression as **unverified** rather than reporting it as
achieved.

**Read the label back after applying it.** A label call reporting success is a claim, not the
outcome (§ Rules that outrank convenience); `pull_request_read` `method: get` returns `labels`.
A run that reports a label it never read has reported a scrutiny decision it did not make.

**Removing the label is a real remedy, for auto-review reviewers only.** A run that discovers it
labelled wrongly — or a labelled PR that later acquires a reviewable path, e.g. a `*.py` fix
committed during the review cycle — removes the label and pushes: an auto-review reviewer reviews on
each push (§ "Obtaining a CodeRabbit review"), so the review is recoverable. A reviewer triggered
only at PR-open is not recovered this way; its `Reopens?` is **`no`** — the trigger has fired and
will not fire again on this PR — not `unknown`, since the reason is established.

Decide the label at creation from the git evidence, then **re-evaluate it against the accumulated
diff on every push**. Where a reviewable class appears later, remove the label. ⛔ **Never hold a
commit back to time the removal** — Step 4's push cadence is unconditional, and by the time the run
can see the new path that commit is already pushed. A head is nonetheless almost always available:
condition 4 requires the **report** to be committed and pushed immediately before arming, and
condition 2's base merge supplies another. That push is the attempt. Record condition 6 as
`unobtainable` only when none of those three — a later deliverable commit, condition 2's base merge,
condition 4's report push — can carry it. Manufacturing a head stays forbidden.

**Two label states lose review coverage, and they lose opposite halves of it. Each gets its own
words; do not use one for the other.**

- **`applied-then-removed` → "PR-open review missed".** The label was on when the reviewers were
  triggered, so the first-pass review of the whole diff never happened. Owed whether or not a later
  push recovered a review, because a push review sees the increment, not the whole diff.
- **`applied-late` → "post-open reviews suppressed".** The PR was created open, so the PR-open
  review **did** fire (§ Step 7's draft route, second outcome) — that is what `applied-late` means. What the
  label then suppresses is every subsequent push review. ⛔ **Do not record "PR-open review missed"
  here**: it is false by this contract's own account of the state, and condition A forbids leaving a
  false statement standing.

Either phrase is stated **alongside** whichever condition-6 arm satisfied the gate, never instead of
it.

Then work the review cycle until it is genuinely finished:

1. Wait for CI, and — on a PR the label rule leaves reviewable — the automated reviewers. On a
   `skip-bot-review` PR there is nothing to wait for **from the reviewers the label governs**; a
   reviewer it does not govern (§ Step 8 condition 5) still reports.
2. Read the actual comment bodies, from **all three** surfaces (see § GitHub access, and the table
   below). A summary of a review is not the review, and a green check is not evidence that a
   reviewer participated.
3. Handle **every** comment: fix it, or reply on the thread explaining why it is not actionable.
   Push fixes as further commits.
4. Re-check after each push — new comments arrive on new commits.

Record in the report which reviewers commented and how each comment was dispositioned.

**PR comments live on three surfaces, and the conversation view is only one of them.** Reviewers file
findings as inline review-thread comments and as review-summary bodies, neither of which the
conversation view contains. Reading only the conversation view and then asserting "all comments
handled" is a false clean signal — the exact failure this lane is built to avoid.

| Surface | Holds | `gh` | GitHub MCP `pull_request_read` method |
|---|---|---|---|
| Issue comments | Free-form conversation comments | `gh pr view {N} --comments` | `get_comments` |
| Review summary bodies | The review bots' **consolidated** findings (often the bulk of them) | `gh pr view {N} --json reviews` | `get_reviews` |
| Inline review threads | Per-file findings anchored to lines | `gh api repos/{owner}/{repo}/pulls/{N}/comments --paginate` | `get_review_comments` |

All THREE surfaces MUST be read before the merge gate — they are three **different** MCP calls, and no
one of them subsumes the others. The trap is specific to the MCP path: `gh pr view {N} --comments`
folds review-summary bodies into its output, but the MCP `get_comments` does **not** — review summaries
live only under `get_reviews`. A run that reads `get_comments` (issue comments) and `get_review_comments`
(inline threads) but skips `get_reviews` will assert "all comments handled" while never having seen the
review bots' main findings — the exact false-clean signal this lane exists to prevent, and one observed
in practice (six bot findings that arrived only in the review summary body).

### Record per-reviewer participation, from the bodies

Reading the comments answers whether each comment was *handled*. It does not answer whether each
expected reviewer *participated* — and those are different questions. A PR that received no review at
all trivially satisfies "every comment handled" against an empty comment set, so the merge gate can
read green on a diff no reviewer looked at. Closing that gap starts here: **establish the expected
reviewer population, then record a verdict per reviewer, from the bodies.**

**The population is derived from configuration, never hand-maintained here.** This repository registers
its automated reviewers in a machine-readable registry — one data block per reviewer at
`marketplace/bundles/plan-marshall/skills/automatic-review/standards/{bot_kind}.md`, each declaring an
`author_login` (parsed generically by that skill's `scripts/bot_registry.py`). Read the `author_login`
of every such registry doc — that
set **is** the expected reviewer population for this PR. Do **not** transcribe a reviewer list into
this contract or into the report: a hand-maintained list is the defect this step exists to prevent,
and it goes stale the instant a reviewer is added to or removed from the registry.

**Classify each member of that population `required` / `optional` / `unclassified`.** The population is
unchanged — it stays the registry-derived `author_login` set above — and the classification is read
from the project's own configuration, in the git-tracked `.plan/marshal.json` that § Scope and
precedence makes readable here: the `automatic-review` step's `required_bots` and `optional_bots` under
`plan.phase-6-finalize.steps["plan-marshall:automatic-review"]`, each a comma-separated string.

⛔ **Those two lists are keyed by `bot_kind`, not by `author_login` — the classification join crosses
two key spaces and must be made explicitly.** Every registry doc declares **both** keys: the
`author_login` the population above is built from, and the `bot_kind` the configuration classifies by.
So classify a reviewer by taking **its registry entry's `bot_kind`** and testing *that* token against
the two lists — never its `author_login`. The two keys coincide for some registered reviewers and
differ for others, which is exactly what makes the wrong join look like it works: matching on
`author_login` classifies the coincident ones correctly while silently leaving every reviewer whose
keys differ **`unclassified`** on every PR, and a permanent false shortfall is then disclosed
downstream at § Step 8 condition 5. A
registered reviewer named by **neither** list is **`unclassified`**, which is a real third value rather
than padding: the configuration genuinely may classify no list for a registered reviewer, and recording
that honestly is what stops a run inferring required-ness from a reviewer's identity, its prominence, or
the mere fact that it reviewed. ⛔ **Do not transcribe a reviewer list here or into the report** — the
population rule above applies to the classification for the same reason.

⛔ **The classification read itself fails closed — an unreadable or malformed configuration is not an
empty one.** The population above is derived from the registry and stands on its own, but each
member's `Class` comes from that configuration, and § Step 8 condition 5 computes its three ratios
against the sets this read produces. So the read is checked *here*, before anything consumes it, and
a failure that leaves the classification unsubstantiated holds it rather than yielding a roster the
run cannot stand behind — the same treatment this subsection gives an unreadable publish surface
below, and for the same reason: a failed read is not a clean result.

- **The configuration is absent, unreadable, or unparseable.** There is no classification at all, and
  a file the run could not read is not a project that classified nothing. Record the failure and the
  reason, and do **not** compute the condition 5 ratios from it — a required-set ratio written over a
  set that was never read is a figure with no denominator behind it. What condition 5 discloses in
  that case is the read failure itself.
- **A list field is present but is not the comma-separated string described above.** Same handling,
  for the same reason: a field of the wrong shape is configuration the run cannot read, not
  configuration that names nothing. Do not coerce it, and do not fall back to treating it as absent.
- **The two configured sets must be unique and disjoint.** A token repeated within one list, or named
  by both, leaves that reviewer's `Class` undetermined — the two are exclusive and the configuration
  is asserting both — so it is malformed configuration and takes the same fail-closed handling,
  naming the colliding token and the list or lists it appeared on. ⛔ **Never resolve a collision by
  precedence.** Preferring one list would settle, on this contract's authority, a question only the
  project's configuration may answer, and it would move a reviewer between denominators without
  saying so.
- **Every configured token must resolve to a registered reviewer.** The lists are keyed by `bot_kind`,
  so a token that no registry doc declares names a reviewer that does not exist here. It **stays in
  the set that named it and in that set's denominator**, recorded as unproven and blocking exactly as
  an absent reviewer is, and it MUST carry its own row in the participation record naming the
  rejection — the row, not removal from a denominator, is what keeps it from reaching a ratio
  unaccounted for. Route it to the `unregistered_kind` treatment the shared contract defines at
  `marketplace/bundles/plan-marshall/skills/automatic-review/standards/bot-participation-contract.md`,
  reading the handling there rather than restating it. Dropping it instead would replace a disclosed
  block with a silent pass, and report a coverage figure the rest of the project computes differently.

None of this touches the third value: a **registered** reviewer that a well-formed configuration
names in neither list is `unclassified`, which is a real reading of that configuration rather than a
failure of it.

**Record a verdict per reviewer, derived from the stored comment bodies** — never from a check state,
a review summary, an absence of complaint, or this contract's prose. For each `author_login` in the
population, read that author's actual comment/review bodies on the PR (all three surfaces above) and
assign exactly one verdict:

| Verdict | Body evidence |
|---|---|
| `reviewed` | The author published a review artifact **against the diff** — an inline thread comment, or a review/issue-comment body **carrying findings**. |
| `reviewed-empty` | The author published a review artifact **against the diff** carrying **no findings** — an explicit "nothing to report" over it. The reviewer ran and found nothing, which is a different fact from finding nine and a different fact again from never having looked. |
| `rate-limited` | The author published **only a refusal/quota notice** in place of a review (e.g. "Review limit reached", "reached your weekly rate limit of … diff characters"). It engaged but did not review this diff. |
| `silent` | The author published **nothing at all** — no review, no notice. Before recording it, run the recovery check below — **not owed where the label governs this reviewer** (⛔ below), owed as usual where it does not; an unexplained silence is recorded as such only once that check has been made. |
| `unreadable` | Either the surface that would carry this author's body **errored**, or the verdict **names no surface** it was read from. Not a statement about the author at all — a statement about the run's access: in both cases the run cannot substantiate what it read. |

`reviewed-empty` is a **completed review**, so it behaves as `reviewed` does wherever the other
verdicts are consumed: its `Reopens?` cell is **blank** (nothing was refused, so there is no limit to
clear), and it leaves no comment to handle, so **merge-gate condition 3 is unaffected** by it. What it
does not do is disappear into `reviewed` — the whole point of the value is that a reader can tell a
reviewer that examined the diff and found nothing from one that filed findings.

⛔ **This step is the single definition of every value set it introduces** — the verdict vocabulary in
the table above, the `required` / `optional` / `unclassified` `Class` values, and the `Reopens?` values
under *Every verdict that reports no review also records whether it reopens* below. The rule is stated
over that population rather than over a count of it: a count is itself a claim that goes stale the
moment a set is added, which is the drift the rule exists to prevent, committed by the rule itself.
Every other passage that needs any of them **cross-references the subsection that defines it and
enumerates none of them**, the § Report participation record included. A value set written down twice
goes stale in one of the two copies, and this contract already applies exactly that remedy one section
away for condition 6's arms (⛔ *"Do not enumerate the arms here … Read them from condition 6"*). Read
each from the subsection that defines it.

⛔ **An unreadable surface is not an empty one, and `silent` MUST NOT be used for it.** `silent` claims
a reviewer published nothing; a run whose read failed cannot make that claim, and recording it as
`silent` manufactures a clean signal out of a tool failure — which is the precise defect this lane
exists to prevent, committed at its own merge gate.

This is not hypothetical. One run found `pull_request_read` `get_comments` and `get_reviews` returning
**HTTP 404 on every attempt for hours**, while `get_review_comments` on the same PR read cleanly and
returned a genuine empty set — so the failure was per-surface, not an outage, and the clean inline read
was trustworthy where the other two were not.

**Take a positive control before believing any absence.** In that run the PR payload's own
`comments: 2` (from `pull_request_read` `method: get`) proved bodies existed that the run had never
read. A count from a surface you *can* read is the cheapest control available; take it, and record what
it says.

⭐ **`unreadable` blocks merge-gate condition 3, where `rate-limited` and `silent` do not** — a statement about condition 3 alone, since condition 6 separately gates CodeRabbit **on a PR carrying no `skip-bot-review` label**, so there a `rate-limited` or `silent` CodeRabbit can hold the merge under *that* condition while leaving condition 3 satisfied. On a labelled PR condition 6 is out of scope and a `silent` CodeRabbit holds nothing. The
shortfall verdicts say a reviewer did not review — condition 3 is about whether every *comment* was
handled, and a reviewer who filed none leaves nothing to handle. An unreadable surface is different in
kind: comments may exist and be unhandled, and the run cannot show otherwise. So condition 3 is **not
established**, and a run that merges anyway is proceeding on an operator's instruction, not on a
satisfied gate. Report it that way — "overridden", never "met".

A check-run state is never a verdict: a green check can conclude having published nothing, and a
reviewer that posts no check at all would read as absent on every run. The verdict comes from the
bodies or it is not evidence.

#### Every verdict names the surfaces it was read from

The verdict says what a reviewer did. It does not say **where the run looked** to establish that — and
without that, `silent` is an assertion a reader must take on trust rather than a claim they can audit.
The three publish surfaces are enumerated above and this step already binds the run to reading all
three, so ⛔ **do not enumerate them again here**; the contract is not missing them. What is added is
the record obligation: **each verdict states which of those surfaces it was read from.** A `silent`
then means *these surfaces were checked and were empty* — checkable against the run's own evidence —
and the failure this closes stops being expressible: the observed run that recorded `sourcery-ai`
`silent` while the review-summary surface carried a rate-limit notice from it could not have written
that row without showing it had read that surface.

⛔ **A verdict that names no surface is `unreadable`, not `silent`.** There is no third state for *the
run did not say*: an unattributed verdict is an unverified claim, and it is recorded as the verdict
that reports the run cannot vouch for what it read. The consequence follows the value, and it is
**intended**: `unreadable` blocks merge-gate condition 3 where `silent` does not (the paragraph above),
so an **unattributed verdict holds the gate**. That is the purpose of the rule, not a side effect of it
— a run that cannot say where it looked has not established that every comment was handled. No grace
period, no "unless", and no carve-out for a run that read the surfaces and merely omitted to record
which.

#### Every verdict that reports no review also records whether it reopens

The verdict says a reviewer did not review. It does not say whether that is temporary — and the two
cases call for opposite handling, so the record carries both. Alongside each verdict that reports the
reviewer did **not** review — that is, every verdict except the two completed-review ones, `reviewed`
and `reviewed-empty` — state **`Reopens? yes / no / unknown`**, except where the label suppressed the
invitation, where the cell is blank because no limit was ever reached:

| Reopens? | Meaning | Example |
|---|---|---|
| `yes` | The limit clears on its own, and the notice usually says when. Re-requesting later is productive. | "Review limit reached … next review available in 27 minutes" |
| `no` | A property of *this diff*, not of the clock. The same request never succeeds at this size, so waiting is futile. | "your pull request is larger than the review limit of 150000 diff characters" |
| `unknown` | The notice states a refusal without a clearing condition, or the reason for silence could not be established. | An unexplained silence; a bare "cannot review this PR" |

⛔ **`rate-limited` alone cannot carry this**, and that is the whole reason for the column: two
reviewers were observed refusing one PR **at the same moment**, one on a countdown that cleared and
one on a size ceiling that never would, and the participation table rendered them identically. A
reader of the table could not tell which — if either — was worth re-requesting.

Take the value from the **notice body**, the same source as the verdict; do not infer it from the
reviewer's identity, since one reviewer can refuse under both kinds.

Record the population, each reviewer's verdict, its `Class`, its `Reopens?` value, and the body
evidence for it in the report's **Reviewer participation** table (§ Report), and state the coverage as
the three named ratios § Step 8 condition 5 defines — required, optional, and overall, each written
against its own denominator — never as one bare figure, so no number can be read against a population
it was not measured over. A reviewer that never spoke is then *visibly* `silent` in the record, not
merely unmentioned.

#### A `Reopens? yes` refusal is RETRIED, not recorded

A `Reopens? no` refusal is a fact about this diff: waiting cannot change it, so it goes straight into
the record. A **`Reopens? yes`** refusal is not a fact about anything — it is a clock. Recording it as
a shortfall the moment it appears converts a delay into a permanent gap, and the run then discloses a
missing review it never actually tried to get.

**So a `Reopens? yes` verdict is provisional.** It becomes a shortfall only once the retry schedule
below is exhausted; until then the run owes another attempt.

- **Wait the window the notice states, then add jitter** — a random 5–20 minutes on top. ⛔ **The
  jitter is not politeness, it is correctness.** Several plans run in parallel against **one
  per-developer allowance**, and every one of them reads the same "available in N minutes" from its
  own notice. Without jitter they all wake at the same instant and contend for a single slot: at most
  one is served, the rest are refused and re-synchronise on the *next* slot, and the convoy never
  breaks up. Jitter is what decorrelates them.
- **Know what an "attempt" IS before making one — it differs per reviewer.** For a reviewer that
  runs automatically (CodeRabbit here) an attempt is a **push**; its trigger comment is inapplicable
  and achieves nothing (§ "Obtaining a CodeRabbit review"). For a reviewer triggered by a comment, an
  attempt is that comment. Read the route before spending a wake on the wrong one.
- **One attempt per wake. Never two.** A second attempt in the same turn cannot succeed where the
  first failed — the window has not moved — so it buys nothing and obscures the record.
- **Never poll in Bash, and never `sleep` on a reviewer.** Arm a timer (§ Cloud session affordances)
  and let the wake do it. Where no timer is available, § Step 8 condition 6's `could-not-re-enter` arm
  applies — do not wait without one.
- **A finished commit is never held back to time an attempt.** § Step 4's push cadence outranks this
  schedule: push it when it is ready, and treat the review the push triggers as that wake's attempt.
  Waiting out a window with completed work uncommitted is the failure durability exists to prevent.
- **Budget: six attempts.** Six covers roughly a working day of hourly windows. When it is spent,
  stop attempting, record `rate-limited` with its `Reopens?` value and the attempt count, and treat
  it as a shortfall from that point on. Count every attempt the run makes, whatever it returned —
  the budget bounds the run's *effort*, not the provider's accounting, which the run cannot observe.

Record every attempt — its time and the notice it drew — in the report. An attempt that was made and
refused is different evidence from one that was never made, and only the record distinguishes them.

#### Obtaining a CodeRabbit review — the strategy that actually works

Written out because three separate mechanisms interact here, and a run that knows only one of them
draws the wrong conclusion from a refusal.

**1. The trigger depends on whether AUTOMATIC review is enabled — and usually it is, which makes the
comment a no-op.** Read the governing `.coderabbit.yaml` (a repository-level file, else the
organization's central one) at `reviews.auto_review`. Where auto-review is on — observed here to be
on for every PR not carrying `skip-bot-review`, but **read it**, do not take that as given — CodeRabbit reviews on the PR-open and on
each **push**, and its own reply to a manual request says the command *"is applicable only when
automatic reviews are paused"*. ⛔ **So on an auto-review repository, posting `@coderabbitai review`
does nothing**, however many times a run posts it, and however open the allowance is. **Where the
config cannot be read** — it may be the organization's central one, in a repository this clone does
not carry — assume auto-review is **on**, take the push route, and record the assumption. **The lever
that works is a push**, which is what the refusal notice itself offers alongside the comment ("or
push new commits to the PR"). Post the comment only where auto-review is genuinely paused.

**2. The allowance is per DEVELOPER, and it is set by HISTORY, not by this PR.** CodeRabbit's notice
states it: the hourly allowance is derived from "a developer's included PR review attempts over the
past 7 days", and "higher sustained activity can lower the allowance until earlier attempts leave the
7-day window". Two consequences a run must not get wrong:

- **A refusal consumes nothing.** The notice says "we couldn't start this review" — nothing ran. Do
  not model refusals as spending a budget; the countdown is the allowance returning, not a balance
  the run drew down.
- **A refusal is often not about this PR at all.** Sibling plans, and this project's own sustained
  volume over the preceding week, set the allowance. ⛔ **So a run that keeps waiting may be waiting
  on something no amount of waiting fixes.** Establish that concretely rather than by feel: after
  **three** of the run's own windows have passed with no review, read `get_reviews` on the two or
  three most recently updated pull requests in the repository (`list_pull_requests`, sorted by
  update). **No CodeRabbit review body on any of them** means the limit is exhausted at the account
  level, not on this PR. Say so to the operator rather than spending the rest of the budget on it;
  the remedy is theirs — an admin raising the limit in Billing, or less concurrent review volume.

**3. The incremental-review property.** CodeRabbit "does not re-review already reviewed commits", so
a request against a head it has already processed yields **nothing**: no review body, no inline
threads, no status change. Combined with (1), this is why a run can post request after request and
observe no review at all — an inapplicable command against an unchanged head cannot produce one.

⛔ **Do not read *"Reviews are available now"* as a review.** It reports the allowance, not the
outcome. Confirm the review from the surfaces (§ Step 7), never from that reply.

**Both problems have the same remedy: a NEW HEAD SHA.** A push re-triggers the automatic review *and*
offers material the reviewer has not seen. Merge `origin/main` in — usually owed anyway under § Step 8
condition 2 — or land the next real commit. **A new PR is not a remedy**: it neither changes the head
nor resets a per-developer allowance.

**When no new head is available** — the base has not moved and the plan has no further commit to make
— there is nothing left that could produce a review. Record it as **`unobtainable`** — condition 6's
own token for this state, not `budget-spent`, which means something else — and proceed under § Step 8
condition 5. ⛔ **Never manufacture a head** with an empty or
cosmetic commit to summon a reviewer: § Step 7 forbids that for CI, and the reason is the same here.

**4. Verify by the bodies.** A review has happened when `get_reviews` carries a summary body from
`coderabbitai`, or `get_review_comments` carries its inline threads. A green check, an absence of
complaint, and the acceptance reply are none of them evidence.

#### A `silent` verdict is not terminal until the recovery check says so — unless the label governs that reviewer

Silence has several causes that look identical from the comment surfaces — the bodies are empty, which
is what `silent` means — and **one of them is recoverable**. So `silent` is a provisional verdict:
before disclosing it, establish *why*, and act on the answer. Where the PR carries
`skip-bot-review` **and** the registry says this reviewer honours it, the why is already established
and no check is owed (⛔ below); for every other reviewer the check is owed as usual.

Check whether the reviewer's workflow ran at all, and split on it:

- **No run at all** → the reviewer never got the event. It is not rate-limited; it was not invited.
  Invite it by whichever route that reviewer actually honours: post the registry's declared
  `trigger_comment` (`marketplace/bundles/plan-marshall/skills/automatic-review/standards/{bot_kind}.md`)
  as a PR comment where a comment is what triggers it, and **a push where the reviewer runs
  automatically** — for CodeRabbit on an auto-review repository the comment is inapplicable and only a
  push works (§ "Obtaining a CodeRabbit review"). Then re-read the surfaces and record the *result* —
  a review that arrives this way is `reviewed` like any other. Where neither route is available (no
  new head to push, comment inapplicable), the check is discharged by establishing that.
- **A run that concluded `skipped`, or failed** → a guard or a failure suppressed it, and no comment
  will change that. Record the run's conclusion as the reason and disclose.

This adds a cheap recovery attempt before the disclosure. It is **not** a gate *of its own*: if the
trigger produces nothing, disclose the shortfall and carry on as § Step 8 condition 5 says — with one
exception it does not override. **For CodeRabbit on a PR carrying no `skip-bot-review` label,
condition 6 still applies**, and this recovery attempt is what satisfies it in the `silent` and
`Reopens? unknown` cases. Carrying on is licensed by having made the attempt, not by skipping it.

⛔ **Do not run this recovery for a reviewer the label governs.** The scope is the reviewer, not
the PR: read `honors_skip_label` from that reviewer's registry doc (§ Step 8 condition 5). Where it
is `true` and the PR carries the label, no recovery is owed — the reason is the spend decision, not
a mechanism, so a run must not undo it by another route, and the prohibition is stated rather than
inferred precisely because a run *may* find a working route. **Where it is `false`, that reviewer
was invited and the recovery check is owed in full**, on a labelled PR exactly as on any other;
suppressing it would leave a real gap recorded as label-explained. A run
must equally **not**
hold back a finished commit to avoid "summoning" a reviewer: Step 4's push cadence is unconditional.
There
the `silent` verdict is expected, is recorded as such, and needs no recovery.

⛔ **Query by `event`, never by head branch.** A **command**-triggered run (`issue_comment`) is
attributed to the repository's **default** branch, because `issue_comment` is not a pull-request
event. A head-branch-filtered query therefore returns `total_count: 0` *whether or not the run
exists*. One run believed that false negative twice — once recording "no workflow run" while a run
existed, and again eleven minutes after the recovery run had already succeeded, nearly reporting the
recovery as failed. Written loosely as "check the Actions API", this rule reproduces the defect it
fixes, because the obvious query is the wrong one.

⭐ **And treat any negative as unverified until a positive control returns.** Before believing a
`total_count: 0`, re-run the same query against something known present — another PR's branch, a
broader filter — and confirm it returns a row. A filtered query that can only ever return zero is
indistinguishable from a true absence, and this generalizes well past this one check: every false
"nothing there" in the run above came from a filtered query believed without a control.

### A push during the review cycle: superseded runs and aborted reviews

Pushing fixes as further commits (above) is mandatory — durability outranks review cleanliness, and
the push-cadence rule at § Step 4 forbids holding a finished commit back. But a mid-cycle push has two
review-side effects, and each has a defined handling so neither is misread:

- **A superseded CI run is not a failure.** A push that lands while `verify` is running cancels the
  in-flight run via Actions concurrency, surfacing a `verify / conclusion` *cancellation*. That is a
  superseded run, not a real failure — do not treat it as a red gate. Step 8 reads the *actual* check
  state of the latest run; wait for the re-triggered run to conclude and judge that one.
- **A push that aborted a review consumed that reviewer's window — re-trigger it, never bank the
  abort.** If a push changed the head while a bot was mid-review, that bot did **not** review the new
  head, and its rate window may now be spent. Record its verdict as `rate-limited` or `silent` per the
  bodies (above), disclose the shortfall (§ Step 8), and — when its window permits — re-request its
  review rather than reading the aborted attempt as coverage. An aborted review is never counted as
  `reviewed`.
