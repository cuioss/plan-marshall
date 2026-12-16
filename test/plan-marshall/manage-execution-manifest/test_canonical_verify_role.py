#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Tests for canonical-verify role resolution in manage-execution-manifest.py.

The composer resolves a phase-5 candidate step ID of the parameterized
canonical-verify shape ``default:verify:{canonical}`` (or its bare
``verify:{canonical}`` form) to a matrix ``role:`` value purely in-code,
deriving the role from the trailing ``{canonical}`` segment via the
``_CANONICAL_TO_ROLE`` table. A single parameterized step backs every
canonical, and the canonical is the parameter that selects the role.

This module covers the HAPPY-PATH role-from-canonical resolution: every
``{canonical}`` entry in ``_CANONICAL_TO_ROLE`` maps to the expected role
through both the ``default:``-prefixed and bare forms. The negative cases
(unknown canonical, external steps, the legacy bare-name path) live in the
sibling modules ``test_canonical_verify_inactive.py`` and
``test_manage_execution_manifest_compose.py`` (``TestRoleLoader``).
"""

import pytest

# Tier 2 direct imports, resolved by (bundle, skill, script).
from conftest import load_script_module

_mem = load_script_module(
    'plan-marshall', 'manage-execution-manifest', 'manage-execution-manifest.py', module_name='_mem_canonical_role'
)
_role_of = _mem._role_of


# The canonical → role expectations the composer must honor. ``_CANONICAL_ROLE_CASES``
# is asserted against the production ``_CANONICAL_TO_ROLE`` keys below, so the
# parametrization cannot drift from the table: both ``verify`` and ``module-tests``
# map to the ``module-tests`` role (running the full module-test suite);
# ``quality-gate`` maps to ``quality-gate``; ``coverage`` to ``coverage``;
# ``compile`` / ``test-compile`` to their own roles; the whole-tree gates map to
# their own roles.
_CANONICAL_ROLE_CASES = [
    ('quality-gate', 'quality-gate'),
    ('verify', 'module-tests'),
    ('module-tests', 'module-tests'),
    ('coverage', 'coverage'),
    ('compile', 'compile'),
    ('test-compile', 'test-compile'),
    ('integration-tests', 'integration'),
    ('e2e', 'e2e'),
]


class TestCanonicalVerifyRoleResolution:
    """``_role_of`` resolves ``default:verify:{canonical}`` via the canonical segment."""

    @pytest.mark.parametrize('canonical,expected_role', _CANONICAL_ROLE_CASES)
    def test_prefixed_canonical_verify_resolves_role(self, canonical, expected_role):
        """``default:verify:{canonical}`` derives its role from the trailing segment."""
        cache: dict[str, str | None] = {}
        assert _role_of(f'default:verify:{canonical}', cache) == expected_role

    @pytest.mark.parametrize('canonical,expected_role', _CANONICAL_ROLE_CASES)
    def test_bare_canonical_verify_resolves_role(self, canonical, expected_role):
        """The bare ``verify:{canonical}`` form resolves to the same role."""
        cache: dict[str, str | None] = {}
        assert _role_of(f'verify:{canonical}', cache) == expected_role

    def test_prefixed_and_bare_forms_agree(self):
        """A given canonical resolves identically through both forms."""
        cache: dict[str, str | None] = {}
        for canonical, _expected in _CANONICAL_ROLE_CASES:
            prefixed = _role_of(f'default:verify:{canonical}', cache)
            bare = _role_of(f'verify:{canonical}', cache)
            assert prefixed == bare

    def test_verify_and_module_tests_canonicals_share_module_tests_role(self):
        """Both ``verify`` and ``module-tests`` canonicals map to ``module-tests``."""
        cache: dict[str, str | None] = {}
        assert _role_of('default:verify:verify', cache) == 'module-tests'
        assert _role_of('default:verify:module-tests', cache) == 'module-tests'

    def test_cases_cover_every_registered_canonical(self):
        """The parametrization covers every key of the production role table."""
        assert {canonical for canonical, _role in _CANONICAL_ROLE_CASES} == set(_mem._CANONICAL_TO_ROLE)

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
