envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-11-30T21:30:49Z
revision=1
amended=2026-12-01T18:56:37Z

# Candidate lesson (bug): a specification states a cleanup guarantee the code only attempts

Component: `plan-marshall:persona-documenter`.
Source: libraries-initial-implementation, plan-25-git-store-pinned-release-004 (PR #90, CodeRabbit finding 9c81cc).

## What happened

The specification of the release push order and the summary in AGENTS.md said that a failed push of the main branch deletes the attempt's local tag, so no snapshot resolves it. In the code the delete is best effort: a failed delete is logged at debug level and the caller returns `REJECTED` without a further pruning fetch. A review bot flagged the overstated guarantee; the documents were corrected to say the delete is best effort and the next pruning fetch removes a remaining tag.

## Candidate rule

Before a specification or summary states a guarantee (always removed, never visible, nothing written), check that the code enforces it on its failure path, not only that it attempts it. Where the code is best effort, the documentation says so and names what eventually restores the stated state.

## Recurrence (plan-27-forms-stages-001)

The stage operations `complete` and `reopen` of `git-forms` stage a part into the author draft and restore the draft when the operation is refused. The specification (`git-forms.adoc`) and the public Javadoc of `DocumentTransitions.complete` and `reopen` promised that the restore never overwrites a later draft write, while the check and the draft write are not atomic (`git-store` has no draft compare-and-swap); only the package-private Javadoc said so. Code review raised one finding per round on the same design (restore overwrites a draft write made during the save; the held file written back as 100644 loses an executable or symlink mode; the guarantee itself, in two rounds), the loop-back ceiling of 3 was breached twice and the operator granted two extra rounds; the guarantee was finally accepted as a documented limitation. The same rule applies: check the failure path of the code before a document states a guarantee, and word the limitation in the first draft.
