# Upgrade Flow

The `upgrade` verb runs the full post-change reconciliation in ONE flow after a
change: bootstrap the executor from the newest plugin cache, regenerate the target tree and/or executor, reconcile `marshal.json` and
migrate the architecture descriptors, verify, then run the existing landing cycle. The verb is pure orchestration glue
over already-shipped machinery — it FIRST calls the deterministic planner
`upgrade.py plan`, which bootstraps the serving executor against the newest
plugin-cache version (regenerating when stale) and then emits the fixed four-stage plan with per-stage gate
dispositions AND per-stage `sub_steps`, then drives each stage's existing
machinery honoring those dispositions.

The plan is **project-kind aware**. A `meta` project (the plan-marshall
meta-project itself) regenerates the `target/claude` tree AND the executor and
verifies with executor preflight AND a content-drift report; a `consumer`
project (a downstream project that consumes plan-marshall) gates on plugin-cache
freshness, regenerates ONLY the executor, and verifies with executor preflight
ONLY — the meta-only sub-steps (`marketplace/targets/generate.py` in Stage 1,
`content_drift_cli.py` in Stage 3) are absent from a consumer plan and MUST NOT
be attempted. Both kinds end Stage 1 with the plugin-cache retention sweep. The
planner detects the kind or is told it explicitly; this flow runs exactly the
`sub_steps` the plan emitted for the resolved kind. The single entry that is
consumer-only — `cache-freshness-check` — and the reason for that asymmetry are
documented in § "Meta/consumer cache-freshness asymmetry" below.

This reference is loaded from two entry points (see [`../SKILL.md`](../SKILL.md)):
Main Menu option 6 ("Upgrade"), and the `upgrade` early verb check (which passes
the `integrate` value from `/marshall-steward upgrade [integrate=true]`).

`{repo_root}` below is the main-checkout repository root the steward is running
against. All git invocations use the explicit `git -C {repo_root} …` form (never
`cd {repo_root} && git …`), all mutations go through scripts (never hand-edits),
and all CI/PR operations go through the `tools-integration-ci:ci` abstraction
(never `gh`/`glab` directly).

## Exit-code convention for every script call

The exit-code contract for every `python3 .plan/execute-script.py` call in this document — of EVERY notation, not only `manage-*` — is stated once in [`tools-script-executor/standards/exit-code-convention.md`](../../tools-script-executor/standards/exit-code-convention.md); it is not restated here.

## The four stages

The four stages and their order are fixed. Each stage runs the `sub_steps` the
plan emitted for the resolved `project_kind`; the meta/consumer matrix below
names them (Stages 2 and 4 are kind-invariant, Stages 1 and 3 drop meta-only
sub-steps on a consumer).

```text
  Stage 1  regenerate-targets   meta:     regenerate-target-tree + regenerate-executor  [mutating]
                                          + cache-retention-sweep
                                consumer: cache-freshness-check + regenerate-executor
                                          + cache-retention-sweep
                                └─ nested gate: cache-retention-prune (still prompts)
  Stage 2  reconcile-config     both:     reconcile-marshal-json [mutating]
                                          + review-held-defaults + migrate-bot-lists
                                          + validate-bot-lists
                                          + migrate-architecture-descriptors
                                └─ nested gate: build-map re-seed (still prompts)
  Stage 3  verify               meta:     executor-preflight + content-drift-report     [read-only]
                                consumer: executor-preflight
  Stage 4  land                 both:     run-landing-cycle                             [mutating]
                                └─ nested gates: land/leave + branch-reuse (still prompt)
```

## Step 0: Bootstrap the executor, then obtain the stage plan

Step 0 does **not** require a working `.plan/execute-script.py`.

**Recovery first — a missing or broken executor.** When `.plan/execute-script.py`
is absent, or invoking it fails with a `ModuleNotFoundError` (the executor still
points at a pruned or partial cache), do NOT hand-repair it and do NOT stop.
The executor's own failure output prints the exact recovery command — the newest
cache's `generate_executor.py recover --project-dir <checkout> --target
<active-target>` — and that command needs no working executor. Run it verbatim:
it finds the newest cache, probes, regenerates, and re-probes.

From a checkout that carries the sources, the same entry runs by its
repository-relative path:

```bash
python3 marketplace/bundles/plan-marshall/skills/tools-script-executor/scripts/generate_executor.py recover --project-dir . --target <active-target>
```

In a consumer checkout the executor's printed command names the newest deployed
cache's `{newest_cache}/skills/tools-script-executor/scripts/generate_executor.py`;
run the printed command as-is.

`recover` reports `action: regenerated` only after the regenerated executor
passes its own import probe. A regenerated executor that still fails to import
reports `action: regenerate_failed` with the probe's reason, never
`regenerated`. Both the repository-relative and the deployed bundle-relative
forms are on the shared R5 allow-list. Once the executor is restored, continue
with the normal call below — restoring it first is what makes every downstream
stage resolve current-version scripts.

**Normal — the executor resolves.** Validate the serving executor against the
newest plugin-cache version and report its currency BEFORE requesting the stage
plan — a stale executor resolves every downstream stage to stale scripts:

```bash
python3 .plan/execute-script.py plan-marshall:marshall-steward:upgrade plan --integrate {integrate} --project-kind auto
```

The `plan` verb **always validates** the serving executor; whether it may
**rewrite** a merely-stale one is gated on `--bootstrap`, which defaults to
`false`. A plain run therefore REPORTS a stale executor (`action:
regenerate_required`, with a consent-prompting `warning`) and leaves it
untouched — `integrate=false` never rewrites the executor unasked. Pass
`--bootstrap true` to authorise the in-place regeneration.

**Allow the regeneration its time.** Every call that can regenerate the executor
(`recover`, `plan` with `--bootstrap true` or over a missing or broken executor,
and the direct `generate` of Stage 1) runs with a Bash timeout of 600000 ms. An
upgrade that changes a shared module re-derives every script surface, which takes
minutes, longer than the default Bash timeout.

Pass the resolved `integrate` value (`true` when the invocation carried
`integrate=true`, otherwise `false`) and `--project-kind auto` (the planner
detects `meta` vs `consumer` from the cwd via a read-only
`marketplace/targets/generate.py` + `marketplace/bundles/` presence check; pass
`meta` or `consumer` explicitly to override the detection).

See the [`../SKILL.md`](../SKILL.md) Canonical invocations (`upgrade — plan`) for
the verb shape. Parse the returned top-level `project_kind`, the `bootstrap`
block, and the `stages[4]{order,key,name,mutating,top_level_gate,nested_gates,sub_steps}` list.

The `bootstrap` block reports `action` (`fresh` | `regenerated` |
`regenerate_required` | `no_cache` | `regenerate_failed` | `unknown`), the
compared `executor_version` / `newest_cache_version`, and a `warning`. A
non-empty `warning` names why the executor cannot serve current scripts instead
of a silently stale run. A skill/planner version split — the installed skill
surface and the planner disagree on the version — carries its remedy: re-sync
the plugin cache (`/plugin update plan-marshall`), reload the session plugin set
so the refreshed cache is visible (resolve the harness-appropriate directive
through `platform_runtime session reload-directive`), then re-request the stage
plan so the skill docs and the planner resolve one version. An observed import
failure names the failure and the restore from the newest cache; the
regeneration is its remedy. `regenerate_failed` carries the generator's own
reason (a timeout included) and its remedy: run the generator directly, as Stage
1's `regenerate-executor` does, then re-request the stage plan. Surface the
warning verbatim before driving any stage, and follow a split's remedy: the plan
just emitted was produced by a planner whose currency is unproven.

Each stage's `top_level_gate` is the disposition this flow honors below: `prompt`
(ask before running the stage) or `suppressed` (run without the top-level
prompt). Each stage's `sub_steps` is the exact ordered list of sub-steps to run
for the resolved kind — run exactly those, and never a sub-step absent from the
emitted list (a `consumer` plan omits the meta-only sub-steps).

## Gate contract

- **Plain mode** (`/marshall-steward upgrade`) — every stage's `top_level_gate`
  is `prompt`. Before running each of the four stages, present a top-level gate
  `AskUserQuestion` (Proceed / Skip this stage / Abort the upgrade).
- **`integrate=true`** (`/marshall-steward upgrade integrate=true`) — every
  stage's `top_level_gate` is `suppressed`. Run all four stages end-to-end
  WITHOUT the top-level prompts.
- **`integrate=true` suppresses ONLY the four top-level stage gates.** The
  **nested** gates are `integrate`-invariant and STILL prompt under
  `integrate=true`: the Stage 1 `cache-retention-prune` gate, the Stage 2
  `build-map` re-seed gate, and the Stage 4 landing land/leave + branch-reuse
  gates. `integrate=true` is therefore **not** a
  globally-unattended mode — it collapses the four stage-boundary prompts, not
  the safety gates that guard destructive or hand-editable state.
- **Do NOT modify the reused sub-flows to add suppression.** The reused
  machinery (the `build-map` drift gate, `landing-cycle.md`) keeps its own
  prompts exactly as-is; this flow never edits those sub-flows to honor
  `integrate`.

### Per-stage top-level gate

For each stage, before running its machinery:

- **`top_level_gate: prompt`** — present:

  ```text
  AskUserQuestion:
    question: "Run upgrade Stage {order} — {name}?"
    header: "Upgrade — Stage {order}"
    options:
      - label: "Proceed"
        description: "Run this stage's machinery"
      - label: "Skip this stage"
        description: "Move to the next stage without running this one"
      - label: "Abort"
        description: "Stop the upgrade; report the partial state"
    multiSelect: false
  ```

  - **Proceed** → run the stage.
  - **Skip this stage** → move to the next stage.
  - **Abort** → follow "Partial-failure and abort handling" below.

- **`top_level_gate: suppressed`** → run the stage without prompting.

## Stage 1: regenerate-targets (mutating)

Honor the Stage 1 top-level gate, then run exactly the Stage 1 `sub_steps` the
plan emitted for the resolved kind:

- **`cache-freshness-check`** (consumer only — absent from a meta plan) — the
  fail-closed gate that establishes the precondition `regenerate-executor`
  depends on: that the plugin cache the generator reads is current with the
  marketplace clone. It is Stage 1's FIRST sub-step because it is
  `regenerate-executor` that reads the (possibly unrefreshed) cache. The verb is
  read-only and mutates nothing:

  ```bash
  python3 .plan/execute-script.py plan-marshall:marshall-steward:cache_freshness check
  ```

  See the [`../SKILL.md`](../SKILL.md) Canonical invocations
  (`cache_freshness — check`) for the verb shape. Parse `freshness`,
  `refuses_upgrade`, `compared_against`, and `remediation`. `compared_against`
  names the scope the verdict was computed over, and a `fresh` verdict MUST be
  reported with that scope attached — "current with the local marketplace clone",
  never a bare "the cache is current", which would read as an upstream-currency
  claim this verb has no leg to make. The verdict set is exactly three-valued
  and there is **no** age-based, mtime-based, or otherwise-inferred fallback that
  downgrades an unsubstantiable verdict to a guess:

  | `freshness` | Meaning | `refuses_upgrade` | Action |
  |-------------|---------|-------------------|--------|
  | `fresh` | The cache is at or ahead of the marketplace-clone manifest version | `false` | Continue to `regenerate-executor` |
  | `stale` | The cache is BEHIND the clone manifest — the consumer never refreshed | `true` | STOP the upgrade; surface `remediation` verbatim |
  | `unknown` | No cache root or clone manifest resolvable — the verdict cannot be substantiated | `true` | STOP the upgrade; surface `remediation` verbatim |

  `unknown` is terminal and refusing, never a vacuous `fresh` (ADR-009). On
  either refusing verdict, follow "Partial-failure and abort handling" below and
  report the emitted `remediation`, which names the operator commands verbatim:
  run `/plugin update plan-marshall` to update the installed plugin in place
  (non-destructive — no uninstall or reinstall), then verify the update landed by
  running `/plugin` and confirming plan-marshall reports the expected version,
  then reload the session's plugin set so the refreshed cache is actually visible
  to it — the plugin registry is pinned at session start, so a session that skips
  the reload keeps reading the pre-update cache. Resolve the harness-appropriate
  directive through `platform_runtime session reload-directive` (on Claude it is
  `/reload-plugins`; on OpenCode the seam returns a `no-op` whose alternative is a
  full session restart). Re-run `/marshall-steward upgrade` afterwards.

  Note the division of labour with Stage 3's `executor-preflight`: preflight
  compares the executor's stamp against a LOCAL manifest and answers "is my
  executor consistent with my cache?"; it is structurally incapable of seeing
  cache-versus-clone skew. This sub-step owns THAT question — is the cache current
  with the local marketplace clone? — and preflight is unchanged. Neither sub-step
  has an upstream leg: whether the clone itself is current with the actual upstream
  is not verified here, and the `cache_freshness` verdict stamps
  `compared_against` to declare that scope: `local_clone_manifest` on a versioned
  cache, `installed_manifest` on a flat install (whose cache version is read from
  the installed `dist-manifest.json` itself). A `fresh` verdict is therefore a
  clone-currency claim (or, on a flat install, an internal-consistency claim),
  never an upstream-currency one; keeping the clone current with upstream (a
  separate `/plugin marketplace update`) is an operator action this gate does not
  perform.

- **`regenerate-target-tree`** (meta only — absent from a consumer plan) —
  regenerate the target tree for the project's target:

  ```bash
  ./pw generate-claude
  ```

  (or `./pw generate-antigravity`, `./pw generate-opencode` depending on the active target).

  Always go through the `./pw` wrapper — `uv` is installed only into the
  project-local `.pyprojectx/` tree and is not on `PATH`, so a bare `uv run …`
  fails outside it. The target aliases carry the
  `--target {target} --output target/{target}` arguments.

- **`regenerate-executor`** (both kinds) — regenerate the executor. Invoke the
  post-change `generate_executor.py` **directly, by its resolved script path**
  — NOT through the `.plan/execute-script.py` proxy — so a recovery run works
  even when the currently-installed executor is broken and cannot proxy at all.
  Resolve the script path per kind: meta uses the marketplace-source generator
  (`marketplace/bundles/plan-marshall/skills/tools-script-executor/scripts/generate_executor.py`);
  consumer uses the newest cache-version generator under the plugin cache, whose
  currency is established by the `cache-freshness-check` sub-step above — this
  sub-step establishes nothing itself and asserts no precondition of its own. Run
  its `generate` verb directly, with a Bash timeout of 600000 ms (Step 0):

  ```bash
  python3 {resolved_generate_executor_path} generate
  ```

  See the `tools-script-executor` Canonical invocations (`generate_executor` →
  `generate`) for the verb shape. The generator's own self-check — the
  TEMPLATE_FORMAT_VERSION handshake, the unsubstituted-placeholder residue
  guard, and the `py_compile` self-check with atomic write — makes every regen
  path fail-safe regardless of how it is invoked: a malformed generation is
  refused with `status: error` and the pre-existing working executor is left
  byte-identical, so a regeneration can never leave a corrupt executor in place.

- **`cache-retention-sweep`** (both kinds) — prune the superseded plugin-cache
  version dirs the executor regeneration leaves behind. Run the DRY RUN first; it
  mutates nothing and reports the full keep/remove partition:

  ```bash
  python3 .plan/execute-script.py plan-marshall:marshall-steward:cache_retention sweep
  ```

  See the [`../SKILL.md`](../SKILL.md) Canonical invocations
  (`cache_retention — sweep`) for the verb shape. Parse `kept`, `removed`,
  `removed_count`, and `summary_message`. The keep-set is a strict UNION: a
  version dir is removed only when NO rule keeps it, so every `kept` row names
  the first keep-rule that fired and a run that removed nothing still explains
  itself. The two operator knobs are
  `system.retention.plugin_cache_keep_versions` (`N`, default `5`) and
  `system.retention.plugin_cache_keep_days` (`D`, default `3`) — see
  [`manage-config` data-model.md](../../manage-config/standards/data-model.md)
  § Retention Fields for their types, defaults, and the union semantics. The
  report echoes the resolved pair plus its `knob_source`, so a surprising
  keep-set is diagnosable without reading the config.

  **Nested gate — `cache-retention-prune` (STILL prompts under
  `integrate=true`).** The destructive apply is never automatic. When
  `removed_count > 0`, show the `removed` rows, then prompt:

  ```text
  AskUserQuestion:
    question: "Remove {removed_count} superseded plugin-cache version dir(s)?"
    header: "cache-retention-prune"
    options:
      - label: "Yes, prune"
        description: "Unlink the version dirs no keep-rule retained"
      - label: "No, keep everything"
        description: "Leave the cache untouched (the dry-run report stands)"
    multiSelect: false
  ```

  - **Yes** → apply the sweep:

    ```bash
    python3 .plan/execute-script.py plan-marshall:marshall-steward:cache_retention sweep --apply
    ```

  - **No** → leave the cache untouched.

  When `removed_count == 0` there is nothing to prune; report
  `summary_message` and continue without prompting. This nested gate prompts even
  when `integrate=true` suppressed the Stage 1 top-level gate.

A `consumer` plan runs `cache-freshness-check`, `regenerate-executor`, and
`cache-retention-sweep`; the meta-only `marketplace/targets/generate.py`
sub-step is absent from its `sub_steps` and MUST NOT be attempted (a consumer has
no marketplace source tree). A `meta` plan runs `regenerate-target-tree`,
`regenerate-executor`, and `cache-retention-sweep`; `cache-freshness-check` is
absent from its `sub_steps`.

> **Reload directive after executor regeneration.** Regenerating the executor may
> change the emitted agent set, and the registry is session-pinned at session
> start — so the running session must pick up the new artifacts. After this stage
> (when the executor was regenerated), resolve the harness-appropriate directive
> through the platform-runtime seam and surface it verbatim to the operator:
>
> ```bash
> python3 .plan/execute-script.py plan-marshall:platform-runtime:platform_runtime session reload-directive
> ```
>
> On Claude the seam returns `/reload-plugins` (which picks up the regenerated
> executor / agent set live — only registered monitors would force a full
> restart, and plan-marshall registers none); on Antigravity or OpenCode it returns a `no-op`
> whose alternative is a full session restart. See [`../SKILL.md`](../SKILL.md) §
> "Session Reload Directive After Executor / Agent Changes" for the WHY the
> registry is session-pinned.

## Meta/consumer cache-freshness asymmetry

The Stage 1 asymmetry is exactly one entry wide, and it is deliberate:

| Kind | Gains `cache-freshness-check` | Gains `cache-retention-sweep` + `cache-retention-prune` |
|------|-------------------------------|----------------------------------------------------------|
| `meta` | **No** | Yes |
| `consumer` | **Yes** | Yes |

**Why the freshness gate is consumer-only.** The meta project keeps its own
plugin cache current through `project:finalize-step-sync-plugin-cache`, which
runs at the end of every plan's finalize phase and mirrors the freshly-generated
`target/claude/` tree into the cache. That step is **meta-project-only** (the
finalize-time counterpart of the meta project's `/sync-harnesses` command — a
project-local, meta-repo-only surface, not bundle content): it is a project-local skill under
project skill roots, registered in the meta project's own `marshal.json`, and
consumer projects neither ship it nor have it seeded. So the mechanism that keeps
the meta cache fresh is invisible to — and does not cover — a consumer, whose
cache is refreshed only when the operator explicitly runs
`/plugin update plan-marshall` and then reloads the session's plugin set so the
refreshed cache becomes visible to the running session. A consumer therefore has a real
"my cache silently fell behind" failure mode that meta does not, which is exactly
the failure the freshness gate refuses on. Adding the gate to the meta kind would
gate on a condition meta's own finalize pipeline already guarantees.

**Why the retention sweep applies to both.** Cache-version accumulation is not
asymmetric: both kinds regenerate the executor against the same versioned cache
tree and both leave superseded version dirs behind. The sweep and its
`cache-retention-prune` gate therefore run for both kinds.

## Stage 2: reconcile-config (mutating)

Honor the Stage 2 top-level gate, then run exactly the Stage 2 `sub_steps` the
plan emitted. That list is kind-invariant — `reconcile-marshal-json`, then
`review-held-defaults`, then `migrate-bot-lists`, then `validate-bot-lists`,
then `migrate-architecture-descriptors` — and all five
sub-steps are expanded below, in that order. The
prose enumerates the emitted set: a sub-step the planner emits but this section
never names is one a reader completes the documented upgrade without ever
running.

### Sub-step `reconcile-marshal-json`

Reconcile `marshal.json`. Run the three reconcile verbs in order —
`sync-defaults` then `steps-sort` then, LAST, `normalize-keys`:

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config sync-defaults --backfill-bot-roster
```

The upgrade passes **`--backfill-bot-roster`** because seeding the standard reviewer
roster is an upgrade-time migration act. A plain `sync-defaults` run anywhere else —
the wizard's silent materialize step, the re-run remediation pass — omits the flag
and therefore never writes a `required_bots` / `optional_bots` the operator has not
answered; only this Stage-2 call opts in, seeds the standard roster into a
never-answered `plan-marshall:automatic-review` block, and records
`bot_lists_provenance: migrated`. See the `manage-config` `sync-defaults` workflow
for the flag contract and [`../../manage-config/standards/data-model.md`](../../manage-config/standards/data-model.md)
for the provenance contract.

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config steps-sort
```

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config normalize-keys
```

See the `manage-config` Canonical invocations (`sync-defaults`, `steps-sort`,
`normalize-keys`) for the verb shapes. All three are idempotent and byte-stable on
an already-current config.

What `normalize-keys` is in this sequence for is **presence, not placement**:
`sync-defaults` and `steps-sort` are conditional writes — they persist only when
they actually change something — so on a config whose only drift is a
non-canonical top-level key order NEITHER writes and the order is never
corrected. `normalize-keys` is the **unconditional** top-level canonicalizer: it
always re-writes in canonical order, which is why the sequence has to contain it
at all.

**Its position among the three does not change the resulting key order.** Every
write to `marshal.json` — from any of the three verbs — goes through
`save_config`, which imposes the canonical top-level order on the way out. So
whichever verb happens to write last has already produced a canonically-ordered
file, and moving `normalize-keys` earlier or later leaves the resulting order
identical. It is written last here only for readability. The Stage-2 order test
asserts this sequence, and what it pins is that all three verbs are present and
run — not that their order affects the outcome. (The Re-Run Remediation Pass step
(a) in [`../SKILL.md`](../SKILL.md) states the same thing about its own ordering;
the two documents agree.)

When `normalize-keys` returns `status: warning` with a non-empty
`unrecognized_keys`, surface that list to the operator: those top-level keys are
absent from the canonical order and were preserved but appended out of position (a
stray or consumer-added block) rather than dropped.

### Sub-step `review-held-defaults`

Run immediately after the three reconcile verbs, before `migrate-bot-lists`.
This is an agent-executed sub-step (no script subcommand): read the
`held_for_ask` / `re_added` buckets off the `sync-defaults` report returned
by the immediately-preceding reconcile call IN THE SAME RUN — never a
re-run's report, which recomputes from the live maps and returns empty
buckets for ids already answered:

- `held_for_ask[]` — curated-but-never-removed gaps: a present step map that
  never carried the step id was NOT expanded with it. The id is held for the
  ask-before-add gate, never auto-added.
- `re_added[]` — gaps that cross an explicit operator `remove-step` (the id is
  in the phase's `removed_steps` list). Each entry names the crossed decision
  (`<dotted-path> (crosses operator removal)`), so a re-add crossing an
  operator decision never reads as a routine addition.

Word the operator prompt identically to the sync report: `re-add` for an entry
in `re_added`, `new default` for an entry in `held_for_ask`. Ask once per
newly-discovered not-yet-selected step; an explicit operator answer adds the
step via `add-step` (which clears the removal record), and a prior removal
survives the upgrade untouched because `sync-defaults` is atomic-once-present
on both step maps. When both buckets are empty there is nothing to ask and the
sub-step is a no-op.

### Sub-step `migrate-bot-lists`

Run after `review-held-defaults` and before the `build-map` drift gate below,
matching the emitted order:

```bash
python3 .plan/execute-script.py plan-marshall:marshall-steward:upgrade migrate-bot-lists
```

A one-shot legacy auto-map of the retired `enabled_bots` knob onto the two-list
participation model (`required_bots` / `optional_bots`) on the
`plan-marshall:automatic-review` step. It takes no arguments and is
**self-disarming**: once the legacy key is gone and no retired kind remains the verb is a
no-op success, so re-running the upgrade flow is always safe. It also SAVES a roster that
names a retired kind: the strip is reported as `state: retired_stripped`, so a consumer
whose configuration still names the withdrawn bot loses the name even though it has no
legacy key left. A strip that emptied `required_bots` re-seeds `coderabbit` and records
`reseeded_required: true`, because a project is never left with no required reviewer. An
operator answer already recorded in the new keys WINS — the migration removes only the
stale legacy key and keeps `bot_lists_provenance: answered`, except when the strip
emptied that answered `required_bots`: the value it replaces no longer exists, so the
re-seed records `migrated`. See the
`marshall-steward` Canonical invocations (`upgrade migrate-bot-lists`) for the verb shape
and `upgrade.py`'s `migrate_bot_lists` docstring for the five exhaustive input states.

Reaching Stage 3 without running this sub-step is the concrete loss it guards: a
project carrying a legacy `enabled_bots` value completes the upgrade with the
retired knob still in `marshal.json` and neither participation list seeded.

### Sub-step `validate-bot-lists`

Run after `migrate-bot-lists` and before the `build-map` drift gate below,
matching the emitted order:

```bash
python3 .plan/execute-script.py plan-marshall:marshall-steward:upgrade validate-bot-lists
```

A read-only report of every `required_bots` / `optional_bots` token on the
`plan-marshall:automatic-review` step that matches no registered reviewer. It runs
AFTER the migration because the migration is what may have just seeded
`required_bots` from a legacy `enabled_bots` value — a value written before the
registry had its current membership, and therefore the likeliest source of a name
no reviewer answers to.

It **reports and never rewrites**: no token is dropped and no list is rejected.
Surface the result to the operator rather than acting on it:

- **`state: clean`** — every checked token is registered. Report it WITH
  `checked_count`, never as a bare "the reviewer configuration is fine": a clean
  verdict over zero configured tokens is not the same claim as a clean verdict
  over three, and the count is what tells them apart.
- **`state: unknown_tokens`** — show `unknown_tokens` alongside `known_bot_kinds`.
  The kind set is the remedy, not decoration: the operator has to pick the
  corrected name out of it. The fix is an edit to `required_bots` /
  `optional_bots`; this flow performs no edit of its own and continues to Stage 3
  either way.
- **`state: noop`** — nothing was checked (no `marshal.json`, or no
  `plan-marshall:automatic-review` step). Report `detail` and continue. Do NOT
  report this as clean, and do NOT substitute a `checked_count` of `0` — the shape
  carries no count precisely so an unchecked run cannot read as a checked one.

See the [`../SKILL.md`](../SKILL.md) Canonical invocations
(`upgrade validate-bot-lists`) for the verb shape and the full emitted-field list,
and
[`../../automatic-review/standards/bot-participation-contract.md`](../../automatic-review/standards/bot-participation-contract.md)
for the non-participation state an unregistered name resolves to at the merge
gate — that taxonomy lives there and is not restated here.

Reaching Stage 3 without running this sub-step is the concrete loss it guards: a
project whose reviewer configuration names a reviewer the registry has never heard
of completes the upgrade reporting nothing, and learns about it only when a
finalize run stalls at the participation barrier — after a pull request exists,
where the same one-line config edit costs a full re-review cycle.

### Sub-step `migrate-architecture-descriptors`

Run after `validate-bot-lists` and before the `build-map` drift gate below,
matching the emitted order. It runs for **both** project kinds: every project
that was ever discovered carries a `.plan/project-architecture/` tree an older
tool version may have written under an older contract.

This sub-step is the sanctioned home of the architecture-descriptor tool
migration. A plan's `architecture-refresh` finalize step writes only the
plan-attributable part of a `discover --force` rewrite and leaves every
migration class unwritten; this sub-step writes exactly the migration part, so
the migration lands on the steward's own PR and never rides along on a plan's.
The delta classes, their attribution and the verdicts they reduce to are
published once, in
[`manage-architecture/standards/manage-api.md`](../../manage-architecture/standards/manage-api.md)
§ discover — see that section; this sub-step consumes the verdict and does not
restate the table.

**(1) Refuse to mix in uncommitted descriptor edits.** Check the descriptor tree
first:

```bash
git -C {repo_root} status --porcelain .plan/project-architecture
```

When the output is non-empty, report the sub-step **skipped because uncommitted
descriptor edits are present** and continue with the next Stage 2 step. Never
run the migration over them: the migration's write would carry those edits into
the steward's PR under a migration it did not cause, and a later reader could
not tell the two apart.

**(2) Write the migration projection.**

```bash
python3 .plan/execute-script.py plan-marshall:manage-architecture:architecture \
  --project-dir {repo_root} discover --force --apply migration
```

Parse `attribution`, `applied`, `delta_classes[]{class,attribution,module_count}`,
`unclassified_fields[]{document,field}`, `unresolved_key_packages[]{module,key}`,
`unresolved_key_packages_count` and `modules_examined`, then branch on
`attribution` and report the outcome:

- **`no_baseline`** — the project was never discovered, so there is nothing to
  migrate. Report a no-op.
- **`clean`** — the regenerated tree carries nothing the on-disk tree lacks.
  Report a no-op together with `modules_examined`, so the clean verdict states
  how many modules it covered.
- **`plan_attributable`** — only structural drift, which is a plan's to commit,
  not the steward's. Nothing was written; report the plan classes as structural
  drift left for a plan finalize.
- **`migration_only`** / **`mixed`** — the migration classes were written
  (`applied: migration`; `none` when the projection already equals the on-disk
  tree). Report the migration classes and `unresolved_key_packages_count`, and
  list `unresolved_key_packages[]`: each is a `key_packages` key the migration
  kept dotted, which an operator resolves with `architecture enrich package`.
  On `mixed`, also report the plan classes as structural drift left for a plan
  finalize — they were not written.
- **`undecidable`** — at least one difference no class explains. Nothing was
  written; report `unclassified_fields[]` so the operator can see which fields
  the tool could not attribute.

**(3) Gate a written migration on the regression check.** When `applied` is
`migration`, compare the migrated tree against the committed `HEAD` baseline:

```bash
python3 .plan/execute-script.py plan-marshall:manage-architecture:architecture \
  --project-dir {repo_root} descriptor-regression-check --pre-ref HEAD
```

- **`status: error`** — the check could not run, so nothing is known about the
  migrated tree; this is NOT a regression verdict. The payload carries none of
  the success-response fields to name — the error shapes are documented in
  `manage-architecture/standards/client-api.md` § descriptor-regression-check.
  STOP the flow per "Partial-failure and abort handling" below, reporting the
  payload's `error` field together with the rest of the payload, and leave the
  migrated descriptor uncommitted in the working tree for the operator to
  inspect.
- **`regressive: true`** — the migration lost curated content. STOP the flow per
  "Partial-failure and abort handling" below, naming the `violations[].field`
  values, and leave the migrated descriptor uncommitted in the working tree for
  the operator to inspect.
- **`regressive: false`** — report `migrations[]`, `unresolved_keys[]` and
  `examined_fields` together with `modules_examined` and `modules_unreadable[]`,
  so the green verdict names both what it covered and what it could not read.

When `applied` is `none`, nothing was written and there is nothing to check.

**(4) Leave the migration for Stage 4.** This sub-step creates no commit of its
own. The written migration stays in the working tree and lands through Stage 4's
existing landing cycle together with the upgrade's other changes, on the
plan-less `chore/` branch PR — never on a plan's PR.

Reaching Stage 3 without running this sub-step is the concrete loss it guards: a
project whose descriptors predate the current contract keeps that migration
pending, and the next plan's finalize is left holding a delta it must refuse to
commit.

### Nested gate — `build-map` re-seed (STILL prompts under `integrate=true`)

The gate belongs to the stage, not to any one sub-step: it runs once, after every
Stage 2 sub-step above has settled.
Compute the drift between the persisted `build.map` and the live-tree derivation,
then gate any re-seed behind an `AskUserQuestion` so deliberate hand-edits are
never clobbered — the same read-only drift gate the Re-Run Remediation Pass step
(c) uses (see [`../SKILL.md`](../SKILL.md)):

```bash
python3 .plan/execute-script.py plan-marshall:manage-config:manage-config build-map drift
```

- **`in_sync: true`** → no drift; continue silently.
- **`in_sync: false`** → show the added/removed-glob diff, then prompt:

  ```text
  AskUserQuestion:
    question: "The persisted build.map differs from the live-tree derivation. Re-seed it?"
    header: "build.map drift"
    options:
      - label: "Yes, re-seed"
        description: "Overwrite build.map with the live derivation"
      - label: "No, leave as-is"
        description: "Keep the persisted build.map (preserves deliberate hand-edits)"
    multiSelect: false
  ```

  - **Yes** → re-seed via the force path:

    ```bash
    python3 .plan/execute-script.py plan-marshall:manage-config:manage-config build-map seed --force
    ```

  - **No** → leave the persisted `build.map` untouched.

This nested gate prompts even when `integrate=true` suppressed the Stage 2
top-level gate.

### Sub-step `reconcile-standing-rules-bridge`

Run after the `build-map` drift gate, still inside Stage 2. Observe the
standing-rules bridge state on every harness: Claude is a no-op success (its
`CLAUDE.md` baseline is authoritative and carries no bridge file), while
Antigravity and OpenCode check the bridge-owned workspace file
(`.agents/rules/plan-marshall-standing-rules.md` and
`.opencode/rules/plan-marshall-standing-rules.md` respectively) for presence and
its `bridge-version` marker.

Owned-file invariant: bridge writes land only in the bridge-owned file and
never in the installed target-rules file (`plan-marshall-target-rules.md`)
shipped by the bundles via `./install.sh --emit-rules`. The reconcile itself
performs no writes — the setup writers run first and heal a drifted or missing
bridge in the bridge-owned file, leaving a current bridge untouched. A stub the
setup writers could not heal (bridge present without its version marker) is
reported with the re-emit command
`python3 .plan/execute-script.py plan-marshall:platform-runtime:platform_runtime project initial-setup --target {harness}`,
never silent, and a stub an older setup left in the installed target-rules file
is reported as clobbered with the `./install.sh --emit-rules` restore command.
The verdict (already current vs damaged vs missing, with the
re-emit command when owed) is reported alongside the Stage 2 outcome. See
`configure_harness.py` `dispatch_platform_runtime_setup`,
`_reconcile_standing_rules_bridge`, `installed_rules_clobbered` and
`bridge_reemit_command` for the implementation; this prose names the stage, not
the code.

## Stage 3: verify (read-only)

Honor the Stage 3 top-level gate, then run exactly the Stage 3 `sub_steps` the
plan emitted for the resolved kind. Neither sub-step mutates the working tree.

**(a) `executor-preflight`** (both kinds) — executor / config staleness preflight:

```bash
python3 .plan/execute-script.py plan-marshall:tools-script-executor:generate_executor preflight
```

See the `tools-script-executor` Canonical invocations (`generate_executor` →
`preflight`) for the verb shape.

**(b) `content-drift-report`** (meta only — absent from a consumer plan) — the
thin CLI over the content-drift engine. Exit `0` means the emitted
`target/claude/` markdown matches a fresh emit; exit `1` means drift was detected
(or `target/claude` is not generated), with the drifted/missing/orphan paths
named in the TOON report:

```bash
./pw content-drift
```

Go through the `./pw` wrapper for the same reason Stage 1's
`regenerate-target-tree` does: the CLI imports `marketplace.targets`, which pulls
in PyYAML, and that dependency lives in the uv-owned project `.venv` rather than
on the host interpreter. A bare
`python3 marketplace/targets/claude/content_drift_cli.py` therefore fails with
`ModuleNotFoundError: No module named 'yaml'` before reaching any drift logic —
so the wrapper is not a stylistic preference here, it is what makes the command
run.

If drift is reported, the fix is to re-run Stage 1's `generate.py` emit — the
source `.md` files under `marketplace/bundles/` are canonical and MUST NOT be
edited to satisfy the gate.

A `consumer` plan runs only `executor-preflight`; the meta-only
`content-drift-report` sub-step is absent from its `sub_steps` and MUST NOT be
attempted (a consumer has no `marketplace/targets/claude/content_drift_cli.py`).

## Stage 4: land (mutating)

Honor the Stage 4 top-level gate, then run the existing landing cycle AS-IS:

```text
Read references/landing-cycle.md
```

Execute that reference's procedure unchanged. Its nested gates — the land/leave
`AskUserQuestion` and the non-base branch-reuse confirmation — STILL prompt even
when `integrate=true` suppressed the Stage 4 top-level gate. Do NOT modify
`landing-cycle.md` to honor `integrate`.

## Partial-failure and abort handling

The upgrade flow performs **no rollback**. On a stage failure (a stage's
machinery exits non-zero or reports an error) OR an operator **Abort**:

1. **STOP at the failed / aborted stage.** Do NOT run any later stage.
2. **Report the partial state** — which stages completed, which stage stopped
   the flow, and the specific failure (e.g. the failing command and its error).
3. **Report the manual resume path** — any already-completed stages' mutations
   remain on disk (regenerated target/executor, reconciled config, migrated
   architecture descriptors); the operator
   can re-run `/marshall-steward upgrade` after resolving the failure to continue
   from a clean state, or run the remaining stages' machinery by hand.

No stage is un-done. The reconciliation is forward-only.

## End-of-flow behavior

When all four stages complete (or the flow stops per the partial-failure
contract), return control to the steward's end-of-flow behavior:

- Invoked from **Main Menu option 6** → return to Main Menu Page 1.
- Invoked from the **`upgrade` early verb check** → the run ends (the verb
  bypassed the menu).
