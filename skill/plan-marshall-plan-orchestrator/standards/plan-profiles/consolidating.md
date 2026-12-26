# `consolidating` Plan Profile

Few plans, each carrying several deliverables. This profile decides that a finding is worth a plan
only when it cannot be left alone, and that residue joins the plan already open for its workstream
or surface instead of opening another one. The operator still owns every fix-plan decision and every
emit. Change the number in the section below, and the orchestrator applies that cap.

## Creating plans

- **Residue is appended to an open staged plan of the same workstream or surface** until that plan
  holds the configured cap of deliverables, and **a new plan is staged only when no open staged
  plan fits**. "Open" means staged and not yet emitted. The append goes through
  `orchestrator corpus append-deliverable`, which numbers the item from the spec's own deliverable
  count; a plan with no spec in this epic is not a destination.
- **The cap is six deliverables**, the same number the scope-bloat guard uses as its advisory soft
  cap. This profile is allowed to exceed it with the rationale recorded as a decision, and it never
  splits on count alone. Change the number here if the epic needs a different one; the orchestrator
  reads the cap from this document.
- **What counts as residue is the severity rule below.** A minor or an info is not residue, so it
  never justifies opening or extending a plan.

## Distributing deliverables

- **Staged closeouts of one workstream with shared surfaces are folded** before either is emitted:
  keep every binding section of both specs, mark the originals `superseded`, and archive them
  through `orchestrator archive-plan`. The fold is proposed by `cleanup`'s distribution pass and
  applied only on the operator's word — no fold is applied silently.
- **Distribution is by workstream and surface, not by finding count.** Two findings in one module
  belong together even when they arrived from different landings; two findings in different
  surfaces do not, however alike they look.
- **A closeout whose landing carried only minors is not a closeout at all** — see below. There is
  nothing to distribute, so no plan is staged and no fold is proposed.

## Handling leftovers

- **Only a blocker, a major, a false claim, or a test that cannot fail becomes a deliverable.**
  Everything else is recorded, not planned.
- **Minors and infos stay in the landing record with their file and line.** The landing record is
  where a later reader finds them; they are not promoted into a deliverable and not appended to an
  open plan.
- **A lane's misstatement is stated once in the landing record** and is not chased with a corrective
  plan of its own.
- **No closeout of a closeout whose landing has only minors.** When a landing's findings are all
  minors and infos, the landing record closes them; staging a follow-up plan to close a plan that
  only carried minors is the pattern this profile exists to stop.
