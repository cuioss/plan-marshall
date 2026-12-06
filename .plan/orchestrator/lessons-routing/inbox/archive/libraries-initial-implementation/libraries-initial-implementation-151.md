envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-12-01T09:09:16Z
revision=3
amended=2026-12-02T16:18:05Z

# Candidate lesson (bug): invented flags and verbs on three scripts, one of them twice in one phase

Components: `plan-marshall:manage-architecture` (`architecture search`), `plan-marshall:manage-findings` (`qgate`).
Source: libraries-initial-implementation, plan-29-forms-hardening-2-009 and -010 (script-failure clusters of the run, exit_code=2, failure_kind=argparse_rejection).

## What happened

1. `architecture search` was called with `--path` in phase-3-outline (2026-11-30T17:29:29Z). The parser declares category, content, ignore-case, literal, pattern, plan-id, pre, pre-ref, project-dir; `--path` exists only on the sibling verb `which-module`. A second call in the finalize code review put `--plan-id` before the verb (`architecture.py --plan-id ... search --content --pattern '...'`); the log records only the command line, not the rejected token.
2. `manage-findings qgate query` was called twice in the outline feedback loop (17:36:40Z and 17:39:51Z). `query` is not a registered verb of `qgate` (registered: add, clear, list, resolve, resolve-by-rule, resolve-evidenced); the correct form is `qgate list`.

## Root cause

The caller paraphrases a verb or flag from the neighbouring verb or from common usage instead of quoting the canonical invocation. The second `qgate query` came after the first rejection had already printed the registered-verb list, so the correction was not read before the retry.

## Candidate rule

Quote flags and verbs from the skill's canonical invocation block, never from memory. After an argparse rejection that lists the registered verbs or declared flags, the next call is built from that list. A flag that exists only on a sibling verb (`--path` on `which-module`) is named in the canonical block of the verb a caller is likely to confuse it with. Related earlier candidate: the `--number` flag of `get-deliverable` (the typed-ID flag rule).

## Recurrence (plan-24-git-core-hardening-007 and -008)

Two more rejections of the same class, in one plan: `manage-references get` was called without the required `--field` (refine re-dispatch, 2026-11-30T17:25:53Z; `get` reads one field, a caller that wants the whole document needs the verb that returns it), and a code-review leaf again passed `--plan-id` to `architecture` before the `search` verb (`architecture.py --plan-id ... search --content --pattern '...'`, 2026-12-01T08:13:06Z). The `ci` router takes `--plan-id` before the verb and the caller seems to assume `architecture` does the same; the log does not record which part was rejected. Addition to the candidate rule: the code-review workflow's content-search example should show the exact `architecture search --content` invocation it expects, with `--plan-id` after the verb.

## Recurrence (plan-27-forms-stages-012)

A fourth plan, three more signatures of the same cause. (a) `manage-status read --field`: `read` declares only `--plan-id` and `--store`; `--field` exists on the sibling verbs `metadata` and `update-field` (read one value with `metadata --field`). (b) `orchestrator inbox detect` without the required `--source-id`, hit at the finalize step's orchestration-context resolution (read it first with `manage-plan-documents request read --section source_id`). (c) a `manage-findings` call with several paths passed as separate words where the flag takes one value (the exact form was not re-verified). Also the third occurrence of `manage-findings qgate query` (message 130). All exited 2 with `argparse_rejection` and were retried. (Sources: plan-27-forms-stages-012 and plan-27-forms-stages-018.)

## Recurrence (plan-16-directory-login-lifecycle-007)

The finalize signal scan of plan-16-directory-login-lifecycle recorded 7 script failures (class `script_failure`) across three notations (`manage-architecture:architecture`, `manage-status:manage-status`, `manage-tasks:manage-tasks`); the individual calls were not re-analysed, so these are leads, not findings. They fit the argparse-rejection signature (an invented verb or flag, or a flag in the wrong position) and should be checked against the `[ERROR]` lines of the plan's script log before a script fix is owed.
