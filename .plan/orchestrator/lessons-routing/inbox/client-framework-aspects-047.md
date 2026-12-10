envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-10T07:37:22Z

component=plan-marshall:workflow-integration-git
category=bug

# A workflow doc prescribes a git-workflow flag that the project's pinned executor version does not declare

The docs a lane reads and the executor it runs must come from one plugin version; a workflow doc that prescribes a flag the project's pinned executor does not declare fails as an argparse rejection that reads like an invented name, and the rejection should name the version skew.

## What happened

In plan plan-11-final-residuals-sweep (PR #921) the lane followed a workflow doc that tells the orchestrator to commit hand-back fixes with `git-workflow commit --record-change`; the call failed with an argparse rejection. The candidate lesson read it as "the flag does not exist". The orchestrator re-read the sources and found a version skew instead:

- The run's executor was plugin 0.1.2133 (`landing-facts` `executor_version=0.1.2133`); the project's `.plan/execute-script.py` resolves that version, and its live `commit --help` declares `--plan-id`, `--project-dir`, `--message`, `--message-file`, `--step`, `--push` and no `--record-change`.
- `git-workflow.py` declares `--record-change` from plugin 0.1.2146 on (cache directories 0.1.2146, 0.1.2149, 0.1.2150 and 0.1.2155 each hold it; every version up to 0.1.2139 holds none), and the docs of 0.1.2155 prescribe it (`workflow-integration-git/SKILL.md:73` and `:171`, `phase-5-execute/SKILL.md:834`, `plan-marshall/workflow/execution.md:449`).
- So a lane that loads the newest docs while the executor stays pinned is told to pass a flag the executor cannot parse.

## Why it matters

- The same rejection was recorded in the PLAN-09 drain of this epic as "a flag the verb does not declare; a new invented name"; the class of "invented flag" rejections hides a doc-versus-executor mismatch, and an agent that assumes it invented the name spends a retry on the wrong cause.
- Every verb whose flag set changed between the pinned executor and the cache is exposed the same way.

## Rule

- After a plugin update, regenerate the project's executor (the steward's upgrade flow) before a plan starts, so the executor and the docs the lane loads are one version; a plan records both versions.
- An argparse rejection of a flag a workflow doc prescribes first compares the executor version with the version of the doc, before it is treated as an invented name.
- Every flag a workflow doc prescribes must exist in the live `--help` of the executor that runs it; a plugin-doctor invocation check over workflow docs catches the class at publish time.

## Recurrence

- Plan plan-10-client-and-cache-residuals (PR #920) met the same rejection the day before PLAN-11's finalize: `--record-change` is "not declared" for `git-workflow` at `2026-11-17T18:31:34Z` (`work.log:256` of the archived plan, read by the orchestrator), on executor 0.1.2133. Its lane reports the skew from the inside, by its own account not re-run: skills loaded from the installed cache resolved to 0.1.2149 while `extension_api resolve-workflow` resolved the workflow doc from 0.1.2155, so two installed versions were active in one session; the lane's ask is that the mismatch is reported before the first script call, by the steward's staleness check or the executor itself. Source: inbox message plan-10-client-and-cache-residuals-006 of epic api-sheriff-seams, 2026-11-18.

- Plan plan-12-open-items-sweep (PR #925), executor 0.1.2133: the phase-5 leaf called `manage-change-ledger append --changed-paths-file <file>` as the phase-5-execute docs prescribe, and the installed verb rejected it in seven `[ERROR]` lines of the plan's work log (`work.log:112, 297, 339, 486, 606, 636, 693`, 2026-11-18T15:37:09Z to 21:38:50Z, read by the orchestrator; the lane's candidate counted five), and one retry that passed the paths as separate positional tokens was rejected again (`work.log:352`). The orchestrator confirmed the skew: the project's live `manage-change-ledger append --help` declares only `--changed-paths`, and `--changed-paths-file` appears in the script and docs of plugin 0.1.2155, 0.1.2157 and 0.1.2159 and in none of the 0.1.2133 cache. The lane's candidate read it as "the doc and the script disagree"; it is the same pinned-executor skew, on a second verb. Source: inbox message plan-12-open-items-sweep-011 of epic api-sheriff-seams, 2026-11-19.

- Plan plan-13-final-finalize (PR #931), executor 0.1.2133, skill documents loaded from 0.1.2159, registry pins 0.1.2139 and 0.1.2167 (the lane's restart-check read, not re-run): the fourth recorded plan after PLAN-09 (presumed), PLAN-10 and PLAN-12. The archived work log shows `manage-change-ledger append` rejected for an unrecognised path list (`work.log:96`, 15:57:41Z), `git-workflow commit --record-change` rejected (`:170`, 16:18:08Z, the declared flags listed in the rejection) and `--changed-paths-file` rejected twice more with a retry on `--changed-paths` (`:326`, `:394`); the change-ledger rows were appended by hand (decision log 927a9b). The skew then became a gate refusal: one commit (`756f0736`) had no `kind=change` row, so the 5-execute to 6-finalize transition was refused once (`work.log:357-358`, 17:57:53Z, `execute_commits_unrecorded`, 1 of 20 commits; inbox -022). The log does not say which writer owed that row. Source: inbox messages plan-13-final-finalize-020, -021 and -022 of epic api-sheriff-seams, 2026-11-19; the landing message's residue states the 0.1.2159 versus 0.1.2133 versions.

- Plan implement-plan-14-closing-sweep (PR #938), executor and plugin `0.1.2133` (`landing-facts` `executor_version` and `plugin_version`): the fifth recorded plan. The lane's candidates -001 and -002 report `manage-change-ledger append --changed-paths-file` and `git-workflow commit --record-change` rejected by argparse and read them as doc-versus-script drift. The orchestrator re-read the plugin cache: the `manage-change-ledger` script and the phase-5-execute docs of plugin 0.1.2173 hold `--changed-paths-file`, the git-workflow script and four docs of 0.1.2173 hold `--record-change`, and neither the script nor the docs of 0.1.2133 or 0.1.2139 hold either, so it is the same pinned-executor skew on the same two verbs; which version the lane's docs came from was not read, and the rejections themselves are the lane's account (no work log read). The lane's candidate -003 (`manage-findings qgate ... --type warning` rejected) was not corroborated and is not counted: no version's phase-6-finalize docs prescribe `--type warning` (they show `--severity warning` and `--type anti-pattern` or `triage`). Source: inbox messages implement-plan-14-closing-sweep-001, -002 and -003 of epic api-sheriff-seams, 2026-11-20.

- Plan plan-15-final-fix-sweep (PR #940), executor and plugin `0.1.2133` (`landing-facts` `executor_version` and `plugin_version`): the sixth recorded plan. `manage-change-ledger append --changed-paths-file` was rejected by the executor at the first deliverable commit (`script-execution-2026-11-20.log:185-186` of the archived plan, read by the orchestrator: `rejected: --changed-paths-file`, the accepted list names `changed-paths` and no file form) and again at the fifth (`work.log:368`, 2026-11-20T20:06:41Z, retried with `--changed-paths`). The lane's candidate -016 reads it as "installed 0.1.2177 declares `--changed-paths` only, not the `--changed-paths-file` the phase-5-execute Step 10a doc names", which is wrong on the version: the plugin cache's `manage-change-ledger.py` of 0.1.2173 and of 0.1.2177 both declare `--changed-paths-file` (four occurrences each) and that of 0.1.2133 and 0.1.2139 declares none, so the executor that ran was the pinned one, and the doc the lane followed was newer than it. It is the same skew, on the verb PLAN-12, PLAN-13 and PLAN-14 met. Source: inbox message plan-15-final-fix-sweep-016 of epic api-sheriff-seams, 2026-11-21, and the archived plan's logs.

- Plan plan-16-statements-and-fixture-residuals (PR #945), executor and plugin `0.1.2133` (`landing-facts`): the seventh recorded plan. `manage-change-ledger append --changed-paths-file` was rejected at the first deliverable commit (`script-execution-2026-11-22.log:46-47` of the archived plan, read: `rejected: --changed-paths-file`, the accepted list names `changed-paths` and no file form) and at `work.log:82` (2026-11-22T11:37:35Z), retried with `--changed-paths`. The lane's candidate -008 reads it as a doc that names a flag the verb does not declare; it is the pinned-executor skew again (the flag is in the plugin cache of 0.1.2173 and later, in none of 0.1.2133 and 0.1.2139). The same candidate reports the 5-execute to 6-finalize transition refused for one commit (`50f3d9b0`) with no `kind=change` row (`work.log:217`, read; a guarded refusal working as designed, the fifth plan) after a first refusal for `worktree_mutated` (`:207`, read). Source: inbox message plan-16-statements-and-fixture-residuals-008 of epic api-sheriff-seams, 2026-11-22.


## Context

- Component: `plan-marshall:workflow-integration-git` and the workflow docs that cite it; the skew is between the plugin cache and the project's pinned executor.
- Source: inbox message plan-11-final-residuals-sweep-004 of epic api-sheriff-seams, 2026-11-18. The orchestrator re-ran `git-workflow commit --help` against the project's executor and searched `git-workflow.py` in each cached version; the lane's account of which docs it followed and the cause of the PLAN-09 occurrence were not re-run.

## Provenance

Routed 2026-12-10 from the TokenSheriff repository, epic `client-framework-aspects`. TokenSheriff lesson `2026-11-18-12-002` (created 2026-11-18, status active); removed there once this message is on main.
Possibly related, for dedup: client-framework-aspects-006.
