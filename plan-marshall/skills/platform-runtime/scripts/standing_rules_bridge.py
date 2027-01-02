#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""The standing-rules bridge shared by the OpenCode and Antigravity runtimes.

Both harnesses deliver the repository's standing rules by writing a bridge file
that CARRIES the ``CLAUDE.md`` baseline, its ``@AGENTS.md`` import expanded, and
records the SHA-256 of that carried text, so an
agent reads the rules from the bridge file alone and drift is a content
comparison. Everything here is harness-independent; the runtime supplies the
only two things that differ — its bridge path (``.opencode/rules`` versus
``.agents/rules``) and the harness label in the bridge heading.

Reader/writer separation is load-bearing and is why these live in one module
rather than in each runtime: two copies of the writer drift apart, and the copy
that is not exercised by the other harness's tests is the one that rots.
"""

from __future__ import annotations

import hashlib
import os
import re
import tempfile
from pathlib import Path
from typing import Any, NamedTuple

from marketplace_paths import expand_agents_import

#: Version of the standing-rules bridge format written by project setup. Bumped
#: only when the bridge file layout changes; drift detection compares the marker
#: embedded in the bridge file against this constant.
BRIDGE_VERSION = 1

#: Baseline source the bridge copies from. ``CLAUDE.md`` stays authoritative —
#: the bridge is current only while it matches this source.
BASELINE = 'CLAUDE.md'

#: Marker embedded in every bridge file so drift detection can tell a current
#: bridge from a stale or foreign one without parsing rule prose.
BRIDGE_MARKER = f'bridge-version: {BRIDGE_VERSION}'

#: The same marker as a BOUNDED match. A plain substring test lets a
#: ``bridge-version: 10`` heading answer for version 1, so a bridge from a newer
#: format would read as current; the trailing digit guard makes the version its
#: own field.
BRIDGE_MARKER_MATCH = re.compile(rf'bridge-version:\s*{BRIDGE_VERSION}(?!\d)')

#: Filename of the bridge-owned standing-rules file. It is deliberately distinct
#: from the installed target rules shipped by ``install.sh --emit-rules``, so a
#: setup write can never land in the installed file.
BRIDGE_RULES_FILENAME = 'plan-marshall-standing-rules.md'

#: Filename of the installed target rules shipped by ``install.sh --emit-rules``.
INSTALLED_RULES_FILENAME = 'plan-marshall-target-rules.md'

#: Pattern matching a bridge stub a previous setup left in the installed target
#: rules. Only the bridge marker spells ``bridge-version`` followed by a colon
#: and a digit; the rule prose carries the bare words, so prose can never
#: false-positive a clobber report.
MARKER_PATTERN = re.compile(r'bridge-version\s*:\s*\d')

#: The content hash the bridge records for the baseline it was generated from.
#: Drift is decided by comparing this hash to the CURRENT baseline, never by
#: mtime: a checkout, a rebase or a ``touch`` moves mtime without changing a
#: rule, and an mtime-only verdict would flag drift on every one of them.
SOURCE_HASH_PATTERN = re.compile(r'^source-sha256:\s*([0-9a-f]{64})$', re.MULTILINE)


class BridgeWrite(NamedTuple):
    """What one bridge write did.

    ``written`` reports that a write happened; ``replaced`` reports that it
    replaced an EXISTING file that differed from what was written; ``failed``
    reports that the write was attempted and the filesystem refused it. The
    second and third fields are the writer's OWN write-time observations, so a
    change made to the bridge between the drift read and the write cannot hide a
    heal behind a stale pre-check, and a refused write cannot read as a clean
    setup.
    """

    written: bool
    replaced: bool
    failed: bool = False


class SetupReport(NamedTuple):
    """What one setup's bridge reconcile found and did — the payload a setup reports.

    ``drift`` is the setup's verdict, not the pre-heal read: a bridge this setup
    rewrote was drifted by definition, and a write the filesystem refused means
    the reconcile did not happen.
    """

    written: bool
    drift: bool
    reason: str


def _is_within(path: Path, root: Path) -> bool:
    """Whether *path* resolves inside *root* (both resolved, symlinks followed).

    A path that does not exist yet resolves its existing ancestors, which is what
    the caller needs before creating the directory.
    """
    try:
        resolved_path = path.resolve()
        resolved_root = root.resolve()
    except OSError:
        return False
    return resolved_path == resolved_root or resolved_root in resolved_path.parents


#: The bridge mode when there is no baseline to inherit from.
_DEFAULT_BRIDGE_MODE = 0o644


def _bridge_mode(baseline_path: Path) -> int:
    """The bridge's mode: never more readable than the baseline it copies.

    The bridge republishes the baseline's text, so a private ``CLAUDE.md`` must
    not become a world-readable bridge in a traversable project directory. Execute
    bits are dropped — a rules file is never executable — and a baseline with no
    read bits of its own yields a private bridge rather than a public one. An
    imported ``AGENTS.md`` is copied too, so its mode narrows the result.
    """
    try:
        baseline_mode = baseline_path.stat().st_mode & 0o666
    except OSError:
        return _DEFAULT_BRIDGE_MODE
    if not baseline_path.is_file():
        return _DEFAULT_BRIDGE_MODE
    try:
        text = baseline_path.read_text(encoding='utf-8')
        if expand_agents_import(text, baseline_path) != text:
            baseline_mode &= baseline_path.with_name('AGENTS.md').stat().st_mode
    except (OSError, UnicodeDecodeError):
        baseline_mode = 0
    return baseline_mode or 0o600


def baseline_text(project_dir: Path, baseline: str = BASELINE) -> str | None:
    """Return the standing-rules baseline's text, or ``None`` when unreadable.

    An ``@AGENTS.md`` import line is expanded: the harnesses this bridge serves do
    not follow it, so the rules it stands for would otherwise be missing.

    Unreadable covers BOTH a file the process cannot read (``OSError``) and a
    file whose bytes are not UTF-8 (``UnicodeDecodeError``): each leaves nothing
    to bridge, so the caller keeps the existing bridge instead of failing.
    """
    path = project_dir / baseline
    try:
        return expand_agents_import(path.read_text(encoding='utf-8'), path)
    except (OSError, UnicodeDecodeError):
        return None


def bridge_body(label: str, carried: str | None, baseline: str = BASELINE) -> str:
    """Render the bridge file for *carried* baseline text.

    The bridge CARRIES the baseline's rules — it is generated from the baseline,
    so a harness agent reads them without a second source of truth — and records
    the baseline's SHA-256 so drift is a content comparison. With no readable
    baseline there is nothing to carry and the bridge stays a marker plus a
    pointer, which is still an honest statement of what was bridged.
    """
    if carried is None:
        return (
            f'# Plan Marshall standing rules ({label} bridge {BRIDGE_MARKER})\n\n'
            f'Standing rules bridged from {baseline} at project setup. '
            'No readable baseline was present, so this file carries no rules yet; '
            're-run setup once the baseline exists.\n'
        )
    digest = hashlib.sha256(carried.encode('utf-8')).hexdigest()
    return (
        f'# Plan Marshall standing rules ({label} bridge {BRIDGE_MARKER})\n\n'
        f'source: {baseline}\n'
        f'source-sha256: {digest}\n\n'
        f'<!-- Generated from {baseline}; edit the baseline, not this file. -->\n\n'
        f'{carried}'
    )


def write_bridge(
    project_dir: Path,
    bridge: Path,
    label: str,
    baseline: str = BASELINE,
) -> BridgeWrite:
    """Write the bridge file that carries the baseline's standing rules.

    Returns what the write did. The bridge owns its own file; the installed
    target rules shipped by ``install.sh --emit-rules`` are never written here,
    so a setup cannot replace the full rules with a stub.

    The two "no text" cases are DIFFERENT and must not be collapsed:

    * A MISSING baseline has nothing to carry, so the bridge becomes the
      marker-only stub — a bridge that still carried rules from a deleted
      baseline would present stale rules as current.
    * A PRESENT but unreadable baseline leaves an existing bridge untouched:
      replacing it with the stub would delete rules the operator still has on
      disk for a transient read failure.

    The equality check is over BYTES: replacement decoding would call an
    invalid-UTF-8 body current whenever the baseline itself carries U+FFFD, and
    the malformed bridge would stay on disk.
    """
    baseline_path = project_dir / baseline
    carried = baseline_text(project_dir, baseline)
    if carried is None and baseline_path.is_file() and bridge.is_file():
        return BridgeWrite(written=False, replaced=False)
    # Containment: the bridge must land inside the project it describes. A
    # ``.opencode``/``.agents`` directory that is a symlink elsewhere would
    # otherwise have this project's rules written over a global bridge — the
    # leaf-level symlink check cannot see that, because it inspects the file, not
    # the path it resolves through.
    if not _is_within(bridge, project_dir):
        return BridgeWrite(written=False, replaced=False, failed=True)
    desired = bridge_body(label, carried, baseline).encode('utf-8')
    try:
        # A symlinked bridge path is never taken as an owned, current bridge —
        # even when its target already matches — because a later change to that
        # target would change the workspace rules without changing the path. An
        # unreadable existing bridge is not "already current" either: the read
        # that would prove equality failed, so fall through and replace it.
        try:
            current = bridge.read_bytes() if bridge.is_file() and not bridge.is_symlink() else None
        except OSError:
            current = None
        if current is not None and current == desired:
            return BridgeWrite(written=False, replaced=False)
        replaced = bridge.is_file()
        bridge.parent.mkdir(parents=True, exist_ok=True)
        # Stage the bytes under a uniquely created name beside the bridge and
        # REPLACE the path: a partial write can never leave a damaged bridge, a
        # planted symlink at the staging name cannot be written through, and a
        # symlinked bridge path becomes the bridge file itself.
        handle, staging_name = tempfile.mkstemp(dir=bridge.parent, prefix=f'.{bridge.name}.', suffix='.tmp')
        staging = Path(staging_name)
        try:
            with os.fdopen(handle, 'wb') as stream:
                stream.write(desired)
            staging.chmod(_bridge_mode(baseline_path))
            staging.replace(bridge)
        except BaseException:
            staging.unlink(missing_ok=True)
            raise
        return BridgeWrite(written=True, replaced=replaced)
    except OSError:
        return BridgeWrite(written=False, replaced=False, failed=True)


def drift_status(
    project_dir: Path,
    bridge: Path,
    label: str,
    baseline: str = BASELINE,
) -> dict[str, Any]:
    """Detect drift of the standing-rules bridge against its baseline.

    Drift is decided by CONTENT: the ``source-sha256`` the bridge recorded is
    compared with the current baseline's hash. ``baseline_changed`` means the
    rules moved; a timestamp change alone is ``in_sync``. A bridge with the
    marker but no recorded hash predates content tracking and is reported as
    ``source_hash_missing`` rather than assumed current. A baseline that exists
    but cannot be decoded is ``baseline_unreadable`` — drift whatever the bridge
    holds, because the rules exist and are not being read — and bridge bytes that
    are not UTF-8 are ``bridge_unreadable``; neither raises. With no baseline
    file at all, a bridge that still carries rules is ``drift`` (the writer
    replaces it with the stub) while the marker-only stub the writer produces is
    current.
    """
    baseline_path = project_dir / baseline
    baseline_present = baseline_path.is_file()
    carried = baseline_text(project_dir, baseline) if baseline_present else None
    if not baseline_present:
        if not bridge.is_file():
            return {'drift': False, 'needs_bridge': True, 'reason': 'baseline_missing'}
        try:
            bridge_bytes = bridge.read_bytes()
        except OSError:
            return {'drift': True, 'needs_bridge': False, 'reason': 'baseline_missing'}
        # A stub carries no rules, so a deleted baseline loses nothing and the
        # bridge is current; a bridge that still carries rules is stale — the
        # writer replaces it with the stub, which is drift.
        return {
            'drift': bridge_bytes != bridge_body(label, None, baseline).encode('utf-8'),
            'needs_bridge': False,
            'reason': 'baseline_missing',
        }
    if carried is None:
        # The baseline exists and the rules are there, but this process cannot
        # read them: the bridge is uncertifiable whatever it holds.
        return {
            'drift': True,
            'needs_bridge': not bridge.is_file(),
            'reason': 'baseline_unreadable',
        }
    if not bridge.is_file():
        return {'drift': False, 'needs_bridge': True, 'reason': 'bridge_missing'}
    try:
        text = bridge.read_text(encoding='utf-8')
    except (OSError, UnicodeDecodeError):
        return {'drift': True, 'needs_bridge': False, 'reason': 'bridge_unreadable'}
    if BRIDGE_MARKER_MATCH.search(text) is None:
        return {'drift': True, 'needs_bridge': False, 'reason': 'marker_mismatch'}
    recorded = SOURCE_HASH_PATTERN.search(text)
    if recorded is None:
        return {'drift': True, 'needs_bridge': False, 'reason': 'source_hash_missing'}
    if recorded.group(1) != hashlib.sha256(carried.encode('utf-8')).hexdigest():
        return {'drift': True, 'needs_bridge': False, 'reason': 'baseline_changed'}
    return {'drift': False, 'needs_bridge': False, 'reason': 'in_sync'}


def setup(
    project_dir: Path,
    bridge: Path,
    label: str,
    baseline: str = BASELINE,
) -> SetupReport:
    """Heal the bridge and report what the setup found and did.

    The drift status is read BEFORE the heal: a setup that rewrites the bridge
    has just found it drifted, and reporting the post-write ``in_sync`` would
    tell the operator nothing needed attention. The writer's own observations
    then add the two cases that pre-heal read cannot see — a body-only edit
    whose recorded hash still matches (``bridge_body_replaced``), and a write the
    filesystem refused (``bridge_write_failed``, which is the dominant fact
    because the reconcile did not happen whatever the pre-heal verdict was).
    """
    drift = drift_status(project_dir, bridge, label, baseline)
    write = write_bridge(project_dir, bridge, label, baseline)
    setup_drift = drift['drift'] or write.replaced
    reason = drift['reason']
    if write.replaced and reason == 'in_sync':
        reason = 'bridge_body_replaced'
    if write.failed:
        setup_drift = True
        reason = 'bridge_write_failed'
    return SetupReport(written=write.written, drift=setup_drift, reason=reason)
