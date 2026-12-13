envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-13T17:58:07Z

Forwarded from git-document-repository, epic libraries-iteration-2 (lesson 2026-12-13-16-001, component manage-architecture, category bug).

Title: needs_profile_enrichment never fires for quality-gate: compares executables that differ by the canonical suffix

The canonical command quality-gate cannot reach a Maven profile that only the parent pom declares, although the project sets the two authored keys.

Observed 2026-12-13 in git-document-repository (plan-marshall 0.1.2254, source at 255e9eb02):

- `.plan/marshal.json` carries `build.maven.profiles.map.canonical = pre-commit:quality-gate` and `build.maven.profiles.mutating = pre-commit`. The profile `pre-commit` is declared in `cui-java-parent` 1.5.8 only.
- `enrich_maven_module('git-store', '.')` returns the profile as `quality-gate`, `mutating: true`; `_enrich_module_commands` merges it into `verify -Ppre-commit -pl git-store -am`.
- `architecture resolve --command quality-gate --module git-store` still returns plain `verify -pl git-store -am`, also after `architecture discover --force`.
- Cause: `_needs_profile_enrichment` (manage-architecture `_cmd_client_query.py`, about lines 877-895) compares `_command_executable(commands, 'quality-gate')` with `_command_executable(commands, 'verify')`. Both strings end in `--canonical <name>`, so they differ and the function returns False. The enrichment is never requested for `quality-gate`.

Fix: compare the command arguments without the `--canonical` suffix, or compare the canonical's `verify{pl_arg}` base the way `_build_commands` does (`cmd_map.get('quality-gate') == f'verify{pl_arg}'`). Add a test with a cheap map whose quality-gate and verify differ only in the suffix.

Effect: a plan passes its quality gate without license headers and OpenRewrite (two plans in a row here).
