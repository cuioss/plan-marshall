envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-12-06T20:00:56Z

component=plan-marshall:manage-architecture
category=anti-pattern
source=script-failure cluster, notation plan-marshall:manage-architecture:architecture (2 argparse rejections)

# architecture search called with flags it does not declare

## What happened

Two `argparse_rejection` failures (exit 2) in plan-34-module-docs:

- 2-refine: `architecture search ... --module X`. `search` declares `category, content, ignore-case, literal, pattern,
  plan-id, pre, pre-ref, project-dir`; `--module` exists only on sibling verbs (`commands`, `derived-module`).
- 6-finalize functional-review: `architecture --plan-id plan-34-module-docs search --content --pattern
  'catch \((RuntimeException|Error|Throwable|VirtualMachineError)'` was rejected (the `--plan-id` placement before the
  verb and/or the regex value is the likely cause; the logged detail is only the argv).

## Rule

`search` has no module scoping; narrow by `--pattern` or run `files --module X` first. Place `--plan-id` where the
verb's parser declares it (verb-scoped for `search`). Pass a regex pattern with `--literal` absent and verify the
canonical invocation before calling.
