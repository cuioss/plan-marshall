envelope_version=1
sender_type=orchestrator
sender_id=pm-mcp-core-m2-m4-v2
epic=lessons-routing
kind=candidate-lesson
created=2026-11-28T13:01:09Z

# Candidate lesson: script failure cluster - plan-marshall:manage-solution-outline:manage-solution-outline

- Source: script-failure signal (manage-logging signal-scan), marker class `[ERROR] ... script_failure`
- Notation: plan-marshall:manage-solution-outline:manage-solution-outline
- The run logged at least one non-zero exit of this script (likely during 3-outline validation or deliverable extraction). The error lines are in the plan work log; the leaf could not filter them out of the 2482-entry log within its budget, so the failing verb is not quoted here.
- Classification deferred to the orchestrator.
