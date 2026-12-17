#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Merge-route outcome for the conflict gate beside a required merge queue.

Only a CONTENT CONFLICT forbids the merge-queue wait, so only that verdict beside a
required merge queue (or an unreadable queue setting) stops the run with a reason
naming the conflict instead of selecting either route. Every other ``needs_user``
verdict keeps its own in-workflow exit — the operator question — and routes by the
queue setting: ``merge-queue`` when the queue is required, ``safe-merge`` otherwise,
never a direct merge beside a required queue. The matched controls differ in one
variable: a content conflict against another ``needs_user`` classification, and a
queue-enabled against a queue-less repository. An unreadable queue setting fails
closed to the same stop, never a direct merge.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, cast

import pytest

from conftest import MARKETPLACE_ROOT, load_script_module

_conflict = load_script_module('plan-marshall', 'phase-6-finalize', 'conflict_gate.py', '_merge_route_conflict_gate')
_gate = load_script_module('plan-marshall', 'phase-6-finalize', 'pre_merge_gate.py', '_merge_route_pre_merge_gate')

evaluate_gate = _conflict.evaluate_gate
resolve_merge_route = _conflict.resolve_merge_route
parse_use_merge_queue_setting = _conflict.parse_use_merge_queue_setting

_BRANCH_CLEANUP_DOC: Path = (
    MARKETPLACE_ROOT / 'plan-marshall' / 'skills' / 'phase-6-finalize' / 'standards' / 'branch-cleanup.md'
)

_CONFLICT_FILES = ['src/main/java/de/cuioss/Api.java']
_BASE = 'main'


def _content_conflict_gate(use_merge_queue: bool | None) -> dict[str, Any]:
    return cast(
        dict[str, Any],
        evaluate_gate(
            classification='overlap_with_content_conflict',
            decision='needs_user',
            conflicts=list(_CONFLICT_FILES),
            base=_BASE,
            threshold='no_overlap_only',
            use_merge_queue=use_merge_queue,
            state='open',
        ),
    )


def _non_content_needs_user_gate(classification: str, use_merge_queue: bool | None) -> dict[str, Any]:
    return cast(
        dict[str, Any],
        evaluate_gate(
            classification=classification,
            decision='needs_user',
            conflicts=[],
            base=_BASE,
            threshold='no_overlap_only',
            use_merge_queue=use_merge_queue,
            state='open',
        ),
    )


def test_content_conflict_with_required_queue_stops_with_a_conflict_reason():
    """The content-conflict verdict and the required queue stop rather than choosing safe-merge."""
    payload = _content_conflict_gate(use_merge_queue=True)

    assert payload['queue_wait'] == 'forbidden'
    assert payload['merge_route'] == 'stop'
    assert payload['question_required'] is False
    assert 'options' not in payload
    assert 'prompt_question' not in payload
    reason = str(payload['merge_stop_reason'])
    assert 'queue_wait=forbidden' in reason
    assert 'required merge queue' in reason
    assert 'no --route selected' in reason


def test_forbidden_without_the_queue_keeps_safe_merge():
    """Matched control to the stop arm: the only change is that the queue is not required."""
    payload = _content_conflict_gate(use_merge_queue=False)

    assert payload['queue_wait'] == 'forbidden'
    assert payload['merge_route'] == 'safe-merge'
    assert 'merge_stop_reason' not in payload


@pytest.mark.parametrize(
    'classification',
    ['overlap_no_content_conflict', 'unclassified'],
    ids=['overlap-without-conflict', 'unclassified'],
)
def test_non_content_needs_user_beside_a_required_queue_keeps_its_question_and_routes_to_the_queue(
    classification: str,
):
    """REWRITTEN ASSERTION — the stop no longer fires on every ``needs_user``.

    The earlier gate routed EVERY ``needs_user`` verdict beside a required queue to
    the stop (``queue_wait=forbidden``), leaving a non-content verdict with no
    in-workflow exit. Only a content conflict stops now: this arm keeps its operator
    question, carries ``queue_wait: permitted`` and routes to ``merge-queue`` (never
    a direct ``safe-merge``). Matched against the content-conflict stop above by the
    one classifier variable.
    """
    payload = _non_content_needs_user_gate(classification, use_merge_queue=True)

    assert payload['status'] == 'success'
    assert payload['question_required'] is True
    assert payload['queue_wait'] == 'permitted'
    assert payload['merge_route'] == 'merge-queue'
    assert payload['merge_route'] != 'safe-merge'
    assert 'merge_stop_reason' not in payload
    assert 'options' in payload


@pytest.mark.parametrize(
    'classification',
    ['overlap_no_content_conflict', 'unclassified'],
    ids=['overlap-without-conflict', 'unclassified'],
)
def test_non_content_needs_user_beside_a_required_queue_offers_no_local_rebase_options(classification: str):
    """The queue route skips the local rebase/force-push, so the prompt must not promise it."""
    queue_route = _non_content_needs_user_gate(classification, use_merge_queue=True)
    local_route = _non_content_needs_user_gate(classification, use_merge_queue=False)

    queue_labels = [option['label'] for option in queue_route['options']]
    assert any('Proceed through the required merge queue' in label for label in queue_labels)
    assert all('rebase' not in label.lower() and 'force-push' not in label.lower() for label in queue_labels)
    proceed = next(
        option for option in queue_route['options'] if option['label'] == 'Proceed through the required merge queue'
    )
    stop = next(
        option for option in queue_route['options'] if option['label'] == 'Stop — do not enqueue the pull request'
    )
    assert proceed['authorizes'] == ['merge-queue']
    assert stop['authorizes'] == []
    assert 'merge queue' in queue_route['prompt_question'].lower()
    assert 'merge queue' in str(queue_route['prompt_description']).lower()

    local_labels = [option['label'] for option in local_route['options']]
    assert any('Rebase and force-push onto the base' in label for label in local_labels)


def test_authorizable_actions_are_derived_from_option_declarations():
    declared = {action for option in _conflict._ALL_OPTIONS for action in (option.get('authorizes') or ())}

    assert declared, 'no option declares an authorizable action'
    assert set(_conflict.AUTHORIZABLE_ACTIONS) == declared
    assert _conflict.AUTHORIZABLE_ACTIONS == ('rebase', 'force-push', 'merge-queue')


def test_the_queue_proceed_option_alone_authorizes_the_enqueue():
    """The merge path checks the selected option authorizes ``merge-queue`` before enqueueing."""
    proceed = 'Proceed through the required merge queue'
    stop = 'Stop — do not enqueue the pull request'

    assert _conflict.authorize_push(proceed, 'merge-queue')['authorized'] is True
    assert _conflict.authorize_push(stop, 'merge-queue')['authorized'] is False
    assert _conflict.authorize_push('Rebase and force-push onto the base', 'merge-queue')['authorized'] is False
    assert _conflict.authorize_push(proceed, 'force-push')['authorized'] is False
    doc = _BRANCH_CLEANUP_DOC.read_text(encoding='utf-8')
    blocks = [
        block for block in doc.split('```')[1::2] if 'push-authorization' in block and '--action merge-queue' in block
    ]
    assert blocks, 'branch-cleanup.md carries no executable push-authorization --action merge-queue check'


def test_a_non_content_needs_user_without_the_queue_keeps_safe_merge():
    """Matched control on the queue axis: without a required queue the route is unchanged."""
    payload = _non_content_needs_user_gate('overlap_no_content_conflict', use_merge_queue=False)

    assert payload['question_required'] is True
    assert payload['queue_wait'] == 'permitted'
    assert payload['merge_route'] == 'safe-merge'
    assert 'merge_stop_reason' not in payload


@pytest.mark.parametrize('classification', ['overlap_no_content_conflict', 'unclassified'])
def test_an_unreadable_queue_setting_fails_closed_to_stop_for_a_non_content_needs_user(classification: str):
    """An unreadable queue requirement is the stop for every verdict class, never a direct merge."""
    payload = _non_content_needs_user_gate(classification, use_merge_queue=None)

    assert payload['merge_route'] == 'stop'
    assert payload['question_required'] is False
    assert 'could not be read' in str(payload['merge_stop_reason'])


def test_permitted_with_required_queue_routes_to_merge_queue():
    """Matched control on the queue_wait axis: permitted with the required queue routes to merge-queue."""
    payload = cast(
        dict[str, Any],
        evaluate_gate(
            classification='no_overlap',
            decision='auto_proceed',
            conflicts=[],
            base=_BASE,
            threshold='no_overlap_only',
            use_merge_queue=True,
            state='open',
        ),
    )

    assert payload['queue_wait'] == 'permitted'
    assert payload['merge_route'] == 'merge-queue'
    assert 'merge_stop_reason' not in payload


@pytest.mark.parametrize(
    ('queue_wait', 'use_merge_queue', 'expected_route'),
    [
        ('forbidden', True, 'stop'),
        ('forbidden', False, 'safe-merge'),
        ('permitted', True, 'merge-queue'),
        ('permitted', False, 'safe-merge'),
    ],
    ids=['forbidden-with-queue', 'forbidden-without-queue', 'permitted-with-queue', 'permitted-without-queue'],
)
def test_resolve_merge_route_matrix(queue_wait: str, use_merge_queue: bool, expected_route: str) -> None:
    """The pure routing matrix carries the one-variable controls directly."""
    outcome = resolve_merge_route(queue_wait, use_merge_queue)

    assert outcome['route'] == expected_route
    assert ('stop_reason' in outcome) is (expected_route == 'stop')


@pytest.mark.parametrize('queue_wait', ['permitted', 'forbidden'])
def test_unreadable_queue_setting_fails_closed_to_stop(queue_wait: str) -> None:
    """An unreadable queue setting never falls through to a direct safe-merge."""
    outcome = resolve_merge_route(queue_wait, None)

    assert outcome['route'] == 'stop'
    assert 'could not be read' in str(outcome['stop_reason'])
    assert 'no direct safe-merge' in str(outcome['stop_reason'])


@pytest.mark.parametrize(
    ('token', 'expected'),
    [('true', True), ('false', False), ('unreadable', None), ('unknown', None), ('', None)],
    ids=['true', 'false', 'unreadable', 'unknown', 'blank'],
)
def test_cli_queue_setting_parser_never_coerces_unreadable_to_false(token: str, expected: bool | None) -> None:
    """Only the explicit false tokens parse to False; everything else is the unreadable state."""
    assert parse_use_merge_queue_setting(token) is expected


def test_gate_parser_supplies_the_unreadable_state_to_evaluate() -> None:
    """The documented ``unreadable`` value reaches the gate as None through the real parser."""
    parser = _conflict.build_parser()
    args = parser.parse_args(
        [
            'gate',
            '--classification',
            'no_overlap',
            '--decision',
            'auto_proceed',
            '--base',
            _BASE,
            '--threshold',
            'no_overlap_only',
            '--use-merge-queue',
            'unreadable',
            '--state',
            'open',
        ]
    )

    assert args.use_merge_queue is None


@pytest.mark.parametrize(
    ('route', 'conflict_merge_route', 'expected_error'),
    [
        ('safe-merge', 'stop', 'route_contradicts_conflict_gate'),
        ('safe-merge', 'merge-queue', 'route_contradicts_conflict_gate'),
        ('merge-queue', 'safe-merge', 'route_contradicts_conflict_gate'),
        ('safe-merge', 'bogus', 'unknown_conflict_merge_route'),
    ],
    ids=['stop-outcome', 'safe-vs-queue', 'queue-vs-safe', 'unknown-value'],
)
def test_pre_merge_gate_refuses_a_route_contradicting_the_conflict_gate(
    route: str, conflict_merge_route: str, expected_error: str
) -> None:
    """The dispatch seam refuses --route when the conflict gate selected stop or another route."""
    refused = _gate.merge(
        'merge-route-gate',
        route=route,
        pr_number=42,
        project_dir='.',
        strategy='squash',
        conflict_merge_route=conflict_merge_route,
    )
    matched = _gate.merge(
        'merge-route-gate',
        route='safe-merge',
        pr_number=42,
        project_dir='.',
        strategy='squash',
        conflict_merge_route='safe-merge',
    )

    assert refused['dispatched'] is False
    assert refused['error'] == expected_error
    assert refused['refusal_category'] == 'invocation'
    assert matched.get('error') != 'route_contradicts_conflict_gate'


def test_unreadable_queue_setting_plans_no_action_on_auto_proceed():
    """The gate payload's planned actions do not claim a direct merge the stop refuses."""
    payload = cast(
        dict[str, Any],
        evaluate_gate(
            classification='no_overlap',
            decision='auto_proceed',
            conflicts=[],
            base=_BASE,
            threshold='no_overlap_only',
            use_merge_queue=None,
            state='open',
        ),
    )

    assert payload['merge_route'] == 'stop'
    assert payload['plan_actions'] == []


def test_branch_cleanup_states_stop_beside_the_required_queue():
    """REWRITTEN ASSERTION — the stop is now scoped to a content conflict.

    The pre-fix section asserted the stop on every ``needs_user``. The stop itself
    is unchanged for a content conflict, so those assertions stay; the section now
    also states that a non-content ``needs_user`` beside a required queue routes to
    ``merge-queue`` rather than stopping or falling back to ``safe-merge``.
    """
    text = _BRANCH_CLEANUP_DOC.read_text(encoding='utf-8')
    merge_section = text.split('#### Merge routing (`use_merge_queue`)', 1)[1].split('\n### ', 1)[0]
    rebase_section = text.split('### Rebase Branch onto Base', 1)[1].split('### Re-review the rebased HEAD', 1)[0]

    assert 'stopping: {queue_wait=forbidden conflicts with the required merge queue' in merge_section
    assert 'never falls back to `safe-merge`' in merge_section
    assert 'no --route is selected' in merge_section
    assert '--conflict-merge-route {merge_route}' in merge_section
    assert 'pre_merge_gate merge --route safe-merge` even when `use_merge_queue == true`' not in merge_section
    assert (
        'content-conflict `queue_wait: forbidden` verdict beside a required merge queue stops the run' in merge_section
    )
    assert 'non-content `needs_user`' in merge_section
    assert 'never a direct merge' in merge_section

    assert 'STOP before any rebase or force-push' in rebase_section
    assert 'queue_wait=forbidden conflicts with the required merge queue' in rebase_section
    assert 'merges directly rather than enqueueing' not in rebase_section
    assert 'non-content `needs_user` beside a required queue is NOT this stop' in rebase_section
    assert 'routes to `merge-queue`' in rebase_section
