# Findings Pipeline Architecture

The plan-marshall findings pipeline routes every quality signal — PR review comments, Sonar issues, build / test / lint failures, and per-phase Q-Gate findings — through a single **FIND → INGEST → VERIFY → one TRIAGE → one RESPOND** flow, gated by the pending-findings invariant. Every producer FINDS (files findings to the `manage-findings` ledger, quarantining untrusted free-text under a `raw_input.{field}` sub-namespace); one batched INGEST pass runs `validate_struct` over every `raw_input.{field}` and promotes the cleaned values to the clean top-level fields; ONE domain-grouped TRIAGE pass then decides dispositions over the whole ledger (reading top-level only, never `raw_input.*`); and ONE RESPOND loop posts the decided dispositions back to the providers. The validity [verify stage](#validity-verification-ext-point-verify) folds into validate-on-file, so triage sees only valid findings. This document is the canonical architectural source of truth. Per-skill SKILL.md files and standards documents document their own slice of the contract (CLI surface, step list, plumbing) and cross-reference here for the architecture-level synthesis.

## Overview

```text
┌─────────────────────────────────────────────────────────────────────────────┐
│                                                                             │
│                      FINDINGS PIPELINE — END TO END                         │
│                                                                             │
│  ┌──────────────────────┐  add  ┌──────────────────────┐  list   ┌────────┐ │
│  │      PRODUCERS       │──────▶│    manage-findings   │◀────────│CONSUMER│ │
│  │                      │       │  .plan/local/        │ resolve │   S    │ │
│  │ workflow-integration-│       │  plans/{id}/         │────────▶│        │ │
│  │  github (PR review)  │       │  artifacts/findings/ │         │ phase- │ │
│  │ workflow-integration-│       │   ├─ pr-comment.jsonl│         │ 6-fin- │ │
│  │  gitlab (MR review)  │       │   ├─ pr-comment-     │         │ alize: │ │
│  │ workflow-integration-│       │   │  overflow.jsonl  │         │  auto- │ │
│  │  sonar (issues)      │       │   ├─ sonar-issue     │         │  matic-│ │
│  │ build-pyproject /    │       │   │     .jsonl       │         │ review,│ │
│  │ build-maven /        │       │   ├─ build-error     │         │  sonar-│ │
│  │ build-gradle /       │       │   │     .jsonl       │         │  round-│ │
│  │ build-npm            │       │   ├─ test-failure    │         │  trip  │ │
│  │   (with --plan-id)   │       │   │     .jsonl       │         │        │ │
│  └──────────────────────┘       │   ├─ lint-issue      │         └───┬────┘ │
│            │                    │   │     .jsonl       │             │      │
│            │ producer-mismatch  │   ├─ qgate-{phase}   │             │      │
│            │ (Q-Gate finding)   │   │     .jsonl       │   per-finding      │
│            ▼                    │   ├─ assessments     │   dispatch         │
│  ┌──────────────────────┐       │   │     .jsonl       │             │      │
│  │  qgate-{phase}.jsonl │       │   └─ … per-type      │             ▼      │
│  │  (producer fidelity  │       │                      │   ┌──────────────┐ │
│  │   contract surface)  │       │  CLI: add / list /   │   │ ext-triage-  │ │
│  └──────────────────────┘       │       resolve /      │   │   {domain}   │ │
│                                 │       promote        │   │ (knowledge   │ │
│                                 │       qgate {add,    │   │  skill)      │ │
│                                 │              list,   │   │              │ │
│                                 │              resolve}│   │ Severity,    │ │
│                                 │       assessment {…} │   │ suppression, │ │
│                                 └──────────┬───────────┘   │ pr-comment   │ │
│                                            │               │ disposition  │ │
│                                            │ pending count └──────────────┘ │
│                                            ▼                                │
│                          ┌──────────────────────────────┐                   │
│                          │  phase_handshake invariant   │                   │
│                          │  pending_findings_           │                   │
│                          │   blocking_count             │                   │
│                          │                              │                   │
│                          │  Guarded boundaries:         │                   │
│                          │   pre_merge_gate merge       │                   │
│                          │   + completion state assert  │                   │
│                          │   (branch-cleanup merge;     │                   │
│                          │    transition / archive      │                   │
│                          │    complete 6-finalize)      │                   │
│                          │                              │                   │
│                          │  Raises BlockingFindings-    │                   │
│                          │   Present when any           │                   │
│                          │   blocking-type finding is   │                   │
│                          │   pending at boundary        │                   │
│                          └──────────────────────────────┘                   │
└─────────────────────────────────────────────────────────────────────────────┘
```

The diagram above shows the store-level producer → store → consumer mechanics. The end-to-end **consolidated** flow that phase-6-finalize runs is the FIND → INGEST → one-TRIAGE → one-RESPOND shape:

```text
ci-complete
   │
   ▼
FIND LOOP      all providers: fetch_findings → ledger, untrusted free-text
   │           quarantined under raw_input.{field}. build/lint/test self-file
   │           during the build run; generators (security-audit, functional-review,
   │           code-review) file find-only (defer triage).
   ▼
INGEST PASS    one batched validate_struct over every raw_input.{field}
   │           → promote clamped values to the clean TOP-LEVEL fields;
   │           head+tail kept, middle elided on cap overflow; a rejection resolves the finding.
   ▼
ONE TRIAGE     one domain-grouped pass over the whole ledger (ext-triage-{domain});
   │           reads TOP-LEVEL fields only, never raw_input.* (plugin-doctor
   │           triage-reads-top-level-only guard); disposition self-consistency
   │           gate folded in.
   ▼
ONE RESPOND    post_responses(triaged) → provider (thread-reply / resolve-thread /
               sonar dismiss), keyed by hash_id. The plan-marshall:automatic-review fix→re-review
               loop runs AFTER triage decides dispositions.
```

**In finalize, one disposition waits for a second respond pass.** On GitHub the respond pass that follows the finalize triage does not transmit a `fixed` disposition: the reply is held until the fix commit is stamped on the finding and is on the pull request head, and a second respond pass, run by the phase-6-finalize hook, transmits it after the push. Every other disposition goes out in the first pass. A respond pass outside finalize — the `/workflow-pr-doctor` run — has no second pass behind it, calls the GitHub verb with `--send-unstamped-fixed`, and transmits `fixed` in the first pass too. GitLab transmits all of them in the first pass, `fixed` included. See [`verification-feedback.md`](../../plan-marshall/workflow/verification-feedback.md) § "Step 8: Respond loop".

Triage is removed from the provider surface: the provider verbs are the pure zero-LLM `fetch_findings` (FIND), `post_responses` (RESPOND) and the plan-less `read_open_issues` (a READ that returns a pull request's open issues to a caller with no finding store); the LLM judgment lives only in the single consolidated TRIAGE pass.

CI completion is resolved as a **dispatcher-side precondition** before the `plan-marshall:automatic-review` consumer's body runs — consumer steps declare `requires: [ci-complete]` in their YAML frontmatter, and the phase-6-finalize dispatcher invokes `ci_complete_precondition.resolve(plan_id, worktree_path, pr_number)` inline ahead of dispatch. The resolver caches success outcomes per HEAD SHA so subsequent same-HEAD lookups short-circuit. The dispatcher gates the review step on its own review arm, not on global CI colour: `arm_proceed` on a terminal arm — a red one included — runs the consumer body, and `arm_pending` defers the step without writing a record, so the next finalize entry re-polls it. The outcome handling is stated once, in [`phase-6-finalize/SKILL.md`](../../phase-6-finalize/SKILL.md) § "Precondition resolution". The precondition isolates CI wait time from the triage budget without introducing a sibling step:

```text
                                                    plan-marshall:automatic-review step
                                                    (phase-6-finalize, requires: [ci-complete])
   ┌─────────────────────────────┐                  ┌─────────────────────┐
   │ dispatcher Step 3:          │── arm_proceed ──▶│ fetch_findings      │
   │ ci_complete_precondition    │   (terminal arm, │ (producer)          │
   │ .resolve(plan_id,           │    red included) │       ▼             │
   │   worktree_path,            │                  │ per-finding         │
   │   pr_number,                │                  │ dispatch (consumer) │
   │   signal_arm='review')      │                  │ — overflow path:    │
   │                             │                  │   pr-comment-       │
   │ per-HEAD cache              │                  │   overflow finding  │
   │ (head_sha-keyed)            │                  │   + outcome=        │
   │                             │                  │   loop_back         │
   │ on success: cache populated │                  └─────────────────────┘
   │                             │── arm_pending ──▶ step deferred, no record;
   └─────────────────────────────┘                   re-polled on re-entry
```

The **`pr-comment-overflow` finding** files when the consumer's 900 s triage budget is nearly exhausted before all `pr-comment` findings are processed. Unlike `pr-comment` (a `findings` record produced by `fetch_findings`), `pr-comment-overflow` is filed by the consumer itself — it carries the unprocessed `pr-comment` `hash_id`s in `detail` so the next iteration can prioritise them. The type is non-blocking; the deferred work is handled by `loop_back` re-entry, not by gating the boundary. See [`manage-findings/standards/jsonl-format.md`](../../manage-findings/standards/jsonl-format.md) § `pr-comment-overflow` for the type's full contract.

The pipeline is structurally enforced: producers can never bypass the store (no inline-JSON batch surfaces remain in LLM-callable scope), consumers can never bypass the per-domain decision-grounding knowledge (every triage decision loads `ext-triage-{domain}`), and boundaries can never be crossed with unresolved blocking findings (the invariant raises `BlockingFindingsPresent`).

The pipeline is the canonical finding store for all plan-marshall phases. The finalize blocking-finding gate is wired at two sites — the pre-merge entry point `pre_merge_gate merge` in `branch-cleanup` (it runs the `findings-check` verdict for `6-finalize` and owns the merge dispatch), and the completion-boundary `assert_finalize_findings_clean` state assertion in the lifecycle verbs (see the § "Guarded boundaries" table below and the diagram above); qgate aggregation is the other boundary area a fresh installation checks.

## Producers

Each producer fetches findings from its upstream source, applies any pre-filter to drop obvious noise, then writes one finding per surviving record into the unified store via `manage-findings add` (or, for Q-Gate findings, `manage-findings qgate add`). The build producers write behind the collapse-and-cap bound stated in § Producer-fidelity contract, so "one record per surviving record" holds for every producer except a build run whose issues collapsed or overflowed the cap. Producers never return finding payloads over stdout for downstream parsing — payloads live on disk and are queried, not piped.

Each provider producer exposes pure zero-LLM verbs — `fetch_findings` (FIND: fetch + pre-filter + file to the ledger, quarantining untrusted free-text under `raw_input.{field}`), `post_responses` (RESPOND: apply the already-decided dispositions back to the provider, keyed by `hash_id`) and, where the provider supports it, a plan-less read (Sonar's `read_open_issues`: return a pull request's open issues to a caller that has no finding store). Triage is NOT on the provider surface. They fail loud (a typed `unconfigured` / `unreachable` signal, never a silent no-op) when the provider is not configured.

| Producer | FIND verb | Finding type | Notes |
|---|---|---|---|
| `workflow-integration-github` | `github_pr fetch_findings --pr-number N --plan-id P` | `pr-comment` | Pre-filter: the shared noise baseline in `comment-patterns.json` plus the per-bot marker lists in `automatic-review/standards/{bot_kind}.md` — see `bot-participation-contract.md` § "The four per-bot marker lists answer four different questions" for which list drops, which strips, and which branches. Untrusted comment body quarantined under `raw_input.{body}`; source-specific metadata (thread_id, author, kind=inline\|review_body) indexed. |
| `workflow-integration-gitlab` | `gitlab_pr fetch_findings --pr-number N --plan-id P` | `pr-comment` | Mirror of GitHub; provider-agnostic schema. |
| `workflow-integration-sonar` | `sonar fetch_findings --plan-id P --project K --pr N` | `sonar-issue` | Pre-filter: `sonar-rules.json` drops issues already suppressed via NOSONAR. Untrusted issue message quarantined under `raw_input`; severity/rule from the issue. `--pr` scopes the enumeration to that pull request and arms the analysis-revision gate; without it the count is confirmed on Compute-Engine state alone. |
| `build-pyproject` / `build-maven` / `build-gradle` / `build-npm` | `run --command-args "…" --plan-id P` (always-on when `--plan-id` is set) | `build-error` / `test-failure` / `lint-issue` | Each parsed log entry self-files during the build run (no respond side). Build tool is the `module` field; issue category becomes `rule`. |

For per-producer CLI specifics see each skill's SKILL.md:
- [`workflow-integration-github/SKILL.md`](../../workflow-integration-github/SKILL.md)
- [`workflow-integration-gitlab/SKILL.md`](../../workflow-integration-gitlab/SKILL.md)
- [`workflow-integration-sonar/SKILL.md`](../../workflow-integration-sonar/SKILL.md)
- [`build-pyproject/SKILL.md`](../../build-pyproject/SKILL.md), [`build-maven/SKILL.md`](../../build-maven/SKILL.md), [`build-gradle/SKILL.md`](../../build-gradle/SKILL.md), [`build-npm/SKILL.md`](../../build-npm/SKILL.md)

### Producer-fidelity contract

Every producer reports `count_fetched` vs `count_stored` mismatches as a `qgate` Q-Gate finding with title prefix `(producer-mismatch)`. Q-Gate findings are blocking by default at every phase boundary, so a producer failure (network blip, parse error, store call fault) surfaces as a fail-loud invariant violation rather than silent under-reporting.

**The build auto-store is bounded, and the bound is accounted for.** The shared build store path collapses identical issues (same finding type, normalised message signature and location) into one finding carrying an `occurrence_count`, then caps the distinct findings one run files per producer and command at `BUILD_FINDINGS_STORE_CAP`, replacing the excess with ONE summary finding (rule `findings-cap`) whose `suppressed_count` names how many issues it stands for and whose `suppressed_types` names every component type it covers. An unchanged overflow folds into its existing summary (reopening it, task ownership included), and the reconciler clears that summary only when a run was entitled to clear EVERY component type it represents — a green compile never resolves suppressed lint issues. The fidelity count compares parsed issues against issues REPRESENTED in the store — occurrences of a collapsed group, plus the issues the summary stands for — so a bound the wrapper applied itself is never reported as a producer mismatch, while a group or summary the store rejected still moves the two apart. The failing run's result carries a `findings_bound` block whenever the bound changed what was stored; a noisy ingest that still lands is reversible per producer and category with `manage-findings bulk-resolve --producer … --category …` (see [`manage-findings/SKILL.md`](../../manage-findings/SKILL.md) § Canonical invocations → `bulk-resolve`) — the call selects every pending finding of that producer and category whatever run filed it — one call per category the run filed, plus one for the `findings-cap` summary (its own category).

## Store

`manage-findings` (`marketplace/bundles/plan-marshall/skills/manage-findings/`) is the unified plan-scoped store. The CLI surface (`add` / `list` / `get` / `resolve` / `bulk-resolve` / `promote` / `ingest` / `qgate {add,list,resolve,clear}` / `assessment {add,list,get,clear}`) is the only access path; direct file I/O on the JSONL files is never permitted.

**Quarantine + ingestion.** Untrusted external free-text (a PR-comment body, a Sonar message) is filed under a quarantined `raw_input.{field}` sub-object, capped per field at `plan.finding_raw_input_max_bytes` (default 64 KiB; head and tail kept, middle elided on overflow). The `ingest` verb runs one batched `validate_struct` pass over every pending finding's `raw_input.{field}` values and promotes only the validated, clamped output to the clean top-level fields — the containment boundary that keeps triage's read surface clean (`raw_input.*` = audit-only quarantine; top-level = clean-by-construction). See [`manage-findings/standards/jsonl-format.md`](../../manage-findings/standards/jsonl-format.md) § "`raw_input` quarantine namespace" and [`untrusted-ingestion/SKILL.md`](../../untrusted-ingestion/SKILL.md) § "Application to the findings ledger".

Storage layout (under `.plan/local/plans/{plan_id}/artifacts/findings/`):

| File | Contents |
|---|---|
| `{type}.jsonl` (one per type) | Plan-scoped findings of that type — `pr-comment.jsonl`, `sonar-issue.jsonl`, `build-error.jsonl`, `test-failure.jsonl`, `lint-issue.jsonl`, plus the long-lived knowledge types `bug.jsonl`, `improvement.jsonl`, `anti-pattern.jsonl`, `triage.jsonl`, `tip.jsonl`, `insight.jsonl`, `best-practice.jsonl` |
| `qgate-{phase}.jsonl` (one per phase) | Per-phase Q-Gate findings: `qgate-2-refine.jsonl` … `qgate-6-finalize.jsonl`. Same type taxonomy and resolution model as plan findings; not promotable. |
| `assessments.jsonl` | Phase-3-outline component assessments (certainty / confidence). Working data, read-only after outline. |

For the per-type file list, schema details, dedup semantics, and resolution model:
- [`manage-findings/SKILL.md`](../../manage-findings/SKILL.md) — CLI reference and the canonical storage tree diagram.
- [`manage-findings/standards/jsonl-format.md`](../../manage-findings/standards/jsonl-format.md) — JSON schema, type taxonomy with promotion targets, severity values, type selection guide.
- [`data-layer.md`](data-layer.md) — manage-findings's place in the broader data layer.
- [`skill-inventory.md`](skill-inventory.md) — one-line skill inventory entry.

## Validity Verification (ext-point-verify)

The verify stage is an **optional, producer-declared, adversarial-refute pass** that runs in the pipeline AFTER the store and BEFORE the consumer-side triage. It is opt-in per producer: it runs only when a producer declares a `verification_profile`. A producer that declares none keeps the legacy `producer → store → consumer (triage) → gate` flow with no verify hop; a producer that declares one inserts the verify stage:

```text
  producer ──▶ store ──▶ VERIFY (ext-point-verify) ──▶ consumer (triage) ──▶ invariant gate
                              │
                              └─▶ refuted finding ──▶ resolve --resolution rejected
                                  (non-pending; never reaches triage)
```

Each candidate finding a participating producer emits is **challenged** before triage sees it: the verify stage resolves the verify skill from the producer's `verification_profile` (e.g. `security` → the `persona-security-expert` adversarial-refute standard), loads it in-context, and runs its refute procedure over each pending finding. Findings that **survive** refutation are left `pending` and flow on to the consumer-side triage unchanged. Findings the stage **refutes** as false positives close with the terminal resolution `rejected` — a non-pending state that never reaches triage and never contributes to the invariant gate's blocking count.

The verify stage is inserted by the orchestrator's [`verification-feedback.md`](../../plan-marshall/workflow/verification-feedback.md) workflow as an optional pre-stage between the producer query and the `ext-triage-{domain}` handoff; [`triage.md`](../../plan-marshall/workflow/triage.md) carries only a cross-reference noting that refuted findings may already be closed `rejected` before its FIX / SUPPRESS / ACCEPT loop runs. The full contract — producer declaration, runtime invocation parameters, lifecycle, and resolution semantics — lives in [`extension-api/standards/ext-point-verify.md`](../../extension-api/standards/ext-point-verify.md); the per-profile refute methodology lives in the verify skill the `verification_profile` resolves to (the pilot being [`persona-security-expert/standards/adversarial-refute.md`](../../persona-security-expert/standards/adversarial-refute.md)).

> The verify stage (validity-verification of *findings* before triage) is distinct from `ext-point-build-verify-step` (the phase-5 build/verify *command* step — `quality-gate`, `module-tests`, `coverage`). They are unrelated concerns.

## Consumer Dispatch

Under the consolidated flow, triage runs as ONE domain-grouped pass over the whole ingested ledger (not per-producer), reading the clean **top-level** fields only — never `raw_input.*`. The decided dispositions are then transmitted back in ONE `post_responses` RESPOND loop, rather than the provider-side acknowledgment being interleaved into the per-finding triage loop; in a finalize run on GitHub a `fixed` reply is the exception and goes out in a second pass (see the note under the consolidated flow in § Overview). The per-finding decision mechanics below are unchanged; only where they run (one consolidated pass) and where the provider acknowledgment happens (one respond loop, after triage) changed.

Wherever a triage decision needs to be made, the consumer:

1. **List pending findings** for the relevant type:
   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-findings:manage-findings list \
     --plan-id {plan_id} --type {type} --resolution pending
   ```
2. **Detect the domain** from each finding's `file_path` (the same `architecture which-module` heuristic verification uses):
   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-architecture:architecture which-module \
     --path {file_path}
   ```
3. **Resolve the per-domain triage skill**:
   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-config:manage-config \
     resolve-workflow-skill-extension --domain {domain} --type triage
   ```
4. **Load the resolved skill** into main context: `Skill: {bundle}:ext-triage-{domain}`. The loaded skill provides the per-domain decision-grounding knowledge (severity tables, suppression syntax, pr-comment-disposition rules, "Acceptable to Accept" criteria) — see [Extension Contract](#extension-contract) below.
5. **Decide per-finding** in main context using the loaded standards. The four canonical outcomes are: **FIX** (create fix-task and loop back to phase-5-execute), **SUPPRESS** (annotation in source per loaded suppression syntax), **ACCEPT** (no source change; provider-side acknowledgment via `pr thread-reply` + `pr resolve-thread` for PR comments, sonar dismiss / comment for Sonar issues), or escalation via `AskUserQuestion` (one per finding, never batched) when the loaded standards leave the decision genuinely ambiguous.
6. **Record the resolution**:
   ```bash
   python3 .plan/execute-script.py plan-marshall:manage-findings:manage-findings resolve \
     --plan-id {plan_id} --hash-id {hash_id} \
     --resolution {fixed|suppressed|accepted|taken_into_account} --detail "{rationale}"
   ```

The orchestration is identical across consumers (PR review GitHub, PR review GitLab, Sonar). For the per-consumer step lists:
- [`automatic-review/SKILL.md`](../../automatic-review/SKILL.md) — PR review consumer dispatch.
- [`phase-6-finalize/workflow/sonar-roundtrip.md`](../../phase-6-finalize/workflow/sonar-roundtrip.md) — Sonar consumer dispatch.
- [`workflow-pr-doctor/standards/automated-review-lifecycle.md`](../../workflow-pr-doctor/standards/automated-review-lifecycle.md) — pr-doctor's automated-review lifecycle pointer.

### By-reference triage dispatch

The per-finding LLM core (steps 4–5 above — load `ext-triage-{domain}`, decide FIX/SUPPRESS/ACCEPT/AskUserQuestion, act on the decision) factors out into one shared workflow doc, [`plan-marshall/workflow/triage.md`](../../plan-marshall/workflow/triage.md), invoked from [`verification-feedback.md`](../../plan-marshall/workflow/verification-feedback.md). The verification-feedback envelope is dispatched under `--phase phase-N --role verification-feedback` with a `producer` runtime input (`build-runner` from phase-5-execute Steps 11/11b; `sonar` / `pr-comment` / `plugin-doctor` / `pr-state` / `finalize-feedback` / `ci-verify` from phase-6-finalize finalize steps, the wait-region unified pass, the red-CI pass and slash commands).

**The dispatch passes `producer` only — never the findings content.** The verification-feedback subagent's first workflow step is its own `manage-findings list --plan-id {plan_id} --resolution pending` call against the same store, which means:

- the store stays the single source of truth (no double-serialization of multi-kilobyte findings into the prompt body),
- loop-back re-entry sees only currently-pending findings (the orchestrator's earlier query result freezes in time; the subagent's own query is fresh), and
- the orchestrator's role at the consumer's "should I dispatch?" decision shrinks to a gate-keeping count.

The smart-grouping algorithm the triage workflow uses (pre-group by `(domain, rule_id)` → one batched LLM decision per group → sequential actions between groups for cross-group feedback) is documented inside `triage.md` itself.

## Invariant Gate

The `pending_findings_blocking_count` invariant in [`plan-marshall/scripts/_invariants.py`](../../plan-marshall/scripts/_invariants.py) raises `BlockingFindingsPresent` at guarded boundaries when any **actionable** finding is in `pending` resolution.

The gate counts only `pending` findings — every terminal resolution is non-blocking. The terminal (non-pending) resolutions are `fixed`, `suppressed`, `accepted`, `taken_into_account`, and `rejected`. The last, `rejected`, is the [verify stage](#validity-verification-ext-point-verify)'s false-positive outcome: a finding the adversarial-refute pass invalidates closes `rejected` and therefore never contributes to the blocking count, exactly like the other terminal states. A `rejected` finding is closed by the verify stage before it ever reaches triage; the gate simply never sees it as `pending`.

### Actionable vs knowledge finding types (fixed rule)

The blocking rule is a **fixed, hardcoded** distinction between two classes of finding type — there is no per-phase configuration partition and no `marshal.json` seed. The set lives as a hardcoded constant in `_invariants.py`:

| Class | Finding types | Blocking behaviour |
|---|---|---|
| **ACTIONABLE** | `build-error`, `test-failure`, `lint-issue`, `sonar-issue`, `qgate`, `pr-comment` | Block when `pending` at the guarded boundary — these are correctness / review gates that must clear before the boundary advances. |
| **KNOWLEDGE** | `insight`, `tip`, `best-practice`, `improvement` | **Never block** — long-lived knowledge types that accumulate across plans. They are excluded by the fixed rule regardless of pending count. |

This is **not** a naive "any pending finding blocks" rule: knowledge types are excluded by the fixed actionable-set membership test. Whether a non-zero actionable pending count actually *raises* `BlockingFindingsPresent` is a separate concern controlled by [Guarded boundaries](#guarded-boundaries) — captures at non-guarded phases read the count passively without raising. The actionable-vs-knowledge classification is not configurable and is not seeded into `marshal.json`.

### Guarded boundaries

| Boundary | How the gate fires |
|---|---|
| finalize merge (pre-merge) | `pre_merge_gate merge` (`plan-marshall:phase-6-finalize:pre_merge_gate`), the only merge-shaped dispatch `branch-cleanup` issues, runs the `findings-check` verdict for `6-finalize` in-process and issues the routed merge verb only on a clean store. A pending actionable finding (`blocking_findings_present`) or an unevaluable count (`query_failed`) returns `dispatched: false` and no merge verb is issued. See [`phase-6-finalize/standards/branch-cleanup.md`](../../phase-6-finalize/standards/branch-cleanup.md) § "Pre-merge blocking-findings store gate". |
| finalize completion | `manage-status transition --completed 6-finalize` and a completion `manage-status archive` (no `--reason`, or `--reason normal_completion`, the one completion-asserting reason) call `_invariants.assert_finalize_findings_clean` — a STATE assertion, armed by reaching the completion boundary — which refuses to mark the plan complete while an actionable finding is pending. |

Every other phase capture reads the `pending_findings_blocking_count` row passively (so retrospective analysis sees the queue at every boundary) but does NOT raise.

**The gate is armed by a state, not a call.** The raise fires only on a `capture` / `findings-check` carrying `--phase 6-finalize`. No orchestration step ever issued one — the `phase_handshake capture --phase 6-finalize` this table once attributed to the Phase Entry Protocol was never emitted, and the intra-finalize re-issues attributed to `automatic-review` / `sonar-roundtrip` were never wired — so the finalize gate was inert fleet-wide: a plan could complete or merge with actionable findings still `pending`. The two firing sites above close that gap, each armed without depending on an optional call: the pre-merge site is armed by the merge dispatch itself — `pre_merge_gate merge` is the only route to the merge verb, so a merge cannot happen without the check having run and passed — and the completion boundary is an unconditional state assertion. The `5-execute → 6-finalize` transition is **not** a firing site — it inlines `phase_handshake verify --phase 5-execute --strict`, which detects drift on the captured row but does not raise `blocking_findings_present` (that raise fires only at `phase == '6-finalize'`, and the functional-review and code-review findings the gate catches are filed *during* finalize, after this boundary).

### qgate aggregation contract

Q-Gate findings live in `qgate-{phase}.jsonl` rather than the canonical `findings/{type}.jsonl` layout — the `qgate` actionable type therefore cannot be reached via the canonical `manage-findings list --type qgate` path (`query_findings` iterates only `FINDING_TYPES`, which excludes `qgate`). The blocking-count helper routes the `qgate` actionable entry through `_query_pending_qgate_count_aggregated` which loops `QGATE_PHASES` and sums each per-phase `qgate list --phase {p} --resolution pending` result. Producer-mismatch findings filed by `add_qgate_finding(...)` from `github_pr.py` / `gitlab_pr.py` / `sonar.py` / `_build_shared.py` therefore block the boundary regardless of which phase they were filed under.

For the full invariant capture / verify mechanics, the row schema, and the structured error envelope: [`plan-marshall/references/phase-handshake.md`](../../plan-marshall/references/phase-handshake.md).

## Extension Contract

Per-domain `ext-triage-{domain}` skills declare the decision-grounding knowledge for the triage extension point. The contract scope covers `pr-comment` and `sonar-issue` finding types — both are dispatched through `ext-triage-{domain}` by the consumer-side flow above.

Each implementor `ext-triage-{domain}` skill ships four standards documents:
- `severity.md` — severity guidelines (when to fix vs suppress vs accept by severity).
- `suppression.md` — domain-specific suppression annotation syntax.
- `acceptable-to-accept.md` — criteria for ACCEPT outcomes that do not need a fix.
- `pr-comment-disposition.md` — per-domain disposition table for PR comments (FIX vs reply-and-resolve vs escalate).

Active implementors:

| Bundle | Skill | Domain |
|---|---|---|
| `pm-dev-java` | `ext-triage-java` | java |
| `pm-dev-frontend` | `ext-triage-js` | javascript |
| `pm-dev-python` | `ext-triage-python` | python |
| `pm-dev-oci` | `ext-triage-oci` | oci-containers |
| `pm-documents` | `ext-triage-docs` | documentation |
| `pm-requirements` | `ext-triage-reqs` | requirements |
| `pm-plugin-development` | `ext-triage-plugin` | plan-marshall-plugin-dev |

For the formal extension contract, the resolver path, and the implementation pattern: [`extension-api/standards/ext-point-triage.md`](../../extension-api/standards/ext-point-triage.md).

## Cross-References

| Sub-domain | Source of truth |
|---|---|
| Storage tree, CLI surface, dedup semantics | [`manage-findings/SKILL.md`](../../manage-findings/SKILL.md) |
| JSONL schema, type taxonomy, severity values, resolution model | [`manage-findings/standards/jsonl-format.md`](../../manage-findings/standards/jsonl-format.md) |
| Per-producer CLI surface | [`workflow-integration-github/SKILL.md`](../../workflow-integration-github/SKILL.md), [`workflow-integration-gitlab/SKILL.md`](../../workflow-integration-gitlab/SKILL.md), [`workflow-integration-sonar/SKILL.md`](../../workflow-integration-sonar/SKILL.md), [`build-pyproject/SKILL.md`](../../build-pyproject/SKILL.md), [`build-maven/SKILL.md`](../../build-maven/SKILL.md), [`build-gradle/SKILL.md`](../../build-gradle/SKILL.md), [`build-npm/SKILL.md`](../../build-npm/SKILL.md) |
| Per-consumer step list | [`automatic-review/SKILL.md`](../../automatic-review/SKILL.md), [`phase-6-finalize/workflow/sonar-roundtrip.md`](../../phase-6-finalize/workflow/sonar-roundtrip.md), [`workflow-pr-doctor/standards/automated-review-lifecycle.md`](../../workflow-pr-doctor/standards/automated-review-lifecycle.md) |
| Invariant capture / verify plumbing, row schema, structured error envelope | [`plan-marshall/references/phase-handshake.md`](../../plan-marshall/references/phase-handshake.md) |
| Extension contract, implementor list, resolver | [`extension-api/standards/ext-point-triage.md`](../../extension-api/standards/ext-point-triage.md) |
| Verify-stage contract (producer `verification_profile`, `rejected` resolution, lifecycle) | [`extension-api/standards/ext-point-verify.md`](../../extension-api/standards/ext-point-verify.md) |
| Glossary entries (finding, Q-Gate, assessment) | [`glossary.md`](glossary.md) |
| Data-layer overview | [`data-layer.md`](data-layer.md) |
| Manage-* contract (TOON / errors / etc.) | [`manage-contract.md`](manage-contract.md) |
