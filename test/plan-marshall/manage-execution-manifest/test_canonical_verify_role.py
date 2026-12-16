#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Tests for canonical-verify role resolution in manage-execution-manifest.py.

The composer resolves a phase-5 candidate step ID of the parameterized
canonical-verify shape ``default:verify:{canonical}`` (or its bare
``verify:{canonical}`` form) to a matrix ``role:`` value purely in-code,
deriving the role from the trailing ``{canonical}`` segment via the
``_CANONICAL_TO_ROLE`` table. A single parameterized step backs every
canonical, and the canonical is the parameter that selects the role.

The parametrized canonical set is derived from the production table itself; a
separate assertion pins the expected role mapping so a table change is caught on
both sides. The negative cases (unknown canonical, external steps, the legacy
bare-name path) live in the sibling modules ``test_canonical_verify_inactive.py``
and ``test_manage_execution_manifest_compose.py`` (``TestRoleLoader``).
"""

import pytest

# Tier 2 direct imports, resolved by (bundle, skill, script).
from conftest import load_script_module

_mem = load_script_module(
    'plan-marshall', 'manage-execution-manifest', 'manage-execution-manifest.py', module_name='_mem_canonical_role'
)
_role_of = _mem._role_of

#: Expected production role mapping, asserted against the table in
#: ``test_expected_role_mappings_match_production_table``.
_EXPECTED_CANONICAL_ROLES = {
    'quality-gate': 'quality-gate',
    'verify': 'module-tests',
    'module-tests': 'module-tests',
    'coverage': 'coverage',
    'compile': 'compile',
    'test-compile': 'test-compile',
    'integration-tests': 'integration',
    'e2e': 'e2e',
}

#: Parametrized over every key the production table declares, so a newly added
#: canonical is exercised by these resolution tests automatically.
_CANONICALS = sorted(_mem._CANONICAL_TO_ROLE)
assert _CANONICALS, 'the production canonical→role table must declare at least one canonical'


class TestCanonicalVerifyRoleResolution:
    """``_role_of`` resolves ``default:verify:{canonical}`` via the canonical segment."""

    def test_expected_role_mappings_match_production_table(self):
        """The production table holds exactly the pinned role mapping."""
        assert _mem._CANONICAL_TO_ROLE == _EXPECTED_CANONICAL_ROLES

    @pytest.mark.parametrize('canonical', _CANONICALS)
    def test_prefixed_canonical_verify_resolves_role(self, canonical):
        """``default:verify:{canonical}`` derives the role the production table maps."""
        cache: dict[str, str | None] = {}
        assert _role_of(f'default:verify:{canonical}', cache) == _mem._CANONICAL_TO_ROLE[canonical]

    @pytest.mark.parametrize('canonical', _CANONICALS)
    def test_bare_canonical_verify_resolves_role(self, canonical):
        """The bare ``verify:{canonical}`` form resolves to the same role."""
        cache: dict[str, str | None] = {}
        assert _role_of(f'verify:{canonical}', cache) == _mem._CANONICAL_TO_ROLE[canonical]

    def test_prefixed_and_bare_forms_agree(self):
        """A given canonical resolves identically through both forms."""
        cache: dict[str, str | None] = {}
        for canonical in _CANONICALS:
            prefixed = _role_of(f'default:verify:{canonical}', cache)
            bare = _role_of(f'verify:{canonical}', cache)
            assert prefixed == bare

    def test_verify_and_module_tests_canonicals_share_module_tests_role(self):
        """Both ``verify`` and ``module-tests`` canonicals map to ``module-tests``."""
        cache: dict[str, str | None] = {}
        assert _role_of('default:verify:verify', cache) == 'module-tests'
        assert _role_of('default:verify:module-tests', cache) == 'module-tests'

    def test_canonical_verify_result_is_cached(self):
        """The per-compose cache short-circuits the second lookup for the same step."""
        cache: dict[str, str | None] = {}
        first = _role_of('default:verify:integration-tests', cache)
        assert first == 'integration'
        # Mutate the cache to a sentinel — the second call MUST observe the
        # cached value rather than re-deriving from the canonical segment.
        cache['default:verify:integration-tests'] = 'mutated-sentinel'
        second = _role_of('default:verify:integration-tests', cache)
        assert second == 'mutated-sentinel'
