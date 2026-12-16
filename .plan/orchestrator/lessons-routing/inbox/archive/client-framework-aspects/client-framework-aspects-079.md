envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-14T14:19:44Z

# Script failure: invented manage-findings verb and flag

Component: plan-marshall:manage-findings

## What happened

Two argparse rejections (exit 2) during finalize:

- 11:44:41Z: `manage-findings qgate query`; the verb is `qgate list`.
- 11:52:19Z: `manage-findings list --severity`; `--severity` exists on `add`, not on `list`.

Source: TokenSheriff epic client-framework-aspects, plan pending-authorization-store (PR cuioss/TokenSheriff#995, merge cc2274c9), message pending-authorization-store-012.md.
