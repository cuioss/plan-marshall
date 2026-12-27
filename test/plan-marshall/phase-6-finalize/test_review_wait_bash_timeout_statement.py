#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Every documented review-wait call states the Bash timeout it must be issued with.

A review wait is a call that holds until a reviewer has answered: ``ci pr
wait-for-comments``, the ``github_re_review re-review`` await, and ``bot_completion`` with
``--wait-seconds``. Each returns a TOON the next step branches on, so each is a
RESULT-BEARING call: it must return inside the Bash call. The observed
failure had the host move them to the background after 180 s — the configured waits
default to 180 s (``review_bot_buffer_seconds``) and 600 s
(``re_review_await_timeout_seconds``) — after which the leaf stopped waiting on its own
background work and reported only on a later notification.

The defect is that the documented invocations carry no Bash-timeout statement at all:
each fence shows the call and says nothing about the Bash tool's ``timeout`` parameter,
so a caller issues it on the host default and the host backgrounds it. This suite pins
the document side of the repair:

* the documented wait-invocation population is DERIVED from the fenced executor calls of
  the documents that show a review wait, never listed — so a wait call added later to
  any of them, in the documented fenced-command shape, fails on arrival;
* every derived invocation is accompanied by a ``**Bash tool timeout**`` statement that
  names the SAME value the call passes as its budget (``--timeout``, or ``--wait-seconds``
  on ``bot_completion``) as a whole token (never a second
  wait constant, and never a value that merely shares its prefix), names the foreground
  window the pair must stay inside, and CROSS-REFERENCES the one section that states the
  margin and the shortening rule (``automatic-review`` § "Result-bearing wait calls and
  the Bash timeout") — REWRITTEN: the margin is stated once there, not restated at every
  site, and the bound is the seam's foreground window, not its ceiling;
* shell line continuations are folded before the subcommand is read, so a documented call
  split across lines is not silently skipped;
* the workflow states that a result-bearing call moved to the background is a contract
  violation the leaf reports as such.

Every reader is exercised against synthetic text first, and the population is asserted
non-empty (per document, not only in total) before anything is swept over it: an empty
sweep is a pytest SKIP, not a failure, so a scan that matched nothing would report a
healthy pass over nothing.

Scope note. An existing documented-invocation guard,
``test_review_merge_invocation_contract_invocation.py``, reads two of these documents
but deliberately derives only its three review/merge SURFACE verbs; its own docstring
excludes ``re-review`` and ``pr wait-for-comments`` from its runnable surface because
their flags are not doc-derivable. Extending that sweep would change what its
argparse-parse invariant means. This module is therefore the one guard of the Bash-timeout
statement, in the same fixture style, over every document that shows a review wait and
the three wait verbs.

Two narrowings are accepted and recorded rather than hidden. The reader sees a wait call
only in the documented shape — a closed fenced block holding a ``python3
.plan/execute-script.py`` invocation — so an inline, tabular or prose-mentioned call is
invisible to it, and an UNCLOSED fence raises rather than silently truncating the sweep.
The documents are named in ``_DOCS``: a document that starts to show a review wait joins
the guard when it is added there, and each named document is asserted to show one.
"""

from __future__ import annotations

import re

import pytest

from conftest import get_skill_dir

_AUTOMATIC_REVIEW = get_skill_dir('plan-marshall', 'automatic-review') / 'SKILL.md'
_BRANCH_CLEANUP_REREVIEW = (
    get_skill_dir('plan-marshall', 'phase-6-finalize') / 'standards' / 'branch-cleanup-rereview.md'
)

#: The documents that show a review wait as a fenced executor call. ``automatic-review`` is
#: the producer; the others issue the same waits and share its contract.
_DOCS = (
    _AUTOMATIC_REVIEW,
    _BRANCH_CLEANUP_REREVIEW,
    get_skill_dir('plan-marshall', 'phase-6-finalize') / 'standards' / 'branch-cleanup.md',
    get_skill_dir('plan-marshall', 'tools-integration-ci') / 'standards' / 'pr-review-operations.md',
    get_skill_dir('plan-marshall', 'workflow-pr-doctor') / 'standards' / 'automated-review-lifecycle.md',
)

#: The wait verbs as a call carries them. Matched on the SUBCOMMAND rather than on
#: the bare script notation: ``github_re_review`` also documents ``recovery-action``,
#: and a bare-notation match would read that as a wait. ``bot_completion`` waits only with
#: its budget flag; without it the verb is a single read that returns at once.
_WAIT_INVOCATION = re.compile(
    r'\bgithub_re_review\s+re-review\b|\bpr\s+wait-for-comments\b|\bbot_completion\b.*--wait-seconds\b'
)

#: The wait's own budget, in either spelling a review wait passes it.
_TIMEOUT_ARG = re.compile(r'--(?:timeout|wait-seconds)\s+(?P<value>\S+)')

#: The heading a site's Bash-timeout statement opens with.
_STATEMENT_LEAD = '**Bash tool timeout**'

#: The seam every statement must name, and the property that keeps the Bash timeout
#: derived from the call's own wait rather than from a second constant.
_CEILING = 'harness bash-timeout-ceiling'

#: REWRITTEN pins: a site statement names the foreground window and cross-references
#: the one section stating the margin + shortening rule, instead of restating the
#: 60-second margin and the ceiling at every site.
_WINDOW = 'foreground window'
_CROSSREF = 'Result-bearing wait calls and the Bash timeout'

#: The document-level rule: a backgrounded result-bearing call is a contract violation
#: the leaf reports as such. Pinned as literals because the sentence IS the contract.
_VIOLATION_RULE = 'A result-bearing call the host moves to the background is a contract violation'
_REPORTS_RULE = 'reports it as such'
_DERIVATION_RULE = 'never a second, independent wait constant'

_EXEC_MARKER = 'python3 .plan/execute-script.py '

#: A fence opens on a run of at least three backticks or three tildes. Markdown has two
#: fence families, and a reader that knows only backticks silently skips a `~~~` block.
_FENCE_OPEN = re.compile(r'(?P<fence>`{3,}|~{3,})')

#: Words that say the margin is TAKEN AWAY. A statement carrying one of them subtracts
#: the margin from the Bash timeout however many addition words it also contains, so it
#: is refused outright: an addition word elsewhere in the paragraph cannot rescue it.
_SUBTRACTION = re.compile(r'\b(?:minus|subtracts?|subtracted|subtracting|less than)\b', re.IGNORECASE)


def _fence_marker(line: str) -> str:
    """The fence marker this line opens, or the empty string for a non-fence line."""
    match = _FENCE_OPEN.match(line.lstrip())
    return match.group('fence') if match else ''


def _closes_fence(line: str, opening: str) -> bool:
    """True when *line* closes a block opened by *opening*.

    The closing fence must use the SAME character family, be at least as long as the
    opening fence, and carry nothing but whitespace after it — so a four-backtick block
    is not closed by three, and a backtick block is not closed by a tilde one.
    """
    marker = _fence_marker(line)
    if not marker or marker[0] != opening[0] or len(marker) < len(opening):
        return False
    return not line.lstrip()[len(marker) :].strip()


def _blocks_with_following_paragraph(text: str) -> list[tuple[str, str]]:
    """Return ``(block, following_paragraph)`` for every closed fenced block.

    ``following_paragraph`` is the first non-empty paragraph after the closing fence,
    read up to the next blank line and indentation-stripped on every line, so a
    statement nested inside a list item is read the same as a top-level one. It is the
    empty string when the fence closes onto a heading, another fence, or end of text.

    An UNCLOSED fence raises: truncating the scan there instead would drop every site
    after it and let the sweep report a healthy pass over a shrunken population.
    """
    lines = text.splitlines()
    pairs: list[tuple[str, str]] = []
    index = 0
    while index < len(lines):
        opening = _fence_marker(lines[index])
        if not opening:
            index += 1
            continue
        opened_at = index + 1
        index += 1
        body: list[str] = []
        while index < len(lines) and not _closes_fence(lines[index], opening):
            body.append(lines[index])
            index += 1
        if index >= len(lines):
            raise ValueError(f'unclosed fenced block opened at line {opened_at} of the document')
        index += 1
        paragraph: list[str] = []
        scan = index
        while scan < len(lines) and not lines[scan].strip():
            scan += 1
        while (
            scan < len(lines)
            and lines[scan].strip()
            and not _fence_marker(lines[scan])
            and not lines[scan].lstrip().startswith('#')
        ):
            paragraph.append(lines[scan].strip())
            scan += 1
        pairs.append(('\n'.join(body), ' '.join(paragraph)))
    return pairs


def _wait_segments(block: str) -> list[str]:
    """The wait invocations in one fenced block, one string per executor call.

    Shell line continuations are folded FIRST: a documented ``github_re_review \\``
    followed by ``re-review`` on the next line is the same subcommand, and a reader that
    matched the raw text would skip that call silently. Each segment is then trimmed at
    ``--message`` before it is tested, so a logging call whose message merely names a
    wait is not a wait call; the trim is PER SEGMENT so a logging call earlier in the
    same block cannot swallow a wait call that follows it.
    """
    folded = re.sub(r'\\\s*\n\s*', ' ', block)
    starts = [match.start() for match in re.finditer(re.escape(_EXEC_MARKER), folded)]
    segments: list[str] = []
    for position, start in enumerate(starts):
        end = starts[position + 1] if position + 1 < len(starts) else len(folded)
        segment = folded[start:end].split(' --message ', 1)[0]
        if _WAIT_INVOCATION.search(segment):
            segments.append(segment)
    return segments


def _mentions(paragraph: str, value: str) -> bool:
    """True when *value* appears as a WHOLE token, so `180` is not satisfied by `1800`."""
    pattern = rf'(?<![A-Za-z0-9_]){re.escape(value)}(?![A-Za-z0-9_])'
    return re.search(pattern, paragraph) is not None


def _sites(text: str) -> list[tuple[tuple[str, ...], str]]:
    """Return ``(timeout_values, following_paragraph)`` per fenced block that waits.

    ``timeout_values`` is every ``--timeout`` value the block's wait calls pass, in
    document order, and the empty tuple when ANY wait call in the block names none —
    a block whose second wait call is unbounded is not a satisfied site, so collapsing
    the block to its timed calls would hide exactly that case.
    """
    sites: list[tuple[tuple[str, ...], str]] = []
    for block, paragraph in _blocks_with_following_paragraph(text):
        segments = _wait_segments(block)
        if not segments:
            continue
        matches = [_TIMEOUT_ARG.search(segment) for segment in segments]
        if any(match is None for match in matches):
            values: tuple[str, ...] = ()
        else:
            values = tuple(match.group('value') for match in matches if match is not None)
        sites.append((values, paragraph))
    return sites


def _violations(sites: list[tuple[tuple[str, ...], str]]) -> list[str]:
    """The sites whose statement is absent, or does not state the contract.

    A site violates when it names no ``--timeout`` value, when its following paragraph
    is not a Bash-timeout statement, when that statement omits a value the call passes,
    when it subtracts from the wait, when it does not name the foreground window the
    pair must stay inside, or when it does not cross-reference the one section stating
    the margin and the shortening rule. The subtraction pin is what keeps a statement
    that subtracts the margin from reading as compliant: the Bash timeout has to
    exceed the wait, or the host backgrounds the call.
    """
    problems: list[str] = []
    for values, paragraph in sites:
        if not values:
            problems.append(f'wait call names no --timeout value: {paragraph[:60]!r}')
            continue
        if not paragraph.startswith(_STATEMENT_LEAD):
            problems.append(f'no {_STATEMENT_LEAD!r} statement follows the call: {paragraph[:60]!r}')
            continue
        missing = [value for value in values if not _mentions(paragraph, value)]
        if missing:
            problems.append(f'statement omits the wait value(s) {missing}: {paragraph[:120]!r}')
        if _SUBTRACTION.search(paragraph):
            problems.append(f'statement subtracts from the wait: {paragraph[:120]!r}')
        if _WINDOW not in paragraph:
            problems.append(f'statement does not name the {_WINDOW!r}: {paragraph[:120]!r}')
        if _CROSSREF not in paragraph:
            problems.append(f'statement does not cross-reference {_CROSSREF!r}: {paragraph[:120]!r}')
    return problems


def _doc_texts() -> dict[str, str]:
    return {doc.name: doc.read_text(encoding='utf-8') for doc in _DOCS}


def _wait_lines(text: str) -> list[int]:
    """The line numbers at which a review wait call starts, for the failure message."""
    lines = text.splitlines()
    found: list[int] = []
    for number, line in enumerate(lines, 1):
        if _EXEC_MARKER not in line:
            continue
        call, cursor = line, number
        while call.rstrip().endswith('\\') and cursor < len(lines):
            call = call.rstrip()[:-1] + ' ' + lines[cursor].strip()
            cursor += 1
        if _WAIT_INVOCATION.search(call.split(' --message ', 1)[0]):
            found.append(number)
    return found


_COMPLETION_CALL = 'python3 .plan/execute-script.py plan-marshall:workflow-integration-github:github_pr bot_completion'
_COMPLETION_STATEMENT = (
    '**Bash tool timeout**: `{wait}` — sized against the foreground window '
    '(§ "Result-bearing wait calls and the Bash timeout").'
)


_SYNTHETIC_COMPLIANT = """\
Run this call:

```bash
python3 .plan/execute-script.py plan-marshall:tools-integration-ci:ci pr wait-for-comments \\
  --pr-number {pr_number} --timeout {review_bot_buffer_seconds}
```

**Bash tool timeout**: `{review_bot_buffer_seconds}` — the value this call passes as
`--timeout`, sized against the foreground window (§ "Result-bearing wait calls and the Bash
timeout" — the one place the margin and the shortening rule are stated); a call the host
backgrounds is a contract violation.

Then branch on the result.
"""

_SYNTHETIC_BARE = """\
Run this call:

```bash
python3 .plan/execute-script.py plan-marshall:workflow-integration-github:github_re_review re-review \\
  --pr-number {pr_number} --bot-kind {bot_kind} --timeout {re_review_await_timeout_seconds}
```

Read `matched` from the result.
"""

_SYNTHETIC_WRONG_VALUE = """\
```bash
python3 .plan/execute-script.py plan-marshall:workflow-integration-github:github_re_review re-review \\
  --pr-number {pr_number} --timeout {re_review_await_timeout_seconds}
```

**Bash tool timeout**: 660 seconds, sized against the foreground window (§ "Result-bearing wait calls and the Bash timeout").
"""

_SYNTHETIC_NO_CEILING = """\
```bash
python3 .plan/execute-script.py plan-marshall:workflow-integration-github:github_re_review re-review \\
  --pr-number {pr_number} --timeout {re_review_await_timeout_seconds}
```

**Bash tool timeout**: `{re_review_await_timeout_seconds}` — sized as § "Result-bearing wait calls and the Bash timeout" states.
"""

_SYNTHETIC_LOGGING_MENTION = """\
```bash
python3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \\
  decision --plan-id {plan_id} --level INFO \\
  --message "github_re_review re-review returned timed_out: true"
```
"""

_SYNTHETIC_MIXED_BLOCK = """\
```bash
python3 .plan/execute-script.py plan-marshall:workflow-integration-github:github_re_review re-review \\
  --pr-number {pr_number} --timeout {re_review_await_timeout_seconds}
python3 .plan/execute-script.py plan-marshall:workflow-integration-github:github_re_review re-review \\
  --pr-number {pr_number}
```

**Bash tool timeout**: `{re_review_await_timeout_seconds}` — sized against the foreground window (§ "Result-bearing wait calls and the Bash timeout").
"""

_SYNTHETIC_SUBTRACTED_MARGIN = """\
```bash
python3 .plan/execute-script.py plan-marshall:tools-integration-ci:ci pr wait-for-comments \\
  --pr-number {pr_number} --timeout {review_bot_buffer_seconds}
```

**Bash tool timeout**: `{review_bot_buffer_seconds}` minus the 60-second margin, within the foreground window (§ "Result-bearing wait calls and the Bash timeout").
"""

_SYNTHETIC_ADDITION_ELSEWHERE = """\
```bash
python3 .plan/execute-script.py plan-marshall:tools-integration-ci:ci pr wait-for-comments \\
  --pr-number {pr_number} --timeout {review_bot_buffer_seconds}
```

**Bash tool timeout**: `{review_bot_buffer_seconds}` minus the 60-second margin, within the foreground window (§ "Result-bearing wait calls and the Bash timeout"); extra waiting is added after this call.
"""

_SYNTHETIC_PREFIX_VALUE = """\
```bash
python3 .plan/execute-script.py plan-marshall:tools-integration-ci:ci pr wait-for-comments \\
  --pr-number {pr_number} --timeout 180
```

**Bash tool timeout**: 1800, sized against the foreground window (§ "Result-bearing wait calls and the Bash timeout").
"""

_SYNTHETIC_CONTINUED_SUBCOMMAND = """\
```bash
python3 .plan/execute-script.py plan-marshall:workflow-integration-github:github_re_review \\
  re-review --pr-number {pr_number} --timeout 600
```
"""

_SYNTHETIC_RESTATED_MARGIN = """\
```bash
python3 .plan/execute-script.py plan-marshall:tools-integration-ci:ci pr wait-for-comments \\
  --pr-number {pr_number} --timeout {review_bot_buffer_seconds}
```

**Bash tool timeout**: `{review_bot_buffer_seconds}` plus the 60-second margin, within the seam-resolved `harness bash-timeout-ceiling`.
"""

_SYNTHETIC_TILDE_FENCE = """\
~~~bash
python3 .plan/execute-script.py plan-marshall:workflow-integration-github:github_re_review re-review \\
  --pr-number {pr_number} --timeout {re_review_await_timeout_seconds}
~~~

**Bash tool timeout**: `{re_review_await_timeout_seconds}` — sized against the foreground window (§ "Result-bearing wait calls and the Bash timeout").
"""

_SYNTHETIC_FOUR_BACKTICKS = """\
````bash
python3 .plan/execute-script.py plan-marshall:tools-integration-ci:ci pr wait-for-comments \\
  --pr-number {pr_number} --timeout {review_bot_buffer_seconds}
```
"""


# ---------------------------------------------------------------------------
# The readers, against synthetic text
# ---------------------------------------------------------------------------


def test_the_block_reader_pairs_each_fence_with_its_following_paragraph():
    pairs = _blocks_with_following_paragraph(_SYNTHETIC_COMPLIANT)

    assert len(pairs) == 1, pairs
    _block, paragraph = pairs[0]
    assert paragraph.startswith(_STATEMENT_LEAD), paragraph


def test_the_site_reader_derives_the_timeout_value_the_call_passes():
    compliant = _sites(_SYNTHETIC_COMPLIANT)

    assert len(compliant) == 1, compliant
    assert compliant[0][0] == ('{review_bot_buffer_seconds}',), compliant
    assert _sites(_SYNTHETIC_BARE)[0][0] == ('{re_review_await_timeout_seconds}',)


def test_the_site_reader_ignores_a_logging_call_that_mentions_the_wait():
    """A log message naming the verb is not a wait call and carries no site."""
    assert _sites(_SYNTHETIC_LOGGING_MENTION) == []


def test_the_site_reader_reads_both_wait_verbs():
    assert _sites(_SYNTHETIC_COMPLIANT), 'pr wait-for-comments not read as a wait'
    assert _sites(_SYNTHETIC_BARE), 'github_re_review re-review not read as a wait'


def test_the_detector_accepts_a_compliant_site():
    assert _violations(_sites(_SYNTHETIC_COMPLIANT)) == []


def test_the_detector_reports_a_call_with_no_statement():
    violations = _violations(_sites(_SYNTHETIC_BARE))

    assert len(violations) == 1, violations
    assert 'no ' in violations[0]


def test_the_detector_reports_a_statement_that_names_a_second_constant():
    """A hard-coded value is reported: it is not the call's own wait value."""
    violations = _violations(_sites(_SYNTHETIC_WRONG_VALUE))

    assert len(violations) == 1, violations
    assert 'omits the wait value' in violations[0], violations


def test_the_detector_reports_a_statement_without_the_window():
    violations = _violations(_sites(_SYNTHETIC_NO_CEILING))

    assert len(violations) == 1, violations
    assert _WINDOW in violations[0]


def test_the_detector_reports_a_block_with_one_unbounded_wait_call():
    """A block is not satisfied by the timed call when a sibling wait names no bound."""
    violations = _violations(_sites(_SYNTHETIC_MIXED_BLOCK))

    assert len(violations) == 1, violations
    assert 'names no --timeout value' in violations[0]


def test_the_detector_reports_a_statement_that_subtracts_the_margin():
    """The Bash timeout has to exceed the wait; a subtraction leaves the host backgrounding it."""
    violations = _violations(_sites(_SYNTHETIC_SUBTRACTED_MARGIN))

    assert len(violations) == 1, violations
    assert 'subtracts from the wait' in violations[0]


def test_a_subtraction_is_refused_even_when_an_addition_word_appears_later():
    """An addition word elsewhere in the paragraph cannot rescue a subtracted margin."""
    violations = _violations(_sites(_SYNTHETIC_ADDITION_ELSEWHERE))

    assert len(violations) == 1, violations
    assert 'subtracts from the wait' in violations[0]


def test_the_detector_reports_a_timeout_value_that_only_shares_a_prefix():
    """`1800` does not name the call's `180`; the value is matched as a whole token."""
    violations = _violations(_sites(_SYNTHETIC_PREFIX_VALUE))

    assert len(violations) == 1, violations
    assert 'omits the wait value' in violations[0]


def test_a_continued_wait_subcommand_is_still_a_site():
    """A backslash-newline between the script and its subcommand must not hide the call."""
    sites = _sites(_SYNTHETIC_CONTINUED_SUBCOMMAND)

    assert len(sites) == 1, sites
    assert 'no ' in _violations(sites)[0]


def test_the_block_reader_raises_on_an_unclosed_fence():
    """An unclosed fence must fail the reader rather than truncate the population silently."""
    unclosed = (
        '```bash\npython3 .plan/execute-script.py plan-marshall:tools-integration-ci:ci pr wait-for-comments \\\n'
    )

    with pytest.raises(ValueError, match='unclosed fenced block'):
        _blocks_with_following_paragraph(unclosed)


def test_the_block_reader_reads_a_tilde_fence():
    """Markdown has two fence families; a `~~~` block is a block."""
    sites = _sites(_SYNTHETIC_TILDE_FENCE)

    assert len(sites) == 1, sites
    assert sites[0][0] == ('{re_review_await_timeout_seconds}',), sites


def test_a_longer_opening_fence_is_not_closed_by_a_shorter_one():
    """A four-backtick opener closed by three leaves the block open — which raises."""
    with pytest.raises(ValueError, match='unclosed fenced block'):
        _blocks_with_following_paragraph(_SYNTHETIC_FOUR_BACKTICKS)


def test_the_detector_reports_a_restated_margin_without_the_cross_reference():
    """REWRITTEN: a site restating margin+ceiling instead of cross-referencing the one
    margin statement is reported on both counts (no window named, no cross-reference)."""
    violations = _violations(_sites(_SYNTHETIC_RESTATED_MARGIN))

    assert len(violations) == 2, violations
    assert any(_WINDOW in violation for violation in violations), violations
    assert any(_CROSSREF in violation for violation in violations), violations


@pytest.mark.parametrize(
    ('flags', 'sites'),
    [('--pr-number 7 --bot-kind coderabbit --wait-seconds {wait}', 1), ('--pr-number 7 --bot-kind coderabbit', 0)],
    ids=['with-a-wait-budget', 'single-read'],
)
def test_a_completion_read_is_a_review_wait_only_with_its_wait_budget(flags: str, sites: int) -> None:
    """The only variable is the wait budget the call passes."""
    text = f'```bash\n{_COMPLETION_CALL} \\\n  {flags}\n```\n\n{_COMPLETION_STATEMENT}\n'

    read = _sites(text)

    assert len(read) == sites, read
    assert _violations(read) == []


@pytest.mark.parametrize(
    'statement', [_COMPLETION_STATEMENT, 'Read `completed` from the result.'], ids=['stated', 'bare']
)
def test_a_completion_wait_needs_the_statement_every_review_wait_needs(statement: str) -> None:
    """The only variable is the paragraph that follows the call."""
    call = f'{_COMPLETION_CALL} --pr-number 7 --bot-kind coderabbit --wait-seconds {{wait}}'
    text = f'```bash\n{call}\n```\n\n{statement}\n'

    violations = _violations(_sites(text))

    assert bool(violations) is (statement != _COMPLETION_STATEMENT), violations


# ---------------------------------------------------------------------------
# The real documents
# ---------------------------------------------------------------------------


@pytest.mark.parametrize('doc', _DOCS, ids=lambda doc: f'{doc.parent.name}/{doc.name}')
def test_each_document_shows_a_review_wait(doc) -> None:
    """A document that shows no review wait would be swept over nothing."""
    text = doc.read_text(encoding='utf-8')

    assert _sites(text), (
        f'no fenced review wait call read from {doc} (lines that start a review wait call: {_wait_lines(text)})'
    )


@pytest.mark.parametrize('doc', _DOCS, ids=lambda doc: f'{doc.parent.name}/{doc.name}')
def test_every_review_wait_of_a_document_states_its_bash_timeout(doc) -> None:
    """Each fenced review wait call is followed by the statement of its Bash timeout."""
    text = doc.read_text(encoding='utf-8')

    violations = _violations(_sites(text))

    assert not violations, (
        f'{doc} shows a review wait without its Bash timeout statement '
        f'(review wait calls start at lines {_wait_lines(text)}):\n' + '\n'.join(violations)
    )


def test_both_documents_still_issue_the_documented_waits():
    """Vacuity guard: each document contributes sites, or nothing below proves anything."""
    texts = _doc_texts()

    assert _sites(texts['SKILL.md']), f'no documented wait invocation scanned from {_AUTOMATIC_REVIEW}'
    assert _sites(texts['branch-cleanup-rereview.md']), (
        f'no documented wait invocation scanned from {_BRANCH_CLEANUP_REREVIEW}'
    )


def test_every_documented_wait_call_states_its_bash_timeout():
    violations: list[str] = []

    for name, text in _doc_texts().items():
        for problem in _violations(_sites(text)):
            violations.append(f'{name}: {problem}')

    assert not violations, (
        'a documented review-wait call carries no Bash timeout statement, so a caller issues it '
        'on the host default and the host backgrounds the result-bearing call:\n' + '\n'.join(violations)
    )


def test_the_workflow_states_a_backgrounded_result_bearing_call_is_a_violation():
    text = _AUTOMATIC_REVIEW.read_text(encoding='utf-8')

    assert _VIOLATION_RULE in text, f'{_VIOLATION_RULE!r} not stated in {_AUTOMATIC_REVIEW}'
    assert _REPORTS_RULE in text, f'the leaf does not report the violation as such in {_AUTOMATIC_REVIEW}'


def test_the_bash_timeout_is_derived_from_the_calls_own_wait_never_a_second_constant():
    text = _AUTOMATIC_REVIEW.read_text(encoding='utf-8')

    assert _DERIVATION_RULE in text, f'the derivation rule ({_DERIVATION_RULE!r}) is not stated in {_AUTOMATIC_REVIEW}'


def test_the_margin_is_stated_once_in_the_result_bearing_section():
    """REWRITTEN pin: the 60 s margin has one statement, in the §202 rule section."""
    text = _AUTOMATIC_REVIEW.read_text(encoding='utf-8')

    assert text.count('60-second teardown margin') == 1, 'the margin must be stated exactly once'
    assert 'foreground_window_seconds' in text, 'the section must name the seam window field'
