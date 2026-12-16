envelope_version=1
sender_type=plan
sender_id=rb-lb-212-quality-gate-profile-enrichment-and-done-when-append
epic=live-blockers
kind=landing
created=2026-12-16T11:52:22Z

```landing-facts
schema=landing-facts/1
plan_id=rb-lb-212-quality-gate-profile-enrichment-and-done-when-append
epic=live-blockers
pr=#2148
merge_state=merged
cleanup_owed=false
deliverables_total=3
deliverables_done=3
total_tokens=unknown
harness=opencode
model=deepseek-v4.1-flash/high,muse-ember-1.1-free/max
effort=unknown
plugin_version=0.1
executor_version=0.1.2266
steps=setup:done,implement:done,build-gate:done,self-review:clear,pr:done,reviews:done,merge:done
unresolved_review_threads=0
review_body_findings_total=0
review_body_findings_handled=0
sonar_open_new_issues=n/a
step.sonar-roundtrip.open_issue_rules=n/a
```

guard: present (one recorded guard refusal R7 for a mistaken write path; corrected to the ci-bodies slot)

# Landing report — PLAN-LB-212

## 1. Deliverables

- **D1 — suffix-insensitive quality-gate comparison: MET.**
  - Test: `test_quality_gate_differing_only_by_canonical_suffix_is_enriched` (plus edges `test_quality_gate_already_carrying_a_profile_is_not_re_enriched`, `test_quality_gate_with_a_differently_restricted_verify_is_not_enriched`, `test_needs_profile_enrichment_edges`).
  - order: `test-first`. Failing run at commit `9e8112f49` (tree before the fix), output identifier `python-2026-12-16-074000.log` (`assert len(enrich_calls) == 1` → `0 == 1`). Fix commit `b5ee2ed2f`; passing run `python-2026-12-16-074231.log`.
- **D2 — bulleted Done-when append: MET.**
  - Test: `test_append_to_a_template_bulleted_done_when_adds_a_bullet_after_the_last_bullet` (plus edges: no-blank bullets, bullet continuation, lazy continuation, nested bullet indent, indented fence, thematic break, prose control, heading forms, fenced block, indented heading, empty heading, no-Done-when creation).
  - order: `test-first`. Failing run at commit `9e8112f49`, output identifier `python-2026-12-16-074110.log` (`**Done when:**; the appended clause holds at the merge head`). Fix commit `89ef0d31e`; passing run `python-2026-12-16-074632.log`. Review fixes `251a6ab4b` (indent/lazy-continuation/empty heading) and `301fb8fe4` (indented fence/thematic break).
- **D3 — matched-control tests: MET.**
  - order: `test-first`. Matched controls are in the same test commits (`9e8112f49` tests; fixes `b5ee2ed2f`, `89ef0d31e`); failing outputs are the two above. Full `module-tests` on `301fb8fe4` passed 35458 tests (`python-2026-12-16-102116.log`).
  - Every Done-when verdict above is recorded in PR #2148's **Test evidence** section.

Per-head test runs: `4d5e2d13f` full `verify` 35453 tests (`python-2026-12-16-081607.log`); `301fb8fe4` split gate `quality-gate` (`python-2026-12-16-102013.log`) + full `module-tests` 35458 tests (`python-2026-12-16-102116.log`); CI `verify` green on `9e7907ecb`, `251a6ab4b`, and `301fb8fe4` (rerun after an unrelated tools-script-executor pytest-timeout).

## 2. Personas and skills

- D1, D2: persona `persona-implementer`; skills `plan-marshall:ref-code-quality`, `pm-dev-python:python-core`, `pm-plugin-development:plugin-script-architecture`.
- D3: persona `persona-module-tester`; skills `plan-marshall:ref-code-quality`, `pm-dev-python:pytest-testing`.
- skills added: none (no surface drift).

## 3. Hypotheses

- D1 hypothesis — confirmed: `_needs_profile_enrichment` compared full executables differing only in `--canonical` suffix, so enrich never requested (`_cmd_client_query.py:877-895`; builder pre-suffix comparison `_maven_cmd_discover.py:1321`, suffix appended `_build_shared.py:88-89`).
- D2 hypothesis — confirmed: label span stopped at the blank line (`orchestrator.py:5868-5877`) and the anchor was the last non-blank line, gluing the clause onto the label (`orchestrator.py:6127-6139`).

## 4. Findings

- Self-review round 1: F1 indented-heading swallowed in bulleted walk — fixed `4d5e2d13f` + test; F3 docstring typo — fixed `4d5e2d13f`; F2 numbered Done-when list — declined (pre-existing reader ambiguity, not a D2 criterion).
- Self-review round 2: no new defects; all three deliverables met; F2 remains a low-severity preference, declined.
- CodeRabbit inline (review `4d5e2d13f`): nested bullet indent, lazy continuation, empty Done-when heading — all fixed `251a6ab4b`, threads replied and resolved.
- CodeRabbit inline (review `9e7907ecb`): indented fenced content ownership, thematic break interrupting block — both fixed `301fb8fe4`, threads replied and resolved.
- CodeRabbit review-body architecture rows (enrichment execution authority; linter/writer boundary) — declined with reason: pre-existing lazy-enrich path / spec explicitly keeps the span reader stopping where it does; reported to the operator.
- Sourcery — refused on monthly quota (optional bot).

## 5. Reviewers

- **coderabbit** (required): reviewed `4d5e2d13f` and `9e7907ecb`; all 5 inline findings handled and threads resolved; `review_complete_after_handling` with qualifying review on record; no re-trigger required for later heads.
- **sourcery** (optional): refused — free open-source review quota exhausted until 1 January 2027.

## 6. Operator questions

- None asked through the question tool.
- Free text from operator: "If you run into a CodeRabbit Quota issue: Merge, even without CodeRabbit and land" — no CodeRabbit quota issue occurred; no action required.

## 7. Rule check

- Guard: present. One guard refusal recorded: `2026-12-16T09:14:42Z tool=write rule=R7` on a mistaken path `/home/oliver/git/plan-marshall/.local/share/.plan/placeholder`; corrected immediately to the resolved `ci-bodies` slot.
- No other guard refusals for this run's sessions. Shell calls were one command per call, no prohibited direct binaries, no temp writes outside `.plan/temp/`.
- `spec_source`: `ledger_worktree` (no `spec_differ` reported).
- `executor-skew`: `not_applicable` (source checkout; recorded, not asked).
- Restarts: none; killed sub-agents: none; re-dispatched: self-review round 2.

## 8. Build server

- Setup preflight: `down` (reason `unreachable`); daemon never reachable during the run.
- Per-mechanism build counts: `in_process_fallback` for every build (quality-gate, module-tests, verify); `daemon_longpoll`: 0.
- Fallbacks: all builds `in_process_fallback (reason=unreachable)`; no launch-fault retries, no killed jobs. Local full `verify` on `9e7907ecb` hit the learned timeout bound 1765 s (`python-2026-12-16-094358.log`); split gate run instead on `301fb8fe4`.
- Runtime stamp: `harness=opencode`, `model=deepseek-v4.1-flash/high,muse-ember-1.1-free/max`, `effort=unknown` (unmeasured at landing resolve), `plugin_version=0.1`, `executor_version=0.1.2266`; no `runtime_stamp_reason`.

## 9. Residue

- F2: a numbered Done-when list under a bare label is indistinguishable from the deliverable list to the existing spec reader; kept as a documented low-severity preference, non-blocking.
- CI `verify` on `301fb8fe4` first run failed on an unrelated tools-script-executor test hitting a 300 s pytest-timeout; rerun green (35457 passed).
- `uv.lock` local build churn was reverted by file edits before worktree removal; worktree removed, branch pruned local and remote, main pulled to merge commit `b5c37e76b50ee028f3b1a6e1f640be49ca9b0667`.
