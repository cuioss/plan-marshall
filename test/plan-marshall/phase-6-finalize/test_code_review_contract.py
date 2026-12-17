#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Doc-contract test for the ``default:code-review`` finalize step body.

``phase-6-finalize/workflow/code-review.md`` is an LLM-driven step body, so
nothing executes it in a test. What CAN be pinned is the contract it states, and
each assertion below pins one clause of it against an independent source:

* the frontmatter facts the composer, the dispatcher and the registry read;
* the recording order — the author brief records nothing, and every terminal
  ``mark-step-done`` call sits after the verifier dispatch;
* the findings schema the step tells the author to write equals the schema
  ``review_support validate --kind code`` checks (its module docstring);
* ``records_facts`` covers every fact ``validate`` derives for a code verdict;
* the inputs — every script call is a ``manage-*`` verb or the step's own
  ``review_support`` helper, and every other command is ``git``;
* the body has no language- or build-system-conditional step;
* the shell-quoting rule for free text is stated once, in the functional-review
  step document, and this document cites it rather than restating it; every
  command template that interpolates free text names it there, and every
  placeholder in a ``--message`` / ``--title`` / ``--detail`` /
  ``--display-detail`` argument sits inside one single-quoted shell word —
  never bare, never partly quoted, never double-quoted — and no placeholder
  rides a bare word after that argument;
* every advisory decision-log template in the recording step is followed by a
  halt rule before the ``mark-step-done`` that records the outcome, so a line
  that was not written is never recorded over;
* the rule-source selection the body states — the profiles it reads and the
  skills it excludes — applied to the real domain declarations through the
  real ``get-skills-by-profile`` resolver: a Python-only plan of this
  repository resolves the ``plan-marshall-plugin-dev`` and ``python`` rule
  sources, a Java-only plan resolves ``java`` and ``java-cui``, and neither
  resolves a security skill;
* the shared review rubric states it is the only place the blocking line is
  stated, and this step body cites its own rubric section instead of restating
  that section's blocking line.

Every extractor carries a control that proves it finds what it targets, so a
broken parser fails here instead of passing vacuously. The quoting and halt
scanners are shared with the functional-review contract test and live in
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

from conftest import load_script_module

#: The real ``get-skills-by-profile`` handler, loaded without a ``sys.modules``
#: registration: the manage-config tests publish ``_cmd_skill_resolution`` under
#: its stem, and this module only needs the returned object.
_cmd_skill_resolution = load_script_module('plan-marshall', 'manage-config', '_cmd_skill_resolution.py', register=False)

_EXT_POINT = 'plan-marshall:extension-api/standards/ext-point-finalize-step'
_STEP = 'default:code-review'

#: The facts the step records beyond the ones ``validate`` derives.
_STEP_OWN_FACTS = {'acceptance', 'may_close', 'work_performed', 'round_kind'}

#: The only script notations the body may call: the manage-* family and the
#: step's own deterministic helper.
_HELPER_NOTATION = 'plan-marshall:phase-6-finalize:review_support'

#: The code-review spine — the rule source every round carries.
_SPINE_SKILL = 'plan-marshall:ref-code-quality'

#: The security skill the body excludes by name, beside the ``-security`` suffix.
_SECURITY_PERSONA = 'plan-marshall:persona-security-expert'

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

#: The two fixture plans of request D11, each as the domain set its footprint
#: resolves to, with the bundle that declares each domain.
_PYTHON_ONLY_PLAN = {'plan-marshall-plugin-dev': 'pm-plugin-development', 'python': 'pm-dev-python'}
_JAVA_ONLY_PLAN = {'java': 'pm-dev-java', 'java-cui': 'pm-dev-java-cui'}

_NOTATION_RE = re.compile(r'execute-script\.py\s+(\S+)')
_JSON_KEY_RE = re.compile(r'"([a-z_]+)"\s*:')
_FENCE_RE = re.compile(r'^```(\w*)\s*$')
_PROFILES_RE = re.compile(r'its ((?:`[a-z_]+`(?:, | and ))+`[a-z_]+`) profiles name')
_SUFFIX_RE = re.compile(r'every skill whose name ends in `(-[a-z]+)`')
_EXCLUDED_NOTATION_RE = re.compile(r'^- `([a-z-]+:[a-z-]+)`\.$', re.MULTILINE)


def _record() -> dict:
    for record in find_implementors(_EXT_POINT):
        if record.get('name') == _STEP:
            return record
    raise AssertionError(f'{_STEP} is not a discovered {_EXT_POINT} implementor, so no assertion has a doc to read.')


def _doc_path() -> Path:
    return Path(_record()['path'])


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


def _section(heading: str, body: str | None = None) -> str:
    """The text of one ``##`` / ``###`` section of ``body`` (this document's by default).

    The section runs up to the next heading of the same or higher level.
    """
    body = _body() if body is None else body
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
    """The JSON keys of one schema (``code`` / ``verifier``) in ``review_support``'s docstring."""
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
    assert record['order'] == 7
    assert record['default_on'] is True
    assert record['presets'] == []
    assert record['source'] == 'built-in'
    assert Path(record['path']).name == 'code-review.md'
    assert Path(record['path']).parent.name == 'workflow'


def test_frontmatter_facts_match_the_contract():
    fields = _fields('mutates_source', 'head_dependent', 'implements')
    assert fields.get('mutates_source') is False
    assert fields.get('head_dependent') is True
    assert set(fields.get('implements') or []) == {
        'plan-marshall:extension-api/standards/ext-point-execution-context-workflow',
        _EXT_POINT,
    }


def test_lane_is_adversarial():
    lane = _read_frontmatter_lane(_doc_path())
    assert lane is not None, 'the lane block must parse, or the class assertion below proves nothing'
    assert lane.get('class') == 'adversarial'


def test_records_facts_cover_every_fact_validate_derives():
    declared = set(_fields('records_facts').get('records_facts') or [])
    derived = set(_val.CODE_FACT_KEYS) | set(_val.SHARED_FACT_KEYS)
    assert derived, 'control: validate must derive a non-empty fact set'
    assert derived <= declared, f'records_facts misses facts validate derives: {sorted(derived - declared)}'
    assert _STEP_OWN_FACTS <= declared, f'records_facts misses the step-own facts: {sorted(_STEP_OWN_FACTS - declared)}'


def test_records_facts_name_no_functional_fact():
    """The two reviews record disjoint verdict facts; a functional fact here would be a copy-paste slip."""
    declared = set(_fields('records_facts').get('records_facts') or [])
    functional_only = set(_val.FUNCTIONAL_FACT_KEYS) - set(_val.CODE_FACT_KEYS)
    assert functional_only, 'control: the functional fact set must differ from the code fact set'
    assert not declared & functional_only


# ---------------------------------------------------------------------------
# Recording order
# ---------------------------------------------------------------------------


def test_author_brief_carries_no_recording_clause():
    """The author's whole procedure (Step 3) records no outcome and files no finding."""
    author = _section('## Step 3: Author the findings')
    assert author.strip(), 'control: the author section must be found, or the scan below reads nothing'
    assert 'mark-step-done' not in author
    assert 'qgate add' not in author
    assert 'record-before-return' not in _body().lower()


def test_every_terminal_record_follows_the_verifier_dispatch():
    """No ``mark-step-done`` call is written before the verifier is dispatched."""
    body = _body()
    record_heading = body.index('## Step 6: Record the outcome (inline)')
    before, after = body[:record_heading], body[record_heading:]
    assert 'name: code-review-verifier' in _section('## Step 5: Verifier (dispatch from the inline context)'), (
        'the verifier dispatch must sit in Step 5, the step before the recording step'
    )
    assert any('mark-step-done' in command for command in _commands(after)), (
        'control: the body must carry terminal mark-step-done calls in the recording step'
    )
    early = [command for command in _commands(before) if 'mark-step-done' in command]
    assert not early, (
        f'a mark-step-done call precedes the verifier dispatch, so a round could record unverified: {early}'
    )


def test_dispatched_workflow_notation_is_the_registry_entry():
    """The author dispatch names this step's own registry document, never a composed path."""
    doc = _doc_path()
    notation = f'plan-marshall:phase-6-finalize/{doc.parent.name}/{doc.name}'
    body = _body()
    workflows = set(re.findall(r'workflow: (\S+)', body)) | set(re.findall(r'--workflow (\S+)', body))
    assert workflows, 'control: the body must name the workflow it dispatches'
    assert workflows == {notation}


def test_author_dispatch_loads_the_code_reviewer_identity():
    step_2 = _section('## Step 2: Choose where the author runs (inline)')
    dispatch = next(block for block in _fenced_blocks(step_2, 'text') if 'name: code-review-author' in block)
    assert 'plan-marshall:persona-code-reviewer' in dispatch
    assert 'Skill: plan-marshall:persona-code-reviewer' in step_2, 'the inline author must load the identity too'


# ---------------------------------------------------------------------------
# Findings schema
# ---------------------------------------------------------------------------


def test_findings_schema_equals_the_schema_validate_checks():
    blocks = _fenced_blocks(_section('## Findings schema'), 'json')
    assert len(blocks) == 1, 'the Findings schema section must carry exactly one JSON block'
    workflow_keys = _json_keys(json.loads(blocks[0]))
    validated_keys = _docstring_schema_keys('code')
    assert validated_keys, 'control: the review_support docstring must yield the code schema keys'
    assert workflow_keys == validated_keys


def test_findings_schema_enumerates_the_validated_vocabularies():
    """The citation forms and failure classes the schema offers are the ones validate accepts."""
    finding = json.loads(_fenced_blocks(_section('## Findings schema'), 'json')[0])['findings'][0]
    forms = {form.strip() for form in finding['rule']['form'].split('|')}
    classes = {value.strip() for value in finding['failure_class'].split('|')}
    assert forms == set(_val.CITATION_FORMS)
    assert classes == set(_val.FAILURE_CLASSES)


def test_verifier_answer_equals_the_schema_validate_checks():
    step_5 = _section('## Step 5: Verifier (dispatch from the inline context)')
    blocks = _fenced_blocks(step_5, 'json')
    assert len(blocks) == 1, 'Step 5 must carry exactly one JSON verifier-answer block'
    assert _json_keys(json.loads(blocks[0])) == _docstring_schema_keys('verifier')


def test_schema_extractor_control():
    """The docstring extractor separates the code schema from its neighbours."""
    code = _docstring_schema_keys('code')
    assert 'findings' in code
    assert 'failure_scenario' in code
    assert 'deliverables' not in code, 'the functional schema leaked into the code key set'
    assert 'grading_supported' not in code, 'the verifier schema leaked into the code key set'


def test_validate_is_called_with_the_code_kind_only():
    kinds = {
        match
        for command in _commands(_body())
        if 'review_support validate' in command
        for match in re.findall(r'--kind (\S+)', command)
    }
    assert kinds == {'code'}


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


def test_body_has_no_language_conditional_step():
    body = _body().lower()
    named = [token for token in _LANGUAGE_TOKENS if re.search(rf'\b{token}\b', body)]
    assert not named, f'the body names a language or build system, so a step may branch on it: {named}'
    assert re.search(r'\bpython\b', 'a python change'), 'control: the token scan must match a whole word'


def test_body_names_both_skills_it_must_not_be_confused_with():
    body = _body()
    assert 'plan-marshall:recipe-code-review' in body
    assert 'plan-marshall:persona-code-reviewer' in body


# ---------------------------------------------------------------------------
# Shell-safe free text in command templates
# ---------------------------------------------------------------------------

_QUOTING_RULE_HEADING = '## Shell-safe free text in command templates'
#: The rule is stated once, in the functional-review step document; this
#: document's templates cite it there.
_QUOTING_RULE_OWNER = 'default:functional-review'
_QUOTING_RULE_ANCHOR = '(functional-review.md#shell-safe-free-text-in-command-templates)'


def _owner_body() -> str:
    """The body of the step document that owns the quoting rule."""
    for record in find_implementors(_EXT_POINT):
        if record.get('name') == _QUOTING_RULE_OWNER:
            text = Path(record['path']).read_text(encoding='utf-8')
            return text[text.index('\n---\n', 4) + 5 :]
    raise AssertionError(f'{_QUOTING_RULE_OWNER} is not a discovered {_EXT_POINT} implementor.')


def test_the_quoting_rule_is_stated_once_in_its_owner_and_covers_every_free_text_flag():
    owner = _owner_body()
    assert owner.count(_QUOTING_RULE_HEADING + '\n') == 1
    rule = _section(_QUOTING_RULE_HEADING, owner)
    assert "'\\''" in rule, 'the rule must say how an embedded single quote is escaped'
    missing = [flag for flag in scan.FREE_TEXT_FLAGS if f'`{flag}`' not in rule]
    assert not missing, f'the rule does not cover these free-text arguments: {missing}'
    assert '(code-review.md)' in rule, 'the owner must say its rule governs this document too'


def test_this_document_cites_the_quoting_rule_instead_of_restating_it():
    pointer = _section(_QUOTING_RULE_HEADING)
    assert _QUOTING_RULE_ANCHOR in pointer, 'the section must cite the rule where it is stated'
    body = _body()
    assert "'\\''" not in body, 'the escape rule is restated here instead of cited'
    assert '**Single-quote the argument**' not in body, 'the rule is restated here instead of cited'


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
    """Control: the scan flags a bare, partly quoted or double-quoted placeholder and passes the safe form."""
    assert scan.unquoted_free_text_arguments('--detail {title}') == ['--detail {title}']
    assert scan.unquoted_free_text_arguments('  --message x{title} \\') == ['--message x{title}']
    assert scan.unquoted_free_text_arguments('--message={title}') == ['--message={title}']
    assert scan.unquoted_free_text_arguments("--title 'code finding at {ref}'x{title}")
    assert scan.unquoted_free_text_arguments('--display-detail "{verdict}"')
    assert not scan.unquoted_free_text_arguments(
        "--title 'code finding at {ref}' --detail '{title} [fix_kind {fix_kind}]' \\"
    )
    assert not scan.unquoted_free_text_arguments('--title not_run --fact acceptance={verifier}')


def test_the_unquoted_argument_scan_reads_every_word_after_the_argument():
    """Control: a placeholder in a bare word after a quoted argument offends, on its own line or a continuation."""
    assert scan.unquoted_free_text_arguments("--detail 'fixed' {title}") == ["--detail 'fixed' {title}"]
    assert scan.unquoted_free_text_arguments("--detail 'fixed' \\\n  {title}") == ["--detail 'fixed' {title}"]
    assert not scan.unquoted_free_text_arguments("--detail 'fixed' --plan-id {plan_id}")


def test_the_flag_pattern_derives_from_the_declared_flag_set():
    """Every declared free-text flag is matched by the derived pattern, and nothing else is."""
    for flag in scan.FREE_TEXT_FLAGS:
        assert scan.FREE_TEXT_ARGUMENT_RE.search(f"{flag} 'x'"), flag
    assert not scan.FREE_TEXT_ARGUMENT_RE.search("--plan-id 'x'")


def test_no_template_interpolates_free_text_in_a_double_quoted_argument():
    blocks = [block for _lead_in, block in scan.bash_blocks_with_lead_in(_body())]
    single = [line for block in blocks for line in scan.free_text_lines(block, scan.SINGLE_QUOTED_PLACEHOLDER_RE)]
    double = [line for block in blocks for line in scan.free_text_lines(block, scan.DOUBLE_QUOTED_PLACEHOLDER_RE)]
    assert single, 'control: the body must carry single-quoted free-text templates, or the scan below reads nothing'
    assert not double, f'a template interpolates free text inside double quotes, which the shell expands: {double}'


def test_the_double_quote_scan_matches_what_it_targets():
    """Control: the scan flags a double-quoted placeholder and passes its single-quoted form."""
    assert scan.DOUBLE_QUOTED_PLACEHOLDER_RE.search('--title "code finding at {ref}" --detail "{title}"')
    assert scan.DOUBLE_QUOTED_PLACEHOLDER_RE.search('  --display-detail "{verdict}" \\')
    assert not scan.DOUBLE_QUOTED_PLACEHOLDER_RE.search("--title 'code finding at {ref}' --detail '{title}'")
    assert not scan.DOUBLE_QUOTED_PLACEHOLDER_RE.search('--title "not_run at code-review"')


def test_the_double_quote_pattern_reads_the_equals_form():
    """``--message="{x}"`` offends exactly as its space-separated form does."""
    assert scan.DOUBLE_QUOTED_PLACEHOLDER_RE.search('--message="{ref}"')


def test_the_single_quote_pattern_reads_the_equals_form():
    """``--message='{x}'`` offends exactly as its space-separated form does."""
    assert scan.SINGLE_QUOTED_PLACEHOLDER_RE.search("--message='{ref}'")


def test_the_quoted_placeholder_patterns_keep_the_space_separated_form():
    """The space-separated forms stay flagged, so the ``=`` form joins them rather than replacing them."""
    assert scan.DOUBLE_QUOTED_PLACEHOLDER_RE.search('--message "{ref}"')
    assert scan.SINGLE_QUOTED_PLACEHOLDER_RE.search("--message '{ref}'")


def _governed_free_text_templates(body: str) -> list[tuple[str, str]]:
    """Every ``(lead_in, block)`` pair of ``body`` whose block carries a single-quoted placeholder."""
    return [
        (lead_in, block)
        for lead_in, block in scan.bash_blocks_with_lead_in(body)
        if scan.SINGLE_QUOTED_PLACEHOLDER_RE.search(block)
    ]


def _templates_without_the_quoting_rule(body: str) -> list[str]:
    """The free-text templates of ``body`` whose lead-in does not name the quoting rule."""
    return [
        scan.free_text_lines(block, scan.SINGLE_QUOTED_PLACEHOLDER_RE)[0]
        for lead_in, block in _governed_free_text_templates(body)
        if _QUOTING_RULE_ANCHOR not in lead_in
    ]


def test_every_free_text_template_names_the_quoting_rule():
    governed = _governed_free_text_templates(_body())
    assert governed, 'control: the body must carry free-text templates for the reference check to read'
    unreferenced = _templates_without_the_quoting_rule(_body())
    assert not unreferenced, f'these templates interpolate free text without naming the quoting rule: {unreferenced}'


#: One free-text template whose lead-in the fixtures below vary.
_FIXTURE_TEMPLATE = (
    '```bash\npython3 .plan/execute-script.py plan-marshall:manage-logging:manage-logging \\\n'
    "  decision --message '{title}'\n```"
)


def _fixture_body(*paragraphs: str) -> str:
    """A document body whose paragraphs precede :data:`_FIXTURE_TEMPLATE`."""
    return '\n\n'.join([*paragraphs, _FIXTURE_TEMPLATE])


def test_the_lead_in_is_the_immediately_preceding_paragraph_only():
    """A citation two paragraphs above the block does not introduce it."""
    two_above = _fixture_body(
        f'Quoted per [§ Shell-safe free text]{_QUOTING_RULE_ANCHOR}.',
        'A further paragraph, with no citation.',
    )
    assert _templates_without_the_quoting_rule(two_above), (
        'a citation two paragraphs above the first block must not introduce it'
    )


def test_the_lead_in_carries_a_citation_from_the_immediately_preceding_paragraph():
    """The citation in the paragraph directly above the block does introduce it."""
    immediately_above = _fixture_body(
        'An earlier paragraph, with no citation.',
        f'Quoted per [§ Shell-safe free text]{_QUOTING_RULE_ANCHOR}.',
    )
    assert not _templates_without_the_quoting_rule(immediately_above)


def test_a_heading_between_the_citation_and_the_block_ends_the_lead_in():
    """A heading starts a new paragraph, so a citation above it does not reach the block."""
    under_a_heading = _fixture_body(
        f'Quoted per [§ Shell-safe free text]{_QUOTING_RULE_ANCHOR}.',
        '## A heading',
        'The sentence under the heading, with no citation.',
    )
    assert _templates_without_the_quoting_rule(under_a_heading)


def test_a_heading_without_blank_line_boundaries_ends_the_lead_in():
    """A heading directly after the citation and directly before the block still ends the lead-in."""
    no_blank_boundary = f'Quoted per [§ Shell-safe free text]{_QUOTING_RULE_ANCHOR}.\n## A heading\n{_FIXTURE_TEMPLATE}'
    assert _templates_without_the_quoting_rule(no_blank_boundary)


def test_an_empty_heading_ends_the_lead_in():
    """An ATX heading of markers alone is a heading, so it ends the lead-in."""
    empty_heading = f'Quoted per [§ Shell-safe free text]{_QUOTING_RULE_ANCHOR}.\n##\n\n{_FIXTURE_TEMPLATE}'
    assert _templates_without_the_quoting_rule(empty_heading)


def test_a_block_clears_the_paragraph_it_interrupts():
    """Prose after a block is not appended to the paragraph that introduced it."""
    interrupted = (
        f'Quoted per [§ Shell-safe free text]{_QUOTING_RULE_ANCHOR}.\n'
        f'{_FIXTURE_TEMPLATE}\n\n'
        'Ordinary prose, with no citation.\n\n'
        f'{_FIXTURE_TEMPLATE}'
    )
    unreferenced = _templates_without_the_quoting_rule(interrupted)
    assert len(unreferenced) == 1, 'only the first template is introduced by the citation'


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
        "  decision --plan-id {plan_id} --level INFO \\\n  --message '(x:code-review) Advisory at {ref} — {title}'\n```"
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
# Rule-source selection (request D11)
# ---------------------------------------------------------------------------


def _rulebook_section() -> str:
    return _section('### 1b. The rulebook this round applies')


def _stated_profiles() -> list[str]:
    match = _PROFILES_RE.search(_rulebook_section())
    assert match, 'the rulebook section must state which profiles it reads'
    return re.findall(r'`([a-z_]+)`', match.group(1))


def _stated_exclusions() -> tuple[str, list[str]]:
    section = _rulebook_section()
    suffix = _SUFFIX_RE.search(section)
    assert suffix, 'the rulebook section must state the security-suffix exclusion'
    return suffix.group(1), _EXCLUDED_NOTATION_RE.findall(section)


def _select(skills_by_profile: dict[str, list[str]]) -> list[str]:
    """The selection rule exactly as the rulebook section states it."""
    suffix, excluded = _stated_exclusions()
    selected: list[str] = []
    for profile in _stated_profiles():
        for notation in skills_by_profile.get(profile, []):
            if notation.endswith(suffix) or notation in excluded or notation in selected:
                continue
            selected.append(notation)
    return selected


def _resolved_profiles(monkeypatch: pytest.MonkeyPatch, domain: str, bundle: str) -> dict[str, list[str]]:
    """The domain's ``skills_by_profile`` through the real ``get-skills-by-profile`` handler."""
    monkeypatch.setattr(_cmd_skill_resolution, 'require_initialized', lambda: None)
    monkeypatch.setattr(_cmd_skill_resolution, 'load_config', lambda: {'skill_domains': {domain: {'bundle': bundle}}})
    result = _cmd_skill_resolution.cmd_get_skills_by_profile(type('Args', (), {'domain': domain})())
    assert result.get('status') == 'success', f'{domain}: the resolver failed: {result}'
    profiles: dict[str, list[str]] = result['skills_by_profile']
    assert profiles, f'control: {domain} must resolve at least one profile'
    return profiles


def _plan_rule_sources(monkeypatch: pytest.MonkeyPatch, plan: dict[str, str]) -> dict[str, list[str]]:
    return {domain: _select(_resolved_profiles(monkeypatch, domain, bundle)) for domain, bundle in plan.items()}


def _is_security_skill(notation: str) -> bool:
    return notation.endswith('-security') or notation == _SECURITY_PERSONA


def test_the_stated_selection_reads_the_three_review_profiles():
    assert _stated_profiles() == ['implementation', 'module_testing', 'quality']
    suffix, excluded = _stated_exclusions()
    assert suffix == '-security'
    assert excluded == [_SECURITY_PERSONA]
    assert 'The `security` profile is not read at all.' in _rulebook_section()


def test_the_spine_is_always_a_rule_source():
    toon = next(block for block in _fenced_blocks(_rulebook_section(), 'toon') if 'skills[' in block)
    assert f'  - {_SPINE_SKILL}' in toon


def test_python_only_plan_resolves_its_two_domains_and_no_security_skill(monkeypatch):
    sources = _plan_rule_sources(monkeypatch, _PYTHON_ONLY_PLAN)

    assert set(sources) == {'plan-marshall-plugin-dev', 'python'}
    assert all(sources.values()), f'a domain resolved no rule source: {sources}'
    assert 'pm-dev-python:python-core' in sources['python']
    assert 'pm-dev-python:pytest-testing' in sources['python']
    flat = [notation for notations in sources.values() for notation in notations]
    assert not [notation for notation in flat if _is_security_skill(notation)]


def test_java_only_plan_resolves_its_two_domains_and_no_security_skill(monkeypatch):
    sources = _plan_rule_sources(monkeypatch, _JAVA_ONLY_PLAN)

    assert set(sources) == {'java', 'java-cui'}
    assert all(sources.values()), f'a domain resolved no rule source: {sources}'
    assert 'pm-dev-java:java-core' in sources['java']
    flat = [notation for notations in sources.values() for notation in notations]
    assert not [notation for notation in flat if _is_security_skill(notation)]


def test_the_fixture_domains_do_declare_security_skills(monkeypatch):
    """Control: the security skills exist in these domains, so their absence above is the selection's doing."""
    plans = {**_PYTHON_ONLY_PLAN, **_JAVA_ONLY_PLAN}
    security = {
        domain: [
            n for n in _resolved_profiles(monkeypatch, domain, bundle).get('security', []) if _is_security_skill(n)
        ]
        for domain, bundle in plans.items()
        if domain in ('python', 'java')
    }
    assert all(security.values()), f'control: python and java must declare a security skill: {security}'


def test_the_exclusion_bites_on_a_security_skill_in_a_read_profile():
    """Control: a security skill placed in a read profile is filtered out by the stated rule."""
    profiles = {
        'implementation': ['pm-x:x-core', 'pm-x:x-security'],
        'module_testing': [_SECURITY_PERSONA, 'pm-x:x-testing'],
        'security': ['pm-x:x-hardening'],
    }
    assert _select(profiles) == ['pm-x:x-core', 'pm-x:x-testing']


# ---------------------------------------------------------------------------
# The shared rubric owns the blocking line
# ---------------------------------------------------------------------------

_RUBRIC_HEADING = '## 3. Code-review grading — `default:code-review`'
_RUBRIC_FUNCTIONAL_HEADING = '## 2. Functional grading — `default:functional-review`'
_RUBRIC_REVIEW = 'code'
_RUBRIC_SECTION_CITATION_RE = re.compile(r'review-rubric\.md[^\n]*§ 3(?!\d)')


def _rubric_path() -> Path:
    return _doc_path().parent.parent / 'standards' / 'review-rubric.md'


def _rubric_text() -> str:
    return _rubric_path().read_text(encoding='utf-8')


def _code_blocking_clauses() -> list[str]:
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


def test_code_review_body_cites_the_code_review_rubric_section():
    """The code-review body points at review-rubric.md § 3; § 30 is not the citation."""
    assert _RUBRIC_SECTION_CITATION_RE.search(_body()), 'workflow/code-review.md must cite review-rubric.md § 3'
    assert _RUBRIC_SECTION_CITATION_RE.search('[review-rubric.md](../standards/review-rubric.md) § 3')
    assert not _RUBRIC_SECTION_CITATION_RE.search('[review-rubric.md](../standards/review-rubric.md) § 30')


def test_code_review_body_does_not_restate_the_rubric_blocking_line():
    """No copy of a § 3 blocking-line distinguishing clause sits beside a grade word in the body."""
    clauses = _code_blocking_clauses()
    assert clauses, 'control: the § 3 blocking line must yield at least one distinguishing clause'
    restated = scan.blocking_line_restatements(_body(), clauses)
    assert not restated, f'workflow/code-review.md restates the rubric § 3 blocking line: {restated}'


def test_blocking_line_detector_passes_a_body_that_only_cites_the_section():
    """A citing body that uses grade words matches no § 3 distinguishing clause."""
    clauses = _code_blocking_clauses()
    citing = (
        'The rubric grades blocking and advisory findings; this body cites '
        '[review-rubric.md](../standards/review-rubric.md) § 3.\n'
    )

    assert scan.blocking_line_restatements(citing, clauses) == []


def test_blocking_line_detector_flags_a_restated_clause():
    """Matched control: the same citing body plus one § 3 blocking-line bullet is flagged."""
    section = scan.rubric_section(_rubric_text(), _RUBRIC_HEADING)
    bullets = scan.blocking_line_bullets(section, _RUBRIC_REVIEW)
    clauses = scan.blocking_line_distinguishing_clauses(bullets)
    citing = (
        'The rubric grades blocking and advisory findings; this body cites '
        '[review-rubric.md](../standards/review-rubric.md) § 3.\n'
    )
    restated = f'{citing}\n{bullets[0]}\n'
    expected = sorted(scan.blocking_line_distinguishing_clauses([bullets[0]]))

    assert expected, 'control: the first bullet must yield distinguishing clauses'
    assert scan.blocking_line_restatements(citing, clauses) == []
    assert scan.blocking_line_restatements(restated, clauses) == expected


def test_a_bold_enumeration_clause_splits_into_each_alternative():
    """A synthetic comma enumeration splits into one distinguishing clause per alternative."""
    clauses = scan.blocking_line_distinguishing_clauses(
        [
            'A finding is `blocking` when its failure scenario produces **a wrong result, lost data, or a broken contract**.'
        ]
    )

    assert clauses == ['a wrong result', 'lost data', 'a broken contract']


def test_blocking_line_detector_flags_a_partial_restatement():
    """Matched control: restating one failure-class clause is flagged."""
    clauses = _code_blocking_clauses()
    citing = (
        'The rubric grades blocking and advisory findings; this body cites '
        '[review-rubric.md](../standards/review-rubric.md) § 3.\n'
    )
    restated = f'{citing}\nA substantiated finding whose failure scenario produces lost data is blocking.\n'

    assert 'lost data' in clauses
    assert scan.blocking_line_restatements(citing, clauses) == []
    assert scan.blocking_line_restatements(restated, clauses) == ['lost data']


def test_blocking_line_section_absent_or_renamed_fails_loudly():
    """A missing section or label is an assertion failure, never a skipped or empty extraction."""
    rubric = _rubric_text()

    with pytest.raises(AssertionError, match='absent or renamed'):
        scan.rubric_section(rubric, '## 3. Code-review grading — renamed')
    with pytest.raises(AssertionError, match='blocking line label'):
        scan.blocking_line_bullets('## 3. Code-review grading\n\nNo blocking line here.\n', _RUBRIC_REVIEW)
    with pytest.raises(AssertionError, match='no bullet clauses'):
        scan.blocking_line_bullets('The blocking line for the code review:\n\nNothing here.\n', _RUBRIC_REVIEW)


def test_the_two_review_steps_read_their_own_rubric_sections():
    """The code test reads § 3 and refuses the § 2 label; the sections are distinct."""
    rubric = _rubric_text()
    code = scan.rubric_section(rubric, _RUBRIC_HEADING)
    functional = scan.rubric_section(rubric, _RUBRIC_FUNCTIONAL_HEADING)
    code_bullets = scan.blocking_line_bullets(code, _RUBRIC_REVIEW)
    functional_bullets = scan.blocking_line_bullets(functional, 'functional')

    assert code_bullets != functional_bullets
    assert 'failure scenario' in code_bullets[0]
    assert 'not_met' not in ' '.join(code_bullets)
    assert 'not_met' in functional_bullets[0]
    with pytest.raises(AssertionError, match='blocking line label'):
        scan.blocking_line_bullets(code, 'functional')
