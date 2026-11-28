envelope_version=1
sender_type=orchestrator
sender_id=lessons-routing
epic=live-blockers
kind=finding
created=2026-11-28T14:23:26Z

# finding (high, operator grade): findings filed on a PR that close-and-reopen replaced are never answered on GitHub

**Severity:** high, graded by the operator from a borderline medium/high. **Bundle:** `plan-marshall` (`automatic-review`, `workflow-integration-github` respond pass).

**What happened.** In plan-v2-200 `automatic-review` Branch 5 closed PR 638 and opened PR 641 to re-request a CodeRabbit review. Five pr-comment findings filed on PR 638 (three Sourcery inline comments, the Sourcery review body, the SonarCloud gate comment) were later triaged and resolved in the store (one rejected, one fixed via TASK-8, three taken into account). The respond pass skipped all five as `belongs_to_pr_638`, so no reply or thread resolution reached GitHub, including the rejection verdict and the fix. The step reported `foreign_stored_findings: 5` and nothing blocked.

**Ground truth (orchestrator, read at `bb32dd156`).** `automatic-review/SKILL.md` Branch 5 (`:1002`) and the sequence after it (`:1024-1041`) re-bind `{pr_number}` to the new PR and say nothing about findings already stored for the old one; the join is scoped by PR on purpose (`:244`, `:281`), which is what makes the old findings invisible to the respond pass. The report's own triage hand-backs are the evidence that the orphaned rows were never answered. The respond-pass code was not re-read.

**Ask of `live-blockers`.** On close-and-reopen either re-home the pending findings to the replacement PR with a link to the original thread, or have the respond pass post on the closed PR; at minimum surface the unanswered set in the step's return so it cannot read as handled. Check the owner of `PLAN-LB-132` (pr-scoped staleness) first.

**Sources.** `pm-mcp-core-m2-m4-v2-076` (candidate-lesson, component `plan-marshall:automatic-review`, category improvement, created 2026-11-27). The SonarCloud comment named in the sources is incidental: Sonar is not enabled for this repository, and the ask does not depend on it.
