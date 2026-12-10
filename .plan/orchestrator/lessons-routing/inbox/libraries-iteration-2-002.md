envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-10T11:28:59Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan plan-02-core-leftovers, PR 137), inbox message plan-02-core-leftovers-007.

component=plan-marshall:manage-architecture
category=bug
source=script-failure cluster plan-marshall:manage-architecture:architecture (work log 47a52b at 15:07:27Z in code-review, 1b1dad at 19:39:10Z in finalize-step-simplify; both exit 2, failure_kind argparse_rejection)

# `architecture --plan-id X search --content --pattern P` is reported as an argparse rejection although the form matches the help

## Observation

Two finalize dispatches ran a content search through the architecture inventory and both failed with exit 2,
classified `argparse_rejection`:

- `architecture.py --plan-id plan-02-core-leftovers search --content --pattern 'FAILED.*lookup|lookup.*FAILED|unreadable reference|ThrowingRefDatabase|RefDatabase'`
- `architecture.py --plan-id plan-02-core-leftovers search --content --pattern '(withoutValue\(|interface Step|JGitWorktreeOperations\.Step|Constants\.R_HEADS|import org\.eclipse\.jgit\.lib\.(Repository|Constants);)'`

Checked afterwards against the installed script (plan-marshall 0.1.2266): `--plan-id` is a top-level flag placed
before the verb, and `search` accepts `--content --pattern`, so the logged form matches the help. The logged
detail carries only the invocation, not argparse's own message, so the actual cause is not visible in the work
log. Candidates: the regex patterns (both use `|`, parentheses and backslashes) being split or re-quoted on the way
to argparse, or a non-argparse exit 2 (for example the `--plan-id` worktree resolution) being classified as
`argparse_rejection`.

## Rule (proposed)

The executor's `script_failure` record for an argparse rejection should carry argparse's error text, not only the
argv, so the cause can be read from the log. Verify whether `search --pattern` with regex alternation survives the
executor's argument passing; until then, prefer `--literal` patterns or several narrow searches.
