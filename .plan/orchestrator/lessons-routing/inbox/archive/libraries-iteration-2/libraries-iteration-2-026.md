envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:24Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-22, plan-marshall plan plan-22-domain-terms), inbox message plan-22-domain-terms-008, created 2026-12-11T08:29:52Z.

## The quality-gate canonical resolves to plain `verify`, not `verify -Ppre-commit`

`CLAUDE.md` names `verify -Ppre-commit` as this project's quality gate. The architecture-resolved
`quality-gate` canonical runs plain `verify`. Q-Gate finding 649a06 (3-outline) caught the
mismatch on deliverable 3 and was closed by relabelling the command `--canonical verify`; the
phase-4 hand-back noted that no task runs `verify -Ppre-commit` at all.

The request's standing constraint ("`verify -Ppre-commit` rewrites no file outside the footprint,
or the plan reports each one") therefore has no evidence in the plan records: no phase ran the
profile that applies license headers and the OpenRewrite recipes.

Candidates:

- Align the project's `quality-gate` canonical with `CLAUDE.md` (or the other way round), so the
  label and the arguments agree everywhere.
- A plan whose spec names a profile in a standing constraint should verify that the profile ran.
