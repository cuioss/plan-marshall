# Platform Runtime TOON Contract

Per-operation TOON schemas for all 27 `platform-runtime` operations. Almost every operation returns one of three status variants: `success`, `error`, or `no-op`. The single exception is `session render-title` on a target that renders the title itself — it owns stdout and returns the empty string, documented in its own section below. Parser: `from toon_parser import parse_toon, serialize_toon` from `plan-marshall:ref-toon-format`.

**Invocation pattern**:
```bash
python3 .plan/execute-script.py plan-marshall:platform-runtime:platform_runtime <operation> [args...]
```

---

## Exit-code convention for every script call

The exit-code contract for every `python3 .plan/execute-script.py` call in this document — of EVERY notation, not only `manage-*` — is stated once in [`tools-script-executor/standards/exit-code-convention.md`](../../tools-script-executor/standards/exit-code-convention.md); it is not restated here.

## Common Shapes

### Base success envelope
```toon
status: success
operation: <operation-name>
```

### Base error envelope
```toon
status: error
operation: <operation-name>
error: <error-code>
message: <human-readable explanation>
```

### Base no-op envelope
```toon
status: no-op
operation: <operation-name>
reason: <why the operation is not supported on this target>
alternative: <what the caller can do instead>
```

`no-op` is not an error. The calling skill must continue after receiving `no-op`.

---

## Error Codes

| Code | Meaning |
|------|---------|
| `invalid_scope` | `--scope` not `project` or `global` |
| `invalid_operation` | The operation's required argument is missing or unusable (`protect-path` path), or a direct runtime call names an unknown operation. The CLI routes `--operation` through argparse `choices`, so an unknown value stops there with an argparse rejection before this code can be returned |
| `invalid_check` | `permission analyze --checks` contains an unknown check name |
| `marshal_not_found` | `.plan/marshal.json` missing |
| `prompt_not_found` | `subagent dispatch` could not read the prompt it was asked for, or could not resolve the agent it was asked for. Three misses share the code. (1) The `--prompt-file` path that does not exist or cannot be read. (2) On Claude — the only target that reads the agent file — an `--agent` name no searched root carries; its message names every root it probed. (3) Also on Claude, an `--agent` value in the `{bundle}:{name}` notation; its message says `--agent` takes an agent file stem and names the stem the value would have meant |
| `unknown_target` | `runtime.target` value not in the target registry |
| `unknown_overwrite_key` | `project install-hook --overwrite` names a conflict key the target does not define; rejected fail-closed before any write, so a typo never reads as "do not overwrite" |
| `hook_not_configured` | SessionStart hook not installed; `$CLAUDE_CODE_SESSION_ID` unset |
| `invalid_settings` | Settings file cannot be used as settings — **not only a JSON parse error**. Two shapes reach it: a JSON root that is not an object, and a `permissions` value that is not a list, or a `permission` value that is not an object. Both are valid JSON, so a syntax check does not catch them. Fail-closed before any write, so a malformed file is never clobbered — returned by `permission configure`, `permission fix`, `permission ensure-wildcards`, `permission web-apply` |
| `load_error` | The OpenCode settings file was not read — unparseable JSON or bytes that are not UTF-8. This is the ONE code every unparseable-JSON case carries: a file that cannot be parsed is never `invalid_settings`, and never loaded as an error skeleton and saved over — returned by `permission configure`, `permission fix` (every operation, `protect-path` included), `permission ensure-wildcards`, `permission web-apply` |
| `permission_conflict` | The requested effect cannot be made effective without crossing a later rule whose matched set overlaps the requested one with a different effect the caller did not ask to change; no rule is written and the file is left as it was — returned by `permission configure`, `permission fix`, `permission ensure-wildcards`, `permission web-apply` |
| `wildcard_action_rule` | The grant to remove is decided by a rule whose `action` is the `*` wildcard, so deleting the named rule would not remove the effect; nothing is written — returned by `permission fix` remove |
| `permission_write_failed` | The baseline permission list could not be written during `project initial-setup`, including for an unreadable settings file; setup stops rather than report a configured project |
| `io_error` | The change was computed but the settings file could not be written; nothing from the run reached disk, and the operation's counters are not reported — returned by every mutating permission op: `permission configure`, `permission fix` (all operations), `permission ensure-wildcards`, `permission ensure-steps`, `permission web-apply` |
| `invalid_marshal` | `.plan/marshal.json` is malformed (parse error); fail-closed instead of degrading to a zero-step audit — returned by `permission analyze`, `permission ensure-steps` |
| `unsupported_observable` | `wait for --observable` names a kind outside the closed enumerated set |
| `invalid_bound` | `wait for --bound-seconds` is not a positive number of seconds |
| `unknown_reference` | `wait for --reference` names no instance of the requested observable kind |
| `observable_unreachable` | The observable's inspection channel could not be reached; the wait was not held and **no outcome is implied** |
| `unexpected_observable_status` | The observable reported a status outside its documented vocabulary; the runtime refuses to infer an outcome from it |

---

## Operations

### `project initial-setup`

One-time project setup: create `.plan/`, bridge standing rules into the
target surface, install a platform hook where supported. Shared `marshal.json` carries no
runtime-owned keys: the retired `runtime.target` seeding writes nothing
there, so setup never creates or mutates it — routing stays config-driven
via the registry.

**Arguments**: `--project-dir <path>` (default `.`), `--target <registered-target>` (default from `platform_runtime._DEFAULT_TARGET`)

**Success**:
```toon
status: success
operation: project initial-setup
target: claude
project_dir: /path/to/project
marshal_written: false
hook_installed: true
```

**Success (OpenCode — no hook)**:
```toon
status: success
operation: project initial-setup
target: opencode
project_dir: /path/to/project
marshal_written: false
hook_installed: false
hook_skip_reason: OpenCode exposes no SessionStart-hook channel (issue anomalyco/opencode#8619)
```

**Error**:
```toon
status: error
operation: project initial-setup
error: unknown_target
message: "Target 'foobar' is not in the registry; valid targets are: antigravity, claude, opencode"
```

No seeding is performed, so there is no corrupt-`marshal.json` refusal on this operation: a `marshal.json` that exists but is unreadable, unparseable, or misshapen is left untouched and the operation still succeeds — setup neither reads it nor falls back to an empty document, since that fallback would destroy exactly the configuration the retired seed existed to preserve.

**Declining.** A target that cannot create this plan state returns a `no-op` with a `reason` and an `alternative` rather than reporting a setup it did not perform.

---

### `project install-hook`

Wire the target's session/display integration into its own configuration. Unlike `project initial-setup`, this does not create `.plan/` or seed `marshal.json` — it is the targeted integration-wiring primitive. Convergent: re-invocation never duplicates an element, and it brings an already-present element onto the current shape rather than making no change — an entry carrying a stale hook `timeout` is rewritten and reported as migrated. An element that is already correct is left untouched.

**The operation is target-opaque on the way in.** The caller names the target and nothing else: no configuration location, event name, or setting key is passed. Where the wiring lands, and what it consists of, is the implementation's to decide.

The response is not symmetric, because a caller that asked for a write has to be told what was written. The success payload names the elements the target manages and reports each one's disposition — on Claude that means `settings_path`, the three `*_events` lists, `capture_status`, `statusLine_status` and `env_status`, all of them Claude's own names. Read them to report or to prompt; never hardcode them, and read the file that was written from `settings_path` rather than assuming which one it was.

Two independent install modes, neither of which disturbs the other's configuration:

- **Default — the session/display integration.** On Claude: the SessionStart capture entry, the nine render-trigger entries, the `statusLine` command, and `env.CLAUDE_CODE_DISABLE_TERMINAL_TITLE`.
- **`--enforcement` — the tool-invocation enforcement integration only.** On Claude: the single matcher-less PreToolUse enforcement entry and no render wiring, no `statusLine`, and no env entry.

**Arguments**:

- `--target <target-id>` (required) — the platform target identifier, as in `marshal.json`'s `runtime.target`.
- `--enforcement` (optional) — select the enforcement mode described above.
- `--overwrite <key>` (optional, repeatable) — authorise overwriting the named conflict. A pre-existing configuration value that differs from the one the integration wants is preserved by default and reported as `already_present_other`, so the caller can prompt; naming its key here overwrites it instead and reports `overwritten`. **The key set is target-defined** — the router does not validate it, and a target that defines a key set rejects a key outside it with `unknown_overwrite_key` rather than silently ignoring it, so a typo can never read as "do not overwrite". A target that declines the operation outright defines no keys and reaches no key check; its `no-op` answers every argument. Claude's keys are `statusline` and `env-disable`.

`target` echoes the argument as passed; `settings_path` is the file the call actually resolved and wrote.

**Claude's settings-file resolution** is internal to that implementation, not part of this contract: `claude` resolves to `.claude/settings.local.json` in both install modes — the default terminal-title mode and `--enforcement` alike — because both payloads are machine-local operator wiring, and `.claude/settings.local.json` is the gitignored file, so absolute per-user paths never enter version control. That implementation additionally honours an absolute path ending in `.json` as a test/recovery override; it is Claude-internal, no other target need offer it, and any other value (a relative path, an unknown identifier) is rejected with `unknown_target` rather than silently creating a stray file.

The terminal-title path ALWAYS emits the first three rows below — the three event lists and the three `*_status` fields are never omitted, so a zero-length list is a measured "none of these", not an absent field. The `--enforcement` path emits its own row instead and none of theirs. Per-element disposition vocabularies differ:

| Field | Values it can take | Assigned in |
|---|---|---|
| `capture_status` | `installed`, `migrated`, `already_present` | `claude_runtime._install_terminal_title_hooks` |
| `statusLine_status`, `env_status` | `installed`, `already_present`, `already_present_other`, `overwritten` | `claude_runtime._install_terminal_title_hooks` |
| `installed_events`, `already_present_events`, `migrated_events` | the render-event labels falling in each bucket | `claude_runtime._install_terminal_title_hooks` |
| `enforcement_status` (`--enforcement` path only) | `installed`, `migrated`, `already_present` | `claude_runtime._install_enforcement_hook` |

The four success blocks and the OpenCode no-op below were captured from real invocations rather than transcribed, with only the temporary directory rewritten to a readable repository path; the two `io_error` blocks are illustrative, and their `message` carries the absolute path the runtime resolves, never a relative one. A list renders as `key[N]:` followed by one indented `- item` per element, an empty list as a bare `key[0]:`, and a value containing `:` or `,` is quoted. `test_contract_doc_toon_is_canonical.py` holds every block in these standards to that shape, so an example the serializer could not emit fails the suite rather than misleading a reader.

**Success (Claude — hook installed)**:
```toon
status: success
operation: project install-hook
target: claude
settings_path: /repo/.claude/settings.local.json
hook_installed: true
already_present: false
installed_events[9]:
  - "SessionStart:matcher-less"
  - "SessionStart:clear"
  - UserPromptSubmit
  - Notification
  - Stop
  - "PreToolUse:AskUserQuestion"
  - "PreToolUse:Bash"
  - "PostToolUse:AskUserQuestion"
  - "PostToolUse:Bash"
already_present_events[0]:
migrated_events[0]:
capture_status: installed
statusLine_status: installed
env_status: installed
```

**Success (Claude — hook already present and already correct)**:
```toon
status: success
operation: project install-hook
target: claude
settings_path: /repo/.claude/settings.local.json
hook_installed: true
already_present: true
installed_events[0]:
already_present_events[9]:
  - "SessionStart:matcher-less"
  - "SessionStart:clear"
  - UserPromptSubmit
  - Notification
  - Stop
  - "PreToolUse:AskUserQuestion"
  - "PreToolUse:Bash"
  - "PostToolUse:AskUserQuestion"
  - "PostToolUse:Bash"
migrated_events[0]:
capture_status: already_present
statusLine_status: already_present
env_status: already_present
```

**Success (Claude — hook already present, stale `timeout` converged)**:
```toon
status: success
operation: project install-hook
target: claude
settings_path: /repo/.claude/settings.local.json
hook_installed: true
already_present: false
installed_events[0]:
already_present_events[0]:
migrated_events[9]:
  - "SessionStart:matcher-less"
  - "SessionStart:clear"
  - UserPromptSubmit
  - Notification
  - Stop
  - "PreToolUse:AskUserQuestion"
  - "PreToolUse:Bash"
  - "PostToolUse:AskUserQuestion"
  - "PostToolUse:Bash"
capture_status: migrated
statusLine_status: already_present
env_status: already_present
```

Note the third capture: the nine render entries migrated and `capture_status` reports `migrated`, while `statusLine_status` and `env_status` stay `already_present` — those two elements carry no `timeout` to go stale. `already_present` is `false` because something changed, which is exactly what that flag is for.

**Success (Claude — `--enforcement`, entry installed)**:
```toon
status: success
operation: project install-hook
target: claude
settings_path: /repo/.claude/settings.local.json
enforcement_installed: true
enforcement_status: installed
already_present: false
```

`already_present: true` is reported only for a genuine no-op. A run that installed or converged anything reports `false` and names what changed — `migrated_events` on the terminal-title path, `capture_status` for the SessionStart capture entry, `enforcement_status: migrated` on the `--enforcement` path.

The capture entry needs its own field because it carries none of the nine render labels the three event lists partition, and the terminal-title path writes the settings file unconditionally. A run whose nine render entries were all already correct and whose capture entry was inserted or converged therefore did change the file; `capture_status` (`installed` / `migrated` / `already_present`) is what makes that visible and what keeps `already_present` honest for it.

**Error (Claude — write failure, terminal-title path)**:
```toon
status: error
operation: project install-hook
error: io_error
message: Failed to install terminal-title hooks into /repo/.claude/settings.local.json
```

**Error (Claude — write failure, `--enforcement` path)**:
```toon
status: error
operation: project install-hook
error: io_error
message: Failed to install enforcement hook into /repo/.claude/settings.local.json
```

**No-op (OpenCode)**:
```toon
status: no-op
operation: project install-hook
reason: OpenCode exposes no session/display hook channel to wire (issue anomalyco/opencode#8619)
alternative: Use OpenCode's built-in session mechanism for plan visibility
```

---

### `layout skill-roots`

Resolve the ordered project-local skill root directories for the active target.

**Arguments**: _(none)_

**Success**:
```toon
status: success
operation: layout skill-roots
target: claude
roots[1]:
  - .claude/skills
```

**Declining.** A target that cannot resolve its project-local-skill discovery roots returns a `no-op` with a `reason` and an `alternative` rather than fabricating a root list.

---

### `layout bundle-cache-root`

Resolve the deployed-bundle cache root directories for the active target.

**Arguments**: _(none)_

**Success**:
```toon
status: success
operation: layout bundle-cache-root
target: claude
roots[1]:
  - /Users/me/.claude/plugins/cache/plan-marshall
```

**Declining.** A target that cannot resolve its deployed-bundle cache root returns a `no-op` with a `reason` and an `alternative` rather than fabricating a cache location.

---

### `harness bash-timeout-ceiling`

Resolve the maximum Bash-tool `timeout` seconds this target's harness honours.

**Arguments**: _(none)_

**Success**:
```toon
status: success
operation: harness bash-timeout-ceiling
target: claude
ceiling_seconds: 600
foreground_window_seconds: 180
```

`foreground_window_seconds` is the window a synchronous result-bearing Bash call has in the foreground before the host moves it to the background; the Claude target backgrounds at about 180 s, below its 600 s ceiling, so result-bearing waits and the execution tier are sized against the window, not the ceiling. A target with no such behaviour reports its ceiling as the window. A window larger than the ceiling is refused (`error: foreground_window_exceeds_ceiling`), never returned.

**Declining.** A target whose host harness enforces no bash-timeout ceiling at all returns a `no-op` with a `reason` and an `alternative` rather than fabricating a number; consumers then fall back to an unclamped bound — and establish no foreground window, so a window-sized consumer fails closed rather than assuming the ceiling.

---

### `session capture`

Persist the current platform session identifier via `manage-status`.

**Arguments**: `--plan-id <id>` (required)

**Success (Claude)**:
```toon
status: success
operation: session capture
plan_id: my-plan
session_id: abc123def456
stored: true
```

**Success (OpenCode — root session measured from the session store)**:
```toon
status: success
operation: session capture
plan_id: my-plan
session_id: ses_root_abc123
stored: true
```

On OpenCode the identity is MEASURED, not self-reported: `$OPENCODE_SESSION_ID`
names the running session, and the runtime resolves it to its ROOT through
`session_v2.parent_id` in `opencode.db`, then appends that root to the plan's
`session_ids` metadata. On the capture path the raw, unresolved id is never stored:
an unavailable ground declines with its named reason instead. (`session bind`
deliberately keeps a raw id when the store cannot answer, so an identity the
caller already holds is not dropped — see its section.)

The climb is **bounded by the plan's worktree**: when the store carries
`session_v2.directory`, it stops at the OUTERMOST ancestor whose directory is the
process's working directory. An operator commonly leaves one long-lived outer
session open and starts a plan from inside it; an unbounded climb would take that
outer session as the plan's root and pull every unrelated descendant into the
measurement. The same resolution — and the same bound — is applied by
`session bind` and `session resolve-plan`, so the three session operations cannot
disagree about which session a plan's identity names.

**Error (Claude — hook not configured)**:
```toon
status: error
operation: session capture
error: hook_not_configured
message: $CLAUDE_CODE_SESSION_ID is unset; run marshall-steward to install the SessionStart hook
```

**No-op (OpenCode — the variable is unset)**:
```toon
status: no-op
operation: session capture
reason: "$OPENCODE_SESSION_ID is unset, so no OpenCode session identity can be measured this run"
alternative: pass --total-tokens manually to metrics capture
```

**No-op (OpenCode — the session store is unavailable)**: the `reason` is the
reader's own named reason, verbatim — one of `db_not_found`, `db_unreadable`,
`schema_unsupported`, or `session_not_found` when the id names no row:

```toon
status: no-op
operation: session capture
reason: db_not_found
alternative: pass --total-tokens manually to metrics capture
```

Every unavailable ground declines and stores NOTHING — never the raw id, and
never an error: these are states the caller degrades from, not wiring defects.

Absent identity is the `NO_SESSION_IDENTITY` sentinel from `runtime_base`
(never null); callers test it with the `has_session_identity` meaning guard
instead of inline truthiness checks.

---

### `permission configure`

Write a semantic permission-intent list to the target platform's settings. Each target renders its own permission-DSL grammar from the intents; no rendered rule text crosses the operation boundary in either direction.

**Arguments**: `--scope project|global` (required), `--permissions <intent> [<intent>...]` (required) — each `<intent>` is a JSON semantic-intent record with a `kind` key (one of `web-domain`, `executor`, `bundle`, `skill`, `path`, `macro`) plus the payload that kind needs. The target renders `WebFetch(...)` / `Bash(...)` / `Skill(...)` / `SlashCommand(...)` from the intents itself.

**Success**:
```toon
status: success
operation: permission configure
scope: project
permissions_written: 3
target_file: /repo/.claude/settings.local.json
```

**Error**:
```toon
status: error
operation: permission configure
error: invalid_scope
message: --scope must be 'project' or 'global'; got 'local'
```

**Error (malformed settings — fail-closed)**:
```toon
status: error
operation: permission configure
error: invalid_settings
message: settings file is malformed JSON; refusing to overwrite
```

---

### `permission analyze`

Read-only audit of permission configuration for hygiene, security, and completeness.

**Arguments**: `--scope global|project|both` (required), `--checks redundant,suspicious,missing-steps,all` (required), `--marshal <path>` (required when `missing-steps` check included)

**Success**:
```toon
status: success
operation: permission analyze
scope: both
checks_run[3]:
  - redundant
  - suspicious
  - missing-steps
total_findings: 3
findings[3]{check,severity,details}:
  redundant,info,"Bash(git:*) present in both global and project settings"
  suspicious,medium,Write(/tmp/**) is a broad write permission; consider scoping to a specific path
  missing-steps,high,"project:finalize-step-plugin-doctor in phase-6-finalize has no matching skill permission"
summary:
  high: 1
  medium: 1
  info: 1
```

**Success (no findings)**:
```toon
status: success
operation: permission analyze
scope: project
checks_run[2]:
  - redundant
  - suspicious
total_findings: 0
findings[0]:
summary:
  high: 0
  medium: 0
  info: 0
```

`findings[]` and `summary` are emitted whether or not anything was found — a zero here is a measured zero, not an absent field.

**OpenCode payload**: the findings model above is the Claude one. OpenCode has no redundant/suspicious rule model to audit, so it reports per-scope coverage instead: `analysis.<scope>` carries `settings_path`, `permission_shape` (`permissions` for the OpenCode 2 list, `permission` for the OpenCode 1 map, `none` when the file carries neither), `has_executor`, `missing_defaults`, and `deny_rules` — each `{action, resource, effect}`. The deny set comes from one reader over the `permissions` list, the `permission` map beside it, and each `agent`/`agents` scope, so a hybrid file reports both shapes and one file cannot be read two ways. The two surfaces still differ in which FILES they read: the audit reports the scoped settings file alone, while the `health` contradiction check also reads the project's `.opencode/opencode.json` and the global config, so a deny that lives only in one of those appears in the health check and not in the audit.

**Error**:
```toon
status: error
operation: permission analyze
error: invalid_check
message: "Unknown check 'typo'; valid checks are: redundant, suspicious, missing-steps, all"
```

**Error (malformed marshal — fail-closed)**:
```toon
status: error
operation: permission analyze
error: invalid_marshal
message: .plan/marshal.json is malformed JSON; cannot audit missing-steps
```

---

### `permission fix`

Apply hygienic fixes to permission configuration.

**Arguments**: `--scope project|global` (required), `--operation normalize|add|remove|ensure|consolidate|protect-path` (required), `--permissions <argument> [...]`, `--dry-run` (optional)

`--permissions` carries the operation's semantic arguments, not one fixed kind of value: JSON semantic intent records (the same shape `permission configure` takes) for `add`, `remove` and `ensure`; **directory paths** for `protect-path`; nothing for `normalize` and `consolidate`.

`protect-path` is the goal-based deny-rule operation: the caller names directories to protect, and the target renders whatever rules express that on its own permission model and writes them itself. No rule text crosses the boundary in either direction, so the response carries counts rather than rendered rules — `paths_named` (how many paths the caller supplied, **not** how many distinct directories are guarded: three spellings of one directory are three names and one protection) and `rules_total` (the de-duplicated rule set actually applied, which is the honest measure) always, and `proposed_count` in place of the other operations' `proposed_additions` under `--dry-run`, since listing the additions would return the rule text this operation exists to keep inside the target. It is the one fix operation that writes the deny list rather than the allow list.

It is also the one that **writes only when it changed something**: the other operations re-serialize the settings file on every non-dry-run call, while `protect-path` returns without writing when `changes_applied` is `0`. That asymmetry is deliberate — the operation is expected to be re-run for its idempotence, and an operator watching a settings file should not see it modified by a call that had no effect.

**Success**:
```toon
status: success
operation: permission fix
scope: project
fix_operation: normalize
dry_run: false
target_file: /repo/.claude/settings.local.json
changes_applied: 4
```

**Success (dry-run)**:
```toon
status: success
operation: permission fix
scope: project
fix_operation: add
dry_run: true
target_file: /repo/.claude/settings.local.json
changes_applied: 0
proposed_additions[1]{kind,runtime}:
  executor,python3
```

**Success (`protect-path`)**:
```toon
status: success
operation: permission fix
scope: global
fix_operation: protect-path
dry_run: false
target_file: /home/u/.claude/settings.json
changes_applied: 19
paths_named: 1
rules_total: 19
```

**Error**:
```toon
status: error
operation: permission fix
error: invalid_scope
message: --scope must be 'project' or 'global'; got 'both'
```

**Error (`protect-path`, unusable path)**:
```toon
status: error
operation: permission fix
error: invalid_operation
message: "cannot protect 'creds': path is not absolute"
```

`protect-path` refuses a path it cannot render faithfully rather than rendering it approximately, because a deny rule is a security control. Refused: an empty or blank path (which would otherwise render a denial of every absolute read and every inline script), a relative path, a path containing any whitespace (a space ends the argument a `Bash(...)` rule names, so the rule would guard a shorter path than the caller gave), a path containing `..` (which names a different directory than it reads as), the filesystem root `/` (whose distinctive-tail rule becomes `Bash(python3 -c */*)`, matching any inline script carrying a slash), and one carrying `(`, `)`, `*` or a control character — the permission grammar has no escape, so such a path renders as a *different* rule. Every refusal above returns `invalid_operation`, whose `message` names the offending path and the reason. `invalid_operation` covers both an unknown `--operation` value and an operation whose required argument is missing or unusable; the `message` distinguishes them.

**Error (`protect-path`, write failed)**:
```toon
status: error
operation: permission fix
error: io_error
message: Failed to write settings to /home/u/.claude/settings.json
```

**Error (malformed settings — fail-closed)**:
```toon
status: error
operation: permission fix
error: invalid_settings
message: settings file is malformed JSON; refusing to overwrite
```

---

### `permission ensure-wildcards`

Ensure all marketplace bundle wildcards exist so skills and commands are accessible without prompting.

**Arguments**: `--scope project|global` (required), `--marketplace-dir <path>` (default `marketplace/`), `--dry-run` (optional)

**Success**:
```toon
status: success
operation: permission ensure-wildcards
scope: project
marketplace_dir: marketplace/
dry_run: false
bundles_scanned: 10
wildcards_added: 3
wildcards_already_present: 7
target_file: /repo/.claude/settings.local.json
```

**Success (dry-run)**:
```toon
status: success
operation: permission ensure-wildcards
scope: project
marketplace_dir: marketplace/
dry_run: true
bundles_scanned: 10
wildcards_added: 0
proposed_additions[2]{kind,name}:
  bundle,plan-marshall
  bundle,example-bundle
```

**Error**:
```toon
status: error
operation: permission ensure-wildcards
error: invalid_scope
message: --scope must be 'project' or 'global'; got 'all'
```

**Error (malformed settings — fail-closed)**:
```toon
status: error
operation: permission ensure-wildcards
error: invalid_settings
message: settings file is malformed JSON; refusing to overwrite
```

---

### `permission ensure-steps`

For each `project:{skill}` step in `marshal.json` phases 5 and 6, ensure a matching skill permission exists.

**Arguments**: `--marshal <path>` (required), `--scope project|global` (required), `--dry-run` (optional)

**Success**:
```toon
status: success
operation: permission ensure-steps
marshal: .plan/marshal.json
scope: project
dry_run: false
steps_scanned: 8
permissions_added: 2
permissions_already_present: 6
target_file: /repo/.claude/settings.local.json
```

**Success (dry-run)**:
```toon
status: success
operation: permission ensure-steps
marshal: .plan/marshal.json
scope: project
dry_run: true
steps_scanned: 8
permissions_added: 0
proposed_additions[2]{kind,name}:
  skill,finalize-step-plugin-doctor
  skill,finalize-step-sync-plugin-cache
```

**Error**:
```toon
status: error
operation: permission ensure-steps
error: marshal_not_found
message: .plan/marshal.json not found; run 'project initial-setup' first
```

**Error (malformed marshal — fail-closed)**:
```toon
status: error
operation: permission ensure-steps
error: invalid_marshal
message: .plan/marshal.json is malformed JSON; cannot scan steps
```

**Targets without a per-skill grant (OpenCode, Antigravity)**: the steps are still READ. No project steps is a measured success (`steps_scanned: 0`, `permissions_added: 0`); declared project steps are a `no-op` naming the scanned count and skills, because the target cannot express the grant — never a success that reads as "already covered":

```toon
status: no-op
operation: permission ensure-steps
reason: "3 project step(s) scanned (ci-verify, finalize-step-deploy-target, finalize-step-plugin-doctor), but OpenCode has no per-skill permission grant to add"
alternative: Project skills run through the script executor; grant it with `permission ensure-wildcards`
```

---

### `permission web-analyze`

Read-only analysis of WebFetch / webfetch domain permissions.

**Arguments**: `--scope global|project|both` (required)

**Success**:
```toon
status: success
operation: permission web-analyze
scope: both
total_domains: 6
domains[6]{domain,category,scope,duplicate}:
  github.com,major,global,false
  api.github.com,major,global,false
  example.com,unknown,project,false
  github.com,major,project,true
  raw.githubusercontent.com,major,global,false
  suspicious-domain.xyz,suspicious,project,false
```

**Error**:
```toon
status: error
operation: permission web-analyze
error: invalid_scope
message: "--scope must be 'global', 'project', or 'both'; got 'all'"
```

---

### `permission web-apply`

Add or remove web domain permissions.

**Arguments**: `--scope project|global` (required), `--add <json-array>` (optional), `--remove <json-array>` (optional), `--dry-run` (optional)

**Success**:
```toon
status: success
operation: permission web-apply
scope: project
dry_run: false
domains_added: 2
domains_removed: 1
target_file: /repo/.claude/settings.local.json
```

**Error**:
```toon
status: error
operation: permission web-apply
error: invalid_scope
message: --scope must be 'project' or 'global'; got 'both'
```

**Error (malformed settings — fail-closed)**:
```toon
status: error
operation: permission web-apply
error: invalid_settings
message: settings file is malformed JSON; refusing to overwrite
```

---

### `session render-title`

Resolve session → plan, read the title state from `status.json` (live first,
archived fallback), compose via the pure `manage-terminal-title` composer, and
emit the result. All session → plan resolution is internal; the only argument is
the optional mode flag, which selects the target's persistent status-readout
channel over its event-driven one.

**Arguments**: `--statusline` _(optional — selects the target's persistent status-readout channel; on Claude that is statusLine mode, plain `{icon} {glyph} {body}` text, instead of the hook JSON envelope)_

**This operation is the one exception to the return-a-TOON rule**, and its stdout
contract is why. A target that renders the title itself writes exactly the bytes
its host parser consumes to stdout and **returns the empty string** — on every
path, success and no-op alike — so the router appends nothing. There is therefore
no success TOON and no no-op TOON on stdout for such a target, and a caller
cannot read the outcome from the return value at all.

Because `""` alone cannot distinguish *painted*, *nothing to paint*, and *the
paint failed*, a rendering target names its outcome on a side channel. Claude
writes one `outcome:` row to **stderr** per render, never to stdout:

```toon
status: success
operation: session render-title
outcome: hook_envelope_written
plan_id: my-plan
```

`outcome` is drawn from a closed set — including `write_failed`, the case where
the system believed it painted and did not, which is named rather than swallowed
precisely because it is indistinguishable from success everywhere else. The full
vocabulary lives with the implementation (`_claude_runtime_impl.session_render_title`).

A target that **declines** the operation is unaffected by any of this: it returns
an ordinary no-op TOON on stdout like every other declined operation.

**No-op (OpenCode)**:
```toon
status: no-op
operation: session render-title
reason: OpenCode has no plugin-driven terminal-title hook (issue anomalyco/opencode#8619)
alternative: Use OpenCode's built-in TUI status surface for plan visibility
```

---

### `session push-title-token`

Parse a store selector and an optional `--icon`, read the title state, and settle it for the next render event to deliver (Claude). No-op on OpenCode. **This seam binds and persists — it does not repaint.** The hook-written `terminalSequence` envelope from `session render-title` is the sole delivery channel and is event-driven rather than callable on demand, so a writer reaches the terminal by settling the state the *next* render reads. It is the seam the `manage-status` phase-state-write drive seam, the lock/build state writers, and the `plan-orchestrator` per-verb call all share. When `--icon` is supplied it overrides the event-resolved icon for non-terminal phases; when omitted the composer applies its default active icon. Router-dispatched in `platform_runtime.py`, abstract in `runtime_base.py`, concrete in `claude_runtime.py` and `opencode_runtime.py` (returns no-op).

**Arguments**: `--store plans|orchestrator` (optional, default `plans`), `--plan-id <id>` (required with the default `plans` store), `--slug <slug>` (required with `--store orchestrator`), `--icon <icon>` (optional — omit for the default active icon)

The two stores are mutually exclusive selectors for where the title state is read from: the default `plans` store resolves the plan's `status.json` by `--plan-id`, while `--store orchestrator` resolves the epic's `status.json` via `get_store_dir('orchestrator', slug)` by `--slug`. Supplying `--store orchestrator` without `--slug`, or the default store without `--plan-id`, returns `error: invalid_argument`.

The `--store orchestrator` branch additionally establishes the session→epic
binding (best-effort), which is what lets the render channel resolve the epic and
deliver its title on subsequent events — the load-bearing reason this seam
exists. It also reports a configured-OFF terminal-title feature as
`reason: feature_inactive`. Two "nothing to settle" outcomes are distinguished on
the return: `no_title_state` (nothing renderable to settle) and
`feature_inactive` (no channel is wired up). Both are `status: success` carrying
a `reason` — as the examples below show — **not** `status: no-op`: a target with a
render channel did its whole job in each case. `no-op` on this operation means
only that the target has no render channel at all. The return carries **no
`pushed` and no `delivery` field**:
both described a repaint this seam does not perform, and delivery is the next
render event's outcome, not this seam's.

**Success (Claude — state settled, plans store)**:
```toon
status: success
operation: session push-title-token
plan_id: my-plan
```

**Success (Claude — state settled, orchestrator store)**:
```toon
status: success
operation: session push-title-token
store: orchestrator
slug: my-epic
```

**Error (store selector missing its required identifier)**:
```toon
status: error
operation: session push-title-token
error: invalid_argument
message: --slug is required with --store orchestrator
```

**Success (Claude — nothing renderable to settle)**:
```toon
status: success
operation: session push-title-token
plan_id: my-plan
reason: no_title_state
```

**Success (Claude — orchestrator store, feature not activated; the epic binding is still established)**:
```toon
status: success
operation: session push-title-token
store: orchestrator
slug: my-epic
reason: feature_inactive
```

**No-op (OpenCode)**:
```toon
status: no-op
operation: session push-title-token
reason: OpenCode has no plugin-driven terminal-title render channel for a later event to deliver on (issue anomalyco/opencode#8619)
alternative: Use OpenCode's built-in TUI status surface for plan visibility
```

---

### `session bind`

Bind the running session to `--plan-id` (last-driven-wins) so `session render-title` and `session resolve-plan` resolve the session to that plan. The caller's own `active-plan` cache slot is written unconditionally — no protect-active, no stale-slot reclaim, no plan-dir-exists check — so a session that switches to drive a different live plan rebinds cleanly. OpenCode resolves its identity from `$OPENCODE_SESSION_ID` and delegates to the shared `session_binding` policy, so the binding is real there too; only a run with no id available is a `no-op`.

**Arguments**: `--plan-id <id>` (required), `--session-id <id>` (optional — falls back to whatever session identifier the active target exposes; on Claude that is `$CLAUDE_CODE_SESSION_ID`, on OpenCode `$OPENCODE_SESSION_ID`, and a target that exposes none returns `no-op`)

**Success (Claude — slot bound)**:
```toon
status: success
operation: session bind
plan_id: my-plan
session_id: abc123def456
bound: true
```

**Success (OpenCode — slot bound)**: the id is resolved to the plan's ROOT session
(the same bounded resolution `session capture` performs) before the slot is
written, so a sub-agent shell's `resolve-plan` finds it. `resolved_as` names which
id was written: `root` when the store answered, `raw` when it could not (the raw
id is bound rather than dropping an identity the caller already holds).
```toon
status: success
operation: session bind
plan_id: my-plan
session_id: ses_root_abc123
resolved_as: root
bound: true
```

**No-op (OpenCode — no id available)**:
```toon
status: no-op
operation: session bind
reason: "no OpenCode session id to bind: pass --session-id or set $OPENCODE_SESSION_ID"
alternative: Use OpenCode's built-in session mechanism for plan visibility
```

---

### `session resolve-plan`

Read the running session's bound plan id — the read side of `session bind`. `session render-title` resolves the session→plan binding through the same read path. OpenCode reads the same per-session slot through the shared `session_binding` policy; only a run with no id available is a `no-op`. OpenCode resolves the id to the plan's ROOT first (the bounded resolution `session capture` and `session bind` apply), so a sub-agent shell holding a CHILD id finds the binding written for the root; `resolved_as` names which id was read.

**Arguments**: `--session-id <id>` (optional — falls back to whatever session identifier the active target exposes; on Claude that is `$CLAUDE_CODE_SESSION_ID`, on OpenCode `$OPENCODE_SESSION_ID`, and a target that exposes none returns `no-op`)

**Success (Claude — bound)**:
```toon
status: success
operation: session resolve-plan
session_id: abc123def456
resolved: true
plan_id: my-plan
```

**Success (OpenCode — bound through the child id the shell holds)**:
```toon
status: success
operation: session resolve-plan
session_id: ses_root_abc123
resolved_as: root
resolved: true
plan_id: my-plan
```

**Success (Claude — unbound slot)**:
```toon
status: success
operation: session resolve-plan
session_id: abc123def456
resolved: false
plan_id: ""
```

**No-op (OpenCode — no id available)**:
```toon
status: no-op
operation: session resolve-plan
reason: "no OpenCode session id to resolve: pass --session-id or set $OPENCODE_SESSION_ID"
alternative: Use OpenCode's built-in session mechanism for plan visibility
```

---

### `session teardown`

Release the caller session's plan binding — the end-of-session counterpart of
`session bind` / `session render-title`. Releasing the binding is the WHOLE of
the teardown: the op writes no title reset, because a reset can only be delivered
on the render channel and nothing may be reset on a channel that cannot deliver.

Fired by the `SessionStart:clear` render trigger, which is the **sole**
binding-release point. `manage-status cmd_archive` deliberately does NOT fire it:
releasing at archive time would destroy the delivery route for the terminal state
the archive just persisted, which the next render event still has to paint.

**Activation-gated, order load-bearing**: the activation signal is read FIRST. When
the terminal-title feature is not wired up (no render-hook entry on any
render-trigger event AND no `statusLine` command in either `.claude/settings.json`
or `.claude/settings.local.json`), the op mutates NO binding and raises nothing.
Best-effort throughout: never raises, never changes the caller's exit code. No-op
on OpenCode.

**Arguments**: _(none)_

**Success (Claude — active, slot dropped)**:
```toon
status: success
operation: session teardown
active: true
unbound: true
```

**Success (Claude — feature not activated; nothing was touched)**:
```toon
status: success
operation: session teardown
active: false
unbound: false
reason: feature_inactive
```

**No-op (OpenCode)**:
```toon
status: no-op
operation: session teardown
reason: "OpenCode exposes no session-lifecycle hook, so there is no binding to release at teardown (issue anomalyco/opencode#8619)"
alternative: Use OpenCode's built-in session mechanism for plan visibility
```

---

### `session doctor`

Visit **every directory under the session-cache root** — not just the ones that yield a readable slot — build a plan→sessions reverse index from the live slots, flag any plan bound by more than one live session (a conflict), identify slots whose plan is archived/deleted (stale), and identify orphan directories that carry no binding at all (an absent, empty, or unreadable `active-plan` file). An archived plan whose terminal title has not been delivered yet is EXEMPT from the stale classification — its binding is the pending render's only route to the plan — and becomes collectable once that state is delivered; the exemption is state-driven, never an elapsed-time grace period. With `--fix`, GC each stale slot and prune each orphan directory. Keeps NO shared mutable index — the scan-then-GC is per-file and idempotent. `scanned` counts the live slots only and does NOT include orphan directories. `orphans_removed` counts orphan directories actually deleted, read from the filesystem after the prune ran: the prune removes only an EMPTY directory, so a non-empty orphan directory it leaves behind stays listed in `orphans` but is not counted. A recognised non-session index directory under the root (`by-cwd`) carries no session binding and is neither a slot nor an orphan. No-op on OpenCode: the binding policy itself is real, but no lifecycle hook maintains a per-session cache to scan.

**Arguments**: `--fix` (optional — GC stale slots whose plan is archived/deleted, and prune orphan directories)

**Success (Claude — report)**:
```toon
status: success
operation: session doctor
fix: false
scanned: 12
conflict_count: 1
conflicts[1]:
  - "my-plan=sid-a,sid-b"
stale_count: 1
stale[1]:
  - sid-c=archived-plan
gc_removed: 0
orphan_count: 1
orphans[1]:
  - sid-d
orphans_removed: 0
```

**No-op (OpenCode)**:
```toon
status: no-op
operation: session doctor
reason: OpenCode exposes no lifecycle hook that maintains a per-session active-plan cache (issue anomalyco/opencode#8619)
alternative: Use OpenCode's built-in session mechanism for plan visibility
```

---

### `session reload-directive`

Resolve and surface the harness-appropriate post-upgrade reload directive after the executor / agent set is regenerated. RESOLVES + SURFACES only — a script cannot type a harness-level slash command, so the payload carries the directive TEXT for the operator/orchestrator to act on. Zero-touch is impossible in any harness.

**Arguments**: none

**Success (Claude — resolved directive)**:
```toon
status: success
operation: session reload-directive
directive: /reload-plugins
caveat: "Only monitors require a full session restart; plan-marshall registers no monitors, so /reload-plugins picks up the regenerated executor / agent set live."
```

**No-op (OpenCode — restart alternative)**:
```toon
status: no-op
operation: session reload-directive
reason: OpenCode exposes no live plugin-reload command equivalent to Claude's /reload-plugins
alternative: Restart the OpenCode session to pick up the regenerated executor / agent set
```

---

### `metrics capture`

Record token consumption for a planning phase.

**Arguments**: `--plan-id <id>` (required), `--phase <phase>` (required), `--total-tokens <n>` (optional)

**Success (Claude)**:
```toon
status: success
operation: metrics capture
plan_id: my-plan
phase: execute
session_id: abc123def456
tokens_captured: 12450
cursor_updated: true
```

**No-op (Claude — session id missing)**:
```toon
status: no-op
operation: metrics capture
reason: Session ID found but transcript/DB query returned no usage data for this phase
alternative: Pass --total-tokens manually
```

**No-op (OpenCode — automatic capture unavailable)**:
```toon
status: no-op
operation: metrics capture
reason: "automatic token capture on OpenCode needs this target to reach the shared metrics-persistence boundary, which it does not"
alternative: "run metrics capture on the Claude target, or wire a shared metrics-persistence boundary OpenCode can reach"
```

**No-op (OpenCode — manual tokens)**:
```toon
status: no-op
operation: metrics capture
reason: "OpenCode reaches no token-persistence boundary, so an explicit count cannot be stored"
alternative: "run metrics capture on the Claude target, or wire a shared metrics-persistence boundary OpenCode can reach"
```

OpenCode declines with a `no-op` on **every** input, manual count included. The ground is the absent token-PERSISTENCE boundary, not the session identity (OpenCode measures its identity from its session store — see `session capture`): the token-cursor write and the `manage-metrics end-phase` call live in the Claude runtime, so a `success` carrying a manual count would be a report of work that did not happen: a measurement the caller could not distinguish from a stored one, silently lost. `Runtime.metrics_capture` requires an explicit count to be persisted before `success`, or declined with `no-op`; OpenCode chooses the honest decline. The recommended remediation is to relocate the (target-neutral) metrics persistence boundary to a shared home both runtimes reach; until then OpenCode declines rather than lying about a write it cannot perform.

**Unknown vocabulary.** A phase that no measured source could supply carries no
measured token figure at all, so downstream `manage-metrics` rows report
`total_tokens: unknown` — the literal `unknown`, never `0`. A measured zero
stays `0`; only never-measured reads as `unknown`. The `transcripts`
capability on the run's `runtime-info` record (`full` vs `none`) states whether
the harness exposes a WALKABLE transcript; it is not by itself evidence that the
runtime declines, because a database-backed source (OpenCode's session store)
answers despite `transcripts: none`.

---

### `metrics normalized-tokens`

Resolve normalized transcript token totals for the active target. On a transcript-walking target it walks the session transcript; on OpenCode it reads the session database through the shared read-only reader and sums the assistant-message usage per half-open `[start, end)` window, splitting the root session's usage (the main context) from its descendants' (the dispatched sub-agents). It writes the per-phase bucket to `--output-file` as JSON and returns the attribution counters (plus `four_field_scope`, which states what the four usage fields already cover — see below). `total` is the canonical four-field sum (`input + output + cache_read + cache_creation`).

On OpenCode the four canonical categories come from the measured message usage: `input_tokens` from `tokens.input`, `output_tokens` from `tokens.output`, `cache_read_input_tokens` from `tokens.cache.read` and `cache_creation_input_tokens` from `tokens.cache.write`. `reasoning_tokens` comes from `tokens.reasoning` — its OWN field, because the store keeps reasoning apart from output. The sub-agent group is measured from the descendant sessions' messages: `subagent_total_tokens` is their `input + output + cache_creation` (cache reads excluded, matching the dispatched-total definition used everywhere else), `subagent_samples` counts the sub-agent sessions observed, `subagent_duration_ms` is the SUM of each session's own span inside the window, and `subagent_tool_uses` counts the `content[]` parts of type `tool` inside the assistant messages. `cost_usd` is the store's own per-message cost, summed. `billing_weighted_total` is ABSENT on this target: it applies Anthropic cache-pricing weights that were never written for its model.

**Arguments**: `--session-id <id>` (required), `--windows-file <path>` (required — a JSON array of `[phase, start_iso, end_iso]` triples), `--output-file <path>` (required)

**Per-phase bucket keys**

| Group | Keys |
|-------|------|
| Normalized token categories | `input`, `output`, `cache_read`, `cache_creation`, `total` |
| Reasoning | `reasoning_tokens` (store-backed targets only; absent where the store keeps no reasoning figure) |
| Billing view (transcript-walking target) | `billing_weighted_total` |
| Store-recorded cost (database-backed target) | `cost_usd` |
| Store-measured tool use | `tool_uses` (present only when every contributing window's messages made the count observable) |
| Subagent attribution | `subagent_total_tokens`, `subagent_tool_uses`, `subagent_duration_ms`, `subagent_samples` |
| Exploration-share turn counts | `exploration_tool_calls`, `work_tool_calls`, `execute_tool_calls`, `orchestration_tool_calls`, `unclassified_tool_calls` |
| Exploration-share payload bytes | `exploration_result_bytes`, `work_result_bytes`, `execute_result_bytes`, `orchestration_result_bytes`, `unclassified_result_bytes` |
| Cache-read attribution | `cache_read_attributed_exploration`, `cache_read_attributed_work`, `cache_read_attributed_execute`, `cache_read_attributed_orchestration`, `cache_read_attributed_unclassified`, `cache_read_unattributed` |
| Exploration sub-sources | `exploration_index_answerable_bytes`, `exploration_doc_residency_bytes`, `exploration_unattributed_bytes` |

The last three groups are a TRANSCRIPT-walk product. A database-backed target (OpenCode) emits the token groups, the reasoning field, `cost_usd` and the sub-agent group, and omits `billing_weighted_total`, the exploration counters, the cache-read attribution and the sub-source split — absent, never zero-filled. Within the sub-agent group, `subagent_tool_uses` is itself absent when no contributing assistant message carried a `content` array.

**`four_field_scope`** states what the four usage fields already cover: `main_plus_subagent` where the walk folds the sub-agent transcripts into them (the transcript-walking target), and `main_context` where the root session and its descendants are kept in separate buckets (OpenCode). A consumer composing a phase total adds the sub-agent figure only in the `main_context` case.

Each observed tool call is classified by its tool name into one of five buckets; the call is counted into `{bucket}_tool_calls` and its result payload's UTF-8 byte length into `{bucket}_result_bytes`, both attributed to the phase window containing the call's timestamp. `exploration + work + execute` is the exploration-share denominator; `orchestration` (control-plane calls, which scale with the workflow rather than the change) and `unclassified` are emitted but excluded from the ratio, so the five buckets partition the observed population and the exclusion stays auditable.

**Cache-read attribution — turn-weighted residency.** The `{bucket}_result_bytes` counters say what ENTERED context; they do not say what that entry COST, because a payload is billed again as `cache_read` on every later turn it stays resident. The attribution group answers the cost question: each bucket's weight is its payload bytes multiplied by the number of the phase's billed turns those bytes remained in context, and the phase's recorded `cache_read` is divided in proportion to those weights. A large payload arriving on the last turn of a phase therefore weighs far less than a smaller one that sat in context for the whole phase.

**Exact reconciliation.** `cache_read_attributed_exploration + …_work + …_execute + …_orchestration + …_unclassified + cache_read_unattributed` equals that phase's recorded `cache_read` EXACTLY. Named parts are floored and the residual is the remainder, so every rounding crumb lands in the residual and never in a named share. `cache_read_unattributed` is the disclosure column — it carries the weight the walk could not tie to an observed payload, including the whole figure when a phase was billed for a context read but no payload residency was observed. The residual is ALWAYS emitted with the group, never omitted when it is zero: a consumer cannot judge how much of a split was explained without reading what was left over.

**Exploration sub-sources — index-answerable vs doc-residency.** Exploration is not one activity. Reading a source or test file is a lookup an INDEX could answer; reading a workflow or standard document is context that has to be RESIDENT to be useful. The three sub-source fields separate them by the call's TARGET PATH, recovered from the `tool_use` item's `input`:

| Sub-source | Target |
|------------|--------|
| `exploration_index_answerable_bytes` | Source or test code |
| `exploration_doc_residency_bytes` | A workflow / standard document — skill and standard markdown bodies, `doc/**`, `*.adoc`, `CLAUDE.md` |
| `exploration_unattributed_bytes` | No recoverable path: the call carried no path input, or it is not path-addressed at all (`WebFetch` / `WebSearch`) |

`exploration_unattributed_bytes` **fails open** exactly as `unclassified` does for tool names: an unrecognised shape is COUNTED and surfaced here, never dropped and never guessed into a named sub-source. Widening the recognised path populations therefore costs visibility only — it can never turn a wrong named attribution into a right one, because there was none.

**Partition invariant.** The three sub-sources sum EXACTLY to `exploration_result_bytes`. They re-cut bytes already counted there and add none. They carry the `_bytes` suffix rather than `_result_bytes` deliberately: they are a byte-only sub-split of ONE bucket and are **not** members of the `{bucket}_{measure}` exploration-counter family, so a consumer deriving that family's key set must not pick them up. There is no matching `_tool_calls` sub-split.

**Absent is not zero.** A target that emits a per-phase bucket at all MUST populate every counter family it CAN measure, so a `0` there is a *measured* zero: a transcript-walking target emits the full counter key set — exploration-share counters, cache-read attribution, and exploration sub-sources alike — so a phase recording no `cache_read` still carries all five attributed keys and the residual at a measured zero, and a phase that ran no exploration call still carries all three sub-source keys at a measured zero. A database-backed target (OpenCode) emits the token groups, whose zeros are measured, and OMITS the transcript-only groups rather than zero-filling them. A target that declines the primitive entirely emits no bucket at all, and its counters are *absent*. Consumers MUST preserve the distinction and MUST NOT substitute `0` for a target that never measured; a zero-initialized bucket on a declining target would make "did not explore" indistinguishable from "was never measured". This is the declinable-primitive posture of ADR-011 and the explicit-unknown rule of ADR-009.

**Unknown outcome vocabulary.** A no-op above is an AVAILABILITY statement, not a
token figure: `transcript_not_found` means no walkable transcript exists, and
`db_not_found` / `db_unreadable` / `schema_unsupported` / `session_not_found`
mean the session store could not answer. On either decline the phase's token
total reports as the literal `unknown` (see
`manage-metrics/standards/data-format.md` § unknown vocabulary). The
`runtime-info` `transcripts` capability (`full` vs `none`) explains only whether
a WALKABLE transcript exists; it does not predict the answer, because OpenCode
reports `transcripts: none` and still answers from its session database.
`unknown` propagates through `enrich`, `generate`, and `record` without ever
collapsing into a measured zero — a reader that sees `unknown` knows no
measurement happened, while a reader that sees `0` knows a measurement happened
and found nothing.

**Success (transcript-walking target)**:
```toon
status: success
operation: metrics normalized-tokens
session_id: 21df86b6-731d-4b88-8ad0-507e05a872fa
output_file: .plan/local/plans/my-plan/work/normalized-tokens.json
phases_attributed: 6
message_count: 412
subagent_phases_attributed: 4
subagent_calls_attributed: 11
subagent_transcripts_walked: 11
four_field_phases_attributed: 6
four_field_scope: main_plus_subagent
unclassified_tool_calls: 0
```

`unclassified_tool_calls` is the run-level count of tool names outside the classifier's population-derived domain. A non-zero value is the signal that a new tool name has appeared and the classifier needs extending — the name was counted, not dropped.

**Success (OpenCode — measured from the session database)**:
```toon
status: success
operation: metrics normalized-tokens
session_id: ses_root_abc123
root_session_id: ses_root_abc123
output_file: .plan/local/plans/my-plan/work/normalized-tokens.json
phases_attributed: 6
four_field_phases_attributed: 6
four_field_scope: main_context
message_count: 412
subagent_calls_attributed: 11
subagent_phases_attributed: 4
```

`root_session_id` is the root the given identity resolved to, so a tree reached
twice (two identities naming the same root) is summed once.
`four_field_phases_attributed` is this SESSION's attribution count — the phases
whose bucket carries the four usage fields — and equals `phases_attributed` on
these targets. `manage-metrics enrich` does not sum it across captured identities:
it reports the DISTINCT-phase count from its merged view, so a plan that captured
two sessions attributing the same phases still reports the number of phases.

`four_field_scope` states what the four usage fields already cover on this target:
`main_plus_subagent` where the walk folds sub-agent transcripts into them, and
`main_context` where the root session and its descendants are kept in separate
buckets. A consumer composing a phase total must add the sub-agent figure only in
the `main_context` case; adding it in the other double-counts the sub-agents.

**No-op (no transcript located)**:
```toon
status: no-op
operation: metrics normalized-tokens
reason: transcript_not_found
alternative: pass --total-tokens manually to metrics capture
```

**No-op (OpenCode — the session store cannot answer)**: the `reason` is the
reader's own named reason, verbatim:

```toon
status: no-op
operation: metrics normalized-tokens
reason: schema_unsupported
alternative: pass --total-tokens manually to metrics capture
```

**Error (output write failed)**:
```toon
status: error
operation: metrics normalized-tokens
error: io_error
message: "Failed to write normalized-token result to <path>: <reason>"
```

**Gate input signal (finalize session routing).** The finalize entry resolver gates its late-capture-failure abort on whether the target's session identity could be RESOLVED this run, read from the live runtime target at the point of use: a `session capture` `no-op` (variable unset, or the store absent / unreadable / schema-unsupported, each carrying its named reason) means the identity could not be resolved, so finalize proceeds unenriched with the population-carrying gap flag; a target that resolved an identity keeps the hard block on absent identity. `metrics normalized-tokens` answering `transcript_not_found` or a named store reason is a consequence of the same condition, not a second signal. No new operation — the existing answers ARE the signal.

---

### `chat extract-signal`

Reduce a platform session transcript to its signal-bearing turns and return a normalized record, so a consumer with a `session_id` gets the conversational signal without touching a session JSONL itself. This operation holds the target's transcript-FORMAT knowledge; a consumer that needs signal from a session transcript invokes it and never parses a transcript.

**Arguments**: `--session-id <id>` (required)

The success payload is always the same seven-field record, whether the reduction kept one turn or none:

```toon
status: success
operation: chat extract-signal
session_id: 21df86b6-731d-4b88-8ad0-507e05a872fa
transcript_path: /home/user/.claude/projects/-home-user-repo/21df86b6-731d-4b88-8ad0-507e05a872fa.jsonl
reduced_transcript: "user: <operator prose>. Another operator turn carries [STATUS]."
raw_turn_count: 120
kept_raw_count: 18
operator_turn_count: 9
gate_decision_count: 2
reduced_bytes: 14832
no_signal: false
```

- `reduced_transcript` — the kept turns as `role: text` blocks in document order, joined by a blank line. Recovered gate decisions are rendered under the `operator-decision` role.
- `raw_turn_count` / `kept_raw_count` — parseable turns before reduction and the raw turns kept. `raw_turn_count - kept_raw_count` is how much was boilerplate. Recovered gate decisions were never raw turns, so they appear as extra entries in `reduced_transcript` and are counted by `gate_decision_count` alone.
- `operator_turn_count` / `gate_decision_count` — the two operator-signal classes, counted separately so a caller can distinguish surviving VOLUME from operator SIGNAL.
- `reduced_bytes` — the UTF-8 byte length of the transcript **this reduction produced**. The runtime reports it and does NOT decide whether it fits a budget: read-budget policy is consumer-side, so the caller derives `over_budget` itself. The reduction is never truncated by the runtime.

  ⛔ **It is a PRODUCTION figure, not a DELIVERY measurement, and a budget decision must not be taken on it.** It describes what the runtime handed to its caller, and says nothing about what that caller in turn emits or what the eventual reader receives — the two diverge exactly when a consumer's serialization loses part of the payload, which is the case a budget decision most needs to see. A consumer that owns a read budget therefore measures the transcript IT emits and gates on that; `plan-retrospective`'s `extract-chat-signal.py` publishes `reduced_transcript_delivered_bytes` for precisely this and derives `over_budget` from it, forwarding `reduced_bytes` unchanged beside it so the gap between the two stays visible rather than being reconciled away.
- `no_signal` — `true` when the transcript carried no operator signal of either kind (`operator_turn_count == 0` AND `gate_decision_count == 0`). Deliberately NOT a survivor count: a survivor count rises with every class of injected instruction text the filter fails to recognise, so keying the verdict on it made reported health strengthen as measured signal degraded. The verdict is keyed on operator-authored counts.

A transcript with no operator signal can still retain marker-bearing `assistant` turns, so a success with `no_signal: true` may carry a non-empty `reduced_transcript`. `no_signal` decides the caller's tier — never the emptiness of `reduced_transcript`.

**No-op (no transcript located / no transcript supported)**:
```toon
status: no-op
operation: chat extract-signal
reason: transcript_not_found
alternative: "run on a target that exposes a session transcript, or record the session with session capture first"
```

A target that exposes no walkable transcript (OpenCode) declines the primitive: it performs no reduction and carries none of the record's signal fields, which are ABSENT rather than zero — an unmeasured target must not be indistinguishable from a target whose transcript genuinely carried no operator signal. This is the declinable-primitive posture of ADR-011 and the explicit-unknown rule of ADR-009.

**Error (transcript read failed)**:
```toon
status: error
operation: chat extract-signal
error: io_error
message: "Failed to read session transcript <transcript_path>: <reason>"
```

### The operator-provenance predicate

The reduction keeps only OPERATOR-AUTHORED `user` turns; the harness injects synthetic turns under the `user` role that carry no operator signal, and a role-only filter cannot tell them apart from a real utterance. The predicate does **not** enumerate the synthetic shapes it knows about. It asks the opposite question: **does operator prose remain once every harness envelope is stripped?** A turn is dropped when the residue is empty.

- an **empty or whitespace-only** turn (a tool-result placeholder with no text block) — no residue;
- a turn that is **wholly a harness envelope** — one or more XML-ish tag blocks with nothing outside them. The match is generic over the tag *name*, so an envelope introduced later is recognised without editing anything;
- a **synthetic skill-load** turn — a loaded skill's body injected into the conversation, recognized by a `Base directory for this skill:` line followed by a markdown heading — or an **envelope-less harness notice** (session re-entry, the local-command caveat, stop-hook feedback), matched as a literal prefix because it carries no tag to key on. The notice is matched against the **residue**, not the raw turn, so an envelope attached ahead of it does not hide it. That prefix list (`_chat_provenance.HARNESS_NOTICE_PREFIXES`) is a sample, not a closed set.

Three rules keep the residue trustworthy:

- **Only a matched open/close pair is an envelope.** Stray markup in operator prose stays in the residue rather than swallowing the rest of the turn.
- **Only the outermost pair is stripped**, so an unmatched tag earlier in a turn cannot suppress stripping of a well-formed envelope that follows it.
- **Some envelopes carry the operator's own words.** A slash command's `<command-args>` wrapper contains the operator's instruction (the primary channel this project drives runs through); its inner text is kept as residue, and this allow-list (`_chat_provenance.OPERATOR_BEARING_TAGS`) is safe in the direction an allow-list can be — an unlisted operator-bearing envelope reads as synthetic, never the reverse.

The direction of failure is the design. An enumeration fails toward *operator* for any wrapper nobody listed — the direction that inflates the survivor count and manufactures a falsely healthy verdict. Residue-based classification fails toward *synthetic* for any injection that carries an envelope; an envelope-less notice is outside that guarantee and covered only by the literal-prefix backstop. The residual gap is published rather than papered over: a new envelope-less notice is a false *operator* and the only part of the mechanism that needs updating when the harness adds a shape.

### The gated-decision channel

On a gated run the operator's decisions arrive as **tool results, not user turns** — a permission grant or refusal, or an `AskUserQuestion` selection. A reducer that keeps only free-form turns measures only the channel the operator did not use. Such results are recovered into the reduced transcript under the `operator-decision` role and counted in `gate_decision_count`. Both tests are deliberately narrow — the answering tool-use id, or a verbatim operator-refusal notice anchored at the payload start — so a counter of operator signal fails toward *not* counting and ordinary tool output is never mistaken for a decision.

**The generalizable rule**: when a channel's producer injects synthetic entries under the same structural label real entries use, a filter keyed on that label measures the label, not the content. Identify provenance positively, so an unrecognised producer shape fails toward *synthetic*; and derive any downstream sufficiency flag from what the surviving set **is**, never from how much of it there is.

---

### `subagent dispatch`

Return the platform-specific invocation parameters for spawning a focused subagent.

**Arguments**: `--agent <name>` (required), `--prompt-file <path>` (optional), `--context <json>` (optional)

`--agent` is the agent file stem — `execution-context-level-3`, not a path, not a glob and not the `{bundle}:{name}` notation a `Task:` call uses. A name outside the stem character set (letters, digits, `_`, `.`, `-`, not starting with `.`) resolves to nothing: on Claude that is a `prompt_not_found` miss, on OpenCode and Antigravity a vacuous tool-mapping check followed by the dispatch. A `{bundle}:{name}` value is refused on Claude with a message that says `--agent` takes an agent file stem and names the stem the value would have meant — the part after the colon — so the miss cannot be read as a wrong name or an unsearched root. No bundle-qualified name is ever resolved; the message adds a diagnosis, never a second lookup form.

The `--context` object carries the caller's dispatch attestations and its prompt substitutions. The two runtimes that carry an inline branch (OpenCode, Antigravity) consume two keys at the seam and never merge them into the prompt: `spawning_tool_available` (the spawning-tool signal — an explicit `false` declares the tool absent in this envelope) and `dispatch_mode` (an explicit `"inline"` pins the inline branch whether or not the tool exists; any other value is rejected as `invalid_argument`). Claude's `Task` tool is always present in the orchestrator's envelope, so its runtime has no inline branch and reads neither key; it merges the remaining `--context` into the prompt as a `## Context` block, where a caller that passes an attestation key sees it.

Every target echoes the requested `--agent` back inside its invocation: as `invocation.subagent_type` on Claude and Antigravity, and as `invocation.agent` on OpenCode 2 (whose sub-agent tool takes `{agent, description, prompt}`). No target substitutes an agent of its own choosing, so a caller's selection always reaches the invocation.

**Agent-file resolution.** Claude resolves `--agent` before composing anything — it sources the invocation description from the agent's markdown and answers `prompt_not_found` when no file resolves. Two SHAPES are probed, each across every root in that order before the next shape starts; the roots are the deployed bundle cache first, then the script-relative `marketplace/bundles` source tree:

1. the FLAT shape, `{root}/{bundle}/agents/{name}.md` — the source tree, and a cache that keeps one directory per bundle;
2. the VERSIONED shape, `{root}/{bundle}/{version}/agents/{name}.md` — the deployed plugin cache, where the version directory is chosen by `script-shared`'s `select_live_version_dir` with eligibility "this version directory carries the requested agent" (so an older directory stays reachable when the newest does not ship it, and the agent can come from an older directory than the one serving the running scripts).

The flat shape going first across all roots is what keeps a bare name resolving from the source tree in a checkout, where the deployed cache carries it too. An emitted `execution-context-level-{N}` variant never lives in `marketplace/bundles`, so in a source checkout it is the versioned pass that resolves it — which is why the level-suffixed names in the examples below are reachable on a machine that has the bundle installed. (An emitted flat tree, `target/{target}/{bundle}/agents/`, carries those variants too, and reaches them through the flat pass like any other flat root.) OpenCode and Antigravity run the same lookup for their tool-mapping check but supply no deployed root, so it sees the source tree only and is vacuous where that tree is absent; their dispatch is unaffected either way.

The admitted registry is `antigravity, claude, opencode` — derived live from `platform_runtime._REGISTRY` via `describe_targets`, never a hard-coded literal.

Per-harness dispatch outcomes:

- **Claude** — `Task` tool with the agent frontmatter description; unmapped frontmatter tools decline as `no-op`.
- **OpenCode** — `subagent` tool, conditional on verify-first clause 1 (tool available in the envelope) and clause 2 (the requested agent's frontmatter tools map onto the OpenCode tool set via `targets/opencode/mapping.json`). A caller passing `task_tool_available: false` (legacy) or the target-neutral `spawning_tool_available: false` in `--context` takes the explicit logged inline branch (`no-op` carrying the inline fallback) instead of a faux success; a caller passing `dispatch_mode: "inline"` takes it by explicit request; an agent requiring an unmapped tool takes the same inline branch.
- **Antigravity** — `invoke_subagent` tool, keeping that mapping on every path, conditional on the same two verify-first clauses: `spawning_tool_available: false` in `--context` takes the explicit logged inline branch, `dispatch_mode: "inline"` pins it by explicit request, and an agent requiring a tool outside `targets/antigravity/mapping.json` takes the same inline branch. When the agent file is unresolvable or the mapping is unreadable the clause-2 check is vacuous and the dispatch proceeds; an agent file that resolves but cannot be read parses as an agent declaring no tools, which answers a measured empty rather than a refusal.

Every inline-branch `no-op` of the two inline-capable runtimes (OpenCode, Antigravity) carries `dispatch_mode: inline` and `dispatch_boundary_rows: 1`: the caller records exactly one dispatch-boundary row for the inline envelope when it returns, so an inlined envelope is as visible in the metrics ledger as a dispatched one. Claude has no inline branch, so no Claude `no-op` carries them.

Transcripts vocabulary: no dispatch has happened at this seam — the payload carries invocation parameters, not a run — so every success carries `usage: unknown` rather than a measured zero, and every inline-branch `no-op` propagates usage as unknown the same way. `unknown` here shares the manage-metrics unknown vocabulary: absent measurement is stated, never zero-filled.

**Success (Antigravity)**:
```toon
status: success
operation: subagent dispatch
platform: antigravity
usage: unknown
invocation:
  tool: invoke_subagent
  description: Run execution-context-level-3
  prompt: ...agent body with context merged...
  subagent_type: execution-context-level-3
```

**No-op (OpenCode inline branch — tool unavailable)**:
```toon
status: no-op
operation: subagent dispatch
reason: OpenCode 'subagent' tool is not available in this envelope — take the explicit logged inline branch instead of dispatching
alternative: Inline the agent logic in-turn and propagate usage as unknown
dispatch_mode: inline
dispatch_boundary_rows: 1
```

**No-op (inline branch pinned by `dispatch_mode`)**:
```toon
status: no-op
operation: subagent dispatch
reason: The caller pinned dispatch_mode=inline for this envelope — run the envelope inline and record one dispatch-boundary row for it when it returns
alternative: Run the agent logic in-turn in the main context and propagate usage as unknown
dispatch_mode: inline
dispatch_boundary_rows: 1
```

**Success (Claude — `execution-context-level-3` resolved from the deployed bundle cache)**:
```toon
status: success
operation: subagent dispatch
platform: claude
usage: unknown
invocation:
  tool: Task
  description: Generic dispatcher for every plan-marshall
  prompt: ...agent body with context merged...
  subagent_type: execution-context-level-3
```

Claude derives `description` from the agent's own frontmatter, truncated to its first five words (`_short_description_from_agent`). A level variant keeps the canonical agent's description, so the string above is the canonical `execution-context` description — which is why this example shows a string different from its `subagent_type`, while the OpenCode example below composes `Run {agent}`.

**Success (OpenCode)**:
```toon
status: success
operation: subagent dispatch
platform: opencode
usage: unknown
invocation:
  tool: subagent
  agent: execution-context-level-3
  prompt: ...agent body with context merged...
  description: Run execution-context-level-3
```

OpenCode composes its `description` as `Run {agent}`, so that field and `agent` always name the same agent — the difference from the Claude example above is the description SOURCE, not the selection: both echo the requested agent.

**No-op (unmapped tools)**:
```toon
status: no-op
operation: subagent dispatch
reason: "Agent team-coordinator-agent requires unmapped tools: SendMessage"
alternative: Remove unsupported tools from agent frontmatter or inline the agent logic
dispatch_mode: inline
dispatch_boundary_rows: 1
```

**Error (prompt file not found)**:
```toon
status: error
operation: subagent dispatch
error: prompt_not_found
message: "prompt file not found: prompts/my-prompt.md"
```

**Error (agent file not found)**:
```toon
status: error
operation: subagent dispatch
error: prompt_not_found
message: "Agent 'execution-context-level-9' not found; searched: /home/me/.claude/plugins/cache/plan-marshall, /home/me/git/project/marketplace/bundles"
```

**Error (bundle-qualified agent name)**:
```toon
status: error
operation: subagent dispatch
error: prompt_not_found
message: "--agent takes an agent file stem, not a bundle-qualified name: pass 'execution-context-level-3' (the part after the colon), not 'plan-marshall:execution-context-level-3'"
```

The agent-file message lists exactly the roots the lookup probed, so a miss distinguishes a wrong name from a root that was never searched. When no root exists at all the message says so instead of listing nothing. A value in the `{bundle}:{name}` notation answers the second message instead: it is not a name that failed to resolve but a name in the wrong form, so the message says what `--agent` takes and names the stem the value would have meant, rather than listing roots as if a lookup had run. A path-shaped or glob-shaped value in either half of that notation is not the notation and keeps the plain miss. An agent file that resolved but could not be read answers the same code with the path it resolved to — on the no-`--prompt-file` path, which is the only one that reads the agent's body. Only Claude answers either: OpenCode and Antigravity run the resolution for their tool-mapping check and dispatch anyway when it comes back empty.

---

### `wait for`

Hold a bounded wait until a **concrete, pollable observable** reaches a terminal state, and return a normalized, observable-independent outcome.

The `--observable` argument names a *kind* drawn from a closed enumerated set — it is deliberately **not** an opaque caller-supplied condition descriptor, because a runtime subprocess has no way to evaluate an arbitrary predicate and could only ever answer one with an unsubstantiated `unknown`. An unrecognised kind is rejected with `unsupported_observable` rather than silently awaited.

**Observable kinds**:

| Kind | `--reference` | Inspected surface |
|------|---------------|-------------------|
| `build-job` | The daemon-assigned `job_id` | The marshalld build-server job status surface, whose terminal vocabulary already distinguishes an externally killed job from a failed one |

**Arguments**: `--observable <kind>` (required), `--reference <id>` (required), `--bound-seconds <n>` (required, positive)

**Outcomes**: `succeeded`, `failed`, `timed_out`, `killed` (all `terminal: true`), and `pending` (`terminal: false`).

Two fail-closed rules are part of the contract. **Silence is not success**: the terminal-state set covers the failure signatures, so a negative outcome is reported as the negative outcome and never mistaken for continued waiting. **A bound is not a verdict**: exhausting `--bound-seconds` yields `outcome: pending` with `terminal: false` — an explicit unknown the caller must act on — never an implicit pass. An unreachable inspection channel is an `error`, likewise never a pass.

The governing policy — when to wait, who may hold a wait, and the tiered realisation — lives in `plan-marshall` `standards/waiting.md`; the placement decision is ADR-011.

**Success (terminal outcome)**:
```toon
status: success
operation: wait for
observable: build-job
reference: job-7f3a91
outcome: succeeded
terminal: true
elapsed_seconds: 47
bound_seconds: 600
```

**Success (bound exhausted — explicit unknown, NOT a pass)**:
```toon
status: success
operation: wait for
observable: build-job
reference: job-7f3a91
outcome: pending
terminal: false
elapsed_seconds: 600
bound_seconds: 600
```

**Success (terminal failure signature)**:
```toon
status: success
operation: wait for
observable: build-job
reference: job-7f3a91
outcome: killed
terminal: true
elapsed_seconds: 112
bound_seconds: 600
```

**Error (unrecognised observable kind)**:
```toon
status: error
operation: wait for
error: unsupported_observable
message: "--observable 'ci-run' is not an inspectable observable kind; valid kinds: build-job"
```

**Error (inspection channel unreachable)**:
```toon
status: error
operation: wait for
error: observable_unreachable
message: the build-job inspection channel could not be reached (socket_absent); the wait is not held and no outcome is implied
```

**No-op (OpenCode — no runtime-held wait channel)**:
```toon
status: no-op
operation: wait for
reason: "OpenCode's runtime holds no wait channel — it has no hook channel (issue anomalyco/opencode#8619) and no shared build layer to inspect an observable through, so a wait held here would be unobservable and could not be re-attached"
alternative: "Invoke the observable's own bounded-wait verb synchronously in-turn (build-server-client wait, ci checks wait), or checkpoint and re-dispatch to re-establish the wait from persisted state"
```

---

### `health-check`

Verify platform integration.

**Arguments**: `--checks all|permissions|display|mcp-diagnostics` (required)

#### The per-label value domain of `detail`

The `display` check's `detail` is a `; `-joined list of per-label readings. Each reading reports its surface against a **three-value** domain, because a surface can be installed in `.claude/settings.json`, in `.claude/settings.local.json`, in both, or in neither:

```text
<label>: present      — the surface is installed in exactly one settings file
<label>: divergence   — the surface is installed in BOTH settings files
<label>: MISSING      — the surface is installed in neither
```

Casing encodes severity. `MISSING` is uppercase because it is the actionable gap and the documented grep target; `present` and `divergence` are lowercase because both report an installed surface.

The `hook` check reports the same four installation states, but its `detail` is **prose naming the settings file(s)**, not a `<label>: <value>` reading — so only `divergence` appears as a literal token there (`SessionStart hook entry: divergence — present in …`). Its absent state reads `missing from both …` in lowercase prose. **The `MISSING` grep target is therefore a `display` guarantee only**; a consumer testing the `hook` check for an absent entry must branch on `healthy: false`, never on a text scan.

`divergence` is **non-fatal and report-only**. It never contributes to a check's `healthy` value and therefore never reaches the `display` check's fail-closed gate — the `error: display_unhealthy` refusal is driven by `healthy: false` alone, and a divergent label is by definition installed. The `hook` check likewise stays `healthy: true` for a dual-homed entry. This is deliberate: consumers branch on the returned `status`, so a divergence that flipped the verdict would route an already-installed project into an install prompt. Nothing in the runtime repairs, migrates, or rewrites a dual-homed install; the report is the whole remedy.

The `results[N]{check,healthy,detail}` row shape is **unchanged** by this domain — no fourth key is added, and the widened vocabulary lives entirely inside the existing `detail` string.

The three values apply uniformly to every label reporting a **hook entry** — the nine render-trigger labels and `PreToolUse:enforcement` alike. The `statusLine` and `env.CLAUDE_CODE_DISABLE_TERMINAL_TITLE` labels stay two-valued: they are not hook entries, and the two files' values are reconciled first-seen-wins rather than being concatenated, so there is no dual-homed state for them to report.

**What `divergence` deliberately does not claim.** Whether Claude Code executes both byte-identical hook entries or collapses them to one is **deliberately left unestablished** — this contract asserts nothing about it. The report is a valid remedy either way: it neither asserts double execution nor requires it. What it does assert is that the operator's configuration says something in two places, which is a fact about the configuration and is worth surfacing whichever way the platform resolves it.

**Success (all checks passing)**:
```toon
status: success
operation: health-check
checks_run[4]:
  - permissions
  - display
  - mcp-diagnostics
  - hook
all_healthy: true
results[4]{check,healthy,detail}:
  permissions,true,settings.json present; allow array has 12 entries
  display,true,render-title hook entry present in .claude/settings.local.json
  mcp-diagnostics,true,"MCP server reachable at 127.0.0.1:64342"
  hook,true,SessionStart hook entry present in .claude/settings.local.json
```

**Success (some checks failing)**:
```toon
status: success
operation: health-check
checks_run[2]:
  - permissions
  - hook
all_healthy: false
results[2]{check,healthy,detail}:
  permissions,true,settings.json present; allow array has 12 entries
  hook,false,SessionStart hook entry missing from both .claude/settings.json and .claude/settings.local.json; run marshall-steward to install
```

The `permissions` check's `detail` names the settings file it **actually resolved** — the read selector's `_claude_project_settings_read_path()` result — never a hardcoded literal. On a project holding only `settings.json` the detail reads `settings.json present; …`; only a project carrying `settings.local.json` reads `settings.local.json present; …`.

**Declining.** A target that cannot report on its platform integration returns a `no-op` with a `reason` and an `alternative` rather than inventing health results.

**Error**:
```toon
status: error
operation: health-check
error: marshal_not_found
message: .plan/marshal.json not found; run 'project initial-setup' first
```

---

### `runtime-info`

Collect runtime information for the `client.toon` pre-flight artifact. See
`standards/runtime-info.md` for the schema,
the best-effort drop semantics, and the extension-point contract.

**Arguments**:
```text
--model <id>      Self-reported model the executing LLM ran under (optional)
--effort <level>  Self-reported effort level (optional)
```

**Success (all attributes readable)**:
```toon
status: success
operation: runtime-info
harness: claude
harness_source: env
transcripts: full
model: claude-sonnet-4-5
model_source: measured
model_type: chat
model_version: 2026-09-01
effort: standard
effort_source: measured
bundle_version: 0.1.1919
executor_version: 0.1.1916
```

**Success (best-effort drop)**:
```toon
status: success
operation: runtime-info
harness: claude
harness_source: local_config
transcripts: full
bundle_version: 0.1.1919
```

**Error (unregistered target)**:
```toon
status: error
operation: runtime-info
error: unknown_target
message: "runtime.target 'unknown-platform' is not in the registry; valid targets are: antigravity, claude, opencode"
```

**Declining.** A target that cannot collect runtime information returns a
`no-op` with a `reason` and an `alternative` rather than fabricating values:

```toon
status: no-op
operation: runtime-info
reason: no script-accessible source exposes runtime information on this target
alternative: record the client attributes manually
```
