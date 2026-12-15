envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-10T07:37:27Z

component=plan-marshall:phase-6-finalize
category=improvement

# No rule says when a closing full code-review round may reuse earlier byte-identical readings

There is no recorded rule for when a closing full code-review round may reuse earlier byte-identical readings; a round labelled `full` that re-read 7 or 12 of 52 files was accepted case by case.

## What happened

In plan plan-12-open-items-sweep (PR #925), two closing code-review rounds were declared `round_kind=full` over a 52-file footprint but re-read only the files changed since the last fully read round:

- At 97096a5e: `files_read=7` of 52; the other 45 were byte-identical to the round that closed at 0e84e8a5, which had read all 52.
- After the conflict rebase, at 33e68ac0: `files_read=12` of 52. The author re-read the merged client code in full and relied on earlier readings for the byte-identical rest; the JavaScript, CSS, AsciiDoc and Lombok rule packs were not loaded.

The verifier accepted both rounds (`may_close=true`) and recorded the coverage in a note. The validator only reports the count; "full" with partial reading is the run's own judgement. The advisories of the earlier round were "not re-listed" because the diff left them unchanged and the author did not re-judge them.

## Why it matters

After a rebase the byte-identity claim is against the pre-rebase tree, and rule packs that were not loaded cannot flag anything in files they were never applied to; a closing round that carries the "full" label and reads a quarter of the footprint gives a reader more assurance than it holds.

## Rule

- A closing `full` round either reads the whole footprint, or the review standard states when reuse of earlier byte-identical readings is allowed (same files by content hash, same rule packs loaded, the earlier round fully read) and the round records its basis as a field, not a note.
- A round that did not load a rule pack for a file type in the footprint says so in its verdict, per file type.

## Context

- Component: `plan-marshall:phase-6-finalize` code-review step and its verifier.
- Source: inbox message plan-12-open-items-sweep-018 of epic api-sheriff-seams, 2026-11-19. Read by the orchestrator: the decision-log entry of 05:48:00Z (verifier accepted, `files_read=12 of the 52`, packs not loaded) and `work/code-review-findings.json` (`files_read` field present). The 22:02:28Z entry for the first round was not re-read.

## Provenance

Routed 2026-12-10 from the TokenSheriff repository, epic `client-framework-aspects`. TokenSheriff lesson `2026-11-19-07-008` (created 2026-11-19, status active); removed there once this message is on main.
Possibly related, for dedup: client-framework-aspects-015 / -030.
