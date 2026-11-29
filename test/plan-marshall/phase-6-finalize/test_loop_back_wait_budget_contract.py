#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Contract tests for the wait budget's documented refusal prompt.

The wait budget is only real if the dispatcher spends an ``await`` round from it
AND tells the operator, on exhaustion, what that budget was. The prose is the code
here — the admission call and its refusal prompt live in markdown — so this module
pins the four sentences a silent regression would drop:

* the item-7b admission call names ``--cause`` and the cause-specific ceiling;
* the refusal prompt is TWO prompts, one per cause, and each grant remedy names the
  cause it extends (a grant on the wrong track leaves the refusal standing);
* the WAIT prompt speaks about waiting and never about unchecked fixes, because a
  wait round spent no fix round;
* ``automatic-review`` records every loop-back it emits as an ``await`` round, so
  its FIND waits never consume its fix-and-recheck budget.

It reads the shipped skill documents through the same accessor the other contract
tests use, so a moved or renamed document fails loudly rather than sweeping nothing.
"""

from conftest import get_skill_dir

_PHASE_6_SKILL_MD = get_skill_dir('plan-marshall', 'phase-6-finalize') / 'SKILL.md'
_AUTOMATIC_REVIEW_SKILL_MD = get_skill_dir('plan-marshall', 'automatic-review') / 'SKILL.md'


def _phase_6_text() -> str:
    return str(_PHASE_6_SKILL_MD.read_text(encoding='utf-8'))


def _automatic_review_text() -> str:
    return str(_AUTOMATIC_REVIEW_SKILL_MD.read_text(encoding='utf-8'))


def _section_between(text: str, start: str, end: str) -> str:
    """Return the text from ``start`` up to (not including) ``end``; empty when absent."""
    head = text.find(start)
    if head < 0:
        return ''
    tail = text.find(end, head + len(start))
    return text[head:] if tail < 0 else text[head:tail]


def test_the_admission_call_names_the_cause_and_its_own_ceiling():
    """One call, two ceilings and a cause: the wait budget cannot be spent by a fix round."""
    text = _phase_6_text()

    assert 'max_wait_iterations' in text, (
        'phase-6-finalize names no wait ceiling, so an await round has no budget of its own'
    )
    admission = _section_between(text, 'loop-back admit', 'Capture `admitted`')
    assert '--cause {fix|await}' in admission, 'the admission call does not name the cause it spends from'
    assert '--ceiling {max_iterations|max_wait_iterations}' in admission, (
        'the admission call does not select the cause-specific ceiling'
    )


def test_the_wait_refusal_is_its_own_prompt_with_its_own_grant_remedy():
    """Two refusal prompts, one per cause, each grant naming its own track."""
    text = _phase_6_text()
    refusal = _section_between(text, 'WHEN `admitted == false`', 'These two verbs are the only sanctioned ways')

    fix_prompt = _section_between(refusal, 'WHEN `cause == fix`', 'WHEN `cause == await`')
    wait_prompt = _section_between(refusal, 'WHEN `cause == await`', 'These two verbs are the only sanctioned ways')

    assert fix_prompt.strip(), 'the fix cause lost its refusal prompt'
    assert wait_prompt.strip(), (
        'the await cause has no refusal prompt of its own — a wait would render the fix-and-recheck text'
    )
    assert '--cause fix' in fix_prompt, 'the fix grant remedy does not name the fix track'
    assert '--cause await' in wait_prompt, (
        'the wait grant remedy does not name the wait track, so an operator following it would extend the other budget'
    )


def test_the_wait_prompt_does_not_claim_fixes_went_unreviewed():
    """A wait round spent no fix round, so the fix prompt's cost statement is false here."""
    text = _phase_6_text()
    refusal = _section_between(text, 'WHEN `admitted == false`', 'These two verbs are the only sanctioned ways')
    wait_prompt = _section_between(refusal, 'WHEN `cause == await`', 'These two verbs are the only sanctioned ways')

    assert 'Stopped waiting' in wait_prompt, 'the wait prompt does not say what actually stopped'
    assert 'nothing checked the fixes for them' not in wait_prompt, (
        'the wait prompt asserts a cost the run never paid — no fix round was spent on a wait'
    )


def test_automatic_review_records_its_loop_backs_as_wait_rounds():
    """Every Branch C site waits on something external; none of them fixes anything."""
    text = _automatic_review_text()
    branch_c = _section_between(text, '**Branch C — loop-back recorded**', '## Resumability')

    assert branch_c.strip(), 'the Branch C section is absent, so this sweep would cover nothing'
    assert '--loop-back-cause await' in branch_c, (
        'automatic-review records a loop-back without the await cause, so a FIND wait spends the fix budget'
    )
    assert '--outcome loop_back' in branch_c, 'the Branch C recording call is gone'
