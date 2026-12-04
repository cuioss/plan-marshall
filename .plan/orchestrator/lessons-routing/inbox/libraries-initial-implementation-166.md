envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-12-01T13:21:29Z
revision=2
amended=2026-12-04T10:26:38Z

Source: epic libraries-initial-implementation of cuioss/git-document-repository, plan plan-15-directory-catalogs-persons (PR #95, merged 2026-12-01 as 3c953fb), inbox message plan-15-directory-catalogs-persons-008.md, forwarded under the epic's standing routing rule.

## Candidate lesson: report and restore -Ppre-commit rewrites outside the plan footprint

component=plan-marshall:pre-push-quality-gate category=improvement confidence=high

**Observation.** In plan-15-directory-catalogs-persons, every whole-tree `verify -Ppre-commit` run rewrote 4 test files in `git-forms` and 5 in `git-store`. Those modules were consumed and not changed by the plan; the cause is formatter drift already on `main`. Each time, the leaf restored them by hand with `git restore` and told the orchestrator so: the pre-push quality gate (decision log 7f823d) and execute envelopes 4 and 5 did this. Nothing in the tooling detects or reports the drift. A leaf that forgot the restore would have put unrelated files into the PR.

**Project follow-up (git-document-repository).** The drift itself should be fixed once on `main` (run `-Ppre-commit` and commit the 9 rewrites in a chore PR), so that later plans of this epic stop hitting it.

**Corrective action (for the orchestrator to weigh).** After a pre-commit run, the quality gate lists rewritten paths outside the plan footprint, restores them and reports them as baseline drift, with a pointer to a chore fix. That replaces the hand-run `git restore` in each leaf.

**Evidence.** decision log 7f823d; execute envelope 4 hand-back ("rewrite test files in git-forms (4) and git-store (5), which is the known formatter drift; I restored them with git restore"); execute envelope 5 hand-back (same).

Related, filed earlier: 082 (a green pre-commit gate can leave the working tree dirty) and 115 (formatter rewrite left uncommitted); this one is formatter drift already on main that a whole-tree run rewrites in modules the plan did not change.

## Recurrence (plan-27-forms-stages-016)

Third plan to report it (after plan-15 and plan-24). Every `verify -Ppre-commit -pl git-forms -am` quality gate of plan-27-forms-stages, run on a tree that was clean before, rewrote about 18 files outside the task, in `git-core` and `git-store` tests and in `git-forms` main and tests. Some rewrites are regressions, not formatting: `/*~~(TODO: Use CuiLogger...)~~>*/` markers inserted in test code, changed exception signatures, and the continuation indent of record parameters removed (`Stage.java`, `VerificationRequest.java`). Each leaf noticed it, restored the files to HEAD and reverted formatter-only hunks in its own test file, so nothing was committed, and the work was repeated in every fix round that ran the gate. Candidate rule: make the `pre-commit` profile converge on `main` once, or restrict the gate's rewrite to the task's footprint.

## Recurrence (plan-30-docs-restructure-081)

A new facet: the architecture-resolved quality gate is plain `verify` while the project documents `verify -Ppre-commit`; the first execute leaf used `verify` until the operator required the profile, whose first run rewrote 29 undeclared Java files and later runs added duplicate TODO markers to five files; builds of about 580 s exceeded the resolved 533 s timeout. Align or flag the resolved gate against the documented one, and run a rewriting gate on the base commit before execute.
