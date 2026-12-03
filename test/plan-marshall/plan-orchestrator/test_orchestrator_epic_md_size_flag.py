#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Tests for the ``epic.md`` size flag the orchestrator's read verbs report.

The flag is the prompt that names compaction: ``status``, ``next`` and
``resume-summary`` report it, ``cleanup`` is named as the remedy, and it is
ADVISORY: it never blocks a verb.

The size is a knob, ``orchestrator.epic_md_warn_bytes``, read through the
configuration's own ``orchestrator get`` verb so its seeded default has one home.
"""

from pathlib import Path

from _ledger_fixtures import write_ledger

from conftest import load_script_module, parse_ns

_ORCH_BUNDLE = 'plan-marshall'
_ORCH_SKILL = 'plan-orchestrator'
_ORCH_SCRIPT = 'orchestrator.py'

_orch = load_script_module(_ORCH_BUNDLE, _ORCH_SKILL, _ORCH_SCRIPT, 'orchestrator_epic_md_size_flag_script')

cmd_resume_summary = _orch.cmd_resume_summary

SLUG = 'fixture-size-flag-epic'
FIXED_TIMESTAMP = '2020-01-01T00:00:00Z'

#: The knob's seeded default, asserted below against the figures that bound it: an
#: uncompacted 108,721-byte ``epic.md`` has to trip it and a freshly compacted
#: 69,499-byte one must not. The default sits in the LOWER HALF of that band, so an
#: epic that has grown past a compaction and deferred the next pass trips it too —
#: the under-delivery the flag exists to surface.
UNCOMPACTED_REPORT_BYTES = 108_721
COMPACTED_REPORT_BYTES = 69_499

_RESUME_ARGS = parse_ns(
    _ORCH_BUNDLE,
    _ORCH_SKILL,
    _ORCH_SCRIPT,
    'resume-summary',
    '--slug',
    SLUG,
    register=False,
)

_SKILL_DIR = Path(_orch.__file__).resolve().parent.parent
_REPO_ROOT = Path(_orch.__file__).resolve().parents[6]
_ORCHESTRATE_DOC = _SKILL_DIR / 'workflow' / 'orchestrate.md'
_ANALYZE_DOC = _SKILL_DIR / 'workflow' / 'analyze.md'
_DATA_MODEL_DOC = _SKILL_DIR.parent / 'manage-config' / 'standards' / 'data-model.md'

_config_defaults = load_script_module(
    'plan-marshall', 'manage-config', '_config_defaults.py', 'config_defaults_size_flag'
)


# =============================================================================
# Fixture builders
# =============================================================================


def _epic_dir(plan_context) -> Path:
    return Path(plan_context.fixture_dir) / 'orchestrator' / SLUG


def _row(plan_id: str, status: str = 'staged') -> dict:
    return {
        'id': plan_id,
        'slug': plan_id.lower(),
        'workstream': 'WS-01',
        'status': status,
        'plan_marshall_plan_id': '',
        'pr': '',
        'landing': '',
    }


def _write_ledger(plan_context, phase: str = 'orchestrating') -> Path:
    root = _epic_dir(plan_context)
    write_ledger(
        root,
        {
            'kind': 'orchestrator',
            'title': 'Fixture Size Flag Epic',
            'phase': phase,
            'workstreams': ['WS-01'],
            'plans': [_row('PLAN-01')],
            'resume_anchor': 'await nothing',
            'metadata': {},
            'created': FIXED_TIMESTAMP,
        },
    )
    path = root / 'plans' / 'PLAN-01-fixture.md'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('# PLAN-01: Fixture spec\n', encoding='utf-8')
    return root


def _write_epic(plan_context, body: str = 'A fixture epic.') -> Path:
    path = _epic_dir(plan_context) / 'epic.md'
    path.write_text(
        f'# Epic: Fixture Size Flag Epic\n\nslug: {SLUG}\n\n## Vision\n\n{body}\n',
        encoding='utf-8',
    )
    return path


def _live_epic(plan_context, *, phase: str = 'orchestrating', body: str = 'A fixture epic.') -> Path:
    _write_ledger(plan_context, phase)
    return _write_epic(plan_context, body)


def _run() -> dict:
    result: dict = cmd_resume_summary(_RESUME_ARGS)
    return result


# =============================================================================
# The flag
# =============================================================================


class TestSizeFlag:
    def test_above_the_knob_flags_cleanup_and_names_the_remedy(self, plan_context, monkeypatch):
        epic_path = _live_epic(plan_context)
        monkeypatch.setattr(_orch, '_epic_md_warn_bytes', lambda: 10)

        result = _run()

        assert result['status'] == 'success'
        assert result['epic_md_compaction_flag'] == 'cleanup'
        assert 'cleanup' in result['epic_md_compaction_reason']
        assert result['epic_md_bytes'] == len(epic_path.read_bytes())
        assert result['epic_md_warn_bytes'] == 10

    def test_below_the_knob_reports_none(self, plan_context, monkeypatch):
        _live_epic(plan_context)
        monkeypatch.setattr(_orch, '_epic_md_warn_bytes', lambda: 10**9)

        result = _run()

        assert result['epic_md_compaction_flag'] == 'none'
        assert result['epic_md_compaction_reason'] == ''
        assert result['epic_md_warn_bytes'] == 10**9

    def test_an_unreadable_knob_reports_unknown_rather_than_a_guess(self, plan_context, monkeypatch):
        _live_epic(plan_context)
        monkeypatch.setattr(_orch, '_epic_md_warn_bytes', lambda: None)

        result = _run()

        assert result['epic_md_compaction_flag'] == 'unknown'
        assert 'epic_md_warn_bytes' in result['epic_md_compaction_reason']
        assert result['epic_md_warn_bytes'] == 'unknown'

    def test_an_absent_epic_md_reports_unknown(self, plan_context, monkeypatch):
        _write_ledger(plan_context)
        monkeypatch.setattr(_orch, '_epic_md_warn_bytes', lambda: 10)

        result = _run()

        assert result['epic_md_compaction_flag'] == 'unknown'
        assert result['epic_md_bytes'] == 'unknown'

    def test_a_closed_epic_is_never_flagged(self, plan_context):
        # Compaction refuses a closed epic, so flagging one would name a remedy the
        # verb itself declines to perform.
        _live_epic(plan_context, phase='closed')

        result = _run()

        assert result['epic_md_compaction_flag'] == 'none'

    def test_a_closed_epic_starts_no_configuration_read(self, plan_context, monkeypatch):
        # The phase settles the flag before the threshold could matter, so a closed
        # epic must not pay for the configuration subprocess — and a hung executor
        # must not be able to stall a READ verb on a frozen tree.
        _live_epic(plan_context, phase='closed')
        notations: list[str] = []
        real = _orch._script_payload

        def _record(notation, *args, **kwargs):
            notations.append(notation)
            return real(notation, *args, **kwargs)

        monkeypatch.setattr(_orch, '_script_payload', _record)

        result = _run()

        assert notations == [], 'a closed epic read the configuration through a subprocess'
        assert result['epic_md_warn_bytes'] == 'unknown'
        assert result['epic_md_compaction_flag'] == 'none'

    def test_the_flag_never_blocks_the_verb(self, plan_context, monkeypatch):
        _live_epic(plan_context)
        monkeypatch.setattr(_orch, '_epic_md_warn_bytes', lambda: 10)

        result = _run()

        assert result['status'] == 'success'
        assert result['operation'] == 'resume-summary'
        assert result['summary'].strip()


# =============================================================================
# The knob
# =============================================================================


class TestKnob:
    def _fixture_checkout(self, plan_context, name: str, config: str | None) -> Path:
        """A checkout the executor resolves on its OWN, carrying ``config``.

        ``.plan/local`` is the cwd rule's root marker, so the child resolves to
        this directory instead of walking up into the real checkout — which is what
        makes the read a FIXTURE configuration rather than this checkout's.
        """
        project = Path(plan_context.fixture_dir) / name
        (project / '.plan' / 'local').mkdir(parents=True, exist_ok=True)
        if config is not None:
            (project / '.plan' / 'marshal.json').write_text(config, encoding='utf-8')
        return project

    def test_the_configuration_verb_reads_a_fixture_checkout_with_no_knob(self, plan_context):
        # The Done-when's scenario: a checkout whose ``marshal.json`` carries no
        # knob. The verb answers its own seeded default, through the real executor
        # and the real verb — never this checkout's configuration.
        project = self._fixture_checkout(plan_context, 'knob-checkout-empty', '{"orchestrator": {}}')

        value = _orch._epic_md_warn_bytes(project_dir=project)

        assert isinstance(value, int) and not isinstance(value, bool)
        assert value >= 1
        assert value == _config_defaults.DEFAULT_ORCHESTRATOR['epic_md_warn_bytes']

    def test_the_configuration_verb_reads_the_fixtures_own_value(self, plan_context):
        # The positive control for the case above: a DISTINCT figure in the fixture
        # is what comes back, so the read is proven to be of the fixture rather than
        # of this checkout's seeded default.
        project = self._fixture_checkout(
            plan_context, 'knob-checkout-set', '{"orchestrator": {"epic_md_warn_bytes": 424242}}'
        )

        assert _orch._epic_md_warn_bytes(project_dir=project) == 424242

    def test_a_fixture_checkout_with_no_marshal_json_answers_none(self, plan_context):
        # The matched negative control: the same resolvable root with no
        # ``marshal.json`` resolves to ``None``, so a failed read is never a guess.
        project = self._fixture_checkout(plan_context, 'knob-checkout-absent', None)

        assert _orch._epic_md_warn_bytes(project_dir=project) is None

    def test_a_relative_executor_fallback_still_reads_the_fixture(self, plan_context, monkeypatch):
        # The executor path's own fallback is the relative `.plan/execute-script.py`.
        # Resolved inside the child's fixture cwd it names nothing, so every read
        # fails: the positive case cannot pass and the negative control passes for
        # the wrong reason. Anchored in the CALLER's directory, both answers are real.
        monkeypatch.setattr(_orch, '_executor_path', lambda: '.plan/execute-script.py')
        empty = self._fixture_checkout(plan_context, 'knob-checkout-fallback-empty', '{"orchestrator": {}}')
        seeded = self._fixture_checkout(
            plan_context, 'knob-checkout-fallback-set', '{"orchestrator": {"epic_md_warn_bytes": 424242}}'
        )

        assert (
            _orch._epic_md_warn_bytes(project_dir=empty) == _config_defaults.DEFAULT_ORCHESTRATOR['epic_md_warn_bytes']
        )
        assert _orch._epic_md_warn_bytes(project_dir=seeded) == 424242

    def test_a_wrongly_set_knob_is_refused_rather_than_defaulted(self, plan_context):
        # A figure the knob's own validator refuses must not fall back to the
        # seeded default: an unreadable setting is reported as one. The behaviour
        # already held at 3a78f5c21, so this case is a control (`order: none`); the
        # base-red half of the clause is the relative-executor case above.
        project = self._fixture_checkout(
            plan_context, 'knob-checkout-invalid', '{"orchestrator": {"epic_md_warn_bytes": 0}}'
        )

        assert _orch._epic_md_warn_bytes(project_dir=project) is None

    def test_the_seeded_default_bounds_the_figures_it_was_chosen_from(self):
        # An uncompacted epic trips it, a freshly compacted one does not, and the
        # default sits in the LOWER HALF of that band — so an epic that has grown
        # past a compaction with the next pass deferred trips it too. The lower-half
        # property is what a later edit that merely "rounds up" the figure would
        # break, and it is stated over the two published measurements rather than
        # over a live epic's current size, which changes on every landing.
        seeded = _config_defaults.DEFAULT_ORCHESTRATOR['epic_md_warn_bytes']

        assert COMPACTED_REPORT_BYTES < seeded < UNCOMPACTED_REPORT_BYTES
        assert seeded < (COMPACTED_REPORT_BYTES + UNCOMPACTED_REPORT_BYTES) // 2
        assert 'epic_md_warn_bytes' in _config_defaults.ORCHESTRATOR_KNOWN_KEYS

    def test_the_block_validator_accepts_a_byte_count_and_refuses_the_rest(self):
        _config_defaults.validate_orchestrator_block({'epic_md_warn_bytes': 90_000})
        for bad in (0, -1, True, '90000'):
            try:
                _config_defaults.validate_orchestrator_block({'epic_md_warn_bytes': bad})
            except ValueError:
                continue
            raise AssertionError(f'the block validator accepted {bad!r} as a byte count')


# =============================================================================
# The documents that report the flag and name the read
# =============================================================================


class TestDocuments:
    def _output_fence_after(self, text: str, marker: str) -> str:
        """The single ```toon fence that follows ``marker``, and nothing else.

        Slicing to the end of the document would let prose elsewhere supply the
        field names, so the test would pass with the field removed from the block it
        is meant to guard.
        """
        start = text.index(marker)
        fence_start = text.index('```toon', start)
        return text[fence_start : text.index('```', fence_start + len('```toon'))]

    def test_orchestrate_documents_the_flag_in_both_verbs_output_blocks(self):
        text = _ORCHESTRATE_DOC.read_text(encoding='utf-8')
        status_block = self._output_fence_after(text, '`status` verb:')
        next_block = self._output_fence_after(text, '`next` verb:')

        for label, block in (('status', status_block), ('next', next_block)):
            assert 'epic_md_compaction_flag' in block, f'the {label} output block never names the flag'
            assert 'cleanup' in block, f'the {label} output block never names cleanup as the remedy'

    def test_orchestrate_instructs_both_verbs_to_carry_the_flag(self):
        text = _ORCHESTRATE_DOC.read_text(encoding='utf-8')
        step_two = text[text.index('### Step 2') : text.index('### Step 3')]

        assert '`status`' in step_two and '`next`' in step_two
        assert 'epic_md_compaction_flag' in step_two

    def test_analyze_step_4_names_the_relocation_read(self):
        text = _ANALYZE_DOC.read_text(encoding='utf-8')
        start = text.index('### Step 4')
        step = text[start : text.index('### Step 5', start)]

        assert 'relocation_candidate' in step
        assert 'cleanup' in step
        assert 'compact' in step

    def test_the_knob_is_documented_where_the_orchestrator_knobs_are(self):
        text = _DATA_MODEL_DOC.read_text(encoding='utf-8')

        assert '### `orchestrator.epic_md_warn_bytes`' in text
        assert '"epic_md_warn_bytes"' in text

    def test_both_configuration_tables_carry_the_knob_row(self):
        # A knob an operator can only discover by reading the code is not surfaced:
        # the extension reference's Orchestrator paths table and the user
        # configuration table are the two places a project's settings are looked up.
        documents = (
            _SKILL_DIR.parent / 'extension-api' / 'standards' / 'marshal-json-reference.md',
            _REPO_ROOT / 'doc' / 'user' / 'configuration.adoc',
        )

        for document in documents:
            rows = [
                line
                for line in document.read_text(encoding='utf-8').split('\n')
                if line.startswith('| `orchestrator.epic_md_warn_bytes`')
            ]
            assert rows, f'{document} has no orchestrator.epic_md_warn_bytes table row'

    def test_the_closed_epic_sentence_is_stated_once_and_linked(self):
        # The rule is a property of the flag, so it is stated where the flag is
        # defined and linked from the places that report it. Four restatements of
        # one sentence are four edits waiting to disagree.
        rule = 'closed epic never reads the threshold'
        skill = _SKILL_DIR / 'SKILL.md'
        assert rule in skill.read_text(encoding='utf-8').lower(), 'SKILL.md no longer states the closed-epic rule'

        for document in (_ORCHESTRATE_DOC, _DATA_MODEL_DOC):
            text = document.read_text(encoding='utf-8')
            assert rule not in text.lower(), f'{document.name} restates the closed-epic rule'
            assert 'plan-orchestrator/SKILL.md' in text, f'{document.name} never links to the rule it dropped'
