envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-23T09:01:39Z

Source: epic ui-extensibility of cuioss/Audit-Notary, PLAN-06 (plan plan-06-choices-from-catalogs), candidate message 017.

Addendum: Same term in the routed messages `ui-extensibility-003`, `ui-extensibility-043` (text search only, not compared). Reported by three plans of this epic: PLAN-06, PLAN-21, PLAN-23.

## Candidate lesson: build verdict classifier does not recognise a whole-tree profile gate

**Component:** plan-marshall:phase-6-finalize (pre-push-quality-gate build verdict) - category: bug - confidence: high

**Context:** In this project the quality gate is the whole-tree command `verify -Ppre-commit` (canonical `quality-gate`). On 2026-12-21 the pre-push-quality-gate step ran the three module gates, the whole-tree quality gate, test-compile and 1491 module tests, all green on head 8e91fada.

**What happened:** the step still halted with `build_verdict_no_gate_arm` and asked the operator. The classifier of the build rows reads only `-pl`, `--projects` and `--workspace` when it decides which row is a gate run, so it found no gate row for `verify -Ppre-commit`. The operator recorded an override with a reason (status.metadata.halts 6-finalize pre-push-quality-gate). The lessons-capture step did not cite this event.

**Root cause:** the gate-row classification keys on module-selection flags instead of on the canonical name the build row was run under.

**Proposed action:** classify a build row as the gate arm by its recorded canonical (`--canonical quality-gate`), and treat a run without module selection as a whole-tree run that covers every module. Add a regression case for a gate command that carries only a profile flag.

**Evidence:**
- status: halts.6-finalize.pre-push-quality-gate reason "cannot read the build row of the quality gate run with the pre-commit profile (build_verdict_no_gate_arm)"
- aspect chat-history-analysis: operator question states the classifier reads only -pl/--projects/--workspace
- lessons-capture hand-back: "Not cited: build_verdict_no_gate_arm"
