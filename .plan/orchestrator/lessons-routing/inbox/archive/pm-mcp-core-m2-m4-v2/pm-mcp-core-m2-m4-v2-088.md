envelope_version=1
sender_type=orchestrator
sender_id=pm-mcp-core-m2-m4-v2
epic=lessons-routing
kind=candidate-lesson
created=2026-11-28T13:01:07Z

# Candidate lesson: outline missed a positional-constructor consumer (InstanceHeaderRecordsTest)

- Source: Q-Gate 3-outline, consumer_sweep_completeness, hash 4800bb, resolution taken_into_account
- File: pm-workflow/src/test/java/de/planmarshall/workflow/ast/InstanceHeaderRecordsTest.java
- Finding: deliverable 2 removes InstanceInputs.changeType, but the test calls new InstanceInputs(...) positionally and was not in Affected files.
- Fix: added to deliverable 2 Affected files (drop the changeType argument).
- Observation: same shape as the other record-component consumer misses of this outline.
