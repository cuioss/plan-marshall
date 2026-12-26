#!/usr/bin/env python3
# SPDX-License-Identifier: FSL-1.1-ALv2
"""Verdict grading for ``review_support validate`` — internal module, not an entry point.

Checks a review author's verdict against the return schema documented in
``review_support.py`` and grades every finding on the blocking line stated in
``phase-6-finalize/standards/review-rubric.md`` (§ 2 functional, § 3 code,
§ 4 evidence, § 5 citation forms). The rubric is the single statement of those
rules; this module applies them and restates none of the reasoning.

Imported as ``from _review_support_validate import ...`` by ``review_support.py``.
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from typing import Any

from _criteria_snapshot import (
    AUTHORED_KEY,
    AUTHORSHIP_SCHEMA,
    CLOSING_VERDICTS,
    CRITERION_UNPARSED,
    PARSER_EXTENDED,
    REFERENCE_CYCLE,
    REFERENCE_SELF,
    REFERENCE_UNKNOWN,
    REFERENCE_UNREADABLE,
    REQUEST_MISSING,
    RETIRED,
    RETIREMENT_CLOSED,
    RETIREMENT_NO_CRITERIA,
    RETIREMENT_NO_DELIVERABLE,
    RETIREMENT_NO_SNAPSHOT,
    RETIREMENT_UNAUTHORIZED,
    SPEC_MISSING,
    SUCCESSOR_SUPERSEDED,
    SUPERSEDED,
    accepted_scope_match,
    authorship_problem,
    canonical_digest,
    deliverable_reference_rejection,
    normalize_criterion,
    read_snapshot,
    retirement_state,
    seal_verdict,
    verdict_row_matches,
)
from file_ops import cwd_checkout_root, get_build_results_dir

KIND_FUNCTIONAL = 'functional'
KIND_CODE = 'code'

FUNCTIONAL_VERDICTS = ('met', 'met_with_residuals', 'not_met', 'superseded', RETIRED)
#: The verdicts that claim the deliverable's value is delivered, so must evidence a criterion.
#: The SAME tuple :data:`CLOSING_VERDICTS` names in ``_criteria_snapshot`` — imported
#: rather than restated, so a verdict added there cannot leave this copy behind.
DELIVERED_VERDICTS = CLOSING_VERDICTS
CRITERION_STATUSES = ('met', 'unevidenced', 'not_met')
FIX_KIND_IMPLEMENTATION = 'implementation'
FIX_KIND_CORRECTION = 'correction'
FIX_KINDS = (FIX_KIND_IMPLEMENTATION, FIX_KIND_CORRECTION)
CITATION_FORMS = ('pack_rule', 'spine_category', 'convention', 'adr')
#: The failure classes review-rubric.md § 3 grades blocking; ``none`` is advisory.
BLOCKING_FAILURE_CLASSES = ('wrong_result', 'lost_data', 'fail_open', 'broken_contract')
FAILURE_CLASSES = (*BLOCKING_FAILURE_CLASSES, 'none')

SEVERITY_BLOCKING = 'blocking'
SEVERITY_ADVISORY = 'advisory'

#: A criterion whose Done-when is a run against the PRE-fix tree.
#:
#: ``pre[-_ ]fix`` requires a separator between the halves. The retired ``pre-?fix``
#: made the separator optional, so it also matched the ordinary word "prefix" — a
#: criterion naming "the canonical prefix set" was read as a pre-fix run and
#: downgraded from ``met`` to ``unevidenced``, a blocking finding.
PRE_FIX_CRITERION_RE = re.compile(
    r'(?i)(?:\bpre[-_ ]fix\b|fails?\s+(?:at|on|against)\s+(?:the\s+)?`?[0-9a-f]{7,40}`?|fails?\s+before\s+the\s+fix)'
)
#: Evidence that names a failing run against the pre-fix tree (a SHA-bearing failure).
PRE_FIX_EVIDENCE_RE = re.compile(r'(?i)(?:\bpre[-_ ]fix\b|before\s+the\s+fix)')
FAILURE_TOKEN_RE = re.compile(r'(?i)\bfail(?:s|ed|ing)?\b')
SHA_RE = re.compile(r'[0-9a-f]{7,40}')
#: Mention of HEAD disqualifies an entry as pre-fix-run evidence: it names the wrong tree.
HEAD_TOKEN_RE = re.compile(r'(?i)\bhead\b')
#: An evidence entry that cites a repository path (optionally ``:line`` and ``::name``).
#:
#: The path component excludes ``:`` deliberately. ``\S+`` used to swallow the
#: ``::`` separator too, so a class-scoped citation
#: (``test/test_parser.py::TestClass.test_method``) resolved to the WHOLE string
#: as its path, failed the existence check, and reported a valid citation as
#: absent at the graded head — the false refusal this pattern exists to avoid.
EVIDENCE_PATH_RE = re.compile(r'^([^:\s]+\.\w+)(?::\d+(?:-\d+)?)?(?:::(\S+))?$')

#: The facts a valid functional verdict records, before the two shared counts.
#: The per-verdict counters are DERIVED from :data:`FUNCTIONAL_VERDICTS`, because
#: ``_grade_row`` builds each name with ``f'deliverables_{verdict}'``: a verdict
#: added to the tuple alone would otherwise raise a KeyError mid-grading.
FUNCTIONAL_FACT_KEYS = (
    'deliverables_reviewed',
    'criteria_checked',
    'files_read',
    *(f'deliverables_{verdict}' for verdict in FUNCTIONAL_VERDICTS),
    'criteria_unevidenced',
    'unrequested_changes',
    'false_self_reports',
)
#: The facts a valid code verdict records, before the two shared counts.
CODE_FACT_KEYS = ('domains_reviewed', 'files_read', 'rules_cited')
#: The counts both kinds record once the findings are graded.
SHARED_FACT_KEYS = ('blocking_count', 'advisory_count')

VERIFIER_ABSENT = 'absent'
VERIFIER_ACCEPTED = 'accepted'
VERIFIER_DECLINED = 'declined'
VERIFIER_MALFORMED = 'malformed'

_LOCATION_RE = re.compile(r'^\S[^:]*:\d+(?:-\d+)?$')
_DELIVERABLE_ID_RE = re.compile(r'(\d+)\s*$')


def deliverable_number(raw: Any) -> int | None:
    """Return the deliverable number a free-form id ends in (``3``, ``'D3'``), or ``None``."""
    match = _DELIVERABLE_ID_RE.search(str(raw if raw is not None else ''))
    return int(match.group(1)) if match else None


def read_json_object(path: str) -> tuple[dict[str, Any] | None, str]:
    """Return ``(object, '')``, or ``(None, problem)`` when the file is unreadable or not an object."""
    try:
        parsed = json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError) as exc:
        return None, str(exc)
    if not isinstance(parsed, dict):
        return None, f'top-level JSON value is {type(parsed).__name__}, not an object'
    return parsed, ''


def is_pre_fix_criterion(text: Any) -> bool:
    """Whether a criterion's Done-when is a run against the pre-fix tree."""
    return bool(PRE_FIX_CRITERION_RE.search(str(text or '')))


def names_pre_fix_run(evidence: list[str]) -> bool:
    """Whether any evidence entry names a FAILING run against the pre-fix tree.

    Three things are required and one is disqualifying: a failure token, a marker
    that the entry is about the pre-fix tree (an explicit pre-fix phrase, or the
    SHA of the tree it failed against), and no attribution of the run to HEAD —
    a run against HEAD is the wrong tree whatever its outcome. So an entry that
    merely mentions the pre-fix tree ("the suite passes on the pre-fix tree")
    names no failure, a green run at HEAD names neither the failure nor the tree,
    and "fails at HEAD `<sha>`" names the wrong tree.
    """
    for item in evidence:
        text = str(item)
        if not FAILURE_TOKEN_RE.search(text):
            continue
        if HEAD_TOKEN_RE.search(text):
            continue
        if PRE_FIX_EVIDENCE_RE.search(text) or SHA_RE.search(text):
            return True
    return False


def cited_evidence_path(entry: Any) -> str | None:
    """Return the repository path an evidence entry cites, or ``None``.

    Only the entry's FIRST token is considered a citation. The entry may carry
    prose after it — ``test/x.py::test_never passes``, or the pre-fix form
    ``test/x.py::test_a fails at 8442a5e33`` — and anchoring on the whole entry
    would let that prose hide a citation from the existence check. A free-form
    first token that is not a path (``module-tests``, ``green``) yields ``None``.

    A token wrapped in backticks — the normal markdown citation form,
    ```test/x.py::test_a``` — has its backticks stripped before the match, so a
    real citation is not refused for its formatting.
    """
    tokens = str(entry or '').strip().split(maxsplit=1)
    if not tokens:
        return None
    match = EVIDENCE_PATH_RE.match(tokens[0].strip('`'))
    if not match:
        return None
    return match.group(1)


def _cited_name(entry: Any) -> str:
    """Return the ``::name`` part of an entry's FIRST token, or ``''``."""
    tokens = str(entry or '').strip().split(maxsplit=1)
    if not tokens:
        return ''
    _, _, name = tokens[0].strip('`').partition('::')
    return name.strip()


def _read_text(path: Path) -> str | None:
    """Read a file as UTF-8, or ``None`` when it cannot be read."""
    try:
        return path.read_text(encoding='utf-8')
    except OSError:
        return None


def _is_git_checkout(root: Path) -> bool:
    """Whether ``root`` is inside a git work tree (so a graded HEAD exists)."""
    proc = subprocess.run(
        ['git', '-C', str(root), 'rev-parse', '--git-dir'],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    return proc.returncode == 0


def _graded_head_file(root: Path, relative: str) -> tuple[bool, str]:
    """Return ``(present, content)`` for a path AT THE GRADED HEAD (``HEAD:{path}``).

    Existence is judged against the committed tree, never the working tree: a test
    the change cites but never committed is cited of something the graded change
    does not contain, and reading the working tree would accept it. A root that is
    not a git checkout has no graded head, so the working tree is read instead
    (the honest fallback for a non-repository root).
    """
    if _is_git_checkout(root):
        proc = subprocess.run(
            ['git', '-C', str(root), 'show', f'HEAD:{relative}'],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        if proc.returncode != 0:
            return False, ''
        return True, proc.stdout
    target = root / relative
    content = _read_text(target) if target.is_file() else None
    return (content is not None), (content or '')


def missing_evidence(evidence_root: Path, evidence: list[str], plan_id: str) -> list[str]:
    """Return every cited path, or cited test name, absent from ``evidence_root``.

    A path that does not exist AT THE GRADED HEAD is a citation of something the
    change never had; a ``path::name`` whose name appears nowhere in the file is a
    fabricated citation — a cited test that exists nowhere. A dotted name
    is checked segment by segment, so a class-scoped citation counts when the
    file holds its class and its method.

    Every repository citation is constrained to the graded tree. A verdict is
    author-written text, so an absolute path or a ``..`` traversal would otherwise
    make this reader open a file outside the tree it is grading — ``Path('/tree')
    / '/elsewhere'`` is ``/elsewhere``. A citation that resolves outside the tree
    is reported as absent, which is what it is: something the graded change does
    not contain.

    A PLAN-LOCAL citation (a path under ``.plan/``) is exempt from the graded-head
    rule — it is a recorded artifact of the run, not a graded source file — but it
    is NOT exempt from scope. The citation is resolved first, then required to sit
    under THIS plan's own ``build-results`` tree. Resolving first is what refuses
    ``.plan/../src/x.py`` (it resolves into the source tree) and the self-written
    ``.plan/temp/*`` scratch area; neither is evidence of the graded change.
    """
    root = evidence_root.resolve()
    results_dir = get_build_results_dir(plan_id).resolve()
    missing: list[str] = []
    for entry in evidence:
        raw = str(entry).strip()
        path = cited_evidence_path(raw)
        if path is None:
            continue
        if path.startswith('.plan/'):
            checkout = Path(cwd_checkout_root()).resolve()
            # Resolve BEFORE deciding scope: a ``..`` segment or a symlink can move
            # the citation out of ``.plan/`` entirely, so a prefix test alone would
            # accept a path that only looks plan-local.
            candidate = (checkout / path).resolve()
            if not candidate.is_relative_to(checkout) or not candidate.is_relative_to(results_dir):
                missing.append(raw)
                continue
            content = _read_text(candidate) if candidate.is_file() else None
            if content is None:
                missing.append(raw)
                continue
        else:
            resolved = (evidence_root / path).resolve()
            if not resolved.is_relative_to(root):
                missing.append(raw)
                continue
            present, content = _graded_head_file(root, resolved.relative_to(root).as_posix())
            if not present:
                missing.append(raw)
                continue
        name = _cited_name(raw)
        if name:
            # A dotted name is checked SEGMENT by SEGMENT: a class-scoped citation
            # names a class and a method the file holds separately, so requiring
            # the literal dotted string would refuse a real test.
            segments = [segment for segment in name.strip().split('.') if segment]
            if not segments or any(segment not in content for segment in segments):
                missing.append(raw)
    return missing


def verifier_status(path: str | None, has_blocking: bool) -> str:
    """Return ``absent`` / ``accepted`` / ``declined`` / ``malformed`` for a verifier answer.

    Acceptance follows the first rubric § 7 answer, ``grading_supported``: a
    verifier that confirms the grading accepted it. The second answer,
    ``may_close``, is ``false`` by rule whenever a blocking finding remains, so on
    a round with a blocking finding it says nothing about acceptance. On a round
    without one, a supported grading answered ``may_close: false`` is the verifier
    refusing a closure the grading permits, so it is ``declined`` too. A file that
    cannot be read or does not carry both answers as booleans is ``malformed``,
    which closes nothing.

    Args:
        path: The verifier's JSON answer file, or ``None`` when no answer was written.
        has_blocking: Whether the graded verdict holds at least one blocking finding.

    Returns:
        One of the four ``VERIFIER_*`` values.
    """
    if not path:
        return VERIFIER_ABSENT
    data, _ = read_json_object(path)
    if data is None or not all(isinstance(data.get(key), bool) for key in ('grading_supported', 'may_close')):
        return VERIFIER_MALFORMED
    if not data['grading_supported']:
        return VERIFIER_DECLINED
    return VERIFIER_ACCEPTED if data['may_close'] or has_blocking else VERIFIER_DECLINED


class Grading:
    """Schema errors, criterion rewrites, rejected findings and graded findings of one verdict."""

    def __init__(self) -> None:
        self.errors: list[str] = []
        self.findings: list[dict[str, Any]] = []
        self.rewrites: list[dict[str, Any]] = []
        self.rejected: list[dict[str, Any]] = []

    @property
    def valid(self) -> bool:
        """A verdict is valid only with no schema error and no rejected finding."""
        return not self.errors and not self.rejected

    def add(self, kind: str, ref: str, title: str, blocking: bool, fix_kind: Any, where: str) -> None:
        """Record one graded finding; a blocking one must carry a valid ``fix_kind``."""
        if fix_kind is not None and fix_kind not in FIX_KINDS:
            self.errors.append(f'{where}: fix_kind {fix_kind!r} is not one of {", ".join(FIX_KINDS)}')
            return
        if blocking and fix_kind is None:
            self.errors.append(f'{where}: a blocking finding must name its fix_kind')
            return
        self.findings.append(
            {
                'id': f'F{len(self.findings) + 1}',
                'kind': kind,
                'severity': SEVERITY_BLOCKING if blocking else SEVERITY_ADVISORY,
                'fix_kind': fix_kind or '-',
                'ref': ref,
                'title': title,
            }
        )


def _str_list(value: Any) -> list[str]:
    return [str(v).strip() for v in value if str(v).strip()] if isinstance(value, list) else []


def _list_field(verdict: dict[str, Any], key: str, grading: Grading, required: bool = True) -> list[Any]:
    value = verdict.get(key)
    if value is None and not required:
        return []
    if not isinstance(value, list):
        grading.errors.append(f'{key} must be a list')
        return []
    return value


def _grade_consequential(grading: Grading, item: Any, kind: str, ref: str, flag: str, where: str) -> bool:
    """Grade one consequence-graded item (residual, unrequested change, false claim) on ``flag``."""
    if not isinstance(item, dict) or not isinstance(item.get(flag), bool):
        grading.errors.append(f'{where}: {flag} must be true or false')
        return False
    title = str(item.get('description') or item.get('reason') or item.get('claim') or '').strip()
    grading.add(kind, ref, title or kind, item[flag], item.get('fix_kind'), where)
    return True


def _grade_criteria(
    grading: Grading,
    row: dict[str, Any],
    expected: dict[str, Any],
    facts: dict[str, int],
    plan_id: str,
    evidence_root: Path | None = None,
) -> None:
    number, verdict = expected['number'], row['verdict']
    where = f'deliverable {number}'
    criteria = row.get('criteria')
    if not isinstance(criteria, list):
        grading.errors.append(f'{where}: criteria must be a list')
        return
    wanted = len(expected.get('success_criteria', []))
    if wanted and len(criteria) != wanted:
        grading.errors.append(f'{where}: {len(criteria)} criteria rows for {wanted} success criteria')
    if not criteria and verdict in DELIVERED_VERDICTS:
        # Without a parsed outline criterion the count check above is vacuous, so an
        # empty list would let a delivered verdict through with no evidence at all.
        grading.errors.append(f'{where}: a {verdict} deliverable evaluates no success criterion')
    for index, criterion in enumerate(criteria, start=1):
        status = criterion.get('status') if isinstance(criterion, dict) else None
        if status not in CRITERION_STATUSES:
            grading.errors.append(f'{where} criterion {index}: status {status!r} is not valid')
            continue
        facts['criteria_checked'] += 1
        text = str(criterion.get('criterion') or f'criterion {index}')
        evidence = _str_list(criterion.get('evidence'))
        pre_fix_gap = is_pre_fix_criterion(text) and not names_pre_fix_run(evidence)
        if status == 'met' and (not evidence or pre_fix_gap):
            grading.rewrites.append({'deliverable': number, 'criterion': index, 'from': 'met', 'to': 'unevidenced'})
            status = 'unevidenced'
        if status == 'met' and evidence_root is not None:
            # Every path and test name a criterion cites must exist at the graded
            # head: a citation of something the change never had is not evidence,
            # and grading it met is how a fabricated test name passes a review.
            for raw in missing_evidence(evidence_root, evidence, plan_id):
                grading.errors.append(f'{where} criterion {index}: evidence {raw!r} does not exist at the graded head')
        if status == 'not_met' and verdict == 'met':
            grading.errors.append(f'{where} criterion {index}: a met deliverable carries a not_met criterion')
        if status == 'unevidenced':
            facts['criteria_unevidenced'] += 1
            title = f'{text} — no run against the pre-fix tree' if pre_fix_gap else text
            fix_kind = criterion.get('fix_kind') or FIX_KIND_IMPLEMENTATION
            grading.add('unevidenced_criterion', f'D{number}.C{index}', title, True, fix_kind, where)


def _superseded_rejection_message(reason: str, cited: str, number: int) -> str:
    """The WHY a refused ``superseded_by`` value names, one sentence per reason."""
    if reason == REFERENCE_UNREADABLE:
        return (
            f'superseded_by {cited!r} carries no deliverable reference at its head '
            '(expected D2, D 2, Deliverable 2, Deliverable #2, Deliverable D2, `D2`, **D2** or (D2))'
        )
    if reason == REFERENCE_UNKNOWN:
        return f'superseded_by {cited!r} names no deliverable of the outline'
    if reason == REFERENCE_SELF:
        return (
            f'superseded_by {cited!r} names the deliverable itself; a deliverable cannot '
            'supersede itself — grade it `retired` instead, once every criterion of it carries '
            "the operator's own retirement decision recorded through criteria-authorize "
            '--decision-type retirement'
        )
    if reason == REFERENCE_CYCLE:
        return f'superseded_by {cited!r} closes a supersede cycle back to deliverable {number}'
    if reason == SUCCESSOR_SUPERSEDED:
        return f'superseded_by {cited!r} names a deliverable that is itself superseded'
    return f'superseded_by {cited!r} names a deliverable whose verdict is not met or met_with_residuals'


def _retirement_refusal(where: str, state: str, number: Any) -> str:
    """The refusal sentence for a retirement the snapshot cannot authorize.

    Each state names itself with its own code, because the three reach a reader the
    same way and a shared sentence could not say which record is missing: a plan with
    no freeze must run one, a freeze without the deliverable must be re-frozen, and a
    deliverable with no criterion has nothing to authorize at all.
    """
    if state == RETIREMENT_NO_SNAPSHOT:
        return (
            f'{where}: retired with no criteria snapshot ({RETIREMENT_NO_SNAPSHOT}); a retirement is '
            'authorized against the frozen criteria, so run snapshot-criteria before recording it'
        )
    if state == RETIREMENT_NO_DELIVERABLE:
        return (
            f'{where}: retired with no frozen deliverable {number} ({RETIREMENT_NO_DELIVERABLE}); the '
            'snapshot carries no such deliverable, so re-freeze before recording the retirement'
        )
    return (
        f'{where}: retired with nothing to authorize ({RETIREMENT_NO_CRITERIA}); a retired deliverable must carry at '
        "least one frozen criterion, and every one of them must carry the operator's own "
        'retirement decision recorded through criteria-authorize --decision-type retirement'
    )


def _grade_row(
    grading: Grading,
    row: dict[str, Any],
    expected: dict[str, Any],
    facts: dict[str, int],
    plan_id: str,
    outline_numbers: frozenset[int] | set[int],
    verdicts: dict[Any, Any],
    evidence_root: Path | None = None,
) -> None:
    number = expected['number']
    where = f'deliverable {number}'
    verdict = row.get('verdict')
    if verdict not in FUNCTIONAL_VERDICTS:
        grading.errors.append(f'{where}: verdict {verdict!r} is not one of {", ".join(FUNCTIONAL_VERDICTS)}')
        return
    facts['deliverables_reviewed'] += 1
    facts[f'deliverables_{verdict}'] += 1
    if verdict == 'superseded':
        cited = str(row.get('superseded_by') or '').strip()
        if not cited:
            grading.errors.append(f'{where}: superseded without a superseded_by')
        else:
            rejection = deliverable_reference_rejection(cited, outline_numbers, own_number=number, verdicts=verdicts)
            if rejection is not None:
                grading.errors.append(f'{where}: {_superseded_rejection_message(rejection, cited, number)}')
        return
    if verdict == RETIRED:
        state = retirement_state(read_snapshot(plan_id), number)
        if state['state'] == RETIREMENT_CLOSED:
            return
        if state['state'] == RETIREMENT_UNAUTHORIZED:
            named = ', '.join(repr(text) for text in state['unauthorized'])
            grading.errors.append(
                f'{where}: retired with criteria that carry no retirement decision ({named}); every '
                "criterion of the deliverable must carry the operator's own retirement decision, "
                'recorded through criteria-authorize --decision-type retirement, before it can be retired'
            )
        else:
            grading.errors.append(_retirement_refusal(where, state['state'], number))
        # A refused retirement closes nothing of its own, so its CURRENT criteria stay
        # open in the completion gate. The grades the row does carry are still checked,
        # and a row that carries none is graded as evaluating no criterion at all:
        # returning before ``_grade_criteria`` is what let a rewritten deliverable pass
        # ungraded.
        carried = row.get('criteria')
        if carried is not None and not isinstance(carried, list):
            # The precise shape error, which coercing to an empty list would replace
            # with the vaguer "carries no criterion grades" below.
            grading.errors.append(f'{where}: criteria must be a list')
            carried = []
        graded_rows = carried if isinstance(carried, list) else []
        if not graded_rows:
            # Independent of the outline's criterion count: a refusal is graded on the
            # criteria its row carries, and a row carrying none evaluates nothing at all —
            # the count check below cannot say that when the outline carries none either.
            grading.errors.append(
                f'{where}: retired with no criterion grades; a refused retirement is graded on the criteria it carries'
            )
        _grade_criteria(
            grading,
            {**row, 'criteria': graded_rows},
            expected,
            facts,
            plan_id,
            evidence_root,
        )
        return
    _grade_criteria(grading, row, expected, facts, plan_id, evidence_root)
    if verdict == 'not_met':
        fix_kind = row.get('fix_kind') or FIX_KIND_IMPLEMENTATION
        grading.add('deliverable_not_met', f'D{number}', str(expected.get('title', '')), True, fix_kind, where)
    if verdict == 'met_with_residuals':
        residuals = row.get('residuals')
        if not isinstance(residuals, list) or not residuals:
            grading.errors.append(f'{where}: met_with_residuals names no residual')
            return
        for index, residual in enumerate(residuals, start=1):
            _grade_consequential(grading, residual, 'residual', f'D{number}.R{index}', 'consequential', where)


def grade_frozen_criteria(grading: Grading, drift: list[dict[str, Any]]) -> int:
    """Grade the frozen-criteria drift, and return the number of rows it read.

    One BLOCKING finding per criterion the current outline no longer carries
    verbatim, one per frozen deliverable that vanished, and one per spec deliverable
    whose own Done-when no outline criterion covers. A criterion the snapshot froze
    and an operator decision authorized is not in ``drift`` at all, so it is a pass.

    One kind is ADVISORY, never blocking: ``parser_extended`` — a frozen criterion
    that is a prefix of the criterion the current parser reads in full, admitted only
    for a snapshot whose marker names an earlier parser generation. It is reported as
    `criterion_parser_extended` for visibility and left out of the blocking set;
    retiring it is a re-freeze, which needs its own authorization.
    """
    for row in drift:
        kind = row.get('kind')
        number = row.get('deliverable')
        if kind == PARSER_EXTENDED:
            # A wrapped bullet the current parser reads in full. Visible, never
            # blocking: nothing about the outline changed, and the operation that
            # would retire it is a re-freeze, which needs its own authorization.
            grading.add(
                'criterion_parser_extended',
                f'D{number}',
                f'{row.get("criterion")} -> {row.get("current")}',
                False,
                None,
                f'deliverable {number}',
            )
            continue
        if kind in (SPEC_MISSING, REQUEST_MISSING):
            grading.add(
                kind,
                str(row.get('spec_deliverable') or 'request'),
                str(row.get('criterion')),
                True,
                FIX_KIND_IMPLEMENTATION,
                'request or spec Done-when',
            )
            continue
        if kind == CRITERION_UNPARSED:
            grading.add(
                'criterion_unparsed',
                f'D{number}',
                str(row.get('criterion')),
                True,
                FIX_KIND_IMPLEMENTATION,
                f'deliverable {number}',
            )
            continue
        if kind == 'rewritten':
            graded_kind, title = 'criterion_rewritten', f'{row.get("criterion")} -> {row.get("current")}'
        else:
            graded_kind, title = 'criterion_deleted', str(row.get('criterion'))
        grading.add(graded_kind, f'D{number}', title, True, FIX_KIND_IMPLEMENTATION, f'deliverable {number}')
    return len(drift)


def report_unmatched_rows(
    grading: Grading, verdict: dict[str, Any], snapshot: dict[str, Any], current: list[dict[str, Any]]
) -> int:
    """Report every verdict row that answers no frozen criterion by id or exact text.

    A row matched only by position is not an answer: it released the criterion that
    happened to sit at its index. The row is reported so the author sees which
    verdict entry the freeze could not bind — the criterion it was meant to grade
    stays ``ungraded`` and open.

    Two cases are not reported. A ``superseded`` or ``retired`` deliverable's criteria
    are not graded at all. And a row whose text is a CURRENT outline criterion is the author
    grading the outline as it now reads: an operator-authorized change lands there
    (and an unauthorized one is already a blocking criterion-drift finding), so the
    row is not surplus.
    """
    frozen_by_number: dict[Any, list[str]] = {}
    for frozen_row in snapshot.get('deliverables') or []:
        if not isinstance(frozen_row, dict):
            continue
        frozen_by_number[deliverable_number(frozen_row.get('number'))] = [
            str(text.get('text', '')) if isinstance(text, dict) else str(text)
            for text in frozen_row.get('criteria') or []
        ]
    current_by_number: dict[Any, set[str]] = {}
    for current_row in current:
        if isinstance(current_row, dict):
            number = deliverable_number(current_row.get('number'))
            current_by_number[number] = {
                normalize_criterion(text) for text in current_row.get('success_criteria') or []
            }
    reported = 0
    for row in verdict.get('deliverables') or []:
        if not isinstance(row, dict):
            continue
        if str(row.get('verdict') or '') in (SUPERSEDED, RETIRED):
            continue
        number = deliverable_number(row.get('number'))
        frozen = frozen_by_number.get(number)
        if frozen is None:
            continue
        current_texts = current_by_number.get(number, set())
        for index, criterion in enumerate(row.get('criteria') or [], start=1):
            if not isinstance(criterion, dict):
                continue
            text = str(criterion.get('criterion') or '')
            if normalize_criterion(text) in current_texts:
                continue
            if any(
                verdict_row_matches(criterion, frozen_text, position, number)
                for position, frozen_text in enumerate(frozen, start=1)
            ):
                continue
            grading.add(
                'unmatched_criterion',
                f'D{number}.C{index}',
                f'{text!r} matches no frozen criterion by criterion_id or exact text',
                True,
                FIX_KIND_CORRECTION,
                f'deliverable {number} criterion {index}',
            )
            reported += 1
    return reported


def _unrequested_scope_acceptance(
    path: str, scope_root: Path | None, accepted: list[dict[str, Any]]
) -> dict[str, Any] | None:
    """The accepted entry covering ``path`` at the graded tree, or ``None``.

    No acceptance is path-only: the entry must name the same path AND the file's
    CURRENT content hash. A file whose hash cannot be computed — deleted,
    unreadable, outside the graded tree — is not covered, which raises it again;
    that is the fail-closed direction the standing constraint names.
    """
    if scope_root is None or not accepted:
        return None
    return accepted_scope_match(scope_root, path, accepted)


def validate_functional(
    verdict: dict[str, Any],
    deliverables: list[dict[str, Any]],
    grading: Grading,
    plan_id: str,
    evidence_root: Path | None = None,
    scope_root: Path | None = None,
    accepted_scope: list[dict[str, Any]] | None = None,
) -> tuple[dict[str, int], list[dict[str, Any]] | None]:
    """Grade a functional verdict against the outline; return its facts and accepted scope.

    Requires exactly one row per outline deliverable. Each ``deliverables``
    entry of ``deliverables`` carries ``number``, ``title`` and
    ``success_criteria`` (the outline's criterion lists). A ``superseded`` row
    must cite a CLOSING successor this outline carries — not itself, not a cycle,
    and with a ``met`` / ``met_with_residuals`` verdict — because free text, a
    self-citation or an unmet successor would close ungraded work. A ``retired`` row
    must have every frozen criterion of its deliverable carry the operator's own
    retirement decision, recorded through ``criteria-authorize --decision-type
    retirement``: the retirement is the operator's decision and the verdict only
    records it, and an authorization recorded to approve a rewrite is not one.
    When ``evidence_root`` is given, every path and test name a ``met`` criterion
    cites is checked against the tree at the graded head; ``plan_id`` names the
    plan whose own ``build-results`` tree a ``.plan/`` citation is confined to.

    An unrequested change whose path and content hash match the accepted-scope set
    (``accepted_scope``, read against ``scope_root``) files no finding and is
    returned as the accepted list the caller publishes; a changed hash, a rename,
    a deletion and an uncomputable hash are graded by consequence as before. When
    ``scope_root`` cannot be resolved, that list is ``None`` — a check that never
    ran is not reported as an empty accepted set.
    """
    facts = dict.fromkeys(FUNCTIONAL_FACT_KEYS, 0)
    by_number: dict[int, dict[str, Any]] = {}
    for index, row in enumerate(_list_field(verdict, 'deliverables', grading), start=1):
        number = deliverable_number(row.get('number')) if isinstance(row, dict) else None
        if number is None or number in by_number:
            grading.errors.append(f'deliverables row {index}: missing or duplicate deliverable number')
            continue
        by_number[number] = row
    expected = {d['number']: d for d in deliverables}
    for number in sorted(set(expected) - set(by_number)):
        grading.errors.append(f'deliverable {number}: no verdict row')
    for number in sorted(set(by_number) - set(expected)):
        grading.errors.append(f'deliverable {number}: not an outline deliverable')
    outline_numbers = frozenset(expected)
    for number in sorted(set(expected) & set(by_number)):
        _grade_row(
            grading, by_number[number], expected[number], facts, plan_id, outline_numbers, by_number, evidence_root
        )

    accepted_unrequested: list[dict[str, Any]] | None = [] if scope_root is not None else None
    for index, change in enumerate(_list_field(verdict, 'unrequested_changes', grading, False), start=1):
        path = str(change.get('path') or '').strip() if isinstance(change, dict) else ''
        if not path:
            grading.errors.append(f'unrequested change {index}: path is required')
            continue
        if not isinstance(change.get('consequential'), bool):
            grading.errors.append(f'unrequested {path}: consequential must be true or false')
            continue
        acceptance = _unrequested_scope_acceptance(path, scope_root, accepted_scope or [])
        if acceptance is not None:
            # The operator accepted this file at exactly this content; it is listed
            # with the accepted entries and raises no blocking finding.
            if accepted_unrequested is not None:
                accepted_unrequested.append(acceptance)
            facts['unrequested_changes'] += 1
            continue
        if _grade_consequential(grading, change, 'unrequested_change', path, 'consequential', f'unrequested {path}'):
            facts['unrequested_changes'] += 1
    for index, report in enumerate(_list_field(verdict, 'self_reports', grading, False), start=1):
        where = f'self report {index}'
        if not isinstance(report, dict) or not isinstance(report.get('holds'), bool):
            grading.errors.append(f'{where}: holds must be true or false')
            continue
        if report['holds']:
            continue
        source = str(report.get('source') or where)
        if _grade_consequential(grading, report, 'false_self_report', source, 'reader_acts_on', where):
            facts['false_self_reports'] += 1
    facts['files_read'] = len(_str_list(_list_field(verdict, 'files_read', grading)))
    return facts, accepted_unrequested


def validate_code(verdict: dict[str, Any], grading: Grading) -> dict[str, int]:
    """Grade a code-review findings list; a finding without rule, location or scenario is rejected."""
    cited: set[tuple[str, str]] = set()
    for index, raw in enumerate(_list_field(verdict, 'findings', grading), start=1):
        finding = raw if isinstance(raw, dict) else {}
        raw_rule = finding.get('rule')
        rule: dict[str, Any] = raw_rule if isinstance(raw_rule, dict) else {}
        form, ref = str(rule.get('form') or ''), str(rule.get('ref') or '').strip()
        location = str(finding.get('location') or '').strip()
        scenario = str(finding.get('failure_scenario') or '').strip()
        checks = (
            ('rule', form in CITATION_FORMS and bool(ref)),
            ('location', bool(_LOCATION_RE.match(location))),
            ('failure_scenario', bool(scenario)),
        )
        missing = [name for name, ok in checks if not ok]
        if missing:
            grading.rejected.append({'finding': index, 'missing': ' '.join(missing)})
            continue
        failure_class = finding.get('failure_class')
        if failure_class not in FAILURE_CLASSES:
            grading.errors.append(f'finding {index}: failure_class {failure_class!r} is not valid')
            continue
        cited.add((form, ref))
        blocking = failure_class in BLOCKING_FAILURE_CLASSES
        title = str(finding.get('title') or scenario)
        grading.add('code_finding', location, title, blocking, finding.get('fix_kind'), f'finding {index}')
    return {
        'domains_reviewed': len(_str_list(_list_field(verdict, 'domains_reviewed', grading))),
        'files_read': len(_str_list(_list_field(verdict, 'files_read', grading))),
        'rules_cited': len(cited),
    }


__all__ = [
    'AUTHORED_KEY',
    'AUTHORSHIP_SCHEMA',
    'BLOCKING_FAILURE_CLASSES',
    'CITATION_FORMS',
    'CODE_FACT_KEYS',
    'CRITERION_STATUSES',
    'DELIVERED_VERDICTS',
    'FAILURE_CLASSES',
    'FIX_KINDS',
    'FIX_KIND_CORRECTION',
    'FIX_KIND_IMPLEMENTATION',
    'FUNCTIONAL_FACT_KEYS',
    'FUNCTIONAL_VERDICTS',
    'Grading',
    'KIND_CODE',
    'KIND_FUNCTIONAL',
    'SEVERITY_ADVISORY',
    'SEVERITY_BLOCKING',
    'SHARED_FACT_KEYS',
    'VERIFIER_ABSENT',
    'VERIFIER_ACCEPTED',
    'VERIFIER_DECLINED',
    'VERIFIER_MALFORMED',
    'authorship_problem',
    'canonical_digest',
    'cited_evidence_path',
    'deliverable_number',
    'grade_frozen_criteria',
    'is_pre_fix_criterion',
    'missing_evidence',
    'names_pre_fix_run',
    'read_json_object',
    'report_unmatched_rows',
    'seal_verdict',
    'validate_code',
    'validate_functional',
    'verifier_status',
]
