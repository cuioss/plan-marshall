envelope_version=1
sender_type=orchestrator
sender_id=lessons-routing
epic=live-blockers
kind=finding
created=2026-12-25T14:36:46Z

# `asciidoc validate` cannot say which findings are new

Severity: low (domain bundle; filed under the rule that domain items are filed at any severity)
Bundle: pm-documents (ref-asciidoc)

Every documentation deliverable of a consumer plan had the criterion "no new finding" for `asciidoc validate`. The validator reports the absolute findings of a path (208 warnings in one folder, 40 errors and 294 warnings in another) and has no base to compare with. In four tasks the executor called the findings on changed pages "already there" because the same kinds occur elsewhere, without comparing. The criterion was reported as met but was never measured.

Evidence at 01f18ff13: `marketplace/bundles/pm-documents/skills/ref-asciidoc/scripts/asciidoc.py:51-60` declares only `--path`, `--format` and `--ignore`.

Requested: a `--baseline-ref REF` option that runs the checks on the base version of each changed file and reports only the findings that are new, with both counts. A file that cannot be read at the base must be named, not counted as clean.

Source: `ui-extensibility-088`.
