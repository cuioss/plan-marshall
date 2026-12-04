# Plan Profiles

A **plan-profile** is the epic's chosen strategy for creating plans, distributing deliverables over
them, and handling the leftovers a landing surfaces. An epic points at exactly one profile, and the
orchestrator verbs read that profile's document rather than carrying the rules themselves.

A plan-profile is **not** a work-activity profile. The `implementation`, `module_testing`,
`integration_testing`, `quality` and `documentation` profiles in
[`extension-api/standards/profiles.md`](../../../extension-api/standards/profiles.md) choose the
skill that executes a task; a plan-profile decides how much work becomes a plan and where the rest
goes. The two share a word and nothing else.

## Exit-code convention for every script call

The exit-code contract for every `python3 .plan/execute-script.py` call in this document — of EVERY notation, not only `manage-*` — is stated once in [`tools-script-executor/standards/exit-code-convention.md`](../../../tools-script-executor/standards/exit-code-convention.md); it is not restated here.

## Where the pointer lives

The epic records its profile in the `plan_profile` metadata entry of its header `status.json`,
beside `parallelization_scope`. `init` asks for it once per epic and records the answer; an epic
that has never recorded one carries the default.

```bash
python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator profile list
python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator profile get --slug {slug}
python3 .plan/execute-script.py plan-marshall:plan-orchestrator:orchestrator profile set --slug {slug} --profile {name}
```

`profile list` reports the documents present in this directory. `profile get` reports the epic's
pointer together with the document it resolves to. `profile set` validates the name against the
documents present and writes nothing when the name is unknown.

**A pointer that names a missing or unreadable document is reported as unevaluated, and the epic
falls back to `default` only with that fact stated** (ADR-019). `profile get` carries
`document_state` and `falls_back_to_default` for exactly that report, and `resume-summary` renders
the same fact in START HERE. No consumer silently substitutes the default.

The operator still owns every fix-plan decision and every emit. No profile removes that, and no
profile stages a plan the operator did not word.

## The fixed section skeleton

Every profile document carries exactly these three `##` sections, in this order, each answering one
question. A profile adds prose inside a section; it never adds, renames or reorders a section.

| Section | The question it answers |
|---|---|
| `## Creating plans` | When does work become a plan, and how large may one plan be? |
| `## Distributing deliverables` | How is work laid out across plans — one plan per unit, or folded so one plan carries several? |
| `## Handling leftovers` | What happens to what a landing surfaces and this run will not fix — which severities become a deliverable, and what stays in the landing record? |

## The shipped profiles

| Profile | Strategy |
|---|---|
| [`default`](default.md) | One plan per shippable unit; every follow-up recorded, none staged without the operator's word. The behaviour the orchestrator had before profiles existed. |
| [`consolidating`](consolidating.md) | Only the findings that cannot be left alone become a deliverable; residue is appended to an open staged plan until it holds the cap; closeouts of one workstream are folded. |

## Adding a profile

Write `{name}.md` in this directory with the three sections above and nothing else structural, then
run `profile get --slug {slug}` against an epic pointed at it to confirm it resolves. This
directory is a document set, not an extension point: no bundle contributes a profile and no
`extension-api` contract covers them. A name that ships no document is refused by `profile set`.
