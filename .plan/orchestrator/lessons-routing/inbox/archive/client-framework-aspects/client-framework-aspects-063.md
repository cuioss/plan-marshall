envelope_version=1
sender_type=orchestrator
sender_id=client-framework-aspects
epic=lessons-routing
kind=candidate-lesson
created=2026-12-10T07:37:30Z

component=plan-marshall:phase-5-execute
category=improvement

# A phase-5-execute leaf reads a deliverable with an undeclared get-deliverable --number flag at every re-entry

A phase-5-execute leaf that reads a deliverable calls `manage-solution-outline get-deliverable --number N`, which the verb does not declare, and repeats the rejection at every re-entry; the leaf's instructions carry no call for the verb, so either they should name `--deliverable-number` or the verb should accept the short name.

## What happened

In plan plan-15-final-fix-sweep (PR #940) the archived work log holds three argparse rejections of the same call (`work.log:164`, `:361` and `:383`, 2026-11-20T19:07:34Z, 20:05:25Z and 20:15:14Z, read): "`--number` is not declared for `manage-solution-outline get-deliverable`", the declared flags being `deliverable-number` and `plan-id`. Each came from a different phase-5-execute envelope entry that read a deliverable, so the correction of the first retry did not reach the next entry.

This is not new in this epic: the Watch in `epic.md` records the same invented `--number` flag in the drains of PLAN-03, PLAN-04, PLAN-07, PLAN-09, PLAN-10, PLAN-11 and PLAN-12, and now PLAN-15 (eight plans; the earlier counts are the orchestrator's own, taken from archived work logs). The verb's own documentation shows `--deliverable-number` (`manage-solution-outline/SKILL.md:171` and `:323` of plugin 0.1.2133, read); a search of the `phase-5-execute` and `execute-task` skills of 0.1.2133 finds no `get-deliverable` call at all, so the leaf that needs the deliverable builds the call from habit.

## Why it matters

- One wasted call per entry, at every plan, in the phase that is billed per envelope.
- The lesson that carried the class (2026-11-11-12-003) is not in the lessons store, so nothing a lane loads says it.

## Rule

- The phase-5-execute and execute-task instructions that read a deliverable show the exact call, `get-deliverable --plan-id {plan_id} --deliverable-number N`, or the verb declares `--number` as an alias of `--deliverable-number`.
- A work-log line for an argparse rejection names the declared flags it saw (it already does), and the next call of the same entry uses them.

## Recurrence

- Plan plan-16-statements-and-fixture-residuals (PR #945), the next plan after the lesson was stored: the same rejection twice, once at the first execute entry (`work.log:57`, 2026-11-21T17:19:51Z) and again at the re-entry (`:111`, 2026-11-22T11:54:18Z), 18 hours apart, each naming the declared flags `deliverable-number` and `plan-id` (read in the archived plan's log). The ninth plan in this epic's record; the correction of the first call did not reach the re-entry's envelope, which confirms the call is built from habit and not from a document. Source: inbox message plan-16-statements-and-fixture-residuals-007 of epic api-sheriff-seams, 2026-11-22.
- Plan plan-12-documentation-review-consolidation (PR #952, epic client-framework-aspects), 2026-11-23: the same rejection in a phase-5-execute entry (work log 2026-11-23T14:20:25Z, entry 6a94f5, exit_code=2, `failure_kind=argparse_rejection`): "`--number` is not declared for `...manage-solution-outline get-deliverable`", the declared flags again `deliverable-number` and `plan-id`. The lesson was already stored when the plan ran, and the call was still built from habit. Source: inbox message plan-12-documentation-review-consolidation-006 of epic client-framework-aspects, 2026-11-23.

## Context

- Component: `plan-marshall:phase-5-execute` (the deliverable read in the envelope entries) and `plan-marshall:manage-solution-outline` (`get-deliverable`).
- Source: inbox message plan-15-final-fix-sweep-010 of epic api-sheriff-seams, 2026-11-21, and the archived plan's work log (lines read). Whether a newer plugin's phase-5-execute docs show the call was searched in 0.1.2133 only.

## Recurrence 2026-12-07 (client-framework-aspects PLAN-17, PR #978)

A phase-5 execute envelope again called `manage-solution-outline get-deliverable --number N` (work log 6a94f5, 12:51:00Z, third execute dispatch); argparse refused it (declared: `--deliverable-number`, `--plan-id`). Recovered in-run (inbox jwks-rotation-publish-rule-and-readiness-009).

## Provenance

Routed 2026-12-10 from the TokenSheriff repository, epic `client-framework-aspects`. TokenSheriff lesson `2026-11-21-13-003` (created 2026-11-21, status active); removed there once this message is on main.
Possibly related, for dedup: client-framework-aspects-014; recurred on plan-11-resource-indicators (phase 4-plan, 2026-12-09).
