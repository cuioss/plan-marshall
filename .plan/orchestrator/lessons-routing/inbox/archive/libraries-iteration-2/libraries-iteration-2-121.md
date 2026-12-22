envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-21T14:34:01Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-07, plan-marshall plan plan-07-directory-contacts), inbox message plan-07-directory-contacts-002, created 2026-12-21T13:41:13Z.

# Candidate lesson 2/8: the outline missed test files that a changed contract breaks

## What happened

Deliverables changed public signatures and behaviour: attach takes Catalogs, create/bind/saveUnbound take contacts, PersonDirectory gains image, pseudonym refuses a pair without an entry, and initials are assigned on every attested write. The Q-Gates in 3-outline and 4-plan then found, one by one, test classes and documents that would no longer compile or pass but were not in any deliverable's affected files:

- 3-outline 9418cb: DirectorySecretsTest and IdentityScopeTest (signature change), plus attach callers.
- 3-outline 4334f6: git-directory/doc/extending.adoc not listed.
- 3-outline 8c5e36: over-coverage. The outline counted six PersonDirectory doubles, but a sweep found four.
- 4-plan 6b52ba (FirstLoginTest), 0917db (ErasureTest, IdentityScopeTest), f8fac8 (ConfirmationTest, PersonSaveTest, DirectorySecretsTest, DirectoryFixtures), 78b379 (ConfirmationTest byte-exact comparisons), 2252eb (git-store/doc/usage.adoc and five more documents).

Every finding was fixed before execution. It still took two outline passes and one plan pass to complete the footprint.

## Evidence

Q-Gate findings 9418cb, 4334f6, 8c5e36 (3-outline); 6b52ba, 0917db, f8fac8, 78b379, 2252eb (4-plan).

## What to do differently

When a deliverable changes a public signature, an interface or an observable behaviour, the outline runs a content sweep before it lists affected files. The sweep covers every caller, every implementer and every assertion of the old behaviour, in the tests and in the documents. Run it once, completely, across all modules. Also count implementers with the sweep, not from memory.
