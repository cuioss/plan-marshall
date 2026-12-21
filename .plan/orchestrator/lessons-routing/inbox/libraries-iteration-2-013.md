envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:15Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-18, plan-marshall plan plan-18-tags-concept), inbox message plan-18-tags-concept-004, created 2026-12-10T12:48:44Z.

component=plan-marshall:automatic-review
category=anti-pattern

# review_completeness: a bot_kind:value pair was passed to the bare-token flag --finished-review-bots

## What happened

During the first automatic-review run of plan-18-tags-concept (PR #140), the agent called
`plan-marshall:automatic-review:review_completeness` with `--finished-review-bots coderabbit:review_body`. The script
rejected the call (exit 1, `error: malformed_bot_flag`): `--finished-review-bots` accepts only bare `bot_kind` tokens
(for example `coderabbit`). A `bot_kind:value` pair belongs on one of the pair-form flags. The guard worked as intended.
Without it, the token would have been read as a bot named `coderabbit:review_body` and matched nothing. The step then
finished with outcome `done`. It was the only failing script notation of the run (`signal_script_failure_clusters_count`
was 1).

## Lesson

Before calling `review_completeness`, take each flag's form (bare `bot_kind` or `bot_kind:value` pair) from the
script's canonical-invocation block, not from the shape of the values you collected. Pass the pair-shaped values,
such as `coderabbit:review_body`, only to the pair-form flags, and pass bare bot names to `--finished-review-bots`.
Possible improvement: in the automatic-review workflow text, show both forms next to each other where the flags are
assembled.
