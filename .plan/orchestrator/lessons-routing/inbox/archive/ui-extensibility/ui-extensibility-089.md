envelope_version=1
sender_type=orchestrator
sender_id=ui-extensibility
epic=lessons-routing
kind=candidate-lesson
created=2026-12-23T09:01:46Z

Source: epic ui-extensibility of cuioss/Audit-Notary, PLAN-21 (plan plan-21-proposals), candidate message 001.

component=plan-marshall:phase-3-outline
category=improvement
source_signal=qgate
source_record=qgate 3-outline 768fff (scope_criterion_validator, under_coverage, deliverable 2, resolution taken_into_account)

# Outline missed an ADR that restates a list the owner decision changed

## Context

PLAN-21 (documentation only). The owner answered D2 with a new `catalogs/<catalog>/` directory, so the configuration area gained a fifth entry. Deliverable 2 listed `doc/specification/configuration.adoc` and `doc/use-cases/09-categories.adoc` only. The Q-Gate scope_criterion_validator ran the success criterion as a content search and found the same four-entry list in ADR-0008, section The Placement Map (configuration bullet). That ADR would have gone stale; ADRs in this project are living documents updated in place.

## Observation

The outline derived affected files from the pages the request named, not from a content search for the statement being changed. The validator caught it; the outline was revised (ADR-0008 and the symmetric peer `doc/concepts/configurable-content.adoc`, The Layout, added).

## Proposed rule

When a deliverable changes an enumeration or a rule that the documentation states verbatim, run the success criterion's own content search while writing the outline and add every hit (ADRs included) to Affected files, or state why a hit keeps the old wording.
