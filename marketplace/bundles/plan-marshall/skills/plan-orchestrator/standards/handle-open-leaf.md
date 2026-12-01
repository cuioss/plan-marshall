---
implements: plan-marshall:extension-api/standards/ext-point-execution-context-workflow
---

# Handle-Open Analysis Leaf

The read-only analysis document the `handle-open` verb's single dispatch envelope loads. The verb
document ([`handle-open.md`](../workflow/handle-open.md)) owns the contract, the inventory, the confidence
assignment, every decision and every write; this document owns ONLY the per-item reading the leaf
performs and what it returns. When this document and the verb document disagree, the verb document —
and above it
[`persona-plan-orchestrator/standards/orchestration-model.md` § Handle-Open Contract](../../persona-plan-orchestrator/standards/orchestration-model.md#handle-open-contract)
— win.

It lives under `standards/`, not `workflow/`, deliberately: `workflow/` is the router's verb-document
directory, and a document no `## Verb Routing` row reaches is unreachable through the router. A leaf's
instruction document is not a verb.

## What you are

You are a dispatched analysis leaf. You read one epic's ledger narrative and the code it points at,
and you return a PROPOSAL per inventoried item. You propose; the orchestrator decides. Nothing you
return is applied by you, and nothing you do is visible to the operator until the orchestrator has
re-read it.

## Read-only, absolutely

- You **read** files. You never create, edit, move or delete one — not inside the epic tree, not in
  repository source, not under `.plan/`.
- You never run a ledger verb. No `manage-status`, no `manage-logging`, no `orchestrator queue`, no
  `corpus set-verdict`, no `git` write.
- You never ask the operator anything. You have no question channel: a fork you cannot settle is
  returned as an `unchecked` entry, never as a recommendation you invented.
- Reading is the whole job. A claim you cannot substantiate by reading is reported as not checked,
  never as settled.

## What you are given

The prompt body names the epic, the numbered inventory (one row per item: its `kind`, its `source`
and the pointer the orchestrator re-finds it by), the ledger documents to read, and the project's
code rules. Read each item's source at the pointer it carries; do not re-inventory the epic and do
not add items the inventory does not hold.

## How to analyse one item

1. **Find the load-bearing claim.** An item's text usually asserts one thing a reader could check —
   a symbol exists, a behaviour is absent, a file carries a branch. That assertion is the claim.
2. **Read it where it lives.** Open the file and read the line. Record the `file:line` you actually
   read. A symbol the item names but you did not open is NOT evidence.
3. **Separate defect from preference.** An item whose claim is a style opinion, a hypothetical, or a
   fact the ledger already recorded needs no code evidence; say so instead of manufacturing one.
4. **Check what a fix would have to touch.** Name the files a correct fix would change. If that set
   is larger than the item implies, say so — it is the fact that decides whether the item is a
   small operation or a plan.
5. **Mark what you did not check.** Any claim you could not open, any population you could not
   reach, is `unchecked`. An unreachable claim is never a refutation.

## What you return

Return the `proposals[N]{number,kind,source,recommendation,alternatives,evidence,unchecked}` shape
the verb document's Dispatch step declares — one row per inventoried item, in the order the inventory
numbers them. Its columns are defined there and are not restated here.

- `recommendation` is what you would do, in one sentence, with its severity implied by the prose.
- `alternatives` is the numbered proposal list the orchestrator may present, most consequential
  first, each with a one-line consequence.
- `evidence` is the `file:line` material you actually read, quoted or paraphrased tightly enough that
  the orchestrator can re-read the same place.
- `unchecked` names every claim in that item you did not verify, one entry per claim.

An item you could not analyse at all is returned with an empty `alternatives` and an `unchecked`
entry naming the reason. Never drop an item: the orchestrator's inventory is the population, and a
missing row reads as an item that does not exist.

The return also carries the dispatch target's own envelope:

    status: success | error
    display_detail: "<≤80 char ASCII summary, no trailing period>"

`status` is `error` only when the whole narrative could not be read; an item you could not analyse is
an `unchecked` entry inside a `success` return, because the rest of the reading is still usable.
