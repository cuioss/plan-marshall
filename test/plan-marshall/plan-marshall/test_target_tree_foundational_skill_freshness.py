#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Every generated target tree names only skills the marketplace still ships.

The source-scoped completeness guard (``test_foundational_skill_completeness.py``)
cannot see this failure, and the blindness is structural rather than an oversight.
A body in the SOURCE can only name a skill the source contains, so a source-scoped
check is green by construction. The name that actually reaches a running agent
lives one layer out: in the generated per-target tree, which is a DERIVED artifact
that survives edits to its source until something regenerates it.

That is how a deployment ends up carrying a notation the marketplace retired. The
body was renamed or the skill was withdrawn; the source was corrected; nobody
regenerated; and the deployed tree kept instructing agents to load a skill that
exists in neither source nor deployment. Every dispatch through that deployed body
then names a skill it cannot load — the exact condition the load-or-fail-closed
rule exists for, reached by a path that rule alone cannot close.

This module reads the direction the existing ``skills_by_profile`` staleness guard
does not: that guard asks whether a CONFIG names a retired skill, and this one asks
whether a DEPLOYED TREE does.

**An absent tree is reported as unevaluated, never as a pass.** The two must not
render identically: a green run over the registered targets and a green run over
none of them are different findings, and collapsing them is how a deployment goes
unexamined for months. The absent case is stated in the failure message of the
aggregate test below, so a reader is told which trees were looked at.

**The population is the registry, not whatever happens to exist.** The expected
tree set is derived from the generator's ``TARGET_REGISTRY`` — the same set
``./pw generate --target all --output target`` writes, one ``target/{name}``
directory per registered target. A sweep over whatever trees exist would read a
PARTIAL generation (only ``target/claude``, say) as a clean sweep over every
target: the empty-population hole and the incomplete-population hole are the same
failure, and each registered tree that is absent is named as unevaluated.

**The module fixture establishes the precondition.** ``target/`` is
gitignored build output, so a fresh clone or worktree carries none of it and
the sweep would report every registered tree as unevaluated. The module-scoped
``trees`` fixture therefore has the generator run when any registered tree is
absent, so the sweep evaluates the full registry instead of reporting it
unevaluated. Each test worker instantiates that fixture, so the generation is
serialised across workers (:mod:`_target_tree_generation`): one generation per
run, whose result or failure every worker shares. A generation that fails — or
still leaves trees absent — keeps the unevaluated failure below; the absent
case is still never a pass.

**The boundary this module can and cannot draw.** A directory under the target
root that carries no markdown is not a tree: the discovery filter excludes it, so
a HALF-WRITTEN tree is indistinguishable from an absent one here — and is
reported as unevaluated for exactly that reason.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from subprocess import TimeoutExpired

import pytest
from _foundational_skills import (
    TARGET_ROOT,
    extract_foundational_notations,
    resolve_notation,
)
from _target_tree_generation import GenerationFailed, GenerationOutcome, ensure_generated

from conftest import PROJECT_ROOT


def discover_target_trees() -> dict[str, Path]:
    """Map each generated target tree to its root.

    Discovered from the generator's own output directory rather than named, so a
    target added to the registry later is swept without an edit here. A directory
    counts as an examined tree only when it carries at least one generated skill
    body (``SKILL.md``) — a directory holding only a README would otherwise pass
    the coverage check while the staleness sweep examined nothing.
    """
    if not TARGET_ROOT.is_dir():
        return {}
    return {path.name: path for path in sorted(TARGET_ROOT.iterdir()) if path.is_dir() and any(path.rglob('SKILL.md'))}


def registered_target_names() -> list[str]:
    """Return every registered target that emits a skill tree — the trees a sweep must examine.

    Read from ``TARGET_REGISTRY`` rather than listed here, so a target added to
    the registry is expected by this guard without an edit. A target whose
    output is not a bundle tree (``emits_bundle_tree`` false — the reviewer-pack
    target) carries no skill bodies and so is not a population this sweep can
    examine. ``generate --target all --output target`` writes each target to
    ``target/{name}``.
    """
    from marketplace.targets import TARGET_REGISTRY

    # ``emits_bundle_tree`` is an instance property; reading it off the class would
    # yield the property object, which is always truthy.
    return sorted(name for name, target_cls in TARGET_REGISTRY.items() if target_cls().emits_bundle_tree)


def unevaluated_targets(trees: dict[str, Path]) -> list[str]:
    """Return the registered targets whose generated tree is absent from *trees*."""
    return sorted(set(registered_target_names()) - set(trees))


def stale_named_skills(tree: Path) -> dict[str, list[str]]:
    """Map every file in *tree* to the notations it names that no longer resolve."""
    stale: dict[str, list[str]] = {}
    for path in sorted(tree.rglob('*.md')):
        text = path.read_text(encoding='utf-8', errors='replace')
        missing = sorted(n for n in extract_foundational_notations(text) if resolve_notation(n) is None)
        if missing:
            stale[path.relative_to(tree).as_posix()] = missing
    return stale


#: Bound on the one-shot precondition generation below: a generator that hangs
#: must fail the module loud instead of stalling the suite past the harness
#: ceiling.
_GENERATE_TIMEOUT_SECONDS = 1200

#: The exit code recorded for a generator that was stopped at that bound; no
#: process exit code is negative one hundred and twenty-four.
_TIMED_OUT_EXIT_CODE = -124


def _text(captured: str | bytes | None) -> str:
    """Return a captured stream as text; a timed-out run may hand back bytes or nothing."""
    if captured is None:
        return ''
    if isinstance(captured, bytes):
        return captured.decode('utf-8', errors='replace')
    return captured


def _generate_target_trees(lock_fd: int) -> GenerationOutcome:
    """Run the generator once (``pw generate --target all --output target``).

    The command inherits *lock_fd*, the descriptor the generation lock is held
    on, so the lock outlives a worker that dies while the generator still runs.
    A generator that exceeds its bound is an outcome like any other failure, so
    the workers waiting for it fail on it instead of each waiting it out again.
    """
    try:
        completed = subprocess.run(
            [sys.executable, str(Path(PROJECT_ROOT) / 'pw'), 'generate', '--target', 'all', '--output', 'target'],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
            timeout=_GENERATE_TIMEOUT_SECONDS,
            pass_fds=(lock_fd,),
        )
    except TimeoutExpired as exc:
        return GenerationOutcome(_TIMED_OUT_EXIT_CODE, f'{exc}\n{_text(exc.stdout)}\n{_text(exc.stderr)}')
    return GenerationOutcome(completed.returncode, f'{completed.stdout}\n{completed.stderr}')


def _ensure_target_trees() -> None:
    """Generate the registered target trees when the sweep would otherwise miss them.

    The sweep's population is the registry, not whatever happens to exist — an
    absent tree is unevaluated, never a pass. In a checkout where generation
    never ran (``target/`` is gitignored build output, so fresh clones and
    worktrees carry none of it), failing the suite for missing build output
    would make the guard unrunnable exactly where it is needed. This helper
    therefore establishes the precondition the two coverage tests assert: when
    any registered tree is absent, the generator runs so the sweep that follows
    evaluates every registered tree.

    Every worker of a run reaches this helper, and ``target/`` is shared by all
    of them, so the generation goes through the one locked path of
    :mod:`_target_tree_generation`: one worker generates and the others wait and
    use the result. A generation failure fails every worker loud with the
    generator's output — still never a pass — and a generation that still
    leaves trees absent falls through to the existing UNEVALUATED assertions.
    """
    try:
        ensure_generated(
            TARGET_ROOT,
            is_complete=lambda: not unevaluated_targets(discover_target_trees()),
            generate=_generate_target_trees,
        )
    except GenerationFailed as exc:
        pytest.fail(f'target-tree precondition generation failed (exit {exc.returncode}):\n{exc.output}')


@pytest.fixture(scope='module')
def trees() -> dict[str, Path]:
    _ensure_target_trees()
    return discover_target_trees()


_REGENERATE_HINT = '`./pw generate --target all --output target`'


class TestTheSweepIsReal:
    def test_the_registry_names_at_least_one_target(self) -> None:
        """The expected population is non-empty, so the coverage check below can fail."""
        assert registered_target_names(), 'TARGET_REGISTRY is empty; the sweep would expect no tree at all'

    def test_every_registered_target_tree_was_examined(self, trees: dict[str, Path]) -> None:
        """A sweep over a SUBSET of the registered trees satisfies "every tree is clean".

        Asserted separately from the staleness check because the two fail for
        unrelated reasons and a reader needs to tell them apart: this one says
        which trees were not generated, the other says a tree names something the
        marketplace retired. A sweep over zero trees is the degenerate case of
        the same shortfall and is reported the same way.
        """
        missing = unevaluated_targets(trees)
        assert missing == [], (
            f'registered target trees absent under {TARGET_ROOT}, reported as UNEVALUATED: {missing} '
            f'(examined: {sorted(trees)}). Run {_REGENERATE_HINT} first.'
        )

    def test_no_tree_names_a_skill_the_marketplace_does_not_ship(self, trees: dict[str, Path]) -> None:
        """The gate: no deployed body names a skill the marketplace does not ship.

        One test over the discovered set rather than a ``parametrize`` over it.
        That is not a style preference: pytest treats an EMPTY parameter set as a
        COLLECTION ERROR, so a run against a checkout where the trees were never
        generated would abort the whole module with a message naming a line
        number instead of reporting the unevaluated sweep this module exists to
        distinguish from a clean one. The registered population is asserted
        first, so a partial or absent tree set reads as "not evaluated", with the
        fix in the message.
        """
        missing = unevaluated_targets(trees)
        assert missing == [], (
            f'registered target trees absent under {TARGET_ROOT}, reported as UNEVALUATED: {missing}. '
            f'Run {_REGENERATE_HINT} first — a partial sweep does not read as a clean one.'
        )

        stale = {name: findings for name, tree in trees.items() if (findings := stale_named_skills(tree))}
        assert stale == {}, (
            f'generated target trees name foundational skills the marketplace does not ship; '
            f'regenerate with `./pw generate`. Offending trees: {stale}'
        )

    def test_a_partial_generation_is_reported_as_unevaluated(self, tmp_path: Path) -> None:
        """Positive control: a tree set carrying ONE registered target names the rest.

        The incomplete-population twin of the empty-population case — the shape a
        local ``./pw generate --target claude`` leaves behind. Without this
        control a coverage check that silently compared against the discovered
        set would pass here as well.
        """
        registered = registered_target_names()
        present = registered[0]

        assert unevaluated_targets({present: tmp_path}) == registered[1:]
        assert unevaluated_targets({}) == registered

    def test_a_readme_only_directory_is_not_an_examined_tree(self, tmp_path: Path, monkeypatch) -> None:
        """A directory with markdown but no skill body is not counted as examined."""
        import sys

        readme_only = tmp_path / 'opencode'
        readme_only.mkdir()
        (readme_only / 'README.md').write_text('# readme', encoding='utf-8')
        with_skill = tmp_path / 'claude' / 'b' / 'skills' / 's'
        with_skill.mkdir(parents=True)
        (with_skill / 'SKILL.md').write_text('# skill', encoding='utf-8')
        monkeypatch.setattr(sys.modules[__name__], 'TARGET_ROOT', tmp_path)

        assert discover_target_trees() == {'claude': tmp_path / 'claude'}

    def test_a_retired_FLAT_notation_is_reported_not_dropped(self, tmp_path: Path) -> None:
        """The gate sees a retired name in the spelling the flat trees emit.

        The OpenCode and Antigravity trees write ``{bundle}-{skill}``, not the
        ``{bundle}:{skill}`` source spelling, so a guard that only reached the
        source spelling would be blind in exactly the shape these trees carry.
        This is the positive control for that reachability: a body naming a flat
        pair whose BUNDLE ships and whose SKILL does not must be reported.

        It is also why the extractor cannot filter flat candidates on resolution
        alone — dropping them here would leave this assertion unreachable and the
        gate green over a retired skill.
        """
        tree = tmp_path / 'opencode'
        body = tree / 'skills' / 'plan-marshall-execute-task' / 'SKILL.md'
        body.parent.mkdir(parents=True)
        body.write_text(
            '## Foundational Practices\n\nLoad `plan-marshall-dev-agent-behavior-rules` before anything else.\n',
            encoding='utf-8',
        )

        assert stale_named_skills(tree) == {
            'skills/plan-marshall-execute-task/SKILL.md': ['plan-marshall-dev-agent-behavior-rules']
        }

    def test_a_bare_skill_name_in_prose_is_not_read_as_a_notation(self, tmp_path: Path) -> None:
        """A hyphenated skill NAME is not a ``{bundle}-{skill}`` pair.

        The mirror of the reachability control above, and the reason the extractor
        filters on a real bundle rather than collecting every hyphenated word:
        ``ref-workflow-architecture`` is one shipped skill, and reporting it as an
        unresolvable notation would make the gate permanently red for prose.
        """
        tree = tmp_path / 'opencode'
        body = tree / 'skills' / 'plan-marshall-execute-task' / 'SKILL.md'
        body.parent.mkdir(parents=True)
        body.write_text(
            '## Foundational Practices\n\nLoad `ref-workflow-architecture` before anything else.\n',
            encoding='utf-8',
        )

        assert stale_named_skills(tree) == {}
