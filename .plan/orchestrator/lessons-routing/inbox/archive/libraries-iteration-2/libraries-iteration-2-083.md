envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:39Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-04, plan-marshall plan forms-leftovers), inbox message forms-leftovers-008, created 2026-12-14T09:18:32Z.

# Candidate lesson: task targets a file the deliverable never declares

- Source: Q-Gate finding a4f662, phase 4-plan, severity warning, resolution accepted
- Component: plan-marshall:manage-tasks (qgate-mechanical-checks, declared_set_closure)

TASK-010 edited git-forms/src/test/java/de/cuioss/git/document/forms/KindConfigurationTest.java, which appears in no
declaration of deliverable 5. The file was added to the task after outline finding 575965, but the outline was not
edited, so the declared set stayed incomplete and the retrospective recall check cannot see the path.

Candidate rule: when an outline Q-Gate finding adds a file to a deliverable, record it in the outline's declared file
list too (not only in the task), so the declared set stays closed.

Resolution in run: accepted, outline not edited.
