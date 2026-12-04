envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-12-01T09:41:59Z

# Candidate lesson (improvement): outline claims of absence and survey lists need a content search over the whole population, and a survey that promotes files must update the declared footprint

Components: `plan-marshall:phase-3-outline`, `plan-marshall:phase-5-execute`.
Source: libraries-initial-implementation, plan-24-git-core-hardening-017 (Q-Gate findings fe1e6f, 9c9b97) and -021 (plan retrospective: artifact-consistency, manifest-decisions rule M6).

## What happened

- The overview claimed no git-core test applied `HermeticGitConfigurationExtension`; a content search showed `RedirectEndToEndTest` already did. The criterion "every class that reads the host configuration carries the annotation" implied 36 test classes while the survey and mutate lists covered 17.
- Deliverable 6 then listed 32 test classes under `Files to survey:` with read intent and 4 under `Files expected to mutate:`; the survey annotated 14 more (19 in total) and the task reported "no divergence to report" because it compared the annotated set with the specification, not with the plan's declared footprint. In the other direction, two deliverables declared two files as unconditional `write-replace` that were conditional edits and stayed unchanged. The retrospective found 2 declared-but-unrealized and 15 realized-but-undeclared paths (recall 91%).

## Candidate rule

An outline claim of absence and a criterion of the form "every class that ..." both need a content search over the whole population, done before the outline is written, with the result in the outline; derive the survey list from the module's file inventory (`architecture files --module`), not by hand. When a survey task moves a file from the survey list to the mutate list, it updates the declared footprint in the same task and reports the promoted paths. Declare a conditional edit with the survey pair (`Files to survey:` plus a change-per-file condition), never as `write-replace` under `Affected files:`.
