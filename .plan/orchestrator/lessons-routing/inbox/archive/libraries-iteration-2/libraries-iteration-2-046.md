envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-16T16:35:29Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-03, plan-marshall plan plan-03-store-leftovers), inbox message plan-03-store-leftovers-001, created 2026-12-13T12:22:07Z.

# Candidate lesson: outline named test files that never used the double being replaced

- Source: Q-Gate finding bf7cbc (phase 3-outline, severity warning, resolution taken_into_account)
- File: git-store/src/test/java/de/cuioss/git/document/store/FailingSigningKeySource.java

## Observation

Deliverable 9 said ConcurrentWritersTest, DebugRecordReferencesTest, ExplicitSaveTest and FinalizeVersionTest "use the EasyMock double where they used FailingSigningKeySource". A content search showed that only StoreProvidersTest uses FailingSigningKeySource. The outline was corrected before task creation.

## Possible rule

When an outline says "replace X with Y in files A, B, C", confirm with a content search that each named file uses X before the deliverable is written.
