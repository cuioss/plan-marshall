#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Doc-contract test for the ``default:functional-review`` finalize step body.

``phase-6-finalize/workflow/functional-review.md`` is an LLM-driven step body, so
nothing executes it in a test. What CAN be pinned is the contract it states, and
each assertion below pins one clause of it against an independent source:

* the frontmatter facts the composer, the dispatcher and the registry read;
* the recording order — the author brief records nothing, and every terminal
  ``mark-step-done`` call sits after the verifier dispatch;
* the verdict schema the step tells the author to write equals the schema
  ``review_support validate --kind functional`` checks (its module docstring);
* the inputs — every script call is a ``manage-*`` verb or the step's own
  ``review_support`` helper, and every other command is ``git``;
* the body names no extension point and no candidate surfacer, and has no
  language- or build-system-conditional step;
* ``records_facts`` covers every fact ``validate`` derives;
* the shell-quoting rule for free text is stated once, here, for both review
  step documents; every command template that interpolates free text names it,
  and every placeholder in a ``--message`` / ``--title`` / ``--detail`` /
  ``--display-detail`` argument sits inside one single-quoted shell word —
  never bare, never partly quoted, never double-quoted — and no placeholder
  rides a bare word after that argument;
* every advisory decision-log template in the recording step is followed by a
  halt rule before the ``mark-step-done`` that records the outcome, so a line
  that was not written is never recorded over;
* the shared review rubric states it is the only place the blocking line is
  stated, and this step body cites its own rubric section instead of restating
  that section's blocking line.

Every extractor carries a control that proves it finds what it targets, so a
broken parser fails here instead of passing vacuously. The quoting and halt
scanners are shared with the code-review contract test and live in
``_review_contract_scanners``.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import _review_contract_scanners as scan
import _review_support_validate as _val
import extension_discovery
import pytest
import review_support
from _manifest_lanes import _read_frontmatter_lane
from extension_discovery import find_implementors

_EXT_POINT = 'plan-marshall:extension-api/standards/ext-point-finalize-step'
_STEP = 'default:functional-review'

#: The facts the step records beyond the ones ``validate`` derives.
_STEP_OWN_FACTS = {'acceptance', 'may_close', 'work_performed', 'round_kind'}

#: The only script notations the body may call: the manage-* family and the
#: step's own deterministic helper.
_HELPER_NOTATION = 'plan-marshall:phase-6-finalize:review_support'

#: Language and build-system names a language-conditional step would have to name.
_LANGUAGE_TOKENS = (
    'java',
    'python',
    'javascript',
    'typescript',
    'kotlin',
    'maven',
    'gradle',
    'npm',
    'pytest',
    'junit',
    'jest',
)

_NOTATION_RE = re.compile(r'execute-script\.py\s+(\S+)')
_JSON_KEY_RE = re.compile(r'"([a-z_]+)"\s*:')
_FENCE_RE = re.compile(r'^```(\w*)\s*$')


def _doc_path() -> Path:
    for record in find_implementors(_EXT_POINT):
        if record.get('name') == _STEP:
            return Path(record['path'])
    raise AssertionError(f'{_STEP} is not a discovered {_EXT_POINT} implementor, so no assertion has a doc to read.')


def _record() -> dict:
    for record in find_implementors(_EXT_POINT):
        if record.get('name') == _STEP:
            return record
    raise AssertionError(f'{_STEP} is not a discovered {_EXT_POINT} implementor.')


def _text() -> str:
    return _doc_path().read_text(encoding='utf-8')


def _body() -> str:
    """The document after its frontmatter block."""
    text = _text()
    assert text.startswith('---\n'), 'the step doc must open with a frontmatter block'
    end = text.index('\n---\n', 4)
    return text[end + 5 :]


def _fields(*keys: str) -> dict:
    return extension_discovery._read_frontmatter_fields(_doc_path(), keys)


def _section(heading: str) -> str:
    """The text of one ``##`` / ``###`` section, up to the next heading of the same or higher level."""
    body = _body()
    level = len(heading) - len(heading.lstrip('#'))
    start = body.index(heading + '\n')
    rest = body[start + len(heading) + 1 :]
    stop = re.search(rf'^#{{1,{level}}} ', rest, re.MULTILINE)
    return rest[: stop.start()] if stop else rest


def _fenced_blocks(text: str, language: str) -> list[str]:
    """Every fenced block of ``language`` in ``text``, as its content."""
    blocks: list[str] = []
    current: list[str] | None = None
    current_language = ''
    for line in text.splitlines():
        match = _FENCE_RE.match(line)
        if match and current is None:
            current, current_language = [], match.group(1)
            continue
        if match and current is not None:
            if current_language == language:
                blocks.append('\n'.join(current))
            current = None
            continue
        if current is not None:
            current.append(line)
    return blocks


def _commands(text: str) -> list[str]:
    """Every command in the ``bash`` blocks of ``text``, continuation lines joined."""
    commands: list[str] = []
    for block in _fenced_blocks(text, 'bash'):
        joined = block.replace('\\\n', ' ')
        commands.extend(line.strip() for line in joined.splitlines() if line.strip())
    return commands


def _docstring_schema_keys(section: str) -> set[str]:
    """The JSON keys of one schema (``functional`` / ``verifier``) in ``review_support``'s docstring."""
    doc = review_support.__doc__ or ''
    start = doc.index(f'    {section}:\n')
    rest = doc[start + len(section) + 6 :]
    stop = re.search(r'^    \w+:\n|^\S', rest, re.MULTILINE)
    return set(_JSON_KEY_RE.findall(rest[: stop.start()] if stop else rest))


def _json_keys(value: object) -> set[str]:
    if isinstance(value, dict):
        return set(value) | {key for item in value.values() for key in _json_keys(item)}
    if isinstance(value, list):
        return {key for item in value for key in _json_keys(item)}
    return set()


# ---------------------------------------------------------------------------
# Frontmatter
# ---------------------------------------------------------------------------


def test_registry_record_carries_the_declared_identity():
    record = _record()
    assert record['order'] == 6
    assert record['default_on'] is True
    assert record['presets'] == []
    assert record['source'] == 'built-in'
    assert Path(record['path']).name == 'functional-review.md'
    assert Path(record['path']).parent.name == 'workflow'


def test_frontmatter_facts_match_the_contract():
    fields = _fields('mutates_source', 'head_dependent', 'implements')
    assert fields.get('mutates_source') is False
    assert fields.get('head_dependent') is True
    assert set(fields.get('implements') or []) == {
        'plan-marshall:extension-api/standards/ext-point-execution-context-workflow',
        _EXT_POINT,
    }


def test_lane_is_adversarial_and_large():
    lane = _read_frontmatter_lane(_doc_path())
    assert lane is not None, 'the lane block must parse, or the class assertion below proves nothing'
    assert lane.get('class') == 'adversarial'
    assert lane.get('cost_size') == 'L'


def test_records_facts_cover_every_fact_validate_derives():
    declared = set(_fields('records_facts').get('records_facts') or [])
    derived = set(_val.FUNCTIONAL_FACT_KEYS) | set(_val.SHARED_FACT_KEYS)
    assert derived, 'control: validate must derive a non-empty fact set'
    assert derived <= declared, f'records_facts misses facts validate derives: {sorted(derived - declared)}'
    assert _STEP_OWN_FACTS <= declared, f'records_facts misses the step-own facts: {sorted(_STEP_OWN_FACTS - declared)}'


# ---------------------------------------------------------------------------
# Recording order
# ---------------------------------------------------------------------------


def test_author_brief_carries_no_recording_clause():
    """The author's whole procedure (Step 3) records no outcome and files no finding."""
    author = _section('## Step 3: Author the verdict')
    assert author.strip(), 'control: the author section must be found, or the scan below reads nothing'
    assert 'mark-step-done' not in author
    assert 'qgate add' not in author
    assert 'record-before-return' not in _body().lower()


def test_every_terminal_record_follows_the_verifier_dispatch():
    """No ``mark-step-done`` call is written before the verifier is dispatched.

    Branch C — the not-run record — sits after the verifier too: it is the one
    record written without a verifier answer, and it records ``loop_back``, never
    a close.
    """
    body = _body()
    record_heading = body.index('## Step 6: Record the outcome (inline)')
    before, after = body[:record_heading], body[record_heading:]
    assert 'name: functional-review-verifier' in _section('## Step 5: Verifier (dispatch from the inline context)'), (
        'the verifier dispatch must sit in Step 5, the step before the recording step'
    )
    assert before.index('name: functional-review-verifier') < record_heading
    assert any('mark-step-done' in command for command in _commands(after)), (
        'control: the body must carry terminal mark-step-done calls in the recording step'
    )
    early = [command for command in _commands(before) if 'mark-step-done' in command]
    assert not early, (
        f'a mark-step-done call precedes the verifier dispatch, so a round could record unverified: {early}'
    )


def test_dispatched_workflow_notation_is_the_registry_entry():
    """The author dispatch names this step's own registry document, never a composed path."""
    record = _record()
    doc = Path(record['path'])
    notation = f'plan-marshall:phase-6-finalize/{doc.parent.name}/{doc.name}'
    body = _body()
    workflows = set(re.findall(r'workflow: (\S+)', body)) | set(re.findall(r'--workflow (\S+)', body))
    assert workflows, 'control: the body must name the workflow it dispatches'
    assert workflows == {notation}


# ---------------------------------------------------------------------------
# Verdict schema
# ---------------------------------------------------------------------------


def test_verdict_schema_equals_the_schema_validate_checks():
    blocks = _fenced_blocks(_section('## Verdict schema'), 'json')
    assert len(blocks) == 1, 'the Verdict schema section must carry exactly one JSON block'
    workflow_keys = _json_keys(json.loads(blocks[0]))
    validated_keys = _docstring_schema_keys('functional')
    assert validated_keys, 'control: the review_support docstring must yield the functional schema keys'
    assert workflow_keys == validated_keys


def test_verifier_answer_equals_the_schema_validate_checks():
    step_5 = _section('## Step 5: Verifier (dispatch from the inline context)')
    blocks = _fenced_blocks(step_5, 'json')
    assert len(blocks) == 1, 'Step 5 must carry exactly one JSON verifier-answer block'
    assert _json_keys(json.loads(blocks[0])) == _docstring_schema_keys('verifier')


def test_schema_extractor_control():
    """The docstring extractor separates the two schemas rather than reading them as one."""
    functional = _docstring_schema_keys('functional')
    verifier = _docstring_schema_keys('verifier')
    assert 'deliverables' in functional
    assert 'grading_supported' in verifier
    assert 'deliverables' not in verifier
    assert 'findings' not in functional, 'the code schema leaked into the functional key set'


# ---------------------------------------------------------------------------
# Inputs and scope
# ---------------------------------------------------------------------------


def test_every_script_call_is_a_manage_verb_or_the_helper():
    notations = [match for command in _commands(_body()) for match in _NOTATION_RE.findall(command)]
    assert notations, 'control: the body must carry script calls'
    offenders = sorted({n for n in notations if n != _HELPER_NOTATION and not n.split(':')[1].startswith('manage-')})
    assert not offenders, f'the body calls scripts outside the manage-* family and its helper: {offenders}'


def test_every_other_command_is_git():
    others = [command for command in _commands(_body()) if 'execute-script.py' not in command]
    assert others, 'control: the body must carry git commands'
    offenders = [command for command in others if not command.startswith('git -C ')]
    assert not offenders, f'the body runs commands that are neither a script call nor git: {offenders}'


def test_body_names_no_extension_point_and_no_surfacer():
    body = _body().lower()
    assert 'ext-point' not in body
    assert not re.search(r'\bsurfac(?:er|ers|ing)\b', body), 'the body names a candidate surfacer'
    review_gates = set(re.findall(r'\b([a-z]+_review)\b', body))
    assert review_gates == {'functional_review'}, (
        f'the body must name its own ceremony gate and no other review gate: {sorted(review_gates)}'
    )
    assert re.search(r'\bsurfac(?:er|ers|ing)\b', 'the candidate surfacer'), 'control: the surfacer scan must match'
    assert 'ext-point' in _text().lower(), 'control: the frontmatter does name its ext-points'


def test_body_has_no_language_conditional_step():
    body = _body().lower()
    named = [token for token in _LANGUAGE_TOKENS if re.search(rf'\b{token}\b', body)]
    assert not named, f'the body names a language or build system, so a step may branch on it: {named}'
    assert re.search(r'\bpython\b', 'a python change'), 'control: the token scan must match a whole word'


# ---------------------------------------------------------------------------
# Shell-safe free text in command templates
# ---------------------------------------------------------------------------

_QUOTING_RULE_HEADING = '## Shell-safe free text in command templates'
_QUOTING_RULE_ANCHOR = '(#shell-safe-free-text-in-command-templates)'


def test_the_quoting_rule_is_stated_once_and_covers_every_free_text_flag():
    """This document owns the rule for both review steps; the code-review document cites it."""
    assert _body().count(_QUOTING_RULE_HEADING + '\n') == 1
    rule = _section(_QUOTING_RULE_HEADING)
    assert "'\\''" in rule, 'the rule must say how an embedded single quote is escaped'
    missing = [flag for flag in scan.FREE_TEXT_FLAGS if f'`{flag}`' not in rule]
    assert not missing, f'the rule does not cover these free-text arguments: {missing}'
    assert '(code-review.md)' in rule, 'the rule must say it governs the code-review document too'


def test_no_template_passes_free_text_outside_one_single_quoted_argument():
    blocks = [block for _lead_in, block in scan.bash_blocks_with_lead_in(_body())]
    commands = [
        command
        for block in blocks
        for command in scan.logical_commands(block)
        if scan.FREE_TEXT_ARGUMENT_RE.search(command)
    ]
    assert commands, 'control: the body must carry free-text arguments, or the scan below reads nothing'
    unquoted = [argument for command in commands for argument in scan.unquoted_free_text_arguments(command)]
    assert not unquoted, f'a template passes free text outside one single-quoted argument: {unquoted}'


def test_the_unquoted_argument_scan_matches_what_it_targets():
    """Control: the scan flags every unsafe placeholder form, a later bare word included, and passes the safe form."""
    assert scan.unquoted_free_text_arguments('--detail {title}') == ['--detail {title}']
    assert scan.unquoted_free_text_arguments('  --message x{title} \\') == ['--message x{title}']
    assert scan.unquoted_free_text_arguments('--message={title}') == ['--message={title}']
    assert scan.unquoted_free_text_arguments("--title '{kind} at {ref}'x{title}")
    assert scan.unquoted_free_text_arguments('--display-detail "{verdict}"')
    assert scan.unquoted_free_text_arguments("--detail 'fixed' {title}") == ["--detail 'fixed' {title}"]
    assert scan.unquoted_free_text_arguments("--detail 'fixed' \\\n  {title}") == ["--detail 'fixed' {title}"]
    assert not scan.unquoted_free_text_arguments(
        "--title '{kind} at {ref}' --detail '{title} [fix_kind {fix_kind}]' \\"
    )
    assert not scan.unquoted_free_text_arguments('--title not_run --fact acceptance={verifier}')


def test_no_template_interpolates_free_text_in_a_double_quoted_argument():
    blocks = [block for _lead_in, block in scan.bash_blocks_with_lead_in(_body())]
    single = [line for block in blocks for line in scan.free_text_lines(block, scan.SINGLE_QUOTED_PLACEHOLDER_RE)]
    double = [line for block in blocks for line in scan.free_text_lines(block, scan.DOUBLE_QUOTED_PLACEHOLDER_RE)]
    assert single, 'control: the body must carry single-quoted free-text templates, or the scan below reads nothing'
    assert not double, f'a template interpolates free text inside double quotes, which the shell expands: {double}'


def test_the_double_quote_scan_matches_what_it_targets():
    """Control: the scan flags a double-quoted placeholder and passes its single-quoted form."""
    assert scan.DOUBLE_QUOTED_PLACEHOLDER_RE.search('--title "{kind} at {ref}" --detail "{title}"')
    assert scan.DOUBLE_QUOTED_PLACEHOLDER_RE.search('  --display-detail "{verdict}" \\')
    assert not scan.DOUBLE_QUOTED_PLACEHOLDER_RE.search("--title '{kind} at {ref}' --detail '{title}'")
    assert not scan.DOUBLE_QUOTED_PLACEHOLDER_RE.search('--title "not_run at functional-review"')


def test_every_free_text_template_names_the_quoting_rule():
    pairs = scan.bash_blocks_with_lead_in(_body())
    governed = [(lead_in, block) for lead_in, block in pairs if scan.SINGLE_QUOTED_PLACEHOLDER_RE.search(block)]
    assert governed, 'control: the body must carry free-text templates for the reference check to read'
    assert any('claimed met without evidence' in block for _lead_in, block in governed), (
        'control: the Step 4 template, indented inside a list item, must be among the templates read'
    )
    unreferenced = [
        scan.free_text_lines(block, scan.SINGLE_QUOTED_PLACEHOLDER_RE)[0]
        for lead_in, block in governed
        if _QUOTING_RULE_ANCHOR not in lead_in
    ]
    assert not unreferenced, f'these templates interpolate free text without naming the quoting rule: {unreferenced}'


# ---------------------------------------------------------------------------
# An advisory line that was not written halts the record
# ---------------------------------------------------------------------------


def test_every_advisory_line_is_followed_by_a_halt_rule_before_the_record():
    record_step = _section('## Step 6: Record the outcome (inline)')
    advisories = [block for block in _fenced_blocks(record_step, 'bash') if scan.is_advisory_template(block)]
    assert len(advisories) == 2, 'control: Branch A and Branch B must each carry an advisory template'
    unhalted = scan.unhalted_advisory_templates(record_step)
    assert not unhalted, f'an advisory line is followed by a mark-step-done with no halt rule: {unhalted}'


def test_the_halt_scan_matches_what_it_targets():
    """Control: an advisory line straight before the record is flagged; a halt rule in between clears it."""
    advisory = (
        '```bash\npython3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \\\n'
        '  decision --plan-id {plan_id} --level INFO \\\n'
        "  --message '(x:functional-review) Advisory {kind} at {ref} — {title}'\n```"
    )
    record = '```bash\npython3 .plan/execute-script.py plan-marshall:manage-status:manage-status mark-step-done\n```'
    halt = (
        'On a non-`success` return from any advisory line — a `status: error` TOON or a non-zero exit — '
        'do NOT record `done`: surface the returned error and halt.'
    )
    assert scan.unhalted_advisory_templates(f'{advisory}\n\nThen record.\n\n{record}')
    assert not scan.unhalted_advisory_templates(f'{advisory}\n\n{halt}\n\n{record}')
    assert not scan.unhalted_advisory_templates(advisory), 'an advisory with no record after it records nothing'


# ---------------------------------------------------------------------------
# Verdict-currency freeze and compare contract
# ---------------------------------------------------------------------------

_FREEZE_HEADING = '## Verdict-currency freeze — judge against outline approval'


def test_freeze_section_names_outline_approval():
    """The freeze section pins the criteria to the outline as approved."""
    body = _body()
    assert _FREEZE_HEADING in body, 'the freeze section must be present'
    section = _section(_FREEZE_HEADING)
    assert 'outline approval' in section.lower()
    assert '3-outline' in section


def test_freeze_flags_rewrites_as_blocking():
    """Criteria rewrites after approval are blocking findings."""
    section = _section(_FREEZE_HEADING)
    assert 'blocking' in section
    assert 'rewrite' in section.lower()


def test_infeasible_verdicts_name_the_work_order_sentence():
    """An infeasible verdict cites the frozen sentence that blocks it."""
    section = _section(_FREEZE_HEADING)
    assert 'infeasible' in section.lower()
    assert 'work-order sentence' in section


def test_weakened_tests_are_blocking():
    """Weakened recorded tests are blocking findings."""
    section = _section(_FREEZE_HEADING)
    assert 'weakened' in section.lower()
    assert 'blocking' in section


def test_head_compare_and_rerun_on_mismatch():
    """The start head is compared before recording; mismatch re-runs."""
    section = _section(_FREEZE_HEADING)
    assert 'compare' in section.lower()
    assert 're-run' in section or 'rerun' in section.lower()


def test_freeze_section_adds_no_fenced_command_block():
    """The freeze section states the rule in prose; it adds no new command template."""
    section = _section(_FREEZE_HEADING)
    assert '```bash' not in section, 'a fenced command block widens the scanned template surface'


def test_freeze_section_names_no_extension_point():
    """The freeze section cites the currency standard without naming an extension point."""
    section = _section(_FREEZE_HEADING)
    assert 'ext-point' not in section.lower()


def test_freeze_section_has_no_language_token():
    """The freeze rule is language-neutral, so it names no language or build system."""
    section = _section(_FREEZE_HEADING).lower()
    named = [token for token in _LANGUAGE_TOKENS if re.search(rf'\b{token}\b', section)]
    assert not named, f'the freeze section names a language or build system: {named}'


# ---------------------------------------------------------------------------
# The shared rubric owns the blocking line
# ---------------------------------------------------------------------------

_RUBRIC_HEADING = '## 2. Functional grading — `default:functional-review`'
_RUBRIC_CODE_HEADING = '## 3. Code-review grading — `default:code-review`'
_RUBRIC_REVIEW = 'functional'
_RUBRIC_SECTION_CITATION_RE = re.compile(r'review-rubric\.md[^\n]*§ 2(?!\d)')


def _rubric_path() -> Path:
    return _doc_path().parent.parent / 'standards' / 'review-rubric.md'


def _rubric_text() -> str:
    return _rubric_path().read_text(encoding='utf-8')


def _functional_blocking_clauses() -> list[str]:
    section = scan.rubric_section(_rubric_text(), _RUBRIC_HEADING)
    bullets = scan.blocking_line_bullets(section, _RUBRIC_REVIEW)
    return scan.blocking_line_distinguishing_clauses(bullets)


def test_rubric_states_it_is_the_only_place_the_blocking_line_is_stated():
    """The rubric pins itself as the sole home of the blocking line, and removing that clause fails."""
    rubric = _rubric_text()
    assert scan.states_only_place_blocking_line(rubric), (
        'review-rubric.md must state that it is the only place the blocking line is stated'
    )
    without = rubric.replace('**only** place the blocking line is stated', 'sole source of the review rules')
    assert not scan.states_only_place_blocking_line(without), (
        'control: removing the only-place clause must fail this assertion'
    )


def test_functional_review_body_cites_the_functional_rubric_section():
    """The functional-review body points at review-rubric.md § 2; § 20 is not the citation."""
    assert _RUBRIC_SECTION_CITATION_RE.search(_body()), 'workflow/functional-review.md must cite review-rubric.md § 2'
    assert _RUBRIC_SECTION_CITATION_RE.search('[review-rubric.md](../standards/review-rubric.md) § 2')
    assert not _RUBRIC_SECTION_CITATION_RE.search('[review-rubric.md](../standards/review-rubric.md) § 20')


def test_functional_review_body_does_not_restate_the_rubric_blocking_line():
    """No copy of a § 2 blocking-line distinguishing clause sits beside a grade word in the body."""
    clauses = _functional_blocking_clauses()
    assert clauses, 'control: the § 2 blocking line must yield at least one distinguishing clause'
    restated = scan.blocking_line_restatements(_body(), clauses)
    assert not restated, f'workflow/functional-review.md restates the rubric § 2 blocking line: {restated}'


def test_blocking_line_detector_passes_a_body_that_only_cites_the_section():
    """A citing body that uses grade words matches no § 2 distinguishing clause."""
    clauses = _functional_blocking_clauses()
    citing = (
        'The rubric grades blocking and advisory findings; this body cites '
        '[review-rubric.md](../standards/review-rubric.md) § 2.\n'
    )

    assert scan.blocking_line_restatements(citing, clauses) == []


def test_blocking_line_detector_flags_a_restated_clause():
    """Matched control: the same citing body plus one § 2 blocking-line bullet is flagged."""
    section = scan.rubric_section(_rubric_text(), _RUBRIC_HEADING)
    bullets = scan.blocking_line_bullets(section, _RUBRIC_REVIEW)
    clauses = scan.blocking_line_distinguishing_clauses(bullets)
    citing = (
        'The rubric grades blocking and advisory findings; this body cites '
        '[review-rubric.md](../standards/review-rubric.md) § 2.\n'
    )
    restated = f'{citing}\n{bullets[0]}\n'

    assert clauses[0], 'control: the first bullet must yield a distinguishing clause'
    assert scan.blocking_line_restatements(citing, clauses) == []
    assert scan.blocking_line_restatements(restated, clauses) == [clauses[0]]


def test_blocking_line_detector_flags_a_partial_restatement():
    """Matched control: a restatement without the section cross-reference is still flagged."""
    clauses = _functional_blocking_clauses()
    citing = (
        'The rubric grades blocking and advisory findings; this body cites '
        '[review-rubric.md](../standards/review-rubric.md) § 2.\n'
    )
    restated = f'{citing}\nA success criterion that is unevidenced is blocking.\n'

    assert 'a success criterion that is unevidenced is blocking' in clauses
    assert scan.blocking_line_restatements(citing, clauses) == []
    assert scan.blocking_line_restatements(restated, clauses) == ['a success criterion that is unevidenced is blocking']


def test_blocking_line_detector_flags_a_section_referenced_restatement():
    """Matched control: an exact copy of the rubric bullet keeps its ``(§ 4)`` and is still flagged."""
    section = scan.rubric_section(_rubric_text(), _RUBRIC_HEADING)
    bullets = scan.blocking_line_bullets(section, _RUBRIC_REVIEW)
    clauses = scan.blocking_line_distinguishing_clauses(bullets)
    citing = (
        'The rubric grades blocking and advisory findings; this body cites '
        '[review-rubric.md](../standards/review-rubric.md) § 2.\n'
    )
    referenced_bullet = next(bullet for bullet in bullets if 'unevidenced' in bullet)
    expected = [clause for clause in clauses if 'unevidenced' in clause]
    restated = f'{citing}\n- {referenced_bullet}\n'

    assert '(§ 4)' in referenced_bullet, 'control: the rubric bullet must carry its section reference'
    assert len(expected) == 1
    assert scan.blocking_line_restatements(citing, clauses) == []
    assert scan.blocking_line_restatements(restated, clauses) == expected


def test_blocking_line_bullets_joins_an_indented_continuation_and_keeps_following_bullets():
    """A wrapped bullet is joined and the rules after it stay in the extracted block."""
    section = (
        'The blocking line for the functional review:\n\n'
        '- A first rule that wraps\n'
        '  onto its continuation line.\n'
        '- A second rule is blocking.\n'
    )

    bullets = scan.blocking_line_bullets(section, _RUBRIC_REVIEW)

    assert bullets == ['A first rule that wraps onto its continuation line.', 'A second rule is blocking.']


def test_blocking_line_bullets_refuses_an_unsupported_structure():
    """An unindented non-bullet line inside the bullet block fails instead of returning partial rules."""
    section = 'The blocking line for the functional review:\n\n- A rule\nnot a continuation\n- Another rule\n'

    with pytest.raises(AssertionError, match='unexpected non-bullet line'):
        scan.blocking_line_bullets(section, _RUBRIC_REVIEW)


def test_blocking_line_section_absent_or_renamed_fails_loudly():
    """A missing section or label is an assertion failure, never a skipped or empty extraction."""
    rubric = _rubric_text()

    with pytest.raises(AssertionError, match='absent or renamed'):
        scan.rubric_section(rubric, '## 2. Functional grading — renamed')
    with pytest.raises(AssertionError, match='blocking line label'):
        scan.blocking_line_bullets('## 2. Functional grading\n\nNo blocking line here.\n', _RUBRIC_REVIEW)
    with pytest.raises(AssertionError, match='no bullet clauses'):
        scan.blocking_line_bullets('The blocking line for the functional review:\n\nNothing here.\n', _RUBRIC_REVIEW)


def test_the_two_review_steps_read_their_own_rubric_sections():
    """The functional test reads § 2 and refuses the § 3 label; the sections are distinct."""
    rubric = _rubric_text()
    functional = scan.rubric_section(rubric, _RUBRIC_HEADING)
    code = scan.rubric_section(rubric, _RUBRIC_CODE_HEADING)
    functional_bullets = scan.blocking_line_bullets(functional, _RUBRIC_REVIEW)
    code_bullets = scan.blocking_line_bullets(code, 'code')

    assert functional_bullets != code_bullets
    assert 'not_met' in functional_bullets[0]
    assert 'failure scenario' not in ' '.join(functional_bullets)
    assert 'failure scenario' in code_bullets[0]
    with pytest.raises(AssertionError, match='blocking line label'):
        scan.blocking_line_bullets(functional, 'code')


# ---------------------------------------------------------------------------
# Unlabelled rubric bullets and the restated body sentences (deliverable 5)
# ---------------------------------------------------------------------------


def _rubric_section_2_sentences() -> list[str]:
    """Sentences of rubric section 2, derived line/cell by line/cell from the rubric."""
    section = scan.rubric_section(_rubric_text(), _RUBRIC_HEADING)
    sentences: list[str] = []
    for line in section.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith('|'):
            cells = [cell.strip() for cell in stripped.strip('|').split('|')]
        else:
            cells = [stripped.lstrip('- ').strip()]
        for cell in cells:
            normalized = scan.normalize_prose(cell)
            for sentence in re.split(r'(?<=[.!?])\s+', normalized):
                sentence = sentence.strip()
                if len(sentence) > 40:
                    sentences.append(sentence)
    return sentences


def test_functional_review_body_contains_no_verbatim_rubric_section_2_sentence():
    """No sentence the rubric section 2 states is copied into the functional-review step body."""
    body_norm = scan.normalize_prose(_body())
    sentences = _rubric_section_2_sentences()
    assert sentences, 'control: rubric section 2 must yield sentences to check'
    assert 'every success criterion of the deliverable carries evidence.' in sentences
    assert 'a declared removal is accepted' in scan.normalize_prose(
        scan.rubric_section(_rubric_text(), _RUBRIC_HEADING)
    )
    present = [sentence for sentence in sentences if sentence in body_norm]
    assert not present, f'functional-review.md still restates rubric section 2 sentences: {present}'
    copied_cell = scan.normalize_prose(_body() + '\nEvery success criterion of the deliverable carries evidence.\n')
    assert [sentence for sentence in sentences if sentence in copied_cell] == [
        'every success criterion of the deliverable carries evidence.'
    ]
    citation_only = scan.normalize_prose(
        'The rubric grades this; see [review-rubric.md](../standards/review-rubric.md) section 2.\n'
    )
    assert not [sentence for sentence in sentences if sentence in citation_only]


def test_scanner_extracts_whole_sentence_clause_from_unlabelled_rubric_bullets():
    """A rubric bullet with no leading bold label contributes its whole first sentence as its clause."""
    bullets = scan.blocking_line_bullets(scan.rubric_section(_rubric_text(), _RUBRIC_HEADING), _RUBRIC_REVIEW)
    unlabelled = [bullet for bullet in bullets if '**' not in bullet]
    assert unlabelled, 'control: the rubric carries an unlabelled blocking-line bullet'
    clauses = scan.blocking_line_distinguishing_clauses(unlabelled)
    for bullet in unlabelled:
        assert scan._first_sentence_clause(bullet) in clauses
    assert 'a not_met deliverable is blocking' in clauses
    synthetic = scan.blocking_line_distinguishing_clauses(['An unlabelled rule is blocking.'])
    assert synthetic == ['an unlabelled rule is blocking']


def test_every_blocking_line_bullet_contributes_a_non_empty_clause():
    """A rewording that empties a bullet's clause set shrinks the clause list rather than passing."""
    bullets = scan.blocking_line_bullets(scan.rubric_section(_rubric_text(), _RUBRIC_HEADING), _RUBRIC_REVIEW)
    clauses = scan.blocking_line_distinguishing_clauses(bullets)
    assert clauses
    assert all(clause.strip() for clause in clauses)
    assert len(clauses) >= len(bullets)
    assert scan.blocking_line_distinguishing_clauses(['.']) == []


def test_the_unlabelled_restatement_detector_flags_a_copy_and_passes_a_citation():
    """Matched control: a restated unlabelled-bullet sentence flags; a citation passes."""
    clause = 'a not_met deliverable is blocking'
    citing = (
        'The rubric grades blocking and advisory findings; this body cites '
        '[review-rubric.md](../standards/review-rubric.md) § 2.\n'
    )
    restated = f'{citing}\nA not_met deliverable is blocking, so the round loops back.\n'

    assert scan.blocking_line_restatements(citing, [clause]) == []
    assert scan.blocking_line_restatements(restated, [clause]) == [clause]


# ---------------------------------------------------------------------------
# Restored operator decision records (deliverable 6)
# ---------------------------------------------------------------------------

_VERIFY_FIRST_SENTENCE = (
    '`verify-first` — re-running the check before the verdict may grade it — is not a path, because it '
    'would record a pre-fix evidence run as a second acceptance route to the same decision the '
    'authorization already owns (operator decision on PLAN-LB-70 D3e).'
)


def test_verify_first_rejection_sentence_is_restored_in_rubric_section_2():
    """The operator's verify-first rejection sentence sits verbatim in the rubric section 2."""
    section = scan.rubric_section(_rubric_text(), _RUBRIC_HEADING)
    assert _VERIFY_FIRST_SENTENCE in ' '.join(section.split())
    removed = ' '.join(section.split()).replace(_VERIFY_FIRST_SENTENCE, '')
    assert _VERIFY_FIRST_SENTENCE not in removed, 'control: removing the sentence must fail the pin'


def test_functional_review_body_cites_the_rubric_for_both_operator_decision_records():
    """The step body cites the rubric for D4c and D3e instead of claiming to record them itself."""
    body = ' '.join(_body().split())
    section = ' '.join(scan.rubric_section(_rubric_text(), _RUBRIC_HEADING).split())
    assert 'the fixture-changed reading (operator decision on PLAN-LB-70 D4c)' in body
    assert 'the rejection of `verify-first` (operator decision on PLAN-LB-70 D3e)' in body
    assert 'this document records the fixture-changed reading' not in body
    assert 'operator decision on PLAN-LB-70 D4c' in section
    assert 'operator decision on PLAN-LB-70 D3e' in section


def _operator_record_ids_absent_from_pointed_file(body_text: str, pointed_text: str) -> list[str]:
    """Operator decision ids the body claims the pointed-to file records but it does not carry."""
    tokens = re.findall(r'PLAN-LB-\d+ D\d+[a-z]?', body_text)
    return sorted({token for token in tokens if token not in pointed_text})


def test_every_operator_decision_record_the_body_names_is_present_in_the_file_it_points_at():
    """The body's operator-decision claims all land in review-rubric.md section 2."""
    body = ' '.join(_body().split())
    section = ' '.join(scan.rubric_section(_rubric_text(), _RUBRIC_HEADING).split())
    missing = _operator_record_ids_absent_from_pointed_file(body, section)
    assert not missing, f'the body claims records absent from the rubric it points at: {missing}'
    bogus = f'{body} (operator decision on PLAN-LB-70 D9z)'
    assert _operator_record_ids_absent_from_pointed_file(bogus, section) == ['PLAN-LB-70 D9z']
