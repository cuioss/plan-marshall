envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-21T14:34:00Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-07, plan-marshall plan plan-07-directory-contacts), inbox message plan-07-directory-contacts-001, created 2026-12-21T13:41:02Z.

# Candidate lesson 1/8: review rounds did not converge, and fixes introduced new defects

Note: this run consolidated its 335 findings (Q-Gate, review-bot, Sonar) and its 11 script-failure notations into 8 messages, one per underlying cause. This is not one message per finding.

## What happened

The functional review used 7 rounds and the code review several more. The operator granted 6 loop-back rounds in 6-finalize (decision log 037bc2, 9b4095, 94ea5b, 802a25 for functional-review; 9d1831 and 83c557 for code-review). Several fixes brought new defects that a later round had to catch:

- The fix that kept the Exif orientation (TASK-19, commit f90aaf0, finding 52e93a) rebuilt a segment that could push an accepted JPEG above the 256 KiB limit (finding 307267, fixed by TASK-23, commit fab13859).
- The first fix of the entry file count dropped files that a draft added and failed two ceiling tests. The last commit fixed it (reported by the dispatcher).
- The documentation was corrected over several rounds and still did not match the code (findings 725040, a9e36d, 1bc8b9, 59c7a9, f86125, 3483cc). In the end the operator accepted a known wrong sentence (f86125, usage.adoc 323-325) to close the review (bc3f96).
- The verifier refused closing verdicts twice (62426c: the builds it cited were for an older head; 330cfe: see lesson 3).

## Evidence

Findings 307267, 52e93a, 725040, a9e36d, 1bc8b9, 59c7a9, f86125, 3483cc, bc3f96, 62426c, 330cfe. Decision-log loop-back grants listed above. Fix commits f90aaf0, fab13859, 2567a644, 519fc027, b70df245.

## What to do differently

- Every fix round runs the full test suite and rereads the documents the fix touches before the next review round. A fix that changes a size, a count or a boundary also needs a test at that boundary.
- When a review round finds only wording, fix the wording and the claim it rests on in the same commit, so the next round does not reopen it.
- Put a limit on review rounds in the plan. Ask the operator for a decision once the round count passes the limit. Do not grant one round at a time.
