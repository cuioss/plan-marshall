envelope_version=1
sender_type=orchestrator
sender_id=lessons-routing
epic=live-blockers
kind=finding
created=2026-12-15T15:14:09Z

**Severity:** high
**Bundle:** plan-marshall (manage-architecture)

**Defect.** `quality-gate` never receives a Maven profile that only a parent pom declares. `_needs_profile_enrichment` decides whether to lazily enrich `quality-gate` by testing `executable == verify_exec`, but every executable string ends in its own `--canonical {name}` suffix, so the two strings are never equal and the enrichment is never requested. The gate then silently runs plain `verify`: a false-green quality gate for every consumer whose gate profile (e.g. `pre-commit`) is inherited from a parent pom.

**Ground truth at `4c796d0b8` (re-read by the orchestrator):**
- `marketplace/bundles/plan-marshall/skills/manage-architecture/scripts/_cmd_client_query.py:877-895` — `_needs_profile_enrichment`: `executable = _command_executable(commands, 'quality-gate')`, `verify_exec = _command_executable(commands, 'verify')`, `return verify_exec is not None and executable == verify_exec`.
- `_cmd_client_query.py:807` — `_command_executable` returns the stored executable unchanged (no suffix stripping).
- `marketplace/bundles/plan-marshall/skills/script-shared/scripts/build/_build_shared.py:88-89` — each command string is built as `... --command-args "{args}" --canonical {name}`, so `quality-gate` and `verify` with identical args still differ in the suffix.
- Not run: no resolve was executed here; the consumer reports `architecture resolve --command quality-gate --module git-store` returning plain `verify -pl git-store -am` even after `architecture discover --force`.

**Consumer evidence:** git-document-repository, plan-marshall 0.1.2254: `build.maven.profiles.map.canonical = pre-commit:quality-gate`, `build.maven.profiles.mutating = pre-commit`, profile declared in `cui-java-parent` 1.5.8 only; two plans in a row passed the quality gate without license headers and OpenRewrite.

**Source:** `libraries-iteration-2-012` (lesson 2026-12-13-16-001, component manage-architecture, category bug). Message body in `lessons-routing/inbox/archive/libraries-iteration-2/`.

**Ask:** compare the command arguments without the `--canonical` suffix (or test `cmd_map.get('quality-gate') == f'verify{pl_arg}'` as `_build_commands` does), and add a regression test with a cheap map whose `quality-gate` and `verify` differ only in the suffix.
