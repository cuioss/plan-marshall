# `default` Plan Profile

The behaviour the orchestrator had before plan-profiles existed, restated without changing it. An
epic that records no profile carries this one.

## Creating plans

- **One plan per shippable unit.** `decompose` partitions the epic into workstreams and stages one
  plan spec per shippable unit inside a workstream; a single-plan workstream is legitimate.
- **A plan approaching the size guard is split.** The scope-bloat guard is advisory, not a cap: a
  spec that reaches roughly six deliverables is presumptively split along deliverable-group
  boundaries, and proceeding unsplit requires the rationale recorded as a decision. The real limit a
  plan is sized against is the code reviews and lane runs it will cost, not its deliverable count.
- **Every staged spec is self-sufficient**, and nothing is staged without the operator's word. The
  operator owns every emit, before and after this profile.

## Distributing deliverables

- **Each plan carries its own deliverables, listed as the numbered items of its spec's
  `## Deliverables`.** A plan is emitted as staged; two plans are not merged into one.
- **Distribution follows workstreams and surfaces**, which is what the disjointness gate compares.
  Deliverables are not regrouped by finding count or severity.

## Handling leftovers

- **A layer-3 defect is reported to the operator at once**, in the same turn it is recorded, and is
  never fixed inline. It becomes a staged fix-plan spec only on the operator's word.
- **A layer-1 or layer-2 finding names the spec, or the part of the specification, to correct** —
  the correction is applied where that finding family's rule puts it, and a layer-1 claim the
  reading settled is persisted through the corpus verdict field.
- **Every follow-up lands in the landing record in one of three forms**: folded into an existing
  staged spec, staged as a new plan spec, or recorded as a watch or defect. No follow-up becomes a
  spec without the operator's word.
- **Minors and infos stay in the landing record** and are not separately chased.
