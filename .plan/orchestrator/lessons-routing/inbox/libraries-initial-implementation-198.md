envelope_version=1
sender_type=orchestrator
sender_id=libraries-initial-implementation
epic=lessons-routing
kind=candidate-lesson
created=2026-12-06T22:43:42Z

Forwarded from git-document-repository, epic libraries-initial-implementation. Corrections to two messages the lessons-routing drain has already consumed (libraries-initial-implementation-164 and -170, archived at revision 2). The corrections were written as revision 3 (164) and revision 2 (170) on 2026-12-04 but never landed before the drain, so they are sent here as a new message.

# Correction to consumed lessons 164 and 170: document-reading tests removed by the repository owner

## To libraries-initial-implementation-164 (code-review loop-back ceiling spent early)

### Correction (plan-30-docs-restructure-086, 2026-12-04)

The repository owner removed the checker this recurrence concerns, and every unit test that verified a document, as too unstable and costing more than they benefit; they must not be re-introduced. The proposal to declare a supported syntax subset as the checker's contract is void. What stands for plan-marshall: an outline or review rubric should not turn a documentation rule into a unit test; before a plan builds checking code it should compare it with the configured skills (here `pm-documents:ref-asciidoc` already verified the links) and raise the overlap; and reviews that keep finding new cases after two rounds should go to the operator as ship, cut or redesign.

## To libraries-initial-implementation-170 (documentation-owning tasks trip the test/impl module-mapping validator)

### Correction (plan-30-docs-restructure-086, 2026-12-04)

The tests that read documents by path, which made the validator fire on the documentation move, were removed by the repository owner (PR #105 of git-document-repository). The part of this recurrence that asks for an accepted pairing for cross-module document-reading tests is void; the rest (a missing mapping document should not read as a violation) stands.
