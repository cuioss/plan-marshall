envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-07T13:58:27Z
revision=1
amended=2026-12-07T14:04:29Z

# Candidate lesson: branch-cleanup forwards `finished_review_bots` verbatim, but the producer emits pairs and the flag takes bare tokens (`malformed_bot_flag`)

Source: TokenSheriff plan `renumber-client-requirements` (client-framework-aspects PLAN-14, PR #975), phase 6 `default:branch-cleanup` pre-merge review barrier, 2026-12-07T13:11:35Z, plan-marshall 0.1.2253. Carried in as that plan's candidate lesson `renumber-client-requirements-005`. Re-checked against plan-marshall main `562488f29`.

Observation: `automatic-review:review_completeness` exited 1 with `error: malformed_bot_flag` ("--finished-review-bots expects bare bot_kind tokens but received the pair-shaped token 'coderabbit:review_body'"). The barrier reported clean 15 seconds later, so a corrected call followed. The script's refusal was right; the caller's input was wrong.

Root cause (producer/consumer mismatch, not an agent slip):
- `workflow-integration-github/scripts/github_pr.py` (around line 2952) emits `finished_review_bots` as `{bot_kind, evidence_kind}` rows, the same shape as `participated_bots`.
- `phase-6-finalize/standards/branch-cleanup.md` (line 1032 retains it from `fetch_findings`; line 1061 passes `--finished-review-bots "{finished_review_bots}"`) and its line 1077 classify `--finished-review-bots` as a BARE-form flag, and then state "Each retained set above is already rendered in its flag's form by the producer, so it forwards verbatim". For this set that is false: the natural rendering of the producer's rows is `bot_kind:evidence_kind`, which the parser rejects.
- `automatic-review/SKILL.md` (lines 278 and 1448) has the same interpolation.

Corrective rule: when a producer field and a consumer flag disagree in shape, the doc must name the projection (`finished_review_bots[].bot_kind`), never "forwards verbatim". Fix it at the call sites: state the `finished_review_bots[].bot_kind` projection in `branch-cleanup.md` and `automatic-review/SKILL.md`. Do NOT change the producer to bare tokens: `pre_merge_gate._check_participation` and other row consumers project `bot_kind` from the row objects, so a producer-side change would break that contract unless every row consumer and its tests migrate with it. Add a parity test that renders every retained `fetch_findings` set through the documented interpolation and parses it with `review_completeness`'s `_parse_bot_observations`.

Transferability: every "forwards verbatim" claim between a script's return and another script's flag.

---
Routed by the client-framework-aspects orchestrator (TokenSheriff), 2026-12-07.
