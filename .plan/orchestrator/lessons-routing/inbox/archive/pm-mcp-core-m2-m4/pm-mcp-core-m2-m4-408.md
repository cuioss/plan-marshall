envelope_version=1
sender_type=orchestrator
sender_id=pm-mcp-core-m2-m4
epic=lessons-routing
kind=candidate-lesson
created=2026-11-29T08:38:06Z

component=plan-marshall:phase-6-finalize
category=improvement

# Sweep the repo for a superseded rule once before the next review round

## Context

In plan-v2-193 a finalize fix task (TASK-8, from CodeRabbit finding e3706e) changed a rule that the specification states: a worker whose project root lies under the system temp directory no longer has the system temp directory in its write set. The code review then used its 3 rounds and 3 more rounds the operator granted. Each extra round found a new set of passages that still stated the old rule: a45678 (job-runtime spec lines 20 and 217-220), eb233c (four probe-workspace passages in two specs, ProbeWorkspace Javadoc and runtime-worker.adoc), and 6ed2b2 (job-runtime spec line 46). In round 6 the two reviewers also disagreed on two of three sentences.

## Root cause

Nothing in the fix-task path asks for a sweep of every statement of the rule being changed. The outline's documentation deliverable listed only the passages known at outline time, so the stale ones were found one review round at a time.

## Proposed action

When a triage fix task or a review fix changes a rule that a specification or developer guide states, add a step to that fix task: run one `architecture search --content` sweep for the old rule's wording (for example "every write set", "system temp", the affected path names) and fix or list every hit before the next code-review round. Record the sweep's pattern and hit count in the task, so the reviewer can check coverage instead of rediscovering it.

## Evidence

- aspect: chat_history_analysis - operator granted 3 extra code-review rounds, each finding a new stale-rule passage
- aspect: request_result_alignment - 10 files changed outside every declared deliverable surface, most of them spec and doc passages fixed in review rounds 4 to 6
- aspect: plan_efficiency - 6-finalize took 58% of 7.58M tokens; code-review fired 8 times and functional-review 9 times
