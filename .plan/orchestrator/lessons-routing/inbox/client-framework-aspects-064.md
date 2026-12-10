envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-10T07:37:31Z

component=plan-marshall:workflow-integration-sonar
category=bug

# sonar_rest search lists resolved issues too, so its rows are not the open-finding count

`sonar_rest search --project {key}` sends no `resolved=false` and lists resolved issues beside open ones, so its count and its rows are not the open-finding count; the open count is `sonar read_open_issues --project {key}`, and the search verb should filter, or say in its output that its rows include resolved issues.

## What happened

On 2026-11-21 the orchestrator of epic api-sheriff-seams asked whether the project had zero open Sonar findings. `sonar_rest search --project cuioss_TokenSheriff` returned 47 issues (44 code smells, 3 bugs; 5 critical, 24 major) with no status column, and a plan (PLAN-17, "Sonar debt to zero") was staged on them. The orchestrator then cross-checked: the merged tree already carried the fixes an archived epic's PLAN-23 (#855, 44 down to 1) had made (`ClientIpExtractorTest` parameterised, `NativeTokenValidatorProducerIT` without `assert true`), yet Sonar still listed their rules on those files. `sonar_rest.py` (`cmd_search`, plugin 0.1.2133) builds its query from `projects`, `ps`, and the optional `pullRequest`, `severities` and `types` only, so the Sonar API's default applies and resolved issues are returned. `sonar read_open_issues --project cuioss_TokenSheriff` answered `count_status: confirmed`, `open_issue_count: 1` (`java:S8714` in `BackChannelHttpBodyPhaseTest`). The staged plan was retired the same turn.

## Why it matters

- The two verbs answer the same question with 47 and 1; an agent that picks the search verb stages work for issues that are already closed.
- The output has no field that tells a resolved row from an open one, so the error cannot be seen from the rows.

## Rule

- To count open findings use `sonar read_open_issues` (it states `count_status`); `sonar_rest search` is for a listing and carries `resolved=false` or a status column.
- A count that disagrees with the last analysis of the same project is checked against the merged tree before work is staged on it.

## Context

- Component: `plan-marshall:workflow-integration-sonar` (`sonar_rest.py search`, `sonar.py read_open_issues`).
- Source: the orchestrator's own reading of 2026-11-21 (the verb's source at `skills/workflow-integration-sonar/scripts/sonar_rest.py:33-50` of plugin 0.1.2133, read, and the two verbs' answers). Whether a newer plugin's `search` filters was not read.

## Provenance

Routed 2026-12-10 from the TokenSheriff repository, epic `client-framework-aspects`. TokenSheriff lesson `2026-11-21-13-004` (created 2026-11-21, status active); removed there once this message is on main.
