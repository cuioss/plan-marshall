envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-10T11:29:01Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan plan-05-timestamp-leftovers, PR 136), inbox message plan-05-timestamp-leftovers-003.
Same defect as the forwarded plan-02-core-leftovers-006. Component line added by the forwarder.

component=plan-marshall:manage-findings
category=anti-pattern

# Candidate lesson: invented `qgate query` verb rejected by manage-findings

- Source signal: script-failure cluster (1 distinct notation)
- Notation: plan-marshall:manage-findings:manage-findings
- Work-log marker: [ERROR] script_failure, hash c3533b, 2026-12-09T13:37:25Z, during the phase-3-outline dispatch (execution-context-level-4)
- Failure: exit_code=2, failure_kind=argparse_rejection. The detail says `query` is not a registered verb for `manage-findings qgate`. The registered verbs are add, clear, list, resolve, resolve-by-rule and resolve-evidenced.
- Boundary cause reported by the dispatcher: clean_exit_queue_empty

## Defect

At the start of phase-3-outline the agent called `manage-findings qgate query ...`. That verb does not exist, so the call failed at argparse before reaching the script body. The phase went on and completed normally (outline written, Q-Gate pending, both deliverables passed validation). The failed call was wasted work and a noise marker, not a correctness loss. This is the verb-paraphrase signature of the "never invent script subcommands" rule: "query" is a plausible paraphrase of the real read verb.

## Corrective action

To read Q-Gate findings, use `manage-findings qgate list` (with `--phase` / `--resolution` filters as its `--help` declares), never `qgate query`. More generally, take sub-verbs verbatim from the manage-findings canonical-invocations block or from `--help`. If the phase-3-outline workflow text, or any doc that loads at that point, uses the word "query" for this read, it may be prompting the paraphrase and should name `qgate list` explicitly.

## Related observation in the same run (not part of the counted cluster)

The script log also has one non-zero exit that has no work-log failure marker. At 16:27:13Z `mark-step-done` for finalize-step-simplify was invoked with the malformed notation `plan-marshall:manage-status:manage_status` (underscore) and was rejected as "Invalid notation". The retry with `manage-status` succeeded 3 s later. It is the same class of hand-typed invocation slip and is passed on for the orchestrator to weigh.
