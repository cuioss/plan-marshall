envelope_version=1
sender_type=orchestrator
sender_id=pm-mcp-core-m2-m4-v2
epic=live-blockers
kind=finding
created=2026-12-04T07:23:15Z

# `plan-orchestrator` stages one plan per landing finding, so the queue of closeout plans never shrinks — the epic `pm-mcp-core-m2-m4-v2` had to add a severity rule, a fold and a slot-count rule by hand

Severity: **high** (it costs a full lane run and its code reviews per plan, and it is not specific to one epic). Bundle: `plan-marshall`, skill `plan-orchestrator`. Kind: missing capability plus a default that works against the operator's goal; the epic works around it with its own standing rule (R22, revision r8, 2026-12-03).
Source: the orchestrator session of the epic `pm-mcp-core-m2-m4-v2` in `pm-mcp-core` (executor 0.1.2235), sixty-fourth run, 2026-12-03 to 2026-12-04. Checked against the installed plugin cache 0.1.2217 (`plan-orchestrator` `workflow/analyze.md`, `workflow/cleanup.md`, `workflow/orchestrate.md`) and the epic's own ledger.

## What happened

The operator asked why the list of staged plans kept growing and set the goal "plans are not to be too small; the limit is the number of code reviews". Counting the epic: **47 of 176 shipped plans were closeouts**, and every analyzed landing staged its own follow-up plan, whatever it found. Closeouts of closeouts recurred (the landing of a closeout produced a closeout). Typical staged plans held two or three deliverables, most of them minors or the lane's own misstatements about its landing, yet each costs one full lane run, a build queue of about 1000 s per build and the review-bot quota, exactly as a large plan does. On the operator's word the epic folded **fourteen staged closeouts into five plans of eight to eleven deliverables** and then changed the practice (below).

## What the epic had to add as its own rules

1. **Severity decides what becomes a deliverable.** Only a blocker, a major, a false claim (a statement of a document, Javadoc or landing that the merge refutes) and a test that cannot fail become a deliverable. Minors and infos stay in the landing record (`landings/PLAN-NN.md`) with file and line.
2. **A lane's misstatement is stated once, in the landing record** and is never a deliverable.
3. **Residue is appended to an open staged plan** of the same workstream or surface until it holds about 8 to 12 deliverables; a new plan is staged only when none fits. A running plan cannot be appended to. The scope-bloat guard's soft cap of about six deliverables is exceeded on purpose, with a recorded rationale; no split on the count alone.
4. **No closeout of a closeout whose landing has only minors.**
5. **Fold what is staged:** staged closeouts of one workstream with shared surfaces are merged into one plan; the binding Re-Ground Records and Carried Items sections are kept as labelled parts; the originals are `superseded` and archived. The epic did this with a roughly 200-line throwaway script (`merge_specs2.py`), which had to learn each spec's variants ("Done when" with and without a colon, extra sections, differing First Instruction wording).
6. **Count the free slots only after asking the operator which emitted plans are running.** With `auto_emit=false` the ledger knows only what the operator said; an emitted and started plan still reads `staged`, and the orchestrator over-counted the free slots once (re-emitted two running plans).

Two smaller gaps seen in the same run:

7. **The emit gate does not read a spec's own "Depends on / do not emit before" text.** It admitted PLAN-V2-148 although its spec says not to emit before 146 and 147 have landed, and the same for 203 (needs 125). The orchestrator found both only by reading each spec's Dependencies section.
8. **The overlap prompt counts a file a plan merely appends to** the same as a file it rewrites; appending a deliverable to a staged plan (point 3) changes the plan's file set and with it the prompt, so a plan can go from admissible to prompt-required by receiving residue (PLAN-V2-258 went from one to two shared files with a running plan).

## What is asked

1. `workflow/analyze.md`, the step that stages leftovers: make the severity threshold of points 1 to 4 the default and say so; add a section "Minors kept here (no deliverable)" to `templates/landing-analysis.md`; when a landing has no blocker, major, false claim or test that cannot fail, stage nothing and say so in the reconciliation actions.
2. A verb to append a deliverable to a staged spec (for instance `plans append-deliverable --plan-id PLAN-NN --deliverable-file …`) that renumbers, extends the Done-when and Expected Surface, and reports the plan's new deliverable count and shared-file count; and a `deliverable_count` column in `corpus enumerate`, so the orchestrator can see which staged plan still has room (8 to 12).
3. A fold verb in `cleanup` (phase "distribution" already fits): group staged plans of one workstream by shared surfaces from `corpus cross-check`, propose the folds, and on the operator's word merge them with the binding sections kept, the originals `superseded` and archived, and the corpus reconciled both ways afterwards. Cleanup should propose a fold whenever two staged plans are closeouts of the same workstream.
4. `workflow/orchestrate.md` (`next`): when `auto_emit=false` and an emit is outstanding (a plan emitted and not yet recorded `running` or `shipped`), do not count slots from the ledger alone; either introduce an `emitted` status between `staged` and `running` that the emit verb sets, or have `next` ask for the running set first.
5. A machine-readable `depends_on: [PLAN-NN, …]` field in the plan spec header that the emit gate honours (a dependency not yet `shipped` blocks the emit and names the dependency), and an overlap computation that distinguishes a file a plan only appends to from one it rewrites.
6. State in `ref-workflow-architecture` or the `persona-plan-orchestrator` standard that the limit on plan size is code reviews and lane runs, not deliverable count, and that the scope-bloat guard is advisory with a recorded rationale.

## Not asked

No change to the lane or to who decides: the operator still owns every fix-plan decision and every emit. The epic keeps R22 in its `standing-rules.md` until the verbs above carry it; when they do, R22 is dropped there with a new revision (the same arrangement as R21, filed as `pm-mcp-core-m2-m4-v2-001`).
