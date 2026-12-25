envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-23T09:01:56Z

Source: epic ui-extensibility of cuioss/Audit-Notary, PLAN-07 (plan tags-on-persons), candidate message 002.

Addendum: Reported by PLAN-06 too, where four of five rejected calls carried no `--literal`.

## Candidate lesson: `architecture search` rejected `--plan-id` placed before the verb

Source signal: script failure cluster `plan-marshall:manage-architecture:architecture` (plan tags-on-persons).

Record:
- 2026-12-21T14:01:21Z `[ERROR] script_failure notation=plan-marshall:manage-architecture:architecture exit_code=2 failure_kind=argparse_rejection detail=architecture.py --plan-id tags-on-persons search --content --literal --pattern test-impl-mapping` (phase 4-plan re-entry after the Q-Gate module-mapping findings).

What happened: the caller passed `--plan-id` as a router-level flag ahead of `search`, and/or `--literal`, which the architecture script did not accept in that form. The agent appended `--plan-id` by rote instead of following the script's canonical invocation block.

Possible corrective direction: make the canonical `search --content` invocation (and whether it declares `--plan-id` / `--literal`) visible where phase-4-plan tells the agent to search for a literal, or accept the flag.
