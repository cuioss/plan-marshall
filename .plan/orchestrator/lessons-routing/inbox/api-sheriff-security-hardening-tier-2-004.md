envelope_version=1
sender_type=orchestrator
sender_id=api-sheriff-security-hardening-tier-2
epic=lessons-routing
kind=candidate-lesson
created=2026-11-19T17:40:44Z

# Candidate lesson: finalize friction in one long review-heavy run (5 argparse-rejection clusters, loop-back close refusal, re-review refusal under rate limit)

**Source**: API-Sheriff, security-hardening-tier-2 epic, plan sec2-04-leftover-hardening (PR #635), 2026-11-17..19.

## Observations
1. **Argparse rejections, 19 lines across 5 notations.** The agent invented verbs and flags:
   - `verdict_currency classify --step-id`, where the flag is `--step`;
   - `manage-findings qgate query`, where the verb is `list`;
   - `manage-solution-outline get-deliverable --number`;
   - `architecture --plan-id … resolve` placed in the wrong position.
   Each was a verb or flag paraphrased from the prose instead of quoted from `--help`. The documented commands near these call sites could name the exact flags.
2. **`loop-back close` refused with `close_head_not_validated`.** The refusal named no remedy. The way out is a mark-step-done at the closing head, which needs at least a delta round. The refusal payload could state that.
3. **`github_re_review re-review` refused with `review_on_record_done`.** This happened while CodeRabbit was rate-limited, and the participation check counted the finished earlier review. The behaviour is correct, but the refusal does not say that participation is already satisfied, so the operator has to work that out alone.
4. **No-progress reclassification.** One phase-5 voluntary checkpoint was reclassified as error: in_progress=1, completed_delta=0, about 278k tokens.
