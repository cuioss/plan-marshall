# SPDX-License-Identifier: FSL-1.1-ALv2
"""Criteria identity tokens normalise markdown emphasis and a double-hyphen dash.

PLAN-LB-215 D3: the identity token kept a trailing ``_`` or ``-`` and glued a
double-hyphen dash to the following word, so a criterion spelling
``_finalize-step-security-audit_`` or ``finalize-step-security-audit--before
push`` named no registered step and the posture cutoff dropped that step. The
token is normalised on both sides of the comparison; a token that is only
separators normalises to nothing and never matches, and a plain spelling is
unchanged.
"""

import pytest

from conftest import load_script_module

_criteria = load_script_module(
    'plan-marshall',
    'manage-execution-manifest',
    '_manifest_criteria.py',
    module_name='_criteria_identity_token',
)
_mem = load_script_module(
    'plan-marshall',
    'manage-execution-manifest',
    'manage-execution-manifest.py',
    module_name='_mem_criteria_identity_token',
)

_STEP = 'finalize-step-security-audit'


class TestIdentityTokenNormalisation:
    """Separator decoration around an identity is normalised before the match."""

    @pytest.mark.parametrize(
        'spelling',
        [
            '_step_',
            '__step__',
            'step_',
            'step__',
            'step--',
            'step-',
            '**step**',
            '`step`',
            'step:',
            'step.md',
            'step/sub',
        ],
    )
    def test_decorated_spelling_names_the_plain_identity(self, spelling):
        assert _criteria.criterion_naming_step(spelling, ('step',)) == 'step'
        assert 'step' in _criteria.identity_tokens(spelling)

    def test_markdown_underscore_emphasis_names_the_registered_step(self):
        assert _criteria.criterion_naming_step(f'__{_STEP}__ must run', (_STEP,)) == _STEP
        assert _criteria.criterion_naming_step(f'_{_STEP}_ must run', (_STEP,)) == _STEP

    def test_double_hyphen_dash_names_the_registered_step(self):
        assert _criteria.criterion_naming_step(f'{_STEP}--before push', (_STEP,)) == _STEP

    def test_double_hyphen_inside_a_word_is_not_a_single_hyphen(self):
        """Matched control: ``a--b`` is a dash boundary, never the identity ``a-b``."""
        assert _criteria.criterion_naming_step('a--b', ('a-b',)) is None
        assert 'a-b' not in _criteria.identity_tokens('a--b')
        assert _criteria.criterion_naming_step('a-b', ('a-b',)) == 'a-b'

    def test_identity_is_normalised_on_both_sides(self):
        """A registered identity carrying trailing separators normalises too."""
        assert _criteria.criterion_naming_step('step', ('step--',)) == 'step--'
        assert _criteria.criterion_naming_step('__step__', ('step_',)) == 'step_'

    def test_separator_only_identity_never_matches(self):
        assert _criteria.criterion_naming_step('___ ---', ('--', '_', '_-_')) is None
        assert _criteria.criterion_naming_step('step', ('__',)) is None
        assert _criteria.identity_tokens('___ ---') == frozenset()

    def test_plain_spelling_is_unchanged(self):
        assert _criteria.criterion_naming_step(f'run {_STEP} before push', (_STEP,)) == _STEP
        assert _criteria.identity_tokens(_STEP) == frozenset({_STEP})


class TestCriteriaImmuneStepSurvivesPostureCutoff:
    """The step a decorated criterion names survives the posture cutoff and is reported."""

    @pytest.mark.parametrize(
        'criterion',
        [
            f'__{_STEP}__ must run',
            f'_{_STEP}_ must run',
            f'{_STEP}--before push',
        ],
    )
    def test_named_step_survives_standard_posture(self, criterion):
        named = _mem._criteria_named_steps([_STEP], [criterion])
        assert named == {_STEP: criterion}

        kept, dropped, warnings = _mem._apply_lane_resolution([_STEP], 'standard', {}, named, 'readable')

        assert kept == [_STEP]
        assert dropped == []
        assert any(_STEP in warning for _, warning in warnings)

    def test_unnamed_control_is_dropped_by_the_cutoff(self):
        """Matched control: the same posture without a naming criterion drops the step."""
        kept, dropped, _warnings = _mem._apply_lane_resolution([_STEP], 'standard', {}, {}, 'readable')

        assert kept == []
        assert [record['step'] for record in dropped] == [_STEP]
