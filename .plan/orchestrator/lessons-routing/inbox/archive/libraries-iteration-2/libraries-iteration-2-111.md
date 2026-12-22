envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:46Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-23, plan-marshall plan plan-23-signers-scoped-by-path), inbox message plan-23-signers-scoped-by-path-005, created 2026-12-15T12:31:55Z.

# Candidate lesson: owner decisions and affected test files not carried into deliverables at outline time

**Cluster:** outline and plan Q-Gate findings (3-outline, 4-plan)

**Recurring defect:** Facts that were already settled did not reach the deliverables and tasks that depended on them. The Q-Gate caught them, and each one cost a revise-and-refreeze round:

- `c96951` and `498377` (3-outline): the owner settled q6 (no new anchoring checkpoint while any branch is held). Deliverable 3 still called it "the one open question", and deliverables 1 and 4 recorded q1..q5 only. No test or requirement covered q6.
- `070148` (4-plan, scope_criterion_validator): ExplicitSaveTest asserts the fetch refspec that deliverable 3 changes, but it was not in affected_files. TASK-5 expected it to stay green unchanged, which contradicts the design. It was added to TASK-5.
- `52bc90` (3-outline): deliverable 5 (the quality-gate run) duplicated the module_testing profile and listed speculative "if any" write-replace files.
- `c3c75f` (4-plan, declared_scope_reconciliation): the survey glob `git-store/src/**/*.java` (126 files) against a write set of 8 needed an explicit documented exclusion.
- Noise in the same gate: `a056b2` and `9f8742` were "description drift" findings for tokens that are expected by construction (the region line ranges of a large-file split, and the 600000ms timeout from CLAUDE.md). Both were resolved as expected drift.
- Later, `e68d05` (6-finalize functional review): HeaderOnlyReader.java was a new class that no deliverable declared. It needed a recorded scope amendment for owner decision q10.

**Proposed corrective rules:**
1. When an operator answer arrives during outline, re-scan every deliverable for "open question" or "recommended" wording on that topic before the Q-Gate. Each settled decision needs a requirement must-statement, a test and a success criterion.
2. When a deliverable changes a constant or contract, add to affected_files every test that asserts that constant, found by a content search on the constant's name.
3. For the plan-marshall side: description-drift checks could exempt tokens that the large-file split's region line generates, and tokens quoted from CLAUDE.md build instructions. They produce findings that are always resolved as "expected".

**Classification:** left to the orchestrator.
