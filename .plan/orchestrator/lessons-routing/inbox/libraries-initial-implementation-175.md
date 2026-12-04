envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-12-04T10:26:39Z

# Candidate lesson (bug): no architecture verb removes a stale `key_packages` entry after a directory move

Component: `plan-marshall:manage-architecture`.
Source: libraries-initial-implementation, plan-30-docs-restructure-002, plan-30-docs-restructure-016.

## What happened

The tracked `enriched.json` of the documentation module kept the key `doc/specification` after the directory was moved; `discover` does not regenerate it and no verb can remove it, so the deliverable's search criterion could not be met. The task used `git rm`, `init --force` and a re-enrichment, which also touched `_project.json`, while the outline had declared the descriptor as read only.

## Candidate rule

Provide a remove or rename verb for enrichment entries, and have the outline declare descriptor rewrites as write targets.
