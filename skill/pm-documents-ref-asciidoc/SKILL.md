---
name: pm-documents-ref-asciidoc
description: AsciiDoc formatting, validation, link verification, and template creation workflows, plus the AsciiDoc review rules a code review cites
mode: workflow
compatibility: Adapted from plan-marshall marketplace (Claude Code native)
metadata:
  bundle: pm-documents
  skill: ref-asciidoc
---

# AsciiDoc Skill

## Enforcement

**Execution mode**: Select workflow and execute immediately using documented script commands.

**Prohibited actions:**
- Do not invoke scripts with arguments other than those documented in workflow steps
- Do not skip the manual verification step in verify-links workflow
- Do not modify AsciiDoc files without first running validate-format

**Constraints:**
- Run scripts EXACTLY as documented using `python3 .plan/execute-script.py pm-documents:ref-asciidoc:asciidoc ...`
- Always load documentation standards before executing format or validation workflows
- Use ref-documentation for content quality concerns; this skill covers syntax and format only

---

Standards and workflows for AsciiDoc formatting, validation, link verification, and document creation from templates.

**Note**: This skill covers AsciiDoc syntax and format. For content quality, tone, and review orchestration, use `pm-documents:ref-documentation`.

## Exit-code convention for every script call

The exit-code contract for every `python3 .plan/execute-script.py` call in this document — of EVERY notation, not only `manage-*` — is stated once in [`tools-script-executor/standards/exit-code-convention.md`](../../../plan-marshall/skills/tools-script-executor/standards/exit-code-convention.md); it is not restated here.

## Available Workflows

This skill provides five specialized workflows:

| Workflow | Purpose | Script Used |
|----------|---------|-------------|
| **format-document** | Auto-fix AsciiDoc formatting issues | `pm-documents:ref-asciidoc:asciidoc format` |
| **validate-format** | Validate AsciiDoc format compliance | `pm-documents:ref-asciidoc:asciidoc validate` |
| **verify-links** | Verify links and cross-references | `pm-documents:ref-asciidoc:asciidoc verify-links` |
| **create-from-template** | Create new document from template | Templates in templates/ |
| **refresh-metadata** | Update metadata and cross-references | Read + Edit |

## Workflow: format-document

Auto-fix common AsciiDoc formatting issues with safety features.

### What It Fixes

- Add blank lines before lists
- Convert deprecated `<<>>` syntax to `xref:`
- Fix header attributes
- Remove trailing whitespace

### Parameters

- `target` (required): File path or directory path
- `fix_types` (optional, default: "all"): Types of fixes: "lists", "xref", "headers", "whitespace", "all"

### Steps

**Step 1: Load Documentation Standards**

Read references/asciidoc-formatting.md

**Step 2: Discover Files**

If target is a file:
- Verify file exists and has `.adoc` extension

If target is a directory, run the canonical `manage-files discover` resolver and capture the returned `paths` array as the discovered file list. Filter out any path under a `target/` build directory afterwards.

```bash
python3 .plan/execute-script.py plan-marshall:manage-files:manage-files discover \
  --root {directory} \
  --glob "*.adoc" \
  --include-files
```

**Step 3: Run Auto-Formatter**

Build command with options:

- If `fix_types` is "all": omit the `-t` flag
- If `fix_types` is specific (e.g., "lists", "xref"): add `-t {fix_type}`

```bash
python3 .plan/execute-script.py pm-documents:ref-asciidoc:asciidoc format [-t {fix_type}] --path {target}
```

**Step 4: Parse Output**

Extract statistics:
- Files processed
- Files modified
- Issues fixed
- Fix details per file

**Step 5: Report Results**

```text
Format Fixes Applied to {target}
Files modified: {count}
Issues fixed: {count}
Changes applied: {list}
```

**Step 6: Validation (after changes applied)**

Run validation:

```bash
python3 .plan/execute-script.py pm-documents:ref-asciidoc:asciidoc validate --path {target}
```

---

## Workflow: validate-format

Validate AsciiDoc files for format compliance.

### What It Checks

- Section headers with blank lines
- Proper list formatting
- Blank lines before/after lists
- Code block formatting

### Parameters

- `target` (required): File path or directory path
- `apply_fixes` (optional, default: false): Apply automatic fixes
- `baseline_ref` (optional): Git ref to compare with, so that only the findings a change introduced are reported

### Steps

**Step 1: Load Documentation Standards**

Read references/asciidoc-formatting.md

**Step 2: Discover Files**

If target is a file:
- Verify file exists and has `.adoc` extension

If target is a directory, run the canonical `manage-files discover` resolver and capture the returned `paths` array as the discovered file list.

```bash
python3 .plan/execute-script.py plan-marshall:manage-files:manage-files discover \
  --root {directory} \
  --glob "*.adoc" \
  --include-files
```

**Step 3: Run Format Validation**

```bash
python3 .plan/execute-script.py pm-documents:ref-asciidoc:asciidoc validate --path {target}
```

If `baseline_ref` is given, append `--baseline-ref {baseline_ref}`. Its fields, statuses and matching rule are stated under [Canonical invocations → validate](#validate).

**Step 4: Parse Output**

Extract warnings matching `Line [0-9]+`:
- Categorize issues by type
- Track by file and line number

**Step 5: Apply Fixes (if requested)**

If apply_fixes=true:
- For each issue, read file context (±5 lines)
- Edit the file to fix the issue
- Track fixes applied

**Step 6: Re-Validate (if fixes applied)**

Re-run validator and compare:
- Before: {total_issues}
- After: {remaining_issues}
- Fixed: {fixed_count}

**Step 7: Generate Report**

```text
## AsciiDoc Format Validation Complete

**Status**: PASS | WARNINGS | FAILURES

**Summary**: Validated {file_count} file(s)

**Metrics**:
- Files validated: {count}
- Format issues found: {count}
- Issues fixed: {count}
- Issues remaining: {count}

**Issues by Category**:
- Blank line after header: {count}
- Blank line before list: {count}
- Other format violations: {count}

**Details by File**:
### {file_1}
- Line {N}: {issue description}
- Status: Clean | Issues remaining
```

---

## Workflow: verify-links

Verify all links and cross-references in AsciiDoc files.

### What It Verifies

- Cross-reference file links (xref:)
- Internal anchor references (<<anchor>> and `link:#anchor`)
- `link:` macros whose target is a relative file path
- Image references (`image::target[]` and `image:target[]`)
- Link formats and syntax

`broken_links` counts only the classes the checker verified and found broken: `<<anchor>>` references, `xref:` targets, `link:` macros whose target is a `#anchor`, `link:` macros whose target is a relative file path, and image targets that are relative local files. A zero is a measured zero for those classes alone — it is not full coverage. A live image is a reference too: it counts in `total_links`, and in `metrics.valid_links` only when its file was opened. A relative image target is resolved from the document, honouring a document-level `:imagesdir:` attribute the way Asciidoctor rebases it.

The result's `unchecked_link_classes` names each class the checker deliberately does not verify, with its class name, its count and its first occurrence: an external `link:` URL (the checker performs no network access), an absolute target (a leading `/` or `\`, which is not relative to the file), an attribute-bearing `link:` target (the checker does not substitute attributes), an external, attribute-bearing or absolute image target, a fragment on a non-AsciiDoc target (it reads anchors from AsciiDoc only), and a reference inside an inline example — one class per mask (`code-span`, `inline-passthrough`, `passthrough`, `pass-macro`). A reference the checker skipped as one of those masks is counted here rather than reported as examined: a `link:` or `xref:` macro, an image macro, a `<<anchor>>` cross-reference, and a `link:`/`xref:` macro whose target is itself wrapped in a mask (`link:++https://example.org/a_b++[x]`, `link:https://x/?q=+foo+[y]`) each appear under the class of the mask that hid it. A macro inside a comment or an escape is not a rendered macro at all, so it is neither verified nor counted as an unchecked link. A listing or literal block is skipped whole — and because such a block can switch macro substitution back on (`[subs="+macros"]`), a `link:` or image inside it may render: treat it as a manual check rather than as dead text. A delimited block that is never closed is reported as an `unreadable` issue naming its opening line, so the rest of the file is not silently skipped.

Directory mode names every population its scan did not examine beside `files_processed`, in `unexamined_files`: one row per class with its `count` and `first` path. The classes are `markdown` (Markdown files in the scanned scope, which this AsciiDoc grammar does not parse) and `target-path` (`.adoc` files under a `target` path component, which a recursive scan drops). The population follows the same discovery scope as the `.adoc` scan: `--recursive` includes subdirectories, otherwise only the directory itself is read. A directory with nothing skipped reports an empty list — a measured zero, not a missing field. File mode checks only the named `.adoc` file and reports an empty list.

A target the checker attempts to read or resolve — a file in the selected input set, a link target carrying a fragment, or any relative image target — that it cannot read (a directory named like an `.adoc` file or an image, a permission error, a non-UTF-8 file) is reported as an `unreadable` issue on that link or file with the reason, and the multi-file run continues with the other files' results. A fragment-less relative `link:` or `xref:` target that resolves and exists is not opened, so an unreadable file behind that name produces no issue; a relative image target IS opened to confirm it can be read, and a target that cannot be resolved into a path or stat-ed, fragment or not, is still reported `unreadable`.

### Parameters

- `target` (required): File path or directory path
- `fix_links` (optional, default: false): Fix broken links

### Steps

**Step 1: Load Documentation Standards**

Read references/asciidoc-formatting.md

**Step 2: Discover Files**

If target is a file:
- Verify file exists and has `.adoc` extension

If target is a directory, run the canonical `manage-files discover` resolver and capture the returned `paths` array as the discovered file list.

```bash
python3 .plan/execute-script.py plan-marshall:manage-files:manage-files discover \
  --root {directory} \
  --glob "*.adoc" \
  --include-files
```

**Step 3: Setup Report Directory**

```bash
mkdir -p target/asciidoc-link-verifier
```

**Step 4: Run Link Verification**

```bash
python3 .plan/execute-script.py pm-documents:ref-asciidoc:asciidoc verify-links --file {file_path} --report target/asciidoc-link-verifier/links.md
```

`--file` takes an `.adoc` file. A file of any other type is refused with the `no_files` error instead of being reported as link-free — the grammar is AsciiDoc's, so a Markdown file is not checked by this step at all.

For directories:
```bash
python3 .plan/execute-script.py pm-documents:ref-asciidoc:asciidoc verify-links --directory {directory} --recursive --report target/asciidoc-link-verifier/links.md
```

**Step 5: Parse Report**

Read `target/asciidoc-link-verifier/links.md` and extract:
- Broken file links, including a live image target whose file is absent
- Broken anchors
- Format violations
- Unchecked link classes (`unchecked_link_classes`), with each class's count and first occurrence — record the disposition of each: an external URL is not fetched, an absolute target is not relative to the file, an attribute-bearing target is not substituted, an external, attribute-bearing or absolute image target is not opened, a fragment on a non-AsciiDoc target is not read for anchors, and a masked reference is not verified. Check every `code-span` reference by hand: a backtick span can still allow macro substitution, so it may render a live link.
- `unexamined_files` — each population directory mode did not examine (`markdown`, `target-path`), with its class, count and first path. Report them beside `files_processed`; a clean AsciiDoc result never implies they were checked.
- `unreadable` issues — a target the checker could not read or resolve, reported with its reason rather than swallowed.

**Step 6: Manual Verification (CRITICAL)**

For each "broken" link reported:
1. Extract target path
2. Resolve absolute path: `realpath {relative_target_path}`
3. Verify by reading the target file
4. If file EXISTS but script reported broken: Report false positive
5. If file NOT FOUND: Confirm broken

**Step 7: Fix Internal Anchors (if approved)**

For missing anchors:
1. Search for matching section header
2. Add anchor ID: `[#anchor-id]` before header
3. Apply the edit

**Step 8: Generate Report**

```text
## AsciiDoc Link Verification Complete

**Status**: PASS | WARNINGS | FAILURES

**Summary**: Verified links in {file_count} file(s)

**Metrics**:
- Files verified: {count}
- Broken file links: {count}
- Broken anchors: {count}
- Issues fixed: {count}

**Details by File**:
### {file_1}
- Line {N}: xref to {target} - {status}
- Line {N}: anchor <<{id}>> - {status}
```

---

## Workflow: create-from-template

Create new AsciiDoc documents from predefined templates.

### What It Creates

- Standard specification documents
- README files
- How-to guides

### Parameters

- `type` (required): standard|readme|guide
- `name` (required): Document name (used in title and filename)
- `path` (optional): Output path (default: inferred from type)

### Steps

**Step 1: Validate Parameters**

```text
If type not in [standard, readme, guide]:
  Error: "Invalid type. Use: standard, readme, guide"

If name is empty:
  Error: "Name is required"
```

**Step 2: Determine Output Path**

```text
If path not specified:
  standard → standards/{name}.adoc
  readme   → {name}/README.adoc or README.adoc
  guide    → docs/{name}.adoc
```

**Step 3: Load Template**

Read template from templates/:
- standard → templates/standard-template.adoc
- readme   → templates/readme-template.adoc
- guide    → templates/guide-template.adoc

**Step 4: Substitute Placeholders**

Replace template placeholders:
- `{{TITLE}}` → Formatted name
- `{{PROJECT_NAME}}` → Name
- `{{GUIDE_TITLE}}` → Formatted guide title
- `{{DESCRIPTION}}` → Empty (user fills in)
- `{{SHORT_DESCRIPTION}}` → Empty (user fills in)
- `{{PURPOSE}}` → Empty (user fills in)

**Step 5: Write File**

Create the file at the output path.

**Step 6: Validate Created File**

Execute validate-format workflow on new file.

**Step 7: Report Result**

```text
Document Created: {output_path}
Type: {type}
Status: Valid format

Next steps:
1. Edit {output_path} to fill in content
2. Run ref-asciidoc validate-format workflow on {output_path} to validate
```

---

## Workflow: refresh-metadata

Update metadata, fix cross-references, and refresh table of contents.

### What It Does

- Updates document metadata
- Fixes broken cross-references
- Regenerates table of contents

### Parameters

- `target` (required): File or directory

### Steps

**Step 1: Discover Files**

If target is a file: `files = [target]`.

If target is a directory, run the canonical `manage-files discover` resolver and capture the returned `paths` array as the discovered file list (recursive `**` pattern).

```bash
python3 .plan/execute-script.py plan-marshall:manage-files:manage-files discover \
  --root {target} \
  --glob "**/*.adoc" \
  --include-files
```

**Step 2: Analyze Metadata**

For each file:
- Check header attributes (:toc:, :sectnums:, etc.)
- Identify missing or outdated metadata

**Step 3: Analyze Cross-References**

```text
Execute verify-links workflow
Collect: broken internal references
```

**Step 4: Fix Cross-References**

For each broken reference:
1. Search for target content by title/anchor
2. If found at new location: Update reference
3. If not found: Report for manual review

**Step 5: Update Metadata**

Apply the edits:
- Ensure standard header attributes present
- Fix attribute formatting

**Step 6: Generate Report**

```text
Metadata Refresh Complete

Files processed: {count}

Updates Applied:
- Metadata fixed: {count}
- Cross-references fixed: {count}
- Headers updated: {count}

Manual Review Needed:
- {file}: {reason}
```

---

## Reference Documents

All reference material is in the `references/` directory:

| Reference | Purpose | When to Load |
|-----------|---------|--------------|
| `asciidoc-formatting.md` | AsciiDoc format rules | Format/validation workflows |
| `readme-structure.md` | README structure patterns | README files |

## Workflow Documents

All workflow procedures are in the `workflow/` directory:

| Workflow | Purpose | When to Load |
|----------|---------|--------------|
| `link-verification.md` | Link verification protocol with manual Read verification | Link workflows |

## Scripts

Script: `pm-documents:ref-asciidoc` → `asciidoc.py`

| Subcommand | Description |
|------------|-------------|
| `stats` | Generate documentation statistics |
| `validate` | Validate AsciiDoc files for compliance |
| `format` | Auto-fix AsciiDoc formatting issues |
| `verify-links` | Verify links and cross-references |
| `classify-links` | Classify broken links to reduce false positives |

**Usage Examples:**
```bash
# Generate statistics
python3 .plan/execute-script.py pm-documents:ref-asciidoc:asciidoc stats -f json --directory /path/to/docs

# Validate formatting
python3 .plan/execute-script.py pm-documents:ref-asciidoc:asciidoc validate --path /path/to/file.adoc

# Format files
python3 .plan/execute-script.py pm-documents:ref-asciidoc:asciidoc format -t all --path /path/to/docs

# Verify links
python3 .plan/execute-script.py pm-documents:ref-asciidoc:asciidoc verify-links --directory /path/to/docs
```

## Review Rules

The review rules of the documentation domain for AsciiDoc formatting and cross-references — what a code review looks for in a changed `.adoc` file. The block follows the harvestable block contract — see [`review-rubric.md` § 10 "Harvestable review-rule blocks"](../../../plan-marshall/skills/phase-6-finalize/standards/review-rubric.md) for its rules, which are not restated here.

- A list with no blank line before it, so AsciiDoc renders the items as a continuation of the preceding paragraph instead of a list.
- A link to another document written as a Markdown link (`[text](file.adoc)`) instead of an `xref:`, so AsciiDoc renders the literal brackets and no link.
- An `xref:` whose target file or anchor does not exist after the change, so the rendered link leads nowhere.
- A delimited block (`----`, `====`, `|===`) whose closing delimiter is missing or does not match the opening one, so the rest of the document renders inside the block.
- A section heading that skips a level (`==` followed directly by `====`), so the renderer warns and the table of contents places the section under the wrong parent.

## Canonical invocations

The canonical argparse surface for `asciidoc.py`. The plugin-doctor `missing-canonical-block` rule checks that this section is PRESENT, matching its heading only — the body is never read; `manage-invocation-invalid` derives its accept-set from a live `--help` walk rather than from this section. Consuming docs xref this section by name instead of restating the command inline. See [`pm-plugin-development:plugin-script-architecture` cross-skill-integration.md](../../../pm-plugin-development/skills/plugin-script-architecture/standards/cross-skill-integration.md) § "Script invocation in documentation". Long flags are shown; several subcommands additionally accept short aliases (`-f`, `-d`, `-i`, `-t`, `-b`).

### stats

```bash
python3 .plan/execute-script.py pm-documents:ref-asciidoc:asciidoc stats \
  [--directory DIRECTORY] [--format {console,json}] [--details]
```

### validate

```bash
python3 .plan/execute-script.py pm-documents:ref-asciidoc:asciidoc validate \
  [--path PATH] [--format {console,json}] [--ignore IGNORE_PATTERNS] [--baseline-ref REF]
```

Without `--baseline-ref` the verb reports every finding of the files it reads: `status` is `success` when there is none and `non_compliant` otherwise.

`--baseline-ref REF` compares each file with its state at a git commit and reports only the findings that are absent there. `REF` names one commit: a branch, a tag, a commit id or an expression such as `HEAD~1`. The old content is read from git's object store, so the working tree and the index stay untouched.

| Field | Content with `--baseline-ref` |
|-------|-------------------------------|
| `status` | `non_compliant` when a new finding exists; otherwise `undecided` when a file could not be read at the ref; otherwise `success` |
| `baseline_ref`, `baseline_commit` | The ref as given and the commit it names |
| `summary.total_findings` | Every finding of the files as they stand. Old findings stay visible here and in the other `summary` totals, which keep their meaning |
| `summary.new_findings` | The findings absent at the ref |
| `summary.undecided_findings` | The findings of files that could not be read at the ref |
| `files` | Only files with a new finding, each with `file`, `errors`, `warnings` and its new `issues` |
| `undecided_files` | Files whose findings could not be compared, in the same shape |
| `unreadable_at_ref` | Every file that could not be read at the ref, with its `reason`, whether or not it has findings now |

**Matching rule.** A finding is matched by its file, its type and its content, never by its line number, so an old finding that moved is not new. The content is the attribute of a `missing_header`, the list type with the full list line and the full line before it of a `list_formatting`, and the `reference` of a `deprecated_xref`: the text from the first `<<` to the last `>>` of its line, reported once per line. Equal findings are matched by count: a second copy of an old finding is new, and the last copy in the file is the one reported.

- A file the ref does not hold has only new findings. The path is compared as it is, so this includes a renamed file.
- A file is unreadable at the ref when git fails while reading it, when it is not UTF-8 text or not a regular file, or when its path lies inside a submodule or below a symbolic link there.
- An error reports no finding: `not_a_git_repository` for a path outside a git working tree, `unknown_baseline_ref` for a `REF` that names no commit, `baseline_unreadable` for a commit whose tree git cannot list, and `git_failed` when git cannot be run or times out before the files are compared.

### format

```bash
python3 .plan/execute-script.py pm-documents:ref-asciidoc:asciidoc format \
  [--path PATH] [--type {all,lists,xref,whitespace}] [--no-backup]
```

### verify-links

```bash
python3 .plan/execute-script.py pm-documents:ref-asciidoc:asciidoc verify-links \
  [--file FILE] [--directory DIRECTORY] [--recursive] [--report REPORT]
```

The link grammar is AsciiDoc's. File mode therefore accepts an `.adoc` file only: any other extension (a `.md` file, an extensionless file) is refused with the `no_files` error the directory mode returns for a directory holding no `.adoc` file, rather than parsed into a clean `total_links: 0` over a file the grammar cannot read. A Markdown file needs a Markdown link grammar, which this checker does not implement.

### classify-links

```bash
python3 .plan/execute-script.py pm-documents:ref-asciidoc:asciidoc classify-links \
  [--input INPUT] [--output OUTPUT] [--pretty]
```
