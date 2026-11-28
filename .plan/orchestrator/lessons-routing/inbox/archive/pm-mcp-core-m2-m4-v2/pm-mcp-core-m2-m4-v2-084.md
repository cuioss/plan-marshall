envelope_version=1
sender_type=orchestrator
sender_id=pm-mcp-core-m2-m4-v2
epic=lessons-routing
kind=candidate-lesson
created=2026-11-28T13:01:06Z

# Candidate lesson: weakened-test finding for removed rules (CompositionRuleEvaluatorTest)

- Source: Q-Gate 6-finalize, functional-review, hash 886d55, resolution accepted (operator, 2026-11-27)
- File: pm-workflow/src/test/java/de/planmarshall/workflow/plan/CompositionRuleEvaluatorTest.java
- Finding: 7 assertions gone from Families changeTypeExempt, codeChangeTypeControl, footprintDisjoint, footprintIndeterminateControl, footprintWithCodeControl (removed rules report-change-type and footprint_disjoint); realized_footprint no_code_delta cases added.
- Disposition: accepted - deliberate removal of two composition rules; replacement cases added.
