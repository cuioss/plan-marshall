# SPDX-License-Identifier: FSL-1.1-ALv2
"""Tests for marketplace_paths shared module.

Resolution follows a SINGLE uniform cwd/worktree-relative rule (ADR-002):
PLAN_BASE_DIR override → walk up from cwd to the nearest ``.plan/local``
ancestor. There is no ``git rev-parse --git-common-dir`` sideways resolution.
``find_marketplace_path`` resolves ``marketplace/bundles`` by walking up from
cwd. These tests pin both PLAN_BASE_DIR and cwd and never contend for the real
``.plan/`` under ``-n auto``.
"""

import json
import os
import re
import subprocess
from pathlib import Path

import marketplace_paths
import pytest
from marketplace_paths import (
    CLAUDE_DIR,
    MARKETPLACE_BUNDLES_PATH,
    PLAN_DIR_NAME,
    PLUGIN_CACHE_SUBPATH,
    _find_plan_root_from_cwd,
    find_marketplace_path,
    get_base_path,
    get_plugin_cache_path,
    get_temp_dir,
    home_root,
    main_anchored_store_owns_bundle,
    main_checkout_root,
    resolve_home,
    resolve_main_anchored_path,
    safe_relative_path,
)


class TestRetiredResolvers:
    """Regression guard for the resolvers removed from the shared module."""

    #: Symbols removed from the shared module that must never reappear on it.
    #: The first two were the sideways ``git rev-parse --git-common-dir``
    #: resolution path the uniform cwd rule (ADR-002) replaced; ``get_plan_dir``
    #: was a duplicate base resolver whose job now lives solely in
    #: ``tools-file-ops/file_ops.py``. Reintroducing any of them re-creates the
    #: duplication its removal closed.
    RETIRED_ATTRIBUTES = [
        'git_main_checkout_root',
        '_resolve_git_main_checkout_root',
        'get_plan_dir',
    ]

    @pytest.mark.parametrize('attribute', RETIRED_ATTRIBUTES, ids=RETIRED_ATTRIBUTES)
    def test_retired_resolver_is_not_a_module_attribute(self, attribute: str):
        assert not hasattr(marketplace_paths, attribute)


class TestFindPlanRootFromCwd:
    """The uniform cwd walk-up: nearest ancestor of cwd containing .plan/local."""

    def test_cwd_in_root_with_plan_local(self, tmp_path, monkeypatch):
        (tmp_path / '.plan' / 'local').mkdir(parents=True)
        monkeypatch.chdir(tmp_path)
        assert _find_plan_root_from_cwd() == tmp_path.resolve()

    def test_cwd_below_root_walks_up_to_nearest(self, tmp_path, monkeypatch):
        (tmp_path / '.plan' / 'local').mkdir(parents=True)
        deep = tmp_path / 'a' / 'b' / 'c'
        deep.mkdir(parents=True)
        monkeypatch.chdir(deep)
        assert _find_plan_root_from_cwd() == tmp_path.resolve()

    def test_cwd_pinned_in_worktree_resolves_worktree_resident(self, tmp_path, monkeypatch):
        # A moved-in worktree has its own .plan/local; cwd pinned inside it must
        # resolve to the worktree, not the main checkout above it.
        main = tmp_path / 'main'
        (main / '.plan' / 'local').mkdir(parents=True)
        worktree = main / '.plan' / 'local' / 'worktrees' / 'plan-x'
        (worktree / '.plan' / 'local').mkdir(parents=True)
        monkeypatch.chdir(worktree)
        assert _find_plan_root_from_cwd() == worktree.resolve()

    def test_cwd_in_unpopulated_worktree_falls_back_to_ancestor(self, tmp_path, monkeypatch):
        # A materialized-but-not-yet-populated worktree (no .plan/local) falls
        # back to the nearest ancestor that has one — the main checkout.
        main = tmp_path / 'main'
        (main / '.plan' / 'local').mkdir(parents=True)
        worktree = main / 'sub' / 'plan-x'
        worktree.mkdir(parents=True)
        monkeypatch.chdir(worktree)
        assert _find_plan_root_from_cwd() == main.resolve()

    def test_no_plan_local_ancestor_returns_none(self, outside_repo_dir, monkeypatch):
        # ``bare`` must be OUTSIDE the repo: pytest's tmp_path now roots under
        # the repo-local --basetemp, whose ancestry HAS a .plan/local, so the
        # walk-up would find one instead of returning None.
        bare = outside_repo_dir / 'bare'
        bare.mkdir()
        monkeypatch.chdir(bare)
        assert _find_plan_root_from_cwd() is None


class TestGetTempDir:
    def test_plan_base_dir_override_takes_precedence(self, monkeypatch):
        monkeypatch.setenv('PLAN_BASE_DIR', '/tmp/base-dir')
        result = get_temp_dir('my-tool')
        assert result == Path('/tmp/base-dir') / 'temp' / 'my-tool'

    def test_cwd_walk_up_anchors_temp(self, tmp_path, monkeypatch):
        monkeypatch.delenv('PLAN_BASE_DIR', raising=False)
        (tmp_path / '.plan' / 'local').mkdir(parents=True)
        monkeypatch.chdir(tmp_path)
        result = get_temp_dir('my-tool')
        assert result == tmp_path.resolve() / '.plan' / 'temp' / 'my-tool'


class TestSafeRelativePath:
    def test_relative_path_under_cwd(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        child = tmp_path / 'sub' / 'file.txt'
        assert safe_relative_path(child) == str(Path('sub') / 'file.txt')

    def test_absolute_path_outside_cwd(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        outside = Path('/some/other/path')
        assert safe_relative_path(outside) == '/some/other/path'


class TestFindMarketplacePath:
    @pytest.fixture()
    def no_pm_marketplace_root(self, monkeypatch):
        """Clear PM_MARKETPLACE_ROOT so resolution falls through to its next source."""
        monkeypatch.delenv('PM_MARKETPLACE_ROOT', raising=False)

    def test_cwd_based_discovery(self, tmp_path, monkeypatch, no_pm_marketplace_root):
        bundles = tmp_path / 'marketplace' / 'bundles'
        bundles.mkdir(parents=True)
        monkeypatch.chdir(tmp_path)
        result = find_marketplace_path()
        assert result == bundles

    def test_parent_cwd_discovery(self, tmp_path, monkeypatch, no_pm_marketplace_root):
        bundles = tmp_path / 'marketplace' / 'bundles'
        bundles.mkdir(parents=True)
        child = tmp_path / 'subdir'
        child.mkdir()
        monkeypatch.chdir(child)
        result = find_marketplace_path()
        assert result == bundles

    def test_not_found(self, outside_repo_dir, monkeypatch, no_pm_marketplace_root):
        # ``bare`` must be OUTSIDE the repo so the cwd walk-up finds no
        # marketplace/bundles ancestor. pytest's tmp_path now roots under the
        # repo-local --basetemp, which DOES have a marketplace/bundles ancestor.
        bare = outside_repo_dir / 'bare'
        bare.mkdir()
        monkeypatch.chdir(bare)
        result = find_marketplace_path()
        assert result is None


class TestFindMarketplacePathResolutionOrder:
    """Regression tests for the three-step resolution order in find_marketplace_path().

    Resolution priority (highest first):
        1. Explicit ``marketplace_root`` parameter
        2. ``PM_MARKETPLACE_ROOT`` environment variable
        3. cwd walk-up — nearest ancestor of cwd containing ``marketplace/bundles``

    Branches 1 and 2 are hard short-circuits (a missing candidate returns None
    without falling through). Branch 3 probes cwd-relatively under the uniform
    cwd rule (ADR-002).
    """

    @staticmethod
    def _make_bundles_root(base: Path, name: str) -> Path:
        """Create ``base/{name}/marketplace/bundles`` and return the anchor path.

        Returns the directory that should be passed as ``marketplace_root`` (i.e.
        the parent of ``marketplace/bundles``), not the bundles dir itself.
        """
        anchor = base / name
        (anchor / 'marketplace' / 'bundles').mkdir(parents=True)
        return anchor

    def test_explicit_param_wins_over_env_and_cwd(self, tmp_path, monkeypatch):
        """Branch 1 wins over branches 2, 3, and 4 when its candidate exists."""
        explicit_anchor = self._make_bundles_root(tmp_path, 'explicit')
        env_anchor = self._make_bundles_root(tmp_path, 'env')
        cwd_anchor = self._make_bundles_root(tmp_path, 'cwd')

        monkeypatch.setenv('PM_MARKETPLACE_ROOT', str(env_anchor))
        monkeypatch.chdir(cwd_anchor)

        result = find_marketplace_path(marketplace_root=explicit_anchor)
        assert result == explicit_anchor / 'marketplace' / 'bundles'

    def test_explicit_param_returns_none_without_falling_through(self, tmp_path, monkeypatch):
        """Branch 1 is a hard short-circuit: a missing candidate returns None
        even when env or cwd would otherwise resolve.
        """
        explicit_anchor = tmp_path / 'does-not-exist'
        env_anchor = self._make_bundles_root(tmp_path, 'env')
        cwd_anchor = self._make_bundles_root(tmp_path, 'cwd')

        monkeypatch.setenv('PM_MARKETPLACE_ROOT', str(env_anchor))
        monkeypatch.chdir(cwd_anchor)

        result = find_marketplace_path(marketplace_root=explicit_anchor)
        assert result is None

    def test_env_var_wins_over_cwd(self, tmp_path, monkeypatch):
        """Branch 2 wins when no explicit param is given, even if the cwd
        walk-up would also resolve.
        """
        env_anchor = self._make_bundles_root(tmp_path, 'env')
        cwd_anchor = self._make_bundles_root(tmp_path, 'cwd')

        monkeypatch.setenv('PM_MARKETPLACE_ROOT', str(env_anchor))
        monkeypatch.chdir(cwd_anchor)

        result = find_marketplace_path()
        assert result == env_anchor / 'marketplace' / 'bundles'

    def test_env_var_loses_to_explicit_param(self, tmp_path, monkeypatch):
        """Explicit param overrides PM_MARKETPLACE_ROOT — establishes the
        precedence direction even when both candidates exist.
        """
        explicit_anchor = self._make_bundles_root(tmp_path, 'explicit')
        env_anchor = self._make_bundles_root(tmp_path, 'env')

        monkeypatch.setenv('PM_MARKETPLACE_ROOT', str(env_anchor))
        monkeypatch.chdir(tmp_path)

        result = find_marketplace_path(marketplace_root=explicit_anchor)
        assert result == explicit_anchor / 'marketplace' / 'bundles'

    def test_env_var_returns_none_without_falling_through(self, tmp_path, monkeypatch):
        """Branch 2 is a hard short-circuit: a missing candidate returns None
        even when the cwd walk-up would otherwise resolve.
        """
        env_anchor = tmp_path / 'env-missing'
        cwd_anchor = self._make_bundles_root(tmp_path, 'cwd')

        monkeypatch.setenv('PM_MARKETPLACE_ROOT', str(env_anchor))
        monkeypatch.chdir(cwd_anchor)

        result = find_marketplace_path()
        assert result is None

    def test_cwd_walk_up_resolves_when_param_and_env_unset(self, tmp_path, monkeypatch):
        """Branch 3 resolves by walking up from cwd to the nearest ancestor
        containing ``marketplace/bundles`` when both branches 1 and 2 are unset.
        """
        anchor = tmp_path / 'synthetic-anchor'
        (anchor / 'marketplace' / 'bundles').mkdir(parents=True)
        deep = anchor / 'a' / 'b'
        deep.mkdir(parents=True)

        monkeypatch.delenv('PM_MARKETPLACE_ROOT', raising=False)
        monkeypatch.chdir(deep)

        result = find_marketplace_path()
        assert result == anchor / 'marketplace' / 'bundles'


@pytest.mark.usefixtures('_route_bundle_cache_to_patched_home')
class TestGetBasePathResolutionOrder:
    """Regression tests verifying that ``get_base_path`` forwards the
    ``marketplace_root`` override to ``find_marketplace_path`` for the
    marketplace-aware scopes (auto, marketplace, cache-first).
    """

    @staticmethod
    def _make_bundles_root(base: Path, name: str) -> Path:
        anchor = base / name
        (anchor / 'marketplace' / 'bundles').mkdir(parents=True)
        return anchor

    def test_auto_explicit_param_wins_over_env_and_cwd(self, tmp_path, monkeypatch):
        explicit_anchor = self._make_bundles_root(tmp_path, 'explicit')
        env_anchor = self._make_bundles_root(tmp_path, 'env')
        cwd_anchor = self._make_bundles_root(tmp_path, 'cwd')

        monkeypatch.setenv('PM_MARKETPLACE_ROOT', str(env_anchor))
        monkeypatch.chdir(cwd_anchor)

        result = get_base_path('auto', marketplace_root=explicit_anchor)
        assert result == explicit_anchor / 'marketplace' / 'bundles'

    def test_auto_env_var_wins_when_param_unset(self, tmp_path, monkeypatch):
        env_anchor = self._make_bundles_root(tmp_path, 'env')
        cwd_anchor = self._make_bundles_root(tmp_path, 'cwd')

        monkeypatch.setenv('PM_MARKETPLACE_ROOT', str(env_anchor))
        monkeypatch.chdir(cwd_anchor)

        result = get_base_path('auto')
        assert result == env_anchor / 'marketplace' / 'bundles'

    def test_marketplace_scope_honors_explicit_param(self, tmp_path, monkeypatch):
        explicit_anchor = self._make_bundles_root(tmp_path, 'explicit')
        # cwd has no bundles, env unset — only the explicit param resolves.
        bare = tmp_path / 'bare'
        bare.mkdir()
        monkeypatch.delenv('PM_MARKETPLACE_ROOT', raising=False)
        monkeypatch.chdir(bare)

        result = get_base_path('marketplace', marketplace_root=explicit_anchor)
        assert result == explicit_anchor / 'marketplace' / 'bundles'

    def test_cache_first_falls_through_to_marketplace_param(self, tmp_path, monkeypatch):
        """``cache-first`` uses the explicit param when no plugin cache exists."""
        explicit_anchor = self._make_bundles_root(tmp_path, 'explicit')
        # No plugin cache under tmp_path/.claude/plugins/cache/plan-marshall.
        monkeypatch.setattr(Path, 'home', lambda: tmp_path)
        monkeypatch.delenv('PM_MARKETPLACE_ROOT', raising=False)
        bare = tmp_path / 'bare'
        bare.mkdir()
        monkeypatch.chdir(bare)

        result = get_base_path('cache-first', marketplace_root=explicit_anchor)
        assert result == explicit_anchor / 'marketplace' / 'bundles'

    def test_auto_raises_when_explicit_param_anchor_missing(self, tmp_path, monkeypatch):
        """Explicit param short-circuits even in get_base_path: a missing
        candidate raises FileNotFoundError without falling through to env or cwd.
        """
        explicit_anchor = tmp_path / 'does-not-exist'
        # Both env and cwd would otherwise satisfy auto.
        env_anchor = self._make_bundles_root(tmp_path, 'env')
        cwd_anchor = self._make_bundles_root(tmp_path, 'cwd')
        monkeypatch.setenv('PM_MARKETPLACE_ROOT', str(env_anchor))
        monkeypatch.chdir(cwd_anchor)

        with pytest.raises(FileNotFoundError):
            get_base_path('auto', marketplace_root=explicit_anchor)


class TestMainAnchoredStoreOwnsBundle:
    """Regression guard for the bundle-name validation in
    ``main_anchored_store_owns_bundle``.

    An empty bundle string used to resolve to the bundles directory itself
    (which exists, incorrectly returning True), and pathlib silently discards
    the left-hand operand when the right-hand side is absolute or contains a
    separator — either of which could bypass the ownership guard. The guard now
    rejects an empty bundle or any bundle carrying a path separator BEFORE
    constructing the path, returning False regardless of any active override.
    """

    @pytest.fixture()
    def plan_base_dir_at_tmp(self, tmp_path, monkeypatch):
        """Point PLAN_BASE_DIR at an isolated tmp_path and return that root."""
        monkeypatch.setenv('PLAN_BASE_DIR', str(tmp_path))
        return tmp_path

    #: Bundle strings the validation guard must reject BEFORE constructing any
    #: path. The empty string used to resolve to the bundles directory itself
    #: (which exists, so it read as owned); the separator-bearing and absolute
    #: forms would make pathlib discard the main root; and ``.`` carries no
    #: separator yet still resolves to the bundles directory. The guard fires
    #: ahead of the PLAN_BASE_DIR short-circuit, so none of them can be reported
    #: as owned even under an active override.
    REJECTED_BUNDLES = ['', 'a/b', '/etc', 'a\\b', '.']

    REJECTED_BUNDLE_IDS = [
        'empty-string',
        'forward-slash',
        'absolute-path',
        'backslash',
        'current-directory',
    ]

    @pytest.mark.parametrize('bundle', REJECTED_BUNDLES, ids=REJECTED_BUNDLE_IDS)
    def test_rejected_bundle_returns_false_even_under_override(self, plan_base_dir_at_tmp, bundle: str):
        assert main_anchored_store_owns_bundle(bundle) is False

    def test_parent_dir_bundle_returns_false_in_production(self, tmp_path, monkeypatch):
        # '..' has no separator but {bundles}/.. resolves to marketplace/ (which
        # exists), so without the traversal-segment rejection the production
        # branch would incorrectly report it as owned. The guard must reject it
        # BEFORE the is_dir() check.
        monkeypatch.delenv('PLAN_BASE_DIR', raising=False)
        monkeypatch.setattr(marketplace_paths, '_override_is_set', lambda: False)
        monkeypatch.setattr(marketplace_paths, '_main_checkout_root', lambda: tmp_path)
        (tmp_path / MARKETPLACE_BUNDLES_PATH / 'plan-marshall').mkdir(parents=True)
        assert main_anchored_store_owns_bundle('..') is False

    def test_valid_simple_name_preserves_is_dir_behavior(self, tmp_path, monkeypatch):
        # In the production branch (no override), a valid simple name resolves to
        # {main_root}/marketplace/bundles/{bundle}.is_dir().
        monkeypatch.delenv('PLAN_BASE_DIR', raising=False)
        monkeypatch.setattr(marketplace_paths, '_override_is_set', lambda: False)
        monkeypatch.setattr(marketplace_paths, '_main_checkout_root', lambda: tmp_path)
        (tmp_path / MARKETPLACE_BUNDLES_PATH / 'plan-marshall').mkdir(parents=True)

        assert main_anchored_store_owns_bundle('plan-marshall') is True
        assert main_anchored_store_owns_bundle('not-a-bundle') is False


@pytest.mark.usefixtures('_route_bundle_cache_to_patched_home')
class TestGetPluginCachePath:
    def test_cache_exists(self, tmp_path, monkeypatch):
        cache = tmp_path / CLAUDE_DIR / PLUGIN_CACHE_SUBPATH
        cache.mkdir(parents=True)
        monkeypatch.setattr(Path, 'home', lambda: tmp_path)
        result = get_plugin_cache_path()
        assert result == cache

    def test_cache_not_exists(self, tmp_path, monkeypatch):
        monkeypatch.setattr(Path, 'home', lambda: tmp_path)
        result = get_plugin_cache_path()
        assert result is None


@pytest.fixture
def _route_bundle_cache_to_patched_home(monkeypatch):
    """Route the deployed-bundle cache resolver at the patched ``Path.home()``.

    ``get_plugin_cache_path`` now resolves through the memoised platform-runtime
    ``layout bundle-cache-root`` op. Cache-resolution tests pin ``Path.home()``
    to a tmp dir; clear the per-process memo and compute the cache root from the
    (patched) home at call time so cache resolution is deterministic and
    order-independent under xdist.
    """
    monkeypatch.setattr(marketplace_paths, '_BUNDLE_CACHE_ROOTS_CACHE', None)
    monkeypatch.setattr(
        marketplace_paths,
        'get_bundle_cache_roots',
        lambda: (str(Path.home() / CLAUDE_DIR / PLUGIN_CACHE_SUBPATH),),
    )


@pytest.mark.usefixtures('_route_bundle_cache_to_patched_home')
class TestGetBasePath:
    @pytest.fixture()
    def in_tmp_cwd(self, tmp_path, monkeypatch):
        """Run with the process working directory inside an isolated tmp_path."""
        monkeypatch.chdir(tmp_path)

    @pytest.fixture()
    def no_pm_marketplace_root(self, monkeypatch):
        """Clear PM_MARKETPLACE_ROOT so resolution falls through to its next source."""
        monkeypatch.delenv('PM_MARKETPLACE_ROOT', raising=False)

    @pytest.fixture()
    def home_at_tmp(self, tmp_path, monkeypatch):
        """Resolve Path.home() to an isolated tmp_path."""
        monkeypatch.setattr(Path, 'home', lambda: tmp_path)

    def test_auto_prefers_marketplace(self, tmp_path, no_pm_marketplace_root, in_tmp_cwd):
        bundles = tmp_path / 'marketplace' / 'bundles'
        bundles.mkdir(parents=True)
        result = get_base_path('auto')
        assert result == bundles

    def test_auto_falls_back_to_cache_without_marketplace(
        self, tmp_path, outside_repo_dir, monkeypatch, home_at_tmp, no_pm_marketplace_root
    ):
        """auto scope falls back to the plugin cache when no marketplace resolves.

        With no explicit anchor and no ``marketplace/bundles`` discoverable by the
        cwd walk-up, ``auto`` resolves to the plugin cache rather than raising.
        This is the auto-scope cache-fallback fix.
        """
        # ``bare`` (cwd) must be OUTSIDE the repo so the cwd walk-up finds no
        # marketplace/bundles ancestor and the cache fallback fires. pytest's
        # tmp_path now roots under the repo-local --basetemp, which HAS a
        # marketplace ancestor. The cache + patched home stay under tmp_path.
        bare = outside_repo_dir / 'bare'
        bare.mkdir()
        monkeypatch.chdir(bare)
        cache = tmp_path / CLAUDE_DIR / PLUGIN_CACHE_SUBPATH
        cache.mkdir(parents=True)
        result = get_base_path('auto')
        assert result == cache

    def test_auto_explicit_param_raises_without_cache_fallback(
        self, tmp_path, monkeypatch, home_at_tmp, no_pm_marketplace_root
    ):
        """An explicit anchor that does not resolve raises WITHOUT cache fallback.

        The explicit-anchor contract is preserved: passing ``marketplace_root``
        (or setting ``PM_MARKETPLACE_ROOT``) short-circuits on the marketplace and
        never falls back to the plugin cache, even when one exists.
        """
        explicit_anchor = tmp_path / 'does-not-exist'
        bare = tmp_path / 'bare'
        bare.mkdir()
        monkeypatch.chdir(bare)
        cache = tmp_path / CLAUDE_DIR / PLUGIN_CACHE_SUBPATH
        cache.mkdir(parents=True)
        with pytest.raises(FileNotFoundError):
            get_base_path('auto', marketplace_root=explicit_anchor)

    def test_auto_prefers_marketplace_over_cache(self, tmp_path, home_at_tmp, no_pm_marketplace_root, in_tmp_cwd):
        """When both marketplace and cache resolve, auto returns the marketplace.

        The cache fallback only fires when the marketplace cannot be found; a
        discoverable marketplace always wins over a present plugin cache.
        """
        bundles = tmp_path / 'marketplace' / 'bundles'
        bundles.mkdir(parents=True)
        cache = tmp_path / CLAUDE_DIR / PLUGIN_CACHE_SUBPATH
        cache.mkdir(parents=True)
        result = get_base_path('auto')
        assert result == bundles

    def test_auto_raises_when_nothing_found(self, outside_repo_dir, monkeypatch, home_at_tmp, no_pm_marketplace_root):
        # ``bare`` (cwd) must be OUTSIDE the repo so the walk-up finds no
        # marketplace; with no cache under the patched home either, auto raises.
        # pytest's tmp_path now roots under the repo-local --basetemp, which HAS
        # a marketplace ancestor and would otherwise resolve without raising.
        bare = outside_repo_dir / 'bare'
        bare.mkdir()
        monkeypatch.chdir(bare)
        with pytest.raises(FileNotFoundError):
            get_base_path('auto')

    def test_cache_first_prefers_cache(self, tmp_path, home_at_tmp, no_pm_marketplace_root, in_tmp_cwd):
        bundles = tmp_path / 'marketplace' / 'bundles'
        bundles.mkdir(parents=True)
        cache = tmp_path / CLAUDE_DIR / PLUGIN_CACHE_SUBPATH
        cache.mkdir(parents=True)
        result = get_base_path('cache-first')
        assert result == cache

    def test_marketplace_scope(self, tmp_path, no_pm_marketplace_root, in_tmp_cwd):
        bundles = tmp_path / 'marketplace' / 'bundles'
        bundles.mkdir(parents=True)
        result = get_base_path('marketplace')
        assert result == bundles

    def test_plugin_cache_scope(self, tmp_path, home_at_tmp):
        cache = tmp_path / CLAUDE_DIR / PLUGIN_CACHE_SUBPATH
        cache.mkdir(parents=True)
        result = get_base_path('plugin-cache')
        assert result == cache

    def test_global_scope(self, tmp_path, home_at_tmp):
        result = get_base_path('global')
        assert result == tmp_path / CLAUDE_DIR

    def test_project_scope(self, tmp_path, in_tmp_cwd):
        result = get_base_path('project')
        assert result == tmp_path / CLAUDE_DIR

    def test_invalid_scope_raises(self):
        with pytest.raises(ValueError, match='Invalid scope'):
            get_base_path('bogus')


class TestGetBasePathGlobalProjectRuntimeRouted:
    """The global/project scopes route through the runtime's permission-settings base.

    D1: ``get_base_path('global')`` / ``get_base_path('project')`` resolve the
    settings BASE directory through the platform-runtime ``permission-settings``
    op instead of constructing ``~/.claude`` / ``./.claude`` segment-wise. Where
    the runtime is unreachable or honestly declines, the Claude-default anchor
    is the fallback — never a constructed answer that pretends a target's
    settings exist.

    The stubs below accept the second ``target`` argument the scopes forward:
    a caller that has already resolved its target passes it so the settings base
    is resolved for THAT target, and the stub that ignored the argument would
    have made this suite pass on a signature that dropped it.
    """

    def test_global_scope_returns_runtime_settings_base(self, tmp_path, monkeypatch):
        """A non-default global settings base supplied by the runtime wins."""
        runtime_base = tmp_path / 'non-default' / 'global-settings'
        monkeypatch.setattr(marketplace_paths, '_invoke_settings_op', lambda scope, target=None: runtime_base)
        assert get_base_path('global') == runtime_base

    def test_project_scope_returns_runtime_settings_base(self, tmp_path, monkeypatch):
        """A non-default project settings base supplied by the runtime wins."""
        runtime_base = tmp_path / 'non-default' / 'project-settings'
        monkeypatch.setattr(marketplace_paths, '_invoke_settings_op', lambda scope, target=None: runtime_base)
        assert get_base_path('project') == runtime_base

    def test_resolved_target_is_forwarded_to_the_settings_op(self, tmp_path, monkeypatch):
        """The caller's resolved target reaches the settings op rather than the ambient one.

        A scope that resolved the ambient target regardless of the ``target``
        argument would still satisfy the two rows above, because their stubs
        ignore the argument. This row is what makes the forwarding observable.
        """
        seen: list[str | None] = []

        def _record(scope, target=None):
            seen.append(target)
            return tmp_path

        monkeypatch.setattr(marketplace_paths, '_invoke_settings_op', _record)

        get_base_path('global', target='opencode')
        get_base_path('project', target='antigravity')

        assert seen == ['opencode', 'antigravity']

    def test_global_scope_falls_back_when_runtime_unresolvable(self, tmp_path, monkeypatch):
        """``global`` falls back to the Claude-default anchor without a runtime."""
        monkeypatch.setattr(marketplace_paths, '_invoke_settings_op', lambda scope, target=None: None)
        monkeypatch.setattr(Path, 'home', lambda: tmp_path)
        assert get_base_path('global') == tmp_path / CLAUDE_DIR

    def test_project_scope_falls_back_when_runtime_unresolvable(self, tmp_path, monkeypatch):
        """``project`` falls back to the Claude-default anchor without a runtime."""
        monkeypatch.setattr(marketplace_paths, '_invoke_settings_op', lambda scope, target=None: None)
        monkeypatch.chdir(tmp_path)
        assert get_base_path('project') == tmp_path / CLAUDE_DIR


class TestEnvAnchorIsLastResort:
    """``PM_MARKETPLACE_ROOT`` is demoted below a declared target.

    The env var promotes itself above the deployed-bundle cache for the
    marketplace-aware scopes only while nothing else has declared the context.
    Each row below therefore pins ONE of the three states: an explicit
    ``marketplace_root`` always wins, a caller that resolved no target but whose
    machine HAS one gets the cache (the env var is demoted), and an unmanaged checkout with no
    declared target keeps the anchor promotion it has always had.
    """

    @pytest.fixture(autouse=True)
    def isolated_context(self, monkeypatch, outside_repo_dir):
        """Pin the cache root and the env tier so the anchor is the only variable.

        Without this the two things the row is NOT about decide the outcome: the
        real ``~/.claude``/``~/.config`` cache roots, and a platform env signal
        the developer's shell may carry (this suite is run on a Claude machine
        and an OpenCode one). Both are pinned so a row can only move when the
        anchor rule moves.
        """
        for name in ('ANTIGRAVITY_AGENT', 'OPENCODE', 'OPENCODE_PID', 'CLAUDE_CODE_SESSION_ID'):
            monkeypatch.delenv(name, raising=False)
        bare = outside_repo_dir / 'bare'
        bare.mkdir(exist_ok=True)
        monkeypatch.chdir(bare)
        cache = bare / 'fake-cache'
        cache.mkdir()
        monkeypatch.setattr(marketplace_paths, '_first_existing_bundle_cache_root', lambda target=None: cache)
        return bare, cache

    def test_explicit_param_outranks_the_env_anchor(self, isolated_context, monkeypatch):
        """The parameter is always the anchor, env var or not."""
        bare, _cache = isolated_context
        bundles = bare / 'marketplace' / 'bundles'
        bundles.mkdir(parents=True)
        monkeypatch.setenv('PM_MARKETPLACE_ROOT', str(bare / 'does-not-exist'))

        assert get_base_path('auto', marketplace_root=bare) == bundles

    def test_env_anchor_is_demoted_when_the_caller_named_a_target(self, isolated_context, monkeypatch):
        """A named target demotes the env anchor for a ``get_base_path`` call that passes no anchor.

        This row measures the ``get_base_path`` leg only. The verb leg — where
        ``target_context.resolve_context`` must not fold the env value into an
        explicit anchor — is pinned in ``test_target_context.py``
        (``test_a_declared_target_does_not_fold_in_the_env_anchor``).

        The env var points at a bundles-less directory and a cache is present, so
        anchor-promotion would RAISE (the explicit-anchor contract skips the
        cache fallback) while demotion resolves through the cache. The raised
        case is what makes this row discriminate: with promotion intact the call
        raises, and with demotion intact it returns the cache.
        """
        bare, cache = isolated_context
        monkeypatch.setenv('PM_MARKETPLACE_ROOT', str(bare))

        assert get_base_path('cache-first', target='claude') == cache

    def test_env_anchor_is_demoted_when_a_local_harness_target_is_declared(self, isolated_context, monkeypatch):
        """A machine-local harness target demotes the env anchor too.

        The second demotion trigger, pinned separately from the explicit
        ``--target`` row: a project that has DECLARED its target must not have
        that declaration silently re-anchored by an inherited env var.
        """
        bare, cache = isolated_context
        harness_dir = bare / '.plan' / 'local' / 'harness'
        harness_dir.mkdir(parents=True)
        (harness_dir / 'opencode.json').write_text(
            json.dumps({'schema_version': 1, 'harness': 'opencode'}), encoding='utf-8'
        )
        monkeypatch.setenv('PM_MARKETPLACE_ROOT', str(bare))

        assert get_base_path('cache-first') == cache

    def test_env_anchor_still_promotes_on_an_unmanaged_checkout(self, isolated_context, monkeypatch):
        """With no target declared anywhere, the env anchor keeps its last-resort role.

        This is the row that keeps the demotion from being a regression: a
        developer who exported ``PM_MARKETPLACE_ROOT`` on a machine with no
        ``runtime.target`` and no platform env signal must still have the verb
        resolve through it, which is the only situation the env var exists for.
        """
        bare, _cache = isolated_context
        bundles = bare / 'marketplace' / 'bundles'
        bundles.mkdir(parents=True)
        monkeypatch.setenv('PM_MARKETPLACE_ROOT', str(bare))

        # ``target=None`` means the caller resolved none, and with the env tier
        # cleared the cascade falls through to its fallback tier — so the env
        # anchor is the last remaining signal and still promotes.
        assert get_base_path('cache-first', target=None) == bundles


def _init_repo(repo: Path) -> None:
    """Initialise a fixture git repo so ``git worktree add`` runs end-to-end.

    Tracks a placeholder file and gitignores ``.plan/local`` so the worktree
    add materialises a clean tree. Mirrors the helper shape in
    ``test_git_workflow_worktree.py`` / ``test_git_merge_lock.py``.
    """
    subprocess.run(['git', 'init', '-q', '-b', 'main', str(repo)], check=True)
    subprocess.run(['git', '-C', str(repo), 'config', 'user.email', 't@t.test'], check=True)
    subprocess.run(['git', '-C', str(repo), 'config', 'user.name', 'Test'], check=True)
    (repo / 'README.md').write_text('x\n')
    (repo / '.gitignore').write_text('.plan/local\n.plan/local/worktrees/\n')
    subprocess.run(['git', '-C', str(repo), 'add', '.'], check=True)
    subprocess.run(['git', '-C', str(repo), 'commit', '-q', '-m', 'init'], check=True)


class TestResolveMainAnchoredPath:
    """The single sanctioned main-anchored exception resolver (ADR-002).

    Mirrors ``test_git_merge_lock.py``'s main-anchoring tests: override-first,
    worktree-cwd-resolves-to-main (real ``git worktree add``), and not-a-repo
    raises. The override-first branch keeps every PLAN_BASE_DIR-based consumer
    test green; the production branch resolves via the git common dir.
    """

    @pytest.fixture()
    def no_plan_base_dir(self, monkeypatch):
        """Clear PLAN_BASE_DIR so resolution falls through to its next source."""
        monkeypatch.delenv('PLAN_BASE_DIR', raising=False)

    def test_resolve_main_anchored_path_honours_plan_base_dir_override(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # PLAN_BASE_DIR is set to a main-checkout stand-in; cwd is pinned into an
        # unrelated worktree-like dir so the override is proven to win over cwd.
        main_base = tmp_path / 'main' / '.plan' / 'local'
        main_base.mkdir(parents=True)
        monkeypatch.setenv('PLAN_BASE_DIR', str(main_base))
        worktree = tmp_path / 'worktrees' / 'some-plan'
        (worktree / '.plan' / 'local').mkdir(parents=True)
        monkeypatch.chdir(worktree)

        resolved = resolve_main_anchored_path('merge.lock')

        assert resolved == main_base / 'merge.lock'
        assert resolved != worktree / '.plan' / 'local' / 'merge.lock'

    def test_resolve_main_anchored_path_resolves_build_queue_fourth_corpus(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # The build queue is the FOURTH ADR-002 bounded-exception corpus
        # (merge.lock, run-configuration.json, lessons-learned, build-queue.json).
        # It must resolve main-anchored through the single sanctioned utility,
        # regardless of caller cwd — same contract as merge.lock.
        main_base = tmp_path / 'main' / '.plan' / 'local'
        main_base.mkdir(parents=True)
        monkeypatch.setenv('PLAN_BASE_DIR', str(main_base))
        worktree = tmp_path / 'worktrees' / 'some-plan'
        (worktree / '.plan' / 'local').mkdir(parents=True)
        monkeypatch.chdir(worktree)

        resolved = resolve_main_anchored_path('build-queue.json')

        assert resolved == main_base / 'build-queue.json'
        assert resolved != worktree / '.plan' / 'local' / 'build-queue.json'

    def test_resolve_main_anchored_path_resolves_to_main_from_worktree_cwd(
        self, tmp_path, monkeypatch, no_plan_base_dir
    ) -> None:
        # A REAL git repo with a REAL linked worktree; no override set, so the
        # production git-common-dir branch is exercised with cwd pinned into the
        # worktree.
        import file_ops

        monkeypatch.setattr(file_ops, '_BASE_DIR_OVERRIDE', None)
        main_repo = tmp_path / 'main'
        main_repo.mkdir()
        _init_repo(main_repo)
        worktree = tmp_path / 'wt'
        subprocess.run(
            ['git', '-C', str(main_repo), 'worktree', 'add', '-q', '-b', 'feat', str(worktree)],
            check=True,
        )
        monkeypatch.chdir(worktree)

        resolved = resolve_main_anchored_path('merge.lock')

        # The path must anchor under MAIN's .plan/local, not the worktree's.
        expected = main_repo.resolve() / PLAN_DIR_NAME / 'local' / 'merge.lock'
        assert resolved.resolve() == expected
        assert resolved.resolve() != (worktree.resolve() / PLAN_DIR_NAME / 'local' / 'merge.lock')

    def test_resolve_main_anchored_path_resolves_from_main_checkout_cwd(
        self, tmp_path, monkeypatch, no_plan_base_dir
    ) -> None:
        # A REAL git repo, no override, cwd pinned at the main checkout itself
        # (not a linked worktree) — the production branch must anchor at the same
        # main root.
        import file_ops

        monkeypatch.setattr(file_ops, '_BASE_DIR_OVERRIDE', None)
        main_repo = tmp_path / 'main'
        main_repo.mkdir()
        _init_repo(main_repo)
        monkeypatch.chdir(main_repo)

        resolved = resolve_main_anchored_path('run-configuration.json')

        expected = main_repo.resolve() / PLAN_DIR_NAME / 'local' / 'run-configuration.json'
        assert resolved.resolve() == expected

    def test_resolve_main_anchored_path_lazy_file_ops_import_no_cycle(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # Force the override branch so the in-function ``import file_ops``
        # executes; a circular import would surface as an ImportError the moment
        # resolve_main_anchored_path runs. The function returning a path proves
        # the lazy import resolved cleanly.
        main_base = tmp_path / 'main' / '.plan' / 'local'
        main_base.mkdir(parents=True)
        monkeypatch.setenv('PLAN_BASE_DIR', str(main_base))

        resolved = resolve_main_anchored_path('lessons-learned')

        assert resolved == main_base / 'lessons-learned'
        # marketplace_paths must carry NO module-top file_ops import — the import
        # stays in-function to avoid the import cycle.
        import inspect

        src = inspect.getsource(marketplace_paths)
        module_top = src.split('def ', 1)[0]
        assert 'import file_ops' not in module_top

    def test_resolve_main_anchored_path_raises_when_not_a_repo(
        self, outside_repo_dir, monkeypatch, no_plan_base_dir
    ) -> None:
        # Outside any git repo, no override — the production branch must raise
        # RuntimeError (identical contract to merge_lock). ``bare`` must be
        # OUTSIDE the repo: pytest's tmp_path now roots under the repo-local
        # --basetemp, where the git resolution succeeds instead of raising.
        import file_ops

        monkeypatch.setattr(file_ops, '_BASE_DIR_OVERRIDE', None)
        bare = outside_repo_dir / 'bare'
        bare.mkdir()
        monkeypatch.chdir(bare)

        with pytest.raises(RuntimeError):
            resolve_main_anchored_path('merge.lock')


class TestHomeRoot:
    """The machine-global home-root tier — a single host-wide directory shared
    across every checkout, distinct from the per-repo main-anchored exception.
    """

    @pytest.fixture()
    def home_at_tmp(self, tmp_path, monkeypatch):
        """Resolve Path.home() to an isolated tmp_path."""
        monkeypatch.setattr(Path, 'home', lambda: tmp_path)

    def test_defaults_to_plan_marshall_under_home(self, tmp_path, monkeypatch, home_at_tmp) -> None:
        # No PLAN_MARSHALL_HOME override → ~/.plan-marshall.
        monkeypatch.delenv('PLAN_MARSHALL_HOME', raising=False)

        assert home_root() == tmp_path / '.plan-marshall'

    def test_plan_marshall_home_env_override_wins(self, tmp_path, monkeypatch, home_at_tmp) -> None:
        # PLAN_MARSHALL_HOME takes precedence over the ~/.plan-marshall default.
        custom = tmp_path / 'custom-home'
        monkeypatch.setenv('PLAN_MARSHALL_HOME', str(custom))

        assert home_root() == custom

    def test_independent_of_cwd_and_not_main_anchored(self, tmp_path, monkeypatch, home_at_tmp) -> None:
        # home_root() resolves to the host-wide directory regardless of cwd — it
        # does NOT walk up to a .plan/local ancestor and is NOT main-anchored.
        monkeypatch.delenv('PLAN_MARSHALL_HOME', raising=False)
        worktree = tmp_path / 'wt'
        (worktree / '.plan' / 'local').mkdir(parents=True)
        monkeypatch.chdir(worktree)

        resolved = home_root()

        assert resolved == tmp_path / '.plan-marshall'
        # Not anchored under any checkout's .plan/local (cwd-independent).
        assert resolved != worktree / '.plan' / 'local' / '.plan-marshall'


class TestResolveHome:
    """The shared home-directory resolver — falls back for restricted envs where
    ``Path.home()`` raises (minimal containers, CI without ``HOME`` set).
    """

    def test_returns_path_home_when_resolvable(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        # The happy path: Path.home() resolves normally → returned verbatim.
        monkeypatch.setattr(Path, 'home', lambda: tmp_path)

        assert resolve_home() == tmp_path

    def test_falls_back_to_home_env_when_path_home_raises(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # Path.home() raises RuntimeError (restricted env) → fall back to $HOME.
        def _raise() -> Path:
            raise RuntimeError('home directory undeterminable')

        monkeypatch.setattr(Path, 'home', _raise)
        fallback = tmp_path / 'env-home'
        monkeypatch.setenv('HOME', str(fallback))

        assert resolve_home() == fallback

    def test_falls_back_to_unshared_path_when_path_home_raises_and_no_home_env(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # Path.home() raises AND $HOME is unset → a path nobody can plant files in.
        def _raise() -> Path:
            raise RuntimeError('home directory undeterminable')

        monkeypatch.setattr(Path, 'home', _raise)
        monkeypatch.delenv('HOME', raising=False)

        assert resolve_home() == Path('/nonexistent')


class TestEnsureHomeRoot:
    """First-touch creation of the home root must be 0o700, never umask-default."""

    def test_creates_home_root_with_0700(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        custom = tmp_path / 'ensure-home'
        monkeypatch.setenv('PLAN_MARSHALL_HOME', str(custom))

        created = marketplace_paths.ensure_home_root()

        assert created == custom
        assert custom.is_dir()
        assert (custom.stat().st_mode & 0o777) == 0o700

    def test_repairs_wider_mode_on_existing_root(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        custom = tmp_path / 'wide-home'
        custom.mkdir(mode=0o755)
        os.chmod(custom, 0o755)
        monkeypatch.setenv('PLAN_MARSHALL_HOME', str(custom))

        marketplace_paths.ensure_home_root()

        assert (custom.stat().st_mode & 0o777) == 0o700

    def test_idempotent_on_correct_mode(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        custom = tmp_path / 'ok-home'
        monkeypatch.setenv('PLAN_MARSHALL_HOME', str(custom))
        marketplace_paths.ensure_home_root()

        again = marketplace_paths.ensure_home_root()

        assert again == custom
        assert (custom.stat().st_mode & 0o777) == 0o700


class TestMainCheckoutRoot:
    """The public thin wrapper over the private ``_main_checkout_root``."""

    def test_delegates_to_private_resolver(self, monkeypatch: pytest.MonkeyPatch) -> None:
        sentinel = Path('/sentinel/main-checkout')
        monkeypatch.setattr(marketplace_paths, '_main_checkout_root', lambda: sentinel)

        assert main_checkout_root() == sentinel

    def test_returns_same_root_as_private_resolver_in_real_repo(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # A REAL git repo with a REAL linked worktree; the public wrapper must
        # return the identical root the private resolver computes.
        monkeypatch.delenv('PLAN_BASE_DIR', raising=False)
        main_repo = tmp_path / 'main'
        main_repo.mkdir()
        _init_repo(main_repo)
        worktree = tmp_path / 'wt'
        subprocess.run(
            ['git', '-C', str(main_repo), 'worktree', 'add', '-q', '-b', 'feat', str(worktree)],
            check=True,
        )
        monkeypatch.chdir(worktree)

        assert main_checkout_root().resolve() == marketplace_paths._main_checkout_root().resolve()
        assert main_checkout_root().resolve() == main_repo.resolve()


# =============================================================================
# _detect_target_from_env / _read_runtime_target — env-var detection (tier 1)
# =============================================================================


class TestDetectTargetFromEnv:
    """Tests for the env-var-based runtime-target detection tier."""

    def test_antigravity_agent_env(self, monkeypatch):
        """_detect_target_from_env returns 'antigravity' when ANTIGRAVITY_AGENT is set."""
        monkeypatch.setenv('ANTIGRAVITY_AGENT', '1')
        monkeypatch.delenv('CLAUDE_CODE_SESSION_ID', raising=False)
        assert marketplace_paths._detect_target_from_env() == 'antigravity'

    def test_claude_session_env(self, monkeypatch):
        """_detect_target_from_env returns 'claude' when CLAUDE_CODE_SESSION_ID is set."""
        monkeypatch.delenv('ANTIGRAVITY_AGENT', raising=False)
        monkeypatch.delenv('OPENCODE', raising=False)
        monkeypatch.delenv('OPENCODE_PID', raising=False)
        monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'test-session')
        assert marketplace_paths._detect_target_from_env() == 'claude'

    def test_no_env_signal(self, monkeypatch):
        """_detect_target_from_env returns None when no platform env var is set."""
        monkeypatch.delenv('ANTIGRAVITY_AGENT', raising=False)
        monkeypatch.delenv('CLAUDE_CODE_SESSION_ID', raising=False)
        monkeypatch.delenv('OPENCODE', raising=False)
        monkeypatch.delenv('OPENCODE_PID', raising=False)
        assert marketplace_paths._detect_target_from_env() is None

    def test_opencode_env(self, monkeypatch):
        """_detect_target_from_env returns 'opencode' when OPENCODE is set."""
        monkeypatch.delenv('ANTIGRAVITY_AGENT', raising=False)
        monkeypatch.delenv('CLAUDE_CODE_SESSION_ID', raising=False)
        monkeypatch.delenv('OPENCODE_PID', raising=False)
        monkeypatch.setenv('OPENCODE', '1')
        assert marketplace_paths._detect_target_from_env() == 'opencode'

    def test_opencode_pid_env(self, monkeypatch):
        """OPENCODE_PID is not a signal OpenCode 2 sets, so it names no target."""
        monkeypatch.delenv('ANTIGRAVITY_AGENT', raising=False)
        monkeypatch.delenv('CLAUDE_CODE_SESSION_ID', raising=False)
        monkeypatch.delenv('OPENCODE', raising=False)
        monkeypatch.setenv('OPENCODE_PID', '12345')
        assert marketplace_paths._detect_target_from_env() is None

    def test_antigravity_precedence_over_opencode(self, monkeypatch):
        """ANTIGRAVITY_AGENT wins over OPENCODE signals."""
        monkeypatch.setenv('ANTIGRAVITY_AGENT', '1')
        monkeypatch.setenv('OPENCODE', '1')
        monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'test-session')
        assert marketplace_paths._detect_target_from_env() == 'antigravity'

    def test_opencode_precedence_over_claude(self, monkeypatch):
        """OPENCODE wins over CLAUDE_CODE_SESSION_ID."""
        monkeypatch.delenv('ANTIGRAVITY_AGENT', raising=False)
        monkeypatch.setenv('OPENCODE', '1')
        monkeypatch.setenv('CLAUDE_CODE_SESSION_ID', 'test-session')
        assert marketplace_paths._detect_target_from_env() == 'opencode'

    def test_read_runtime_target_detects_opencode_from_env(self, tmp_path, monkeypatch):
        """_read_runtime_target returns 'opencode' when OPENCODE is set without config."""
        monkeypatch.delenv('ANTIGRAVITY_AGENT', raising=False)
        monkeypatch.delenv('CLAUDE_CODE_SESSION_ID', raising=False)
        monkeypatch.delenv('OPENCODE_PID', raising=False)
        monkeypatch.setenv('OPENCODE', '1')
        monkeypatch.chdir(tmp_path)
        assert marketplace_paths._read_runtime_target() == 'opencode'

    def test_env_takes_precedence_over_marshal_json(self, tmp_path, monkeypatch):
        """Env-var tier (tier 1) wins over marshal.json config (tier 2)."""
        plan_dir = tmp_path / PLAN_DIR_NAME
        plan_dir.mkdir()
        (plan_dir / 'marshal.json').write_text('{"runtime": {"target": "opencode"}}')
        monkeypatch.chdir(tmp_path)
        monkeypatch.setenv('ANTIGRAVITY_AGENT', '1')
        monkeypatch.delenv('CLAUDE_CODE_SESSION_ID', raising=False)
        assert marketplace_paths._read_runtime_target() == 'antigravity'


# =============================================================================
# The bounded main-anchored corpus set — stated in TWO docstrings
# =============================================================================


class TestMainAnchoredCorpusEnumeration:
    """The bounded main-RESIDENT corpus set, derived from the docstrings themselves.

    ``marketplace_paths`` states the bounded set TWICE — once in the module
    docstring and once in ``resolve_main_anchored_path``'s. Two enumerations
    that can drift independently are the defect this class exists to catch, so
    the set is DERIVED by parsing it out of the prose, and the two derivations
    are compared against each other. Deriving is what makes a future
    re-addition of ``orchestrator`` fail: a hard-coded count alone would pass
    against any five names.

    The derived set is ADDITIONALLY pinned against a transcribed expected set
    (:data:`EXPECTED_CORPORA`, with :data:`RETIRED_CORPUS` as its named
    exclusion). Both are carried because they catch different defects, and the
    transcribed literal is the STRONGER of the two: derivation plus a
    cardinality-and-no-``orchestrator`` check still passes when some OTHER name
    is silently swapped in, and a swap is a different defect from a
    re-addition. The transcribed set closes that hole; the derivation keeps the
    two prose enumerations honest against each other.
    """

    #: The corpus the orchestrator store used to occupy. It now resolves on the
    #: git-tracked, cwd-relative config tier
    #: (``file_ops.get_tracked_config_dir``), so it must never reappear in
    #: either enumeration.
    RETIRED_CORPUS = 'orchestrator'

    #: The bounded set as it stands, pinned as a SET rather than as a count.
    #: Cardinality plus a no-orchestrator check still passes when some OTHER
    #: name is silently swapped in, and a swap is a different defect from a
    #: re-addition — this closes that hole.
    EXPECTED_CORPORA = frozenset(
        {
            'merge.lock',
            'run-configuration.json',
            'lessons-learned',
            'merge-queue.json',
            'harness/',
            'plans/NO_PLAN/build-results',
        }
    )

    #: An RST double-backtick literal.
    _LITERAL_RE = re.compile(r'``([^`]+)``')

    @staticmethod
    def _slice_between(text: str, start_marker: str, end_marker: str, where: str) -> str:
        """Return the text between two prose anchors, failing loudly if either moved.

        An anchor that no longer matches means the enumeration was reworded, not
        that it is empty — so this asserts rather than returning ``''``, which
        would reach the caller as a silently-empty corpus list.
        """
        start = text.find(start_marker)
        assert start != -1, f'{where}: start anchor {start_marker!r} not found — the enumeration prose moved'
        start += len(start_marker)
        end = text.find(end_marker, start)
        assert end != -1, f'{where}: end anchor {end_marker!r} not found — the enumeration prose moved'
        return text[start:end]

    @classmethod
    def _module_corpora(cls) -> list[str]:
        """The corpora enumerated in the module docstring, in source order."""
        segment = cls._slice_between(
            marketplace_paths.__doc__ or '',
            'bounded exception set — ',
            ' — every other resolution',
            'module docstring',
        )
        return [m.group(1) for m in cls._LITERAL_RE.finditer(segment)]

    @classmethod
    def _function_corpora(cls) -> list[str]:
        """The corpora enumerated in ``resolve_main_anchored_path``'s docstring."""
        segment = cls._slice_between(
            resolve_main_anchored_path.__doc__ or '',
            'corpora is exactly: ',
            '(the plan-less build',
            'resolve_main_anchored_path docstring',
        )
        return [m.group(1) for m in cls._LITERAL_RE.finditer(segment)]

    def test_function_docstring_enumerates_exactly_six_corpora(self):
        corpora = self._function_corpora()
        # Non-vacuity guard: a parse that matched nothing must not arrive at the
        # count assertion as a confusing ``0 != 6``.
        assert corpora, 'no corpora parsed from resolve_main_anchored_path.__doc__'
        assert len(corpora) == 6, f'expected six main-resident corpora, got {len(corpora)}: {corpora}'

    def test_module_docstring_enumerates_exactly_six_corpora(self):
        corpora = self._module_corpora()
        assert corpora, 'no corpora parsed from the module docstring'
        assert len(corpora) == 6, f'expected six main-resident corpora, got {len(corpora)}: {corpora}'

    def test_orchestrator_is_not_a_main_anchored_corpus(self):
        assert self.RETIRED_CORPUS not in self._function_corpora()
        assert self.RETIRED_CORPUS not in self._module_corpora()

    def test_both_enumerations_agree(self):
        # The two lists can drift independently; that drift IS the defect.
        assert set(self._module_corpora()) == set(self._function_corpora())

    def test_enumerated_set_is_the_expected_bounded_set(self):
        assert set(self._function_corpora()) == self.EXPECTED_CORPORA
