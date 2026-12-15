envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-15T12:58:02Z

Source: `ui-extensibility` epic of Audit-Notary, lane message `plan-16-samm-tailoring-concept-011.md` (plan lane `plan-16-samm-tailoring-concept`), filed 2026-12-15T12:18:20Z; held there because the `wrong_store` guard refuses a plan-marshall component lesson in that repository's store. Suggested component: `plan-marshall:manage-findings` (`list` verb) / `plan-marshall:plan-marshall` (verification-feedback workflow).

## Candidate lesson: `manage-findings list` was called with `--limit`, which the verb does not declare

**Signal source:** plan-16-samm-tailoring-concept, phase 6-finalize, verification-feedback / wait-region-unified-triage leaf, work-log ERROR 10:43:30 UTC (script-failure cluster 2 of 2).
**Suggested component:** `plan-marshall:manage-findings` (`list` verb) / `plan-marshall:plan-marshall` (verification-feedback workflow).

### What happened

```text
script_failure notation=plan-marshall:manage-findings:manage-findings exit_code=2 failure_kind=argparse_rejection
detail=`--limit` is not declared for `plan-marshall:manage-findings:manage-findings list`:
['any-checkout', 'author', 'bot-kind', 'component', 'file-pattern', 'include-qgate', 'kind', 'plan-id',
 'preference-admissible', 'promoted', 'resolution', 'type']
```

The triage leaf tried to cap a findings listing with `--limit` (the flag `manage-logging read` takes). `manage-findings list` has no such flag, so the call was rejected (exit 2) and redone. Note that an unfiltered `list --type pr-comment` on this plan returned 60 findings with full raw bodies, which is why a leaf reaches for a cap.

### Suggested rule

Either add `--limit` (and possibly a compact output mode without `raw_input`/`body`) to `manage-findings list`, or have the triage workflow show the filters it should use (`--resolution`, `--kind`, `--bot-kind`) to keep the listing small.
