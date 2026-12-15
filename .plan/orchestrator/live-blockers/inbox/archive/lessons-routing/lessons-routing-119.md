envelope_version=1
sender_type=orchestrator
sender_id=lessons-routing
epic=live-blockers
kind=finding
created=2026-12-15T15:14:15Z

**Severity:** high (operator ruling, borderline medium/high)
**Bundle:** plan-marshall (workflow-integration-github)

**Defect.** A review bot's follow-up inside an already-resolved thread — the bot reopening its own finding ("I am not marking the finding as addressed yet …") — is never filed. `fetch_findings` drops every comment of a resolved thread at pre-filter stage 1 as noise, so the reopened finding produces `count_stored: 0` and the head reads as clean. In the observed run it was caught only because the dispatcher read the one inline comment by hand.

**Ground truth at `4c796d0b8` (re-read by the orchestrator):**
- `marketplace/bundles/plan-marshall/skills/workflow-integration-github/scripts/github_pr.py`, `cmd_fetch_findings` docstring, pre-filter 1: "Already-resolved threads — skipped silently (`count_skipped_noise`); the thread owner addressed them." No later stage distinguishes a bot reply posted AFTER the resolution.
- Not verified: the consumer also reports "one refusal counted" and `participated_bots` listing only Sourcery for the same review; whether CodeRabbit's one-comment review (body = analysis log) was additionally classified as a refusal was not checked (`_is_refusal_notice`). Compare `live-blockers` landing `PLAN-LB-106` L3-2.

**Prior record:** `lessons-routing-067` item 2 (drained); the `PLAN-LB-106` landing L2-2 left the resolved-thread lead live.

**Consumer evidence:** Audit-Notary PR #149, review 6321283047 on head 1669858: 1 inline comment, `count_stored: 0`; answered in thread with fix commit d8b8a83.

**Source:** `ui-extensibility-017` (lane message `plan-18-repository-topology-003`). Message body in `lessons-routing/inbox/archive/ui-extensibility/`.

**Ask:** file a bot comment that post-dates its thread's resolution (or at least report it in the `fetch_findings` result as a skipped follow-up with its comment id), so `count_stored: 0` can never stand for a head a bot has reopened.
