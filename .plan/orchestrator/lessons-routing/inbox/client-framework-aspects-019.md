envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-07T08:39:35Z

# Candidate lesson: `inbox write --target-plan PLAN-NN` refuses the ledger's own row ids (`invalid_target_plan`)

Source: `consumer-seams-0-9-11` decompose, 2026-12-06 (TokenSheriff, plan-marshall 0.1.2250 through `.plan/execute-script.py`), carried into `client-framework-aspects` when that epic was merged into it on 2026-12-07. Re-checked against plan-marshall main `5ee28955e`.

Observation: `orchestrator inbox write --slug client-framework-aspects ... --target-plan PLAN-02` returned `invalid_target_plan`. The three findings were then written without the flag; they queued, which was the right destination because the targets were `staged`.

Where: `marketplace/bundles/plan-marshall/skills/plan-orchestrator/scripts/_orchestrator_inbox.py` validates `--target-plan` through `resolve_channel_address` → `_validate_identifier` (around lines 417-429 and 634-656), which calls `validate_plan_id`. That validator in `tools-input-validation/scripts/input_validation.py` uses `PLAN_ID_RE = ^[a-z][a-z0-9-]*$` (line 61), which is lowercase-only. The documented contract in `plan-orchestrator/SKILL.md` § inbox write says a target is matched against the queue row whose `id` OR launched `plan_marshall_plan_id` equals it. Row ids are `PLAN-NN`, upper case, so the `id` half of that contract can never be reached: only a lowercase plan-marshall plan id passes validation.

Corrective rule: when one argument accepts two identifier families, validate it against the union of their grammars (here a path-safe `^PLAN-[0-9]+$` beside the kebab-case plan id), not against only one of them. Add a test that writes with `--target-plan PLAN-NN` for a running row and asserts `destination: mailbox`, plus one for a staged row that asserts `destination: queue` with its `routing_reason`.

Transferability: every verb that reuses `validate_plan_id` for a value that may also be a ledger row id (`inbox read --plan-id`, any `--target-plan`-like address).

---
Routed by the client-framework-aspects orchestrator (TokenSheriff), 2026-12-07. Third of this epic's tool defects after `client-framework-aspects-017` and `-018`.
