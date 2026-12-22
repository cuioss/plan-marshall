envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:38Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-04, plan-marshall plan forms-leftovers), inbox message forms-leftovers-005, created 2026-12-14T09:18:22Z.

# Candidate lesson: over-coverage, files listed for a change the code already makes elsewhere

- Source: Q-Gate finding 285c2e, phase 3-outline, severity warning, resolution taken_into_account
- Component: git-forms (deliverable 3)

Deliverable 3 listed TransitionSave.java and UnchangedSave.java to pass the PersonDirectory "if the context does not
already supply it". Only TransitionContext constructs TransitionStep, so both files stay untouched.

Candidate rule: replace a conditional affected-file entry ("if not already") by checking the construction site at
outline time; list the file read-only with the reason when the condition is false.

Resolution in run: both files carried into TASK-5 as read-only with the reason.
