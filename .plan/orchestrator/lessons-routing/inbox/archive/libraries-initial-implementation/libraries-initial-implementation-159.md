envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-12-01T09:42:00Z

# Candidate lesson (improvement): copy a verification command from `architecture resolve` verbatim, label and arguments together

Component: `plan-marshall:phase-3-outline`.
Source: libraries-initial-implementation, plan-24-git-core-hardening-018 (Q-Gate finding 734c90).

## What happened

A deliverable's verification ran `maven run --command-args "verify" --canonical quality-gate`. The architecture-resolved quality-gate executable is `--command-args "verify -pl git-core -am" --canonical quality-gate`, and the project's CLAUDE.md names `verify -Ppre-commit` as the quality gate and `verify` as the full verify: three meanings of "quality gate" in one repository. The run-path truth guards read the `--canonical` label, so the arguments and the label must name the same canonical command.

## Candidate rule

Copy verification commands from `architecture resolve` output verbatim, label and arguments together; never pair a hand-written argument string with a canonical label.
