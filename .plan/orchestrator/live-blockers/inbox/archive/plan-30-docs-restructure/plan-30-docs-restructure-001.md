envelope_version=1
sender_type=plan
sender_id=plan-30-docs-restructure
epic=live-blockers
kind=finding
created=2026-12-04T11:32:58Z

## `verify-links` limits, and a plan that rebuilt the check by hand

Reported from a consumer repository: `cuioss/git-document-repository`, plan `plan-30-docs-restructure`, PR #104 (merged as `bd259b2`). Plugin `pm-documents` 0.1.2228, skill `ref-asciidoc`.

### Limits of `asciidoc verify-links`

Probed on 2026-12-04 with a fixture holding four broken references and one missing image.

1. **Image targets are not verified, and the result does not say so.** `image::absent.svg[]` produced no issue, was not counted (`total_links: 6` for the six `xref:`, `<<>>` and `link:` references) and `unchecked_link_classes` was empty. `broken_links: 0` therefore reads as clean while no image was looked at. The skill text says `unchecked_link_classes` names each class the checker deliberately does not verify.
2. **Markdown is not checked.** Documented: `.adoc` only. `README.md`, `AGENTS.md`, `CLAUDE.md` and other `.md` files of a repository get no link check.

What the probe confirmed as working: a missing `xref:` file, a missing anchor, an unknown `<<anchor>>` and a missing relative `link:` file are reported; a generated section id is accepted. On the consumer's documents: 1,236 links, 0 broken, 145 external URLs listed as unchecked.

### What it led to

The spec asked for a reference check as a test ("plain file reads", no new dependency) and, separately, named `pm-documents:ref-asciidoc` as the validator. No question put to the operator raised the overlap. The run hand-wrote a line-based AsciiDoc and Markdown reader of 738 lines and copied it into six modules (4,360 added lines). Each review round found another unhandled syntax form.

| Measure | Value |
|---|---|
| Wall time / idle / worked | 39h06m / 34h09m / 4h56m |
| Tokens (mixed populations) | 144M |
| Plan limits | 3.5M tokens, 240 minutes |
| Code review runs / functional review runs | 10 / 17 |

### Owner's decision (2026-12-04)

No unit test verifies AsciiDoc. Such tests are too unstable and cost more than they benefit. There is no CI integration for document checks either. In the consumer repository every such test is to be removed, the older ones that compare a table or listing of a document with the code included, and none is to be re-introduced.

### Suggested changes (proposals, not decisions)

- `verify-links`: verify local image targets, or list images in `unchecked_link_classes`.
- `verify-links`: say in the result that Markdown files below a checked directory were not examined, or check them.
- Spec, outline and Q-gate: never plan a unit test or a CI step that verifies AsciiDoc; document checks stay with the document skill, run on demand.
- A standing lesson of the form "a rule a spec states needs a test that fails when the rule is removed" must exclude documentation rules.
- Outline or Q-gate: raise a finding when a deliverable would rebuild what a configured skill already provides.
- Finalize: bound the review-and-fix rounds on one artifact and force a ship, cut or redesign decision when the findings do not converge.
