## Step 6 — Pre-PR verification sub-agent

**Before creating the PR**, dispatch an independent sub-agent to verify the work against the plan.
This is the lane's self-review gate, and its independence is the point: the agent that wrote the
code is the worst judge of whether it satisfies the requirement.

Dispatch it with the Task tool (`general-purpose`), read-only in effect: **the sub-agent reports, it
never fixes.**

Give it, at minimum:

- the path to `plan.md` and the instruction to verify against **its** requirements, not against the
  diff's apparent intent;
- the diff under review (`git diff origin/main...HEAD`);
- the instruction to check each deliverable for: implemented at all, implemented as specified,
  covered by a test where a test is warranted, and no undeclared collateral change;
- when the change alters a value, default, constant, or schema that documentation restates, the
  instruction to sweep **beyond the diff** — across the owning bundle/skill, not only the diff's own
  hunks — for any comment, docstring, or prose statement the change makes false. A stale claim in an
  *untouched* file (a "stays unset", a "defaults to `null`", a "the seeded shape is X") is the same
  misleading-signal defect as one in a touched file, and the diff-scoped collateral check above cannot
  see it — an observed run had to re-dispatch a second time to catch two such statements in bundle
  docs the diff never opened. **Sweep the changed value's consumers by kind, not by a single
  phrasing.** One value is restated in several distinct forms — a prose restatement, a schema field or
  its placeholder, a worked example, a cross-document reference, a test fixture or stub that hardcodes
  the value, a prose-bearing string literal in production code — and a sweep that greps for the way the
  primary claim happens to be phrased finds the
  restatement that reads like it and silently misses the rest. An observed run's single value change (a
  `SKILL.md`-only path widened to a `SKILL.md`-plus-`standards/*.md` set) had three stale consumers of
  three different kinds — an echo-field enumeration, a check description, and a schema placeholder — and
  no single reviewer caught all three: the phrase-oriented sub-agent sweep found the enumeration while
  the automated PR reviewer found the description and the placeholder. A later run surfaced the
  highest-risk kind of all: a **test stub/fixture that hardcodes the retired value and still passes**,
  because it is driven by a synthetic double rather than the real code path (a `_StubAttributor`
  encoding the old `(prefix, module)` claim), so neither the local build gate nor CI ever fails on it —
  it survived two sub-agent sweeps and was caught only by a third that explicitly grepped `*.py`
  fixtures. A further run surfaced the kind that hides in the seam between the two sweeps a run already
  performs: **prose embedded in production code as a string literal** — an argparse
  `help=` / `description=` / `epilog=`, an error-message or log-line template, an operator-facing
  message assembled in code. It reads as documentation and lives as code, so a documentation sweep
  never opens the file and a code sweep never reads the sentence; it is also the surface an **operator**
  reads directly, which makes a stale claim there worse than a stale doc — it misinforms a human
  decision rather than a later author. In that run the missed consumer was a subcommand's argparse
  `description` restating the retired predicate verbatim, and the same literal was **already** stale
  from an earlier change to the same code: two independent changes, one surface, and no gate that could
  see either, because the literal type-checks, lints, and passes every test while stating something
  false. ⛔ Naming the kind is not sufficient on its own — the same run then missed a SECOND instance,
  a module-docstring verb summary, in the very file whose argparse string it had just corrected. So
  re-walk the whole file, not the line the finding named. The sweep covers **test fixtures and stubs
  (`*.py`) AND prose-bearing string literals in production code, not only prose and docs**; name the
  consumer kinds a changed value can take and sweep for each in turn, which surfaces the restatements by
  construction rather than by luck;
- when the change introduces a computed metric — a rate, a share, a total, a duration roll-up — the
  instruction to test it at the boundaries of **its own** precision: one unit below its rounding
  granularity, and the smallest value its producing format can express. **A fixture set that shares the
  implementation's scale cannot see a scale defect.** An observed run's roll-up rounded to deciseconds
  before dividing, so two `0.06 s` inputs each published `0.1 s` and **both reported 100 %**, while a
  lone `0.04 s` call published `0.0 s`. Four verification rounds read that arithmetic — one of them
  brute-forcing 3,970 corpora against a *different* property of the same function — and none used an
  input below the rounding granularity, because every round inherited the whole- and tenth-second
  fixtures of the change under review. The defect was invisible by construction, and it misreported
  precisely the class the instrument existed to surface: a dominant-but-fast script is by definition one
  with many small durations;
- the instruction to report every gap it finds with file and symbol, and to state explicitly when a
  deliverable cannot be verified from the diff alone rather than assuming it passed;
- the instruction that a clean verdict must name what it checked, so an empty finding list is
  distinguishable from a check that examined nothing;
- **the stop question**, asked directly: *does anything you found remain that condition A or B forbids
  leaving open?* — with A and B quoted to it, and every survivor still open from earlier rounds listed
  for re-checking. Its answer is what ends the loop on the verifier exit (§ "When the loop stops"; the
  other exit is a spent budget no operator extended), so it is asked of the verifier here rather than decided by the
  author afterwards.

Then:

- **Findings that are real** → fix them, then re-dispatch. A verification pass that found a defect
  has not finished — unless conditions **A** and **B** permit that finding to be left open, or the
  round budget is spent with no operator extending it, in which case everything **A** forbids is still
  **fixed**, B's survivors are characterised, and the loop ends there (§ "When the loop stops", at the
  end of this step).
- **Findings you reject** → record the finding *and the reason for rejecting it* in the report. A
  dismissed finding is still evidence.
- Every finding — fixed, rejected-with-reason, deferred to a named follow-up, or left open as a
  **survivor** — goes in the run report (§ Report). A *deferred* finding is real and unfixed here;
  a *survivor* is one the run argues needs no fixing at all (§ "When the loop stops"). Neither is
  available to a finding condition **A** governs: a false statement is fixed, not deferred. And
  **B reaches a deferred behavioural finding too** — deferring it is still leaving it open, so it
  carries the same (a) proof or (b) bound a survivor carries, or it is fixed here.

**A fix is a change, so it gets the same beyond-diff sweep the original change got.** The sweep above
is written against the diff under review; by the second round the diff under review is largely the
*previous round's fixes*, and the sweep that matters is over what those fixes made false elsewhere. So
before re-dispatching, list the claims your fix changed — the value, the ordering, the count, the
mechanism it renamed — and sweep each one's restatements the same way: by **consumer kind** (naming
each kind a changed value can take — prose, docs, tests, `*.py` fixtures and stubs, and prose-bearing
string literals in production code — and sweeping for
each in turn, per the sub-agent instruction above), exactly as you did for the original change.

### Sweep-and-count: a claim is corrected at every site or it is not corrected

⛔ **Before recording a finding as fixed, enumerate every site that states the claim, and correct them
in one commit.** Not the site the finding named — *every* site. The enumeration is the work; the edit
is the easy part.

This is not the beyond-diff sweep restated. That one asks *"what did my change make false
elsewhere?"* — it hunts for **collateral**. This one asks *"where else is the thing I just corrected
also asserted?"* — it hunts for **the same claim, unfixed**. A run can perform the first perfectly and
still leave the corrected claim standing in four other places, because those places were never false
in a new way; they were false all along, and only one of them was pointed at.

⭐ **A fix applied at n−1 of n sites is why a corrected claim keeps reappearing round after round.**
One run's verification loop measured it directly:

| Round | Findings | Of which were a prior round's fix applied at too few sites |
|---|---|---|
| 3 | 11 | 5 |
| 4 | 13 | 5 — 1-of-3 surfaces, 2-of-7 statements, 1-of-4 enumerations, 1-of-3 |
| 5 | 6 | 3 |
| 6 | 4 | 1 |

Its round-4 verifier diagnosed the pattern in one line: *"each round's fix was sound where it landed
but applied at fewer sites than the claim it corrected spans."* Two rounds later the same run
corrected a claim **two lines from where the previous round's sweep had stopped**, inside the very
comments that round had edited.

The mechanical form, and it is cheap:

- **Grep for the claim before fixing any instance of it.** Its distinctive phrase, the value it names,
  the symbol it cites — then fix the whole set together.
- **A contract has surfaces, not a site.** When a fix implements a contract another surface already
  implements, enumerate that contract's surfaces and check each. One run's `unmeasured` contract had
  three (withhold the counts, suppress the summary metric, flag the downstream coupling); the fix
  applied one, and a later round found the withheld zero still being persisted and still rendering
  downstream.
- **Prefer naming to counting, and never write a count you have not just re-derived.** "The three
  mechanisms below" stood above four entries at three separate sites in one run — an enumeration that
  run had already fixed once.

**Sweep the previous round's fixes as a first-class surface, not only the original change.** A
"round" here is one iteration of this step's dispatch → fix → re-dispatch loop, within a single run —
not a prior PR and not a previous execution of the plan. By round N the highest-risk text is what
round N−1 *wrote*: a docstring, a table row, or a decision record added to explain a fix, which is
young, unreviewed, and not yet on anyone's list of consumers to grep for. So before re-dispatching:

- List the files the previous round edited, and re-read each against the current design —
  **especially any prose it added**, which no reviewer has yet seen.
- Where the fix amended a shared or governing document, check every sibling surface that cites it. A
  cross-surface record made true for the surface you fixed can be made false for the one you did not.
- List the fields, constants, and return keys the previous round **added**, and confirm each has a test
  that fails if its documented behaviour regresses. An untested addition is the highest-risk item in the
  round's own diff, because nothing but prose describes it — so the next round has only prose to check
  it against, and prose is what goes wrong. An observed run added five fields in one round and gave four
  of them pinning tests; the fifth is precisely the one whose docstring the next round got wrong, and the
  error survived until the round after that. That same round's commit message had already made "with a
  regression test that would have caught it" its stated standard, and then did not apply it to the field
  it was itself adding.

### A guard must not derive its expectation from the code it guards

⛔ **A test written to close a verification finding is itself unverified until it has been shown to
FAIL against the defect it names.** Write it, then break the code the way the finding describes, and
watch it go red. If it stays green, it is not a guard — it is a second copy of the implementation
wearing a test's name, and recording the finding as closed on its strength is a false clean signal.

The failure has a specific and recurring shape: **the guard computes its expectation with the very
function whose blind spot it exists to detect.** Both sides then agree by construction, and the
contradiction is invisible to the assertion. One run wrote a census guard whose expectation came from
the production population-reader; a check publishing its population under a name that reader did not
recognise was judged to have a full population by *both* the code and the test, so the block saying
`0` and the census saying "a non-empty population was examined" never contradicted each other in the
suite. The fix was to share the *key set* with production while reading the block *independently* —
sharing what must not drift, deriving separately what must be checked.

⭐ **Two more shapes from the same run, all three written by a run that had just been told about
vacuous guards, in a plan whose entire subject was detectors that cannot fire:**

| Shape | How it passed anyway |
|---|---|
| The fixture reached the asserted state by a **different route** than the one the test named — a non-shipping plan starved the check via the shipping exclusion, not the axis under test | Mutating the axis under test changed nothing |
| The assertion was **negative-only** (`X not in row`) | A regression to any *third* value also satisfied it |
| The test asserted a **splitter** while its name claimed a **coupling** — it called the parser directly instead of proving any pattern could reach it | Deleting the only pattern that reaches that branch left it green |

So, before recording a finding closed:

- **Mutation-test the new guard against the defect the finding names.** Not against a plausible
  neighbouring defect — that one.
  - ⛔ **Restore the mutated file from a snapshot the harness took itself — NEVER with a git command.**
    `git checkout -- <path>`, `git restore <path>` and `git restore --worktree <path>` all rewrite the
    working tree from the **index**, and `git stash` moves the edit aside; every one of them discards
    the *unstaged* changes in that file, not just the mutation. Mutating a file the run has edited but
    not committed therefore reverts the run's own work, and every red count the sweep then reports is
    measured against reverted code — a clean matrix that means nothing. An observed run lost a whole
    round's fixes this way and caught it only because the next mutation's anchor happened not to match;
    looser anchors would have left it undetected.
    **Order matters: commit everything the sweep must not lose (`git status --porcelain` empty), THEN
    snapshot, THEN mutate.** A commit records only what was staged, so an unstaged remnant is still
    unprotected. The snapshot is the harness's own copy of each file's bytes, written back in a
    `finally` — which covers a normal return and any exception but **not** a killed process, so
    re-check `git status` when the sweep ends and treat a surviving mutation as a failed sweep rather
    than a result.
  - ⛔ **Scratch paths are unique per agent.** Put the snapshot under a path carrying the agent's own
    name or role (`$TMPDIR/{agent}-mutsweep/…`), never a shared generic one. A run's mutation sweeps
    can be in flight concurrently — the author's and a dispatched verifier's — and two agents choosing
    the same filename clobber each other's snapshot, so the `finally` restores the *other* agent's
    bytes. An observed run had exactly this collision between two independent sub-agents.
- **Assert the verdict positively.** `assert x == expected`, never only `assert wrong not in x`.
- **Check the fixture reaches the state by the route the test claims**, and pin that precondition with
  its own assertion where a second route exists.
- **Quantify over the registry, not over a name list.** A guard looping three hard-coded names
  reproduces the n−1-of-n failure above by construction; one looping the live registry covers a
  member added later without anyone remembering.

⛔ **This is not the paragraph above it restated, and reading it as one is how the defect survives.**
That one says *sweep what your fix made false elsewhere in the tree*; this one says *the fix's own new
text is itself a surface, and the next fix will invalidate it.* One run leaked this exact class four
rounds running while obeying the paragraph above:

| Round | What leaked |
|---|---|
| 1→2 | Round 1 wrote a docstring describing the marker it introduced; round 2 replaced the marker without re-reading it, leaving a module's own return contract describing a field that no longer existed. |
| 2→3 | Round 2 rewrote one test's docstring to disclaim an invariant and left the neighbouring assertion **in the same file** encoding it. |
| 3→4 | Round 3 amended a governing ADR and did not check the sibling extension axis citing it, making that record false for a surface the fix never touched. |

Each round swept the surface the *original* change touched and missed the surface the *previous
round's fix* touched.

**A fix that hardens one value is checked against every value that must hold the same property.** Both
sweeps above look *outward* — what did this fix make false elsewhere in the tree. This one looks
*inward*, at the fix's own diff: when a change guards, validates, normalises, or clamps one value, name
the values that must hold that property alongside it and check each. A numerator and its denominator, a
reader and its writer, a getter and its setter, both ends of a range. It is a narrower and far more
mechanical question than the outward sweeps, and it catches what they structurally cannot. An observed
run hardened one side of a rate against `None`, non-integer, and negative input and left the other side
— one line away, part of the same expression — unguarded, so a null numerator raised `TypeError`
instead of being classified as the recording gap the function existed to classify. **Four verification
rounds read that line and none caught it**, because each saw a guard and confirmed that the guard was
correct. The question every round was answering is "is this guard right?"; the question that finds the
defect is "what else needs this guard?"

**A rationale you *wrote* is a claim about code you may not have read.** The sweeps above both ask
what your change made **false** — text that was true once and is not any more. This asks the other
question, about text that was **never** true: of the prose this round *added*, which sentences assert a
**mechanism** rather than restating the assertion beside them? "Rejected by the fail-closed whitelist",
"these two can disagree", "a falsy sentinel would satisfy this comparison" — each names behaviour
somewhere else in the tree. For every such clause, name the file and symbol that makes it true and
confirm it there, or delete the clause and keep the plain restatement.

⛔ **Nothing else in this contract catches an invented rationale, because there is nothing to catch it
against.** A stale claim contradicts the current tree, so a sweep can find it. An invented one
contradicts only reality: the suite is green, the linter is clean, the doctor passes, and the sentence
has no earlier version to diff against. It is introduced most often at exactly the moment least
scrutinised — writing a docstring to *explain a fix a reviewer just asked for*.

An observed run produced all three of the examples above, each in prose written by the round that was
fixing the previous round's finding:

| Written to explain | The claim | What the code said |
|---|---|---|
| a knob-registration table | an unregistered knob "is rejected by the fail-closed provisioning whitelist" on `set` | that whitelist is wired to three unrelated blocks and never to these knobs — and it is `get` that rejects, not `set` |
| the same table's header | the constant and the assembled config "can disagree" | assembly deep-copies the constant wholesale, so for these knobs they cannot |
| an identity assertion | `''` "would satisfy `== None`-style chains" | `'' == None` is `False`; the counterexample does not exist |

The fix in each case was right; only the *reason given for it* was wrong — which is the worst form,
because a docstring that explains **why** is trusted more than one that repeats **what**. That is
exactly why an unverified rationale is worse than none: it is the sentence a later reader believes
instead of checking. Prefer no rationale to an unchecked one.

⭐ **If the clause asserts what a function RETURNS, run the function.** Reading the callee and finding
it compatible is not confirmation — it is the same act that produced the claim, so it agrees with the
claim by construction. A rationale of the form *"X maps to Y"*, *"this shape resolves to Z"*, *"that
predicate covers W"*, *"the producer only ever emits V"* is a prediction about an executable, and the
tree can settle it in one call. Execute it on the **actual** argument the clause is about, not on a
representative one: the two defects this rule comes from were both claims that held for the value
their author had in mind and failed for the value the code actually passes.

⛔ **This is not the paragraph above it restated.** That one asks whether a named site *says*
something compatible; this one asks what the site *does* with your input. One run wrote both of these
and neither sweep caught either:

| Where | The claim | What running it showed |
|---|---|---|
| a run report's findings table | nine test stubs "supply a non-empty path, which the state machine maps to `materialized`" | True of the path; the stubs return a **boolean** as the tuple's first element. `True == 'materialized'` is `False`, so every one of them silently took the fallback branch. The build failed 12 tests |
| a docstring, inside the check written to prevent this exact class | `documentation_only` "is the only bucket checkable without the build extensions" | Calling the aggregator on a config-only write-set returns `documentation_only`. The check was **rejecting three shapes the classifier accepts**, blocking valid outlines |

⛔ **When the clause asserts something ENVIRONMENT-DERIVED, running it once is not enough — run it
against a second shape it will actually meet.** A path's depth below `/`, a hostname, a user, a home
directory, a locale, a CPU count, a temp-dir location: each is a property of the *machine*, not of the
code, so executing the claim where it was written confirms it by construction — the same failure this
rule already names, one level up. The check is to evaluate it against a shape CI will present, not
merely a representative one.

This is the class the local build gate **structurally cannot** catch, which is what makes it worth its
own paragraph. An observed run's test hard-coded `../../../etc` to escape the repository and asserted
the result was `/etc`. That holds only from a checkout three levels below `/`; the authoring machine's
was, a GitHub Actions checkout at `/home/runner/work/{repo}/{repo}` is five. `./pw verify` reported
`SUCCESS` with the whole suite green **on the exact commit CI rejected**, and the test's own docstring
stated the false premise as a fact — *"`PROJECT_ROOT` is three levels below `/`"* — so test and prose
agreed, both derived from the same unexamined assumption. Four verification rounds read the file.

⭐ **And such a fix is verified by DERIVATION, not by re-running**, because the machine that must
confirm it is the one that cannot reproduce the failure. Evaluate the corrected expression against
several shapes — the authoring path, CI's actual path, a degenerate one — and show it holds for each.
A green local re-run proves only that the machine still agrees with itself.

Both were one function call from being falsified, and both were expensive to find: a full build, and
a dispatched sub-agent. The second is the sharper warning — the sentence violating this rule sat
three lines from the sentence stating the rule it violated, in prose written to explain a fix a
reviewer had just asked for.

The obligations below are part of that same per-round sweep, not a separate pass done once at the
end. Each is checked **before every re-dispatch and again before the merge gate**.

**The run report is part of that surface.** A findings table recording a disposition the artifacts
contradict — a row saying "fixed at all four sites" when one still carries the old claim — is the same
defect as a stale doc, and it is the one a re-dispatch is *least* likely to catch, because the
verifier reads the code rather than the record. Re-read your own dispositions against the artifacts
before declaring a round closed.

**So is the PR description — and it is the surface most likely to be missed.** Every sweep you run
treats *the repository* as the thing being checked, and the description lives outside it: written once
at PR-creation time, never re-read, and yet the one restatement most reviewers actually read. Re-read
it against the tree and update stale claims, on the same cadence as the report. One observed
description reached the merge gate carrying four false statements — a control-flow ordering the code
no longer had, two test counts that had moved twice since, and "none rejected" on a PR with two
reasoned rejections — none of which any verification round could have caught, because none of them
reads the description.

**Figures that move between rounds are re-derived at the moment of the claim, never carried forward.**
Test totals, character budgets, population counts: each round's fixes change them, and a number copied
from an earlier round is stale by construction. Re-derive it (collect the tests, measure the string,
re-run the query) every time you state it, and say which unit you are stating — a count of test
*functions* and a count of *collected cases* are different numbers, and a reader who runs the suite
sees only the second.

⛔ **An enumeration lead-in is a figure.** "Two obligations follow", "three consumers", "N of M rounds
ran", a numbered list's introducing count, and an ordinal that names an object described elsewhere
("a **fourth** declaration surface") are all figures that move the moment the run edits the thing they
count — and they do **not read as figures**, which is exactly why they survive a sweep that catches
test totals. Count the items in the file as it now stands, at the moment of the claim. **A correction
to a count is itself a count**: re-count after editing it, because the corrected value is as easily
guessed as the original was.

The failure this closes is mechanical, not careless. One run applied this rule diligently to a
`20298 passed` figure and to a five-number population table — every one of which survived five rounds
of audit intact — while walking twice past a "Two obligations follow" lead-in over a six-item list,
"correcting" it to "Five". Across that run the same shape recurred **nine** times: a one-item list
introduced as "Two further consumers"; "Two independent verification rounds" standing above three
sections; a build-gate count the same commit had just invalidated; one object called "fourth",
"fifth", and "second" in three places. Three consecutive rounds introduced a fresh instance of this
defect *while fixing the previous one*.

Two corollaries follow from that pattern:

- **Prefer naming to counting.** "W3 and W4 are rows that were not actually fixed" cannot go stale;
  "Two rows were not actually fixed" goes stale the moment a third is found. Where a count carries no
  information the names do not, drop it.
- **Do not number an object across category boundaries.** The "fourth/fifth/second" drift above came
  from numbering a *declaration surface* into a sequence of *denominator consumers*. Once an ordinal
  spans two kinds of thing, every later edit to either kind invalidates it somewhere. Describe the
  object; let the reader count if they need to.

The run-report, PR-description, and moving-figure obligations above all exist because runs paid for
them: across one run's four verification rounds, each round's fixes landed at the site the finding
named and not at the sites restating the same claim — twice in the run report's own findings table.
(They are named rather than counted here for the reason the enumeration rule gives: a count in this
position goes stale the moment an obligation is added to the list — as one was, in the very commit
that rewrote this sentence.)

### When the loop stops

"Re-dispatch until a round finds nothing" is not a terminating rule: a round can always probe one
more mutation, one more boundary, one more restatement. The evidence runs both ways. One observed run
reached **twelve** rounds, eleven of which found a defect in the previous round's
fix, and concluded that *"no findings" is not a state this process reaches*. Another went five, and
its rounds 3–5 produced **zero** findings against the code and every finding against the run's own
report — each round's fixes are new unreviewed prose, so the loop keeps finding defects in its own
corrections long after the artefact under review has stopped improving.

**The loop ends in exactly one of two ways**, and the report says which (§ Report):

- **(i) the verifier answers that nothing remains** that A or B forbids leaving open, on the evidence
  required below; or
- **(ii) the round budget is exhausted** and no operator extends it — the hard terminator, because
  (i) is not guaranteed to be reachable. A reachable operator is asked at that boundary and may grant
  another five rounds; the loop ends here only once the answer is "stop", or once there is nobody to
  ask — the budget rule and its headless carve-out are stated later in this section.

Either way, **A and B govern what may be left open**. Call them **A** and **B** (§ Step 8's merge gate
has its own numbered conditions; these are not those).

**A — nothing false is left, ever.** A finding that some STATEMENT is false — a comment, a docstring,
a bundle doc, a test's own description, a report figure, the PR description — is fixed, wherever it
lives and whether or not it executes. This step's beyond-diff sweep and its ⛔ on invented rationales
exist to produce exactly these findings. **A is not subject to the budget below**: running out of
rounds bounds how often you *verify*, never whether you *fix* what verification already found.

**B — every behavioural finding left open is a characterised survivor.** For a finding about
behaviour under some input — a mutant, an edge case, a shape no test covers — the loop may leave it
open only when the run can state either

> **(a)** a proof that it cannot change what the deliverable does, or
> **(b)** the bound on what it *can* reach, and the promise it stays outside of — that promise named
> in the plan's own terms.

**(a) and (b) reach only a finding about behaviour under some input.** Both are stated about what the
*deliverable* does, so neither is available to a finding that changes **a test's meaning or a
deliverable's verdict**: those reset the loop always. That scoping is load-bearing, not pedantry — a
vacuous test satisfies (a) trivially, since it cannot change what the code does at runtime, and a
vacuous test is precisely the defect that hides a real one. **A finding that changes code behaviour
resets the loop too, absent (a) or (b)** — fix it and re-dispatch. Characterisation is the only thing
that lets one stay open, and being small is not characterisation. Survivors are listed individually;
a bulk mention is not a disclosure. **A finding that is both a false statement and a behavioural
defect is governed by A** — it is fixed, not characterised.

**Exit (i) requires evidence stronger than another read.** A verifier's "nothing remains" rests on
something that could have come back different: a differential run against the merge base, a fuzz
sweep, a mutation test that proves a new guard non-vacuous, an exhaustive enumeration of a function's
return branches — or, where the deliverable is prose, opening every cross-reference onto the section
it names and re-deriving every figure from its source, each of which returns a verdict rather than an
impression. A bundle skill is behavioural prose reviewed as code (§ Step 7), so exit (i) is reachable
for a prose deliverable; what it is not reachable by is another read.
*"Three agents read it and found nothing"* is not that. Where the late rounds'
findings are not merely fewer but **narrower** — about the run's own report and plan documents rather
than the shipped change — say so, as the observation it is.

⛔ **Whether A and B are met is the VERIFIER's call, not the author's.** The dispatch checklist above
puts the question to the round, over its own findings *and* every survivor still open from earlier
rounds. Honour the answer.
The author is the party motivated to stop, and in the twelve-round run **three** of the tests written
to close previously-found gaps were themselves vacuous — they passed against the fixed code *and*
against the defect they named. An author polling their own work for permission to stop will get it.

⛔ **Stopping is a decision the run discloses, never a state it reports.** The verifier supplies the
answer; the run still owns the act of stopping on it, and must not launder the one into the other.
"Verification converged" and "I stopped at round 6, on the verifier's answer, with these survivors
open" are different claims. Writing the first is the same unmeasurable-rendered-as-measured defect
this lane exists to catch, applied to the lane's own process.

**The round budget is FIVE, unless the plan sets another.** It is not the run's to choose,
because the run is the party motivated to stop. It is a default plus a checkpoint: a fixed ceiling with
no way to extend it would stop a run that is still finding real defects in its own fixes.

Exhausting the budget is a **STOP CONDITION**. What happens next depends on whether anyone can be
asked.

**With a reachable operator, ask at the boundary — do not stop, and do not continue, silently.**
Report where the loop stands and put the choice to the operator via `AskUserQuestion`:

- how many rounds have run, and what the last one found;
- whether the findings are getting **narrower** (about the run's own report and plan documents) or are
  merely fewer — the distinction that says whether more rounds would buy anything;
- every survivor still open, with its (a) proof or (b) bound;
- the question itself: **another five rounds, or stop here?**

A granted extension is another five on identical terms — the same boundary question again when it
runs out, the same fallback if the operator has since become unreachable. Record the question, the
answer, and every extension in the report: a conversation event is not a committed artifact, so the
report is its only durable trace.

⛔ **A headless run does NOT ask, and MUST NOT block waiting for an answer.** A cron-fired run, or a
dispatched leaf with no operator to reach, takes the autonomous fallback below the moment the budget
is spent.

This carve-out is what makes the budget safe to enforce at all, and it must not be "simplified" away
by a later editor who reads the ask as unconditional. An unconditional ask turns every unattended run
into one that stalls forever at round five — strictly worse than stopping with survivors disclosed,
because a stalled run delivers nothing and discloses nothing. Escalation is the reachable case's
**obligation** and the headless case's **impossibility**; the headless path always remains a complete,
unblocked outcome.

**The autonomous fallback** — taken when the budget is spent and no operator extends it, whether
because none is reachable or because the operator said stop. The run still **fixes everything A
forbids**, then stops with B's survivors characterised and disclosed per instance. Nothing false ships
because the rounds ran out. `Outcome` keeps its ordinary meaning — a verdict on the **deliverables**
(§ Report), not on the loop — so a run whose deliverables are complete records `completed` and
discloses its survivors, exactly as one that exited on a verifier's "nothing left" would.

The budget, every extension and who granted it, the round that ended the loop, the verifier's last
answer, and every survivor go in the report either way.

⭐ **A stopped loop is not defect-free code, and the report must not blur them.** In one five-round run
the loop was correctly assessed as finished — and an external reviewer then found **two real
code defects** in the same diff, one of them a `Path.cwd()` fallback the run had seen and consciously
left. What either exit licenses is stopping *this loop*; it licenses no claim about the code's
correctness. Where a reviewer is still owed a look (§ Step 7), give it to them: this loop is not a
substitute for review coverage, and a rate-limited reviewer whose window reopens is worth
another attempt precisely because its method differs from the loop that just ended — by whichever
route that reviewer honours (§ Step 7), which for an auto-review reviewer is a push and not a comment.
None of this applies to a reviewer the label governs on a `skip-bot-review` PR, where no attempt
is owed at all — but it applies in full to a reviewer that does **not** honour the label
(`honors_skip_label: false` in its registry doc), which is invited on a labelled PR like any other.
