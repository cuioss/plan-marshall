envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-11-30T16:54:16Z

# Candidate lesson: a finalize-step-simplify re-fire edit was reverted by the review-commitment reconciliation

Component: `plan-marshall:phase-6-finalize` (finalize-step-simplify and the review-commitment reconciliation).
Source: libraries-initial-implementation, plan-28-identity-seams-014 (orchestrator-reported; finalize-step-simplify ran at 10:15:42Z and again at 10:58:41Z after the TASK-8/TASK-9 loop-back).

## What happened

On the second firing of finalize-step-simplify, after the review-fix loop-back, simplify made an edit that the review-commitment reconciliation then reverted. Two finalize mechanisms acted on the same code in opposite directions: simplify changed code a review response had already committed to, and the reconciliation restored the committed state. Net effect zero, at the cost of an edit and a revert. The plan logs do not record which file was edited.

## Candidate rule

On a re-fire after a review loop-back, simplify should treat the lines a review response committed to (the fix commits of resolved pr-comment and sonar findings) as fixed and leave them alone, or the reconciliation should run before simplify and hand it the protected set. The two steps need a shared notion of committed lines.
