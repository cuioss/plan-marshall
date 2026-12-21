envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:44Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-06, plan-marshall plan directory-leftovers), inbox message directory-leftovers-011, created 2026-12-14T12:09:01Z.

# Agents appended `--plan-id` to `architecture search`, which declares none (2 rejections)

Source: work log of plan directory-leftovers, script-failure cluster `plan-marshall:manage-architecture:architecture`, failure_kind=argparse_rejection:

- 2026-12-13T19:38:51Z, hash 5cc1db (functional-review envelope): `architecture.py --plan-id directory-leftovers search --content --pattern 'WRITE_REFUSED|refused\(|NOT_SUPPORTED|MANAGED_BY_SOURCE'`
- 2026-12-13T19:44:21Z, hash 4e41ea (phase-5-execute loop-back envelope): `architecture.py --plan-id directory-leftovers search --content --pattern 'class .*Attempt|tipBlobIds|mode\(String'`

`architecture search --help` (checked 2026-12-14) declares only `--content`, `--pattern`, `--category`, `--literal`, `--ignore-case`; no `--plan-id`, before or after the verb.

Defect pattern: `--plan-id` appended by rote in the router position, the case the execution-context dispatcher contract warns about ("never append --plan-id by rote"). The pre-verb placement mirrors the `ci` router convention, so agents may be carrying that convention over to scripts that do not have it.

Component: plan-marshall:manage-architecture (callers: functional-review, phase-5-execute); possibly the client-api.md search examples.
