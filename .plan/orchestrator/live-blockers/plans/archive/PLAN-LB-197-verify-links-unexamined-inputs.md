# PLAN-LB-197: verify-links reads image targets and names what it did not examine

epic: live-blockers
workstream: WS-06

> Staged plan spec — one shippable unit of work, ready for hand-off.
> Source: inbox finding `plan-30-docs-restructure-001` (reported from the consumer repository `cuioss/git-document-repository`, its PR #104; items "Limits of `asciidoc verify-links`" 1 and 2 and suggested changes 1 and 2), verified against HEAD.
> This spec is SELF-SUFFICIENT: the emitted command is a one-line pointer and carries no brief.

## Objective

`asciidoc verify-links` reports `broken_links: 0` over a document whose `image::` target does not exist, because it never reads an image macro and names no unchecked class for it. In directory mode it also scans `*.adoc` only, so Markdown files below the directory, and `.adoc` files under a path with a `target` component, are skipped with nothing in the result to say so. A caller reads that result as a clean documentation set. Make the checker open local image targets, class the ones it does not open, and report every population it skipped beside the one it checked.

## Deliverables

1. The extractor reads block `image::target[...]` and inline `image:target[...]` macros as references of their own type, under the same comment, delimited-block and inline-mask rules as the existing link forms, so a live image is a reference and a masked image example is counted under its mask class.
   - Skills: pm-dev-python:python-core, plan-marshall:ref-code-quality
   - Persona: implementer
2. A live image target is classed like a link target and checked: a URL, an attribute-bearing or an absolute-path target is named under `unchecked_link_classes` and never opened; a relative local target is resolved from its document and reported `broken` when the file is absent and `unreadable` when it cannot be resolved or read; images count in `total_links` and in `valid_links` only when opened.
   - Skills: pm-dev-python:python-core, plan-marshall:ref-code-quality
   - Persona: implementer
3. Directory mode reports every population it did not examine beside `files_processed`: Markdown files below the directory, and `.adoc` files dropped by the `target` path-component rule, each as a row with its class, count and first path; a directory with none reports an empty list, a measured zero.
   - Skills: pm-dev-python:python-core, plan-marshall:ref-code-quality
   - Persona: implementer
4. `ref-asciidoc/SKILL.md`, the link-verification workflow's link types and the documentation guidebook state that images are checked, which image targets are classed unchecked, and that the result names the files it skipped.
   - Skills: pm-plugin-development:plugin-architecture
   - Persona: documenter
5. Tests cover a missing, a present, an external, an attribute-bearing and an absolute image target, a block and an inline form, a masked image example, a Markdown file beside `.adoc` files, a `target` path component, and a directory with nothing skipped.
   - Skills: pm-dev-python:pytest-testing, pm-dev-python:python-core, plan-marshall:ref-code-quality
   - Persona: module-tester

Done when: a document whose `image::absent.svg[]` names a file that does not exist reports one `broken` issue carrying its file, line and target, fails at `8852e16b5`; the same document with the image file present reports no issue and counts the reference in `total_links`, fails at `8852e16b5`; an image whose target is a URL, carries an attribute reference or is an absolute path is named under `unchecked_link_classes` and is never reported `broken`, fails at `8852e16b5`; a directory holding one `.adoc` file and two `.md` files reports a Markdown row of count 2 with the first path under its unexamined-files list, fails at `8852e16b5`; a directory holding only `.adoc` files reports an empty unexamined-files list, holds at `8852e16b5`.

## Standing Constraints

- ADR-019: a target the checker could not resolve or read is `unreadable`, never absent or clean, and a population it skipped is reported with its count, never omitted. A zero is a measured zero.
- The checker stays a plain file read: no network access, no new dependency, no second AsciiDoc parser beside the existing masks. Image grammar is shared with `_cmd_stats.py` where that file already reads `image::`, not copied.
- No change to how an anchor, an `xref:` or a `link:` target is read or reported.
- The result fields that exist today keep their names and meaning; a new field is added beside them.
- A document check stays an on-demand skill action. This plan adds no unit test that verifies the content of a project's documents and no CI step for document checks: its tests exercise the checker against fixtures only.

## Claim Labels

- OBSERVED: the extractor reads `<<anchor>>`, `xref:` and `link:` forms and no image macro — read at `marketplace/bundles/pm-documents/skills/ref-asciidoc/scripts/_cmd_verify_links.py` § `_extract_from_file` (the four `re.finditer` loops); a content sweep for `image::` over the inventory (3780 files, none unreadable, not truncated) names `_cmd_stats.py` among the scripts of the skill and not `_cmd_verify_links.py`
- OBSERVED: `unchecked_link_classes` is documented as "one row per class the checker deliberately does not verify" and no class names an image — read at `marketplace/bundles/pm-documents/skills/ref-asciidoc/scripts/_cmd_verify_links.py` § `summarise_unchecked_link_classes` and the class constants at the top of the module
- OBSERVED: directory mode collects `*.adoc` only and drops a path with a `target` component, and the result carries `files_processed` and no count of anything skipped — read at `marketplace/bundles/pm-documents/skills/ref-asciidoc/scripts/_cmd_verify_links.py` § `cmd_verify_links`
- OBSERVED: file mode already refuses a non-`.adoc` file with `no_files`, so the Markdown gap is directory mode only — read at the same `cmd_verify_links` § (the `path.suffix != '.adoc'` branch)
- OBSERVED: a `link:` or `xref:` target is resolved from the containing file's directory and a missing one is `broken` — read at `marketplace/bundles/pm-documents/skills/ref-asciidoc/scripts/_cmd_verify_links.py` § `_resolve_target` and `_target_exists`
- HYPOTHESIS: a relative image target resolves against the document's `:imagesdir:` attribute when it declares one, and otherwise against the file's directory — confirm/refute at the Asciidoctor image macro reference and `marketplace/bundles/pm-documents/skills/ref-asciidoc/scripts/_cmd_stats.py` § image counting (verify-at-outline)
  - verdict: corroborated | checked_at: 993c3356948c9353e706f426758a0af66f6d294b | by: live-blockers/analyze | rescoped: n/a | evidence: _cmd_verify_links.py:354-360 sets and unsets imagesdir outside blocks and comments; :446-447 rebases a relative image target onto it, else the target resolves from the document directory.
- HYPOTHESIS: `_cmd_stats.py` already carries an image grammar this plan can share instead of writing a second one — confirm/refute at `marketplace/bundles/pm-documents/skills/ref-asciidoc/scripts/_cmd_stats.py` § `image::` (verify-at-outline)
  - verdict: contradicted | checked_at: 993c3356948c9353e706f426758a0af66f6d294b | by: live-blockers/analyze | rescoped: no | evidence: _cmd_stats.py at base 8852e16b5 counts images with len(re.findall(r'image::', content)) and holds no target grammar; the shared grammar was newly created in _image_macros.py:17. The lane absorbed this in the implementation, not in the spec text.
- HYPOTHESIS: `classify-links` and the review-orchestration workflow consume issue types and descriptions, so a new `broken` image issue needs no change there — confirm/refute at `marketplace/bundles/pm-documents/skills/ref-asciidoc/scripts/_cmd_classify_links.py` § classification (verify-at-outline)
  - verdict: corroborated | checked_at: 993c3356948c9353e706f426758a0af66f6d294b | by: live-blockers/analyze | rescoped: n/a | evidence: _cmd_classify_links.py:11-24 categorizes a broken issue by its link string alone, so a broken image issue needs no change there; the file is untouched in the merge. A # in the link still downgrades it to likely-false-positive (:14), a layer-3 minor.
- HYPOTHESIS: the reporter's probe (a fixture of four broken references and one missing image; `total_links: 6`, empty `unchecked_link_classes`, plugin 0.1.2228) reproduces at HEAD — not re-run here; confirm/refute by running `verify-links` over such a fixture at outline (verify-at-outline)
  - verdict: unverifiable | checked_at: 993c3356948c9353e706f426758a0af66f6d294b | by: live-blockers/analyze | rescoped: n/a | evidence: The reporter's six-link probe reproduces only by running verify-links over such a fixture; the analysis reads and does not run. The lane's progress file reports the image part reproduced at base and the full probe not re-run.
- Verify-first clause: settle at outline the `:imagesdir:` resolution rule and whether `total_links` includes images or a separate figure carries them; a refutation of the `:imagesdir:` hypothesis re-scopes deliverable 2.

## Expected Surface

- OBSERVED: `marketplace/bundles/pm-documents/skills/ref-asciidoc/scripts/_cmd_verify_links.py`
- HYPOTHESIS: `marketplace/bundles/pm-documents/skills/ref-asciidoc/scripts/_cmd_stats.py` (swept: the file exists and carries one `image::` match; verify-at-outline)
- HYPOTHESIS: `marketplace/bundles/pm-documents/skills/ref-asciidoc/scripts/_cmd_classify_links.py` (swept: the file exists; verify-at-outline)
- OBSERVED: `marketplace/bundles/pm-documents/skills/ref-asciidoc/SKILL.md`
- OBSERVED: `marketplace/bundles/pm-documents/skills/ref-asciidoc/workflow/link-verification.md`
- OBSERVED: `marketplace/bundles/pm-documents/skills/ref-documentation/references/repository-documentation-guidebook.md`
- OBSERVED: `test/pm-documents/ref-asciidoc/test_asciidoc.py`
- OBSERVED: `test/pm-documents/ref-asciidoc/fixtures/link-verify/`

## Dependencies and Sequencing

- Depends on: none
- Overlaps with: none (no staged or live spec of this epic declares a `pm-documents` path)
- Adjacent to: the finding's proposals on the outline, the Q-gate and finalize round-bounding (a finding when a deliverable rebuilds what a configured skill provides; a ship-or-cut decision when review findings do not converge) are design asks for the plan lifecycle and are not part of this plan; the consumer repository's removal of its own document tests is that repository's decision

## Hand-Off Command

```text
/plan-marshall-runbook-lane plan=.plan/orchestrator/live-blockers/plans/PLAN-LB-197-verify-links-unexamined-inputs.md
```

## Write-Boundary

The plan implementing this spec touches only its own repository source and tests. It creates
and edits NO file under `.plan/orchestrator/` other than its own
`inbox/{sender}-{seq}` message — the orchestrator owns every other ledger write — and reports
its outcome through its PR and its inbox message. See
`persona-plan-orchestrator/standards/orchestration-model.md` § Ledger Write-Boundary.
