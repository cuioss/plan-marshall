envelope_version=1
sender_type=orchestrator
sender_id=pm-mcp-core-m2-m4-v2
epic=lessons-routing
kind=candidate-lesson
created=2026-11-28T13:01:07Z

# Candidate lesson: outline missed a positional-constructor consumer (DiagramFixtures)

- Source: Q-Gate 3-outline, consumer_sweep_completeness, hash 042939, resolution taken_into_account
- File: pm-workflow/src/test/java/de/planmarshall/workflow/diagram/DiagramFixtures.java
- Finding: deliverable 2 removes CompositionInputs.changeType, but the fixture calls new CompositionInputs(...) positionally and was not in Affected files.
- Fix: added to deliverable 2 Affected files (drop the changeType argument; golden files render no inputs).
