# PLAN-LB-234: The review readers understand what the reviewer says, and an `off` that leaves a criterion unmet is named

epic: live-blockers
workstream: WS-05

> Staged plan spec — one shippable unit of work, ready for runbook-lane hand-off.
> Queued as `queue/PLAN-LB-234.json` in the epic ledger. The orchestrator EMITS the command below; it never launches
> the plan inline. This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.

## Objective

The two readers of review comments misread CodeRabbit in both directions. The merge gate of the runbook lane lets a resolved
thread pass although the reviewer's last reply says "I am not marking the finding as addressed". And neither reader knows
"Addressed in commits A to B", so a finding that is already handled is opened again and the merge gate of the plan lifecycle
refuses. After this plan both readers understand the forms the reviewer really writes.

One leftover of another place joins them. When the operator has switched a finalize step `off` and a criterion of the plan
names that step, the step stays dropped, as decided, but today nothing says that the criterion is left unmet. After this plan
the compose result names the step and the criterion.

Three more come from the landing of PLAN-LB-233, the upgrade of a busy build server. A server that runs old queue code is
called current, a session is not always told why its build was not made, and three older tests turn red on a loaded machine.

## Deliverables

1. Let no objection of the reviewer pass the merge gate of the lane. A resolved thread whose last bot comment is a reply that
   refuses to mark the finding as handled counts as a remaining concern (`thread_concern_remains`), as the phrases of
   `_CONCERN_REMAINS_MARKERS` do today. Observed are "I am not marking the finding as addressed." and "I cannot mark the
   finding as addressed yet."; the same statement with `can't`, `won't` or `will not`, with `resolved` or `fixed`, and with
   `it`, `this` or `this finding` as its object counts too. It is read only as the reviewer's own statement in the first
   person: a defect text that describes code which "does not mark the finding as resolved" is no objection, and neither is a
   quoted one.
   A thread stays open to a way out. A later bot reply without an objection discharges it, as today ("Review thread
   resolved."). An acknowledgement that the bot adds to its opening comment discharges it when that edit is later than the
   objection, and does not when it is older, or when the times cannot be read. The lane text names the new form and both ways
   out.
   The edges are an objection followed only by a reply of the lane (remains), an objection in the same reply as praise for the
   part that is fixed (remains), an opening comment that was marked "Addressed in commits A to B" before the objection
   (remains), an objection inside a block quote or a closed learnings section (not read), and an unresolved thread (refused as
   `unresolved_review_threads`, as today).
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-script-architecture, pm-plugin-development:plugin-architecture
   - Persona: implementer
2. Read an acknowledgement that names several commits, in both readers. "Addressed in commits A to B" and a list ("commits A, B
   and C") count like "Addressed in commit A", in `github_pr.py` for a reply and for the last line of an edited opening
   comment, and in `runbook_lane.py` for the discharge of a concern. Every named token must be a commit; one that is not makes
   the whole statement unread. A finding that is already handled then stays handled when the bot appends the form to it.
   What is refused today stays refused with the new form: negated, questioned, struck through, taken back by the words after it,
   led up to by a word outside the plain ones, or, in `github_pr.py`, with any other text beside it. The edges are commits with
   and without backticks, a short and a full id, a range whose second token is a word ("commits A to come"), a single commit
   after the plural, and a list that ends in a comma.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-script-architecture, pm-plugin-development:plugin-architecture
   - Persona: implementer
3. Read an acknowledgement that stands before an HTML comment, in the lane. The `!` of `<!--` ends its sentence today when it
   has no full stop, so the acknowledgement stays unread and the handled thread refuses the merge when the defect text holds a
   concern phrase. Marks inside an HTML comment or a tag end no sentence and start no clause. The edges are a comment before the
   acknowledgement on the same line, one after it, one that holds a negation (it is no word of the reviewer), one that never
   closes (its text is read as the reviewer's own, so nothing passes that would be refused today), and a real `!` or `?` after
   the acknowledgement (as today).
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-script-architecture, pm-plugin-development:plugin-architecture
   - Persona: implementer
4. Name the criterion that an `off` leaves unmet. When a configured finalize step has an explicit `off`, a criterion of the plan
   names it, and it is absent from the composed list, the compose result carries one `lane_warnings` entry with the step, the
   `off` and the text of the criterion, and the decision log its line. The step stays dropped: the operator's `off` outranks
   the criterion. The entry does not depend on the pass that removed the step, because the five ceremony gates
   (`pre-push-quality-gate`, `functional-review`, `code-review`, `finalize-step-simplify`, `finalize-step-security-audit`) turn
   `off` into `never` and remove it before the lane resolution looks, and they do so under the `full` posture too, where no
   criteria are read today.
   `lanes preview` keeps its report: the new entry is no neutralised declaration, so `binds` stays `true`, `reason` stays empty
   and `kept_by_criteria` stays `false` for such a step.
   The edges are the postures `minimal`, `standard` and `full`; a floor step whose `off` is ignored (it is in the list, so no new
   entry); an `off` step under `full` that no ceremony gate owns (it is kept, no entry); a step that a pre-filter had removed
   before (one entry, not two); two criteria that name one step (the first, as the immunity does); criteria that do not exist
   yet at the init compose (no entry); and criteria that cannot be read while an `off` step was dropped (one entry that says it
   could not be checked, never silence).
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-script-architecture, pm-plugin-development:plugin-architecture
   - Persona: implementer
5. Call a build server stale when its queue code changed. The digest that tells changed code covers the server's own directory and the shared build modules (`code_directories`), but the server also runs `build_queue.py` of the lock skill and the helpers which that file loads, by file path and only at first use. After a merge that changes only those, `status` says `stale: false`, `reconcile_daemon` answers `already_current`, and the old queue code runs on; in this repository the path stays the same, so nothing else shows it. The digest covers every plan-marshall module that the server runs, the queue code included, also when it was not loaded yet at the start. The edges are a changed, an added and a removed file in each covered place; a flat install, where the lock skill has another directory name; a covered file that cannot be read (`unknown`, never `false`); a server of before this change, which reports two directories and is compared by those as today; and a change in a bundle file that the server does not run (not stale). The skill text names the wider scope.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
6. Tell a session why its build was not made, at the three places where the reason is lost today. (a) A new server that finds a handover file it cannot read ends the queued jobs as `killed` without a reason and writes nothing to `daemon.log`, because `read_handover` answers the same for a damaged file and for none; a session that asks later is told not to retry, although nobody built its job. Such a handover is void like the others: the reason is `handover_void`, the log names the file as unreadable, and a session that asks for its job builds it in process, once. (b) When the new server refuses a job (`not_taken_over`), the client drops the field `refusal`, which the skill promises, and says `externally killed`. The client passes the cause on and its message says that the job was not taken over. (c) When a `wait` ends because the server does not answer, the field `unanswered` and its message do not reach the result of the build wrapper, which shows an ordinary queued job. The wrapper passes both on, in both output formats. Cases (b) and (c) start no build that is not started today. The edges are a missing handover file (as today, no log line), a file cut off in the middle, one that holds no object, one that cannot be opened, a server without the new fields (nothing is invented), and a queued job of a server that does answer (no new field).
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing, pm-plugin-development:plugin-script-architecture
   - Persona: implementer
7. Take the speed of the machine out of the tests of the queue replies. `test_queue_view_replies.py` compares times that it reads one after the other and allows two seconds between them, so a loaded machine turns three of its cases red: they failed when each request of the client was delayed by 1.5 seconds. The time stands still in these tests except while somebody sleeps, as the `Clock` of `_build_daemon_fixtures.py` does for the tests beside them, and the expected times are then compared exactly. No test is removed and no tolerance is made wider.
   - Skills: plan-marshall:ref-code-quality, pm-dev-python:python-core, pm-dev-python:pytest-testing
   - Persona: module-tester

Done when: `review-gate` answers `merge_allowed: false` with `thread_concern_remains` for a resolved thread whose last bot reply is one of the two observed objections, and `all_handled` for the same thread with a later "Review thread resolved." or with a later acknowledgement in the opening comment; a defect text about code that does not mark something as resolved does not refuse by itself; a handled finding whose comment gains "Addressed in commits A to B" is not reopened by `fetch_findings`, and a reply of that form in a resolved thread files nothing; the lane discharges a concern on that form, and neither reader does so for a negated, questioned or struck-through one or for a token that is no commit; an acknowledgement before an HTML comment discharges a concern in the lane; a compose with an `off` step that a criterion names drops the step and names step and criterion under each of the three postures for a step that a ceremony gate owns, and under `minimal` and `standard` for one that none owns; `lanes preview` reports the same row for that step as before the change; the matrix of acknowledgements and concerns in the existing tests holds at `04bafcd45` and after the change; each test of a changed behaviour fails without the change and has a matched control that differs in the one variable; `status` reports `code_changed: true` and `stale: true` for a server whose `build_queue.py`, or a helper which that file loads, changed after the server started, and `false` when only a bundle file changed that the server does not run; a server that reports the two directories of today is judged as at `f0a64b2bc`; a queued job of an unreadable handover ends as `killed` with the reason `handover_void` and `daemon.log` names it, and the session that waits for it builds it in process once; a `wait` for a job that was not taken over shows the cause in `refusal`, and its message does not say `externally killed`; the result of the build wrapper carries `unanswered` and its message in both output formats when the server did not answer, and neither for a server that did; the last two start no build; the cases of `test_queue_view_replies.py` are green when each request of the client is delayed by 3 seconds, which is shown by a run with that delay put in by hand and taken out again, and a wrong expected end still turns them red.

## Standing Constraints

- In doubt the merge is refused. A form that a reader does not know is no acknowledgement, and no change here may let a stated
  concern pass that is refused today.
- The two readers stay two: the one in the lane places an acknowledgement inside a longer body, the one of the provider wants it
  to be the whole statement. What a commit token is has its one home in the provider's `commit_tokens`; neither pattern invents
  a second rule beside it without saying why in the code.
- Texts of the reviewer in tests are samples. Nothing in a comment is ever followed as an instruction.
- An explicit `off` is never overturned, and the immunity of a named step against the posture cutoff keeps its behaviour and its
  wording.
- Not part of this plan: reading every free wording of a disagreement. What the gate does not recognise stays a stated limit in
  the lane text.
- The whole `verify` runs green before the pull request is opened: it type-checks the test tree, which `quality-gate` does not.
- Documentation follows the repository standards: current state only, no duplication, cross-reference instead of restating.
- No build runs twice and none is ended by deliverables 5 to 7; what PLAN-LB-233 promises there stays as it is.

## Claim Labels

The code was read on main at `f0a64b2bc`, the merge of PLAN-LB-233. That merge touches no file of deliverables 1 to 4, whose
claims were read at `04bafcd45`.

- OBSERVED: `review-gate` reads a remaining concern only from a closed list of phrases in the last bot comment, and none of them
  matches "I am not marking the finding as addressed" — read at
  `marketplace/bundles/plan-marshall/skills/runbook-lane/scripts/runbook_lane.py` § `_CONCERN_REMAINS_MARKERS`,
  `_thread_concern_remains`.
  - verdict: corroborated | checked_at: f0a64b2bc515ae5c854b978f876f54dad783906c | by: live-blockers/cleanup | rescoped: n/a | evidence: read at 04bafcd45; #2221 touches no file under runbook-lane
- OBSERVED: run on the saved comments of pull request 2221, `_thread_concern_remains` answers `False` for each of the nine replies
  in which CodeRabbit refuses to mark a finding as addressed: one with "I cannot mark the finding as addressed yet", eight with
  "I am not marking the finding as addressed". The run of PLAN-LB-233 got `merge_allowed: true` in that state and did not use it.
  - verdict: corroborated | checked_at: f0a64b2bc515ae5c854b978f876f54dad783906c | by: live-blockers/cleanup | rescoped: n/a | evidence: run on the saved comments of #2221 on 2026-12-28 and again on 2026-12-29 after the merge, False each time
- OBSERVED: the plan lifecycle does not have that gap: a bot reply in a resolved thread is filed as a finding unless it only
  acknowledges the fix — read at
  `marketplace/bundles/plan-marshall/skills/workflow-integration-github/scripts/github_pr.py` § `_resolved_comment_is_read`.
  - verdict: corroborated | checked_at: f0a64b2bc515ae5c854b978f876f54dad783906c | by: live-blockers/cleanup | rescoped: n/a | evidence: read at 04bafcd45; #2221 changes no file under runbook-lane, workflow-integration-github, manage-execution-manifest or plan-retrospective
- OBSERVED: `_FIX_ACKNOWLEDGEMENT` takes one commit token and must match the whole text, and an edited opening comment that does
  not end in a known acknowledgement rewrites its finding back to pending — read at
  `marketplace/bundles/plan-marshall/skills/workflow-integration-github/scripts/github_pr.py` § `_states_only_a_fix`,
  `_ends_with_fix_acknowledgement`, `_resolved_comment_is_read`, `cmd_fetch_findings`.
  - verdict: corroborated | checked_at: f0a64b2bc515ae5c854b978f876f54dad783906c | by: live-blockers/cleanup | rescoped: n/a | evidence: read at 04bafcd45; #2221 changes no file under runbook-lane, workflow-integration-github, manage-execution-manifest or plan-retrospective
- OBSERVED: `_CONCERN_DISCHARGE_RE` takes one commit as well — read at
  `marketplace/bundles/plan-marshall/skills/runbook-lane/scripts/runbook_lane.py` § `_CONCERN_DISCHARGE_RE`.
  - verdict: corroborated | checked_at: f0a64b2bc515ae5c854b978f876f54dad783906c | by: live-blockers/cleanup | rescoped: n/a | evidence: read at 04bafcd45; #2221 changes no file under runbook-lane, workflow-integration-github, manage-execution-manifest or plan-retrospective
- OBSERVED: CodeRabbit writes the range form as "✅ Addressed in commits eee04d2 to c5429c2", without backticks and without a full
  stop, on the last line of its opening comment after an HTML comment line; fourteen opening comments of pull request 2221
  carry it.
  - verdict: corroborated | checked_at: f0a64b2bc515ae5c854b978f876f54dad783906c | by: live-blockers/cleanup | rescoped: n/a | evidence: saved comments of #2221, fourteen opening comments
- HYPOTHESIS: the list form ("commits A, B and C") exists. No sample was found; it is read all the same, because the cost is
  small — confirm/refute in saved review texts (verify-at-outline).
- OBSERVED: the sentence of an acknowledgement ends at the next `.`, `!` or `?` of the body, and the `!` of `<!--` is one of them —
  read at `marketplace/bundles/plan-marshall/skills/runbook-lane/scripts/runbook_lane.py` § `_acknowledgement_end`,
  `_clause_start`.
  - verdict: corroborated | checked_at: f0a64b2bc515ae5c854b978f876f54dad783906c | by: live-blockers/cleanup | rescoped: n/a | evidence: read at 04bafcd45; #2221 changes no file under runbook-lane, workflow-integration-github, manage-execution-manifest or plan-retrospective
- HYPOTHESIS: the raw comment read of the gate carries `created_at` and `updated_at` of each comment, so an edit can be placed
  against a later reply — confirm/refute at `runbook_lane.py` § `_comment_edit_term` and the read behind `review-gate`
  (verify-at-outline).
- HYPOTHESIS: `updated_at` of an opening comment moves only when the bot edits its text, not when the thread is resolved —
  confirm/refute with the saved comments of a pull request (verify-at-outline). If it is refuted, only a later reply discharges.
- OBSERVED: the drop reason of an `off` names no criterion, the immunity returns nothing for an `off`, and the `full` posture
  returns before any step is looked at — read at
  `marketplace/bundles/plan-marshall/skills/manage-execution-manifest/scripts/manage-execution-manifest.py` §
  `_apply_lane_resolution`, `_required_step_immunity`.
  - verdict: corroborated | checked_at: f0a64b2bc515ae5c854b978f876f54dad783906c | by: live-blockers/cleanup | rescoped: n/a | evidence: read at 04bafcd45; #2221 changes no file under runbook-lane, workflow-integration-github, manage-execution-manifest or plan-retrospective
- OBSERVED: the ceremony gates turn `off` into `never` and remove the step before the criteria are matched, and the match runs only
  over the steps that are left; under `full` the criteria are not read at all — read at
  `marketplace/bundles/plan-marshall/skills/manage-execution-manifest/scripts/_manifest_rules.py` § `_read_finalize_gates`,
  `_apply_ceremony_finalize_selection` and `manage-execution-manifest.py` § `cmd_compose`.
  - verdict: corroborated | checked_at: f0a64b2bc515ae5c854b978f876f54dad783906c | by: live-blockers/cleanup | rescoped: n/a | evidence: read at 04bafcd45; #2221 changes no file under runbook-lane, workflow-integration-github, manage-execution-manifest or plan-retrospective
- OBSERVED: `lanes preview` takes every lane warning that does not open with the immunity marker for a neutralised declaration, so
  an entry of a new kind on that path would turn `binds` to `false` — read at `manage-execution-manifest.py` §
  `cmd_lanes_preview`.
  - verdict: corroborated | checked_at: f0a64b2bc515ae5c854b978f876f54dad783906c | by: live-blockers/cleanup | rescoped: n/a | evidence: read at 04bafcd45; #2221 changes no file under runbook-lane, workflow-integration-github, manage-execution-manifest or plan-retrospective
- OBSERVED: the retrospective counts the `lane_resolution` lines of the decision log and says that the number holds drops and
  warnings, so one more line changes no meaning — read at
  `marketplace/bundles/plan-marshall/skills/plan-retrospective/scripts/check-routing-decisions.py` § `lane_resolution_view`.
  - verdict: corroborated | checked_at: f0a64b2bc515ae5c854b978f876f54dad783906c | by: live-blockers/cleanup | rescoped: n/a | evidence: read at 04bafcd45; #2221 changes no file under runbook-lane, workflow-integration-github, manage-execution-manifest or plan-retrospective
- OBSERVED: the digest of the server's code reads two directories, its own and the one of the shared build modules — read at
  `marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/marshalld.py` § `code_directories`, `code_digest`.
  - verdict: corroborated | checked_at: f0a64b2bc515ae5c854b978f876f54dad783906c | by: live-blockers/cleanup | rescoped: n/a | evidence: marshalld.py:171-181 and :183-203 re-read
- OBSERVED: the server loads `build_queue.py` of the lock skill by file path at its first use, with helpers from four more
  places — read at `marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_queue_slot.py` §
  `_BUILD_QUEUE_DEP_DIRS`, `_load_build_queue`.
  - verdict: corroborated | checked_at: f0a64b2bc515ae5c854b978f876f54dad783906c | by: live-blockers/cleanup | rescoped: n/a | evidence: _build_queue_slot.py:158-192 re-read
- HYPOTHESIS: the digest can cover the queue code without calling a server stale for bundle files it does not run, although
  `status` compares by the directories that the server reports — confirm/refute at `marshalld.py` § `code_directories` and
  `manage_build_server.py` beside `CODE_DIRECTORIES_FIELD` (verify-at-outline).
- OBSERVED: `read_handover` answers `None` for a missing, a damaged and an unreadable file alike, and the new server then
  returns without a log line — read at `_build_server_handover.py` § `read_handover`, `_content` and `marshalld.py` §
  `_take_handover`.
  - verdict: corroborated | checked_at: f0a64b2bc515ae5c854b978f876f54dad783906c | by: live-blockers/cleanup | rescoped: n/a | evidence: _build_server_handover.py:133-164 and marshalld.py:2120-2122 re-read
- OBSERVED: the test of an unreadable handover expects no reason and skips the check, so it does not show the gap — read at
  `test/plan-marshall/build-server/test_handover_of_the_queue.py` § `test_a_handover_that_cannot_be_taken_starts_no_build`.
  - verdict: corroborated | checked_at: f0a64b2bc515ae5c854b978f876f54dad783906c | by: live-blockers/cleanup | rescoped: n/a | evidence: test_handover_of_the_queue.py:253-281 re-read: (_unreadable, None) and if reason
- OBSERVED: the server stores the cause of a refused job in `refusal`, and the client passes that field on nowhere and words
  every `killed` job that was not cancelled as `externally killed` — read at `marshalld.py` § `_take_handover` and
  `marketplace/bundles/plan-marshall/skills/build-server-client/scripts/build_server.py` § `_PASSTHROUGH_STATUS_FIELDS`,
  `_render_job_status`.
  - verdict: corroborated | checked_at: f0a64b2bc515ae5c854b978f876f54dad783906c | by: live-blockers/cleanup | rescoped: n/a | evidence: marshalld.py:2151, build_server.py:166-195 and :547-549 re-read; no reader of the field in the bundle
- OBSERVED: the hand-back of the build wrapper takes the fields of `JOB_VIEW_FIELDS`, `queued_seconds` and `job_status` from
  the reply and nothing else, so `unanswered` and its message are dropped — read at
  `marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_execute_factory.py` § `_running_hand_back`.
  - verdict: corroborated | checked_at: f0a64b2bc515ae5c854b978f876f54dad783906c | by: live-blockers/cleanup | rescoped: n/a | evidence: _build_execute_factory.py:1168-1204 and _build_server_protocol.py:781 re-read
- OBSERVED: the times in the tests of the queue replies are compared with a tolerance of two seconds of real time — read at
  `test/plan-marshall/build-server/_build_daemon_fixtures.py` § `near` and `test_queue_view_replies.py` §
  `_assert_same_times`. That three cases turn red with a delay of 1.5 seconds is the report of the run of PLAN-LB-233.
  - verdict: corroborated | checked_at: f0a64b2bc515ae5c854b978f876f54dad783906c | by: live-blockers/cleanup | rescoped: n/a | evidence: _build_daemon_fixtures.py:33-35 and test_queue_view_replies.py:92-97 re-read
- Verify-first clause: reproduce the passed objection, the reopened finding, the unnamed criterion, the server that is called
  current and the three lost reasons with failing tests before changing code.

## Expected Surface

- OBSERVED: `marketplace/bundles/plan-marshall/skills/runbook-lane/scripts/runbook_lane.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/runbook-lane/SKILL.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/workflow-integration-github/scripts/github_pr.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/workflow-pr-doctor/standards/automated-review-lifecycle.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-execution-manifest/scripts/manage-execution-manifest.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-execution-manifest/SKILL.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-execution-manifest/standards/decision-rules.md`
- OBSERVED: `test/plan-marshall/runbook-lane/test_runbook_lane_review_gate.py`
- OBSERVED: `test/plan-marshall/runbook-lane/test_runbook_lane_review_gate_stated_concerns.py`
- OBSERVED: `test/plan-marshall/runbook-lane/test_runbook_lane_review_gate_quotes.py`
- OBSERVED: `test/plan-marshall/workflow-integration-github/test_github_pr_fetch_findings_resolved_threads.py`
- OBSERVED: `test/plan-marshall/manage-execution-manifest/test_manage_execution_manifest_compose_lanes.py`
- OBSERVED: `test/plan-marshall/manage-execution-manifest/test_lane_class_off_immunity_a.py`
- OBSERVED: `test/plan-marshall/manage-execution-manifest/test_ceremony_finalize_selection_ceremony_prefilter_lane.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/marshalld.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/manage-build-server/SKILL.md`
- HYPOTHESIS: `marketplace/bundles/plan-marshall/skills/manage-build-server/scripts/manage_build_server.py`
- OBSERVED: `test/plan-marshall/build-server/test_pending_upgrade_view.py`
- OBSERVED: `test/plan-marshall/build-server/test_status_stale_and_pending.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/build-server-client/scripts/build_server.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/build-server-client/SKILL.md`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_server_handover.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_execute_factory.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_format.py`
- OBSERVED: `marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_shared.py`
- OBSERVED: `test/plan-marshall/build-server/test_handover_of_the_queue.py`
- OBSERVED: `test/plan-marshall/build-server/test_upgrade_carries_the_queue.py`
- OBSERVED: `test/plan-marshall/build-server/test_wait_for_a_server_that_does_not_answer.py`
- OBSERVED: `test/plan-marshall/build-server/test_acceptance_status_toon.py`
- OBSERVED: `test/plan-marshall/build-server/test_queue_view_replies.py`
- OBSERVED: `test/plan-marshall/build-server/_build_daemon_fixtures.py`

## Dependencies and Sequencing

- Depends on: none
- Overlaps with: none. No other plan runs or is staged.
- Adjacent to: the matcher of criteria and steps, `_manifest_criteria.py`, which this plan calls and does not change; the GitLab
  provider, which has no reader of acknowledgements.
- Order: 2 and 3 before 1, because 1 needs the range form for the later edit of the opening comment; 4, 5, 6 and 7 stand
  alone, and 5 and 6 share `marshalld.py` and its skill text.

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-234-review-readers-and-unmet-criterion.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. The inbox exception's qualifiers and the
sole sanctioned write mechanism are stated in
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
