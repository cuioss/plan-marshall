envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=finding
created=2026-12-10T07:37:33Z

# Finding: plugin registry pins and executor version disagree, and a consumer repository cannot repin

`orchestrator cleanup restart-check` in TokenSheriff (2026-12-10) answers `registry_parity: not_ready`: the registry pins
0.1.2184 / 0.1.2266 against executor 0.1.2253. The remedy it names (`marketplace/targets/claude/registry_pin.py --apply`)
exists only in the plan-marshall repository, so a consumer repository stays `not_ready` with no action of its own.
Sessions also loaded skills from 0.1.2266 while the executor profile resolver read from 0.1.2253.

## Provenance

Routed 2026-12-10 from the TokenSheriff repository, epic `client-framework-aspects`.
