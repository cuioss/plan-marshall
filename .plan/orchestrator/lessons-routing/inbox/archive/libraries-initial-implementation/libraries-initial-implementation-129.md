envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-11-30T16:54:13Z
revision=2
amended=2026-12-04T10:26:38Z

# Candidate lesson: `architecture search --content` was rejected with `--plan-id` before the verb

Component: `plan-marshall:manage-architecture`.
Source: libraries-initial-implementation, plan-26-git-timestamp-hardening-002.

## What happened

Two content searches in phase 5 were rejected by argparse (exit 2, `failure_kind=argparse_rejection`):

- 10:01:50Z `architecture.py --plan-id <plan> search --content --pattern 'clientBuilder|ProcessBuilder|AiaRetrievalProbe|toString\(\)'`
- 10:59:23Z `architecture.py --plan-id <plan> search --content --pattern 'static byte\[\] dnsName'`

Both put `--plan-id` before the `search` verb; the first pattern also used regex alternation. The script log records only the command line, not the parser message, so the cause is unknown. After the second rejection the leaf found the code with `git show` instead.

## Candidate rule

Before calling `architecture search --content` with `--plan-id`, check the canonical-invocation block for where `--plan-id` goes and whether it is accepted at all; do not assume the router position the `ci` script uses. Check whether `--pattern` is a regex or a literal before passing alternation or escaped metacharacters. A follow-up should find out which of the two caused the rejection, and the script log should keep the parser message.

## Recurrence (plan-27-forms-stages-010)

The run called `architecture.py --plan-id P search --content --pattern '...'` (`--plan-id` before the verb) and then a `search` with `--module`, which `search` does not declare (declared: category, content, ignore-case, literal, pattern, plan-id, pre, pre-ref, project-dir; `--module` exists only on sibling verbs such as `commands` and `derived-module`). Both exited 2 with `argparse_rejection`. Same rule: pass `--plan-id` after the verb and narrow by the pattern, or by `architecture files --module X` first.

## Recurrence (plan-30-docs-restructure-077)

Four finalize rejections: `--plan-id` before `resolve` once and before `search` twice, and an undeclared `search --module` once. Three logged only the command line, so the parser's reason is lost.
