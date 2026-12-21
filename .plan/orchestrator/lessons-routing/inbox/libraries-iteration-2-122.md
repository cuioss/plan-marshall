envelope_version=1
sender_type=orchestrator
sender_id=libraries-iteration-2
epic=lessons-routing
kind=candidate-lesson
created=2026-12-21T14:34:02Z

Forwarded from git-document-repository, epic libraries-iteration-2 (plan PLAN-07, plan-marshall plan plan-07-directory-contacts), inbox message plan-07-directory-contacts-003, created 2026-12-21T13:41:22Z.

# Candidate lesson 3/8: the scope checks compare against the declared set only

## What happened

Two checks read only the outline's declared affected files. Neither used the change ledger's attribution of files to deliverables.

- The 5-execute scope-creep check fired three times (3b8992: 14 files, 2a3f76: 15 files, 6e4134: 16 files; threshold 5). It compared the whole branch diff with the declared files of the current fix task, so it flagged files that earlier deliverables had changed. All three were accepted as false signals.
- The functional-review verifier refused the closing round at 026a1700 (330cfe). It counted 10 files as unrequested changes. The validator attributes those files to deliverables 1 to 4 through the change ledger (first-login.svg, CatalogCheck, Catalogs, DirectoryConfiguration, ProfileImages, AuthoredWrites, CloneWrites, DraftReferences, StoreWriter with the new public discardDraft, ExplicitSaveTest). The operator had to close the review by hand after 7 rounds.

## Evidence

Q-Gate findings 3b8992, 2a3f76, 6e4134 (component plan-marshall:phase-5-execute:scope_creep_check) and 330cfe (functional-review-state).

## What to do differently

Tooling: the scope-creep check and the functional-review verifier should use the same attributed set the validator uses: the declared files plus the files the change ledger attributes to a deliverable. A fix task's check should compare only that task's own diff.

Plan side: when the outline grows during execution (a new helper, a new public method), add the file to the deliverable's affected files when you add it. Then no check has to rely on attribution.
