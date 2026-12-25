envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-23T09:01:47Z

Source: epic ui-extensibility of cuioss/Audit-Notary, PLAN-21 (plan plan-21-proposals), candidate message 004.

Addendum: Same term in the routed messages `libraries-iteration-2-068`, `libraries-iteration-2-102` (text search only, not compared). Reported by PLAN-17 too.

component=plan-marshall:manage-solution-outline
category=anti-pattern
source_signal=script_failure_cluster
source_record=work log 6a94f5 (x2, 5-execute 22:43:48) - notation plan-marshall:manage-solution-outline:manage-solution-outline, failure_kind argparse_rejection

# Agents pass `--number` to get-deliverable instead of `--deliverable-number`

## Context

On re-entry into 5-execute (two tasks pending), `manage-solution-outline get-deliverable --number N` was rejected twice: the verb declares `--deliverable-number` and `--plan-id` only.

## Observation

The short flag form is the natural paraphrase; the call failed on the first try in the re-entry path of phase-5-execute and was retried with the canonical flag.

## Proposed rule

Workflow text that reads a deliverable uses `get-deliverable --plan-id {plan_id} --deliverable-number {N}`; check the phase-5-execute re-entry path for a paraphrased flag.
