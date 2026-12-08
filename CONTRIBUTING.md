# Contributing to the quiz library

## Pack layout and identity

Store Markdown packs under `packs/{pl,en,es}/`. Choose a descriptive, stable ASCII kebab-case filename for new packs (recommended, not enforced). Do not rename existing files or change question text merely for cosmetic consistency: paths identify packs and question text identifies answer history.

Use exactly one nonempty H1 pack title, then nonempty H2 category headings and H3 questions. Every question belongs to a category; categories must contain questions and have unique names within the pack. Prefer short category names in the pack language; there is no prescribed number or universal category taxonomy.

Each question has 2–20 Markdown task-list options, with exactly one checked option. Answer texts must be distinct. Optional explanations use a Markdown blockquote. Use unindented ATX headings and top-level task-list answers; ordinary list items are not answers. Fenced code blocks are ignored by the structural validator. This validator checks the supported authoring subset, not the full runtime Markdown parser. Example:

```markdown
# Example
## Geography
### What is the capital of France?
- [x] Paris
- [ ] Rome

> Explanation: Paris is the capital of France.
```

## Manifest v1

Index every Markdown pack exactly once in root `manifest.json`. Each entry has a relative path, language (`pl`, `en`, `es`) matching its directory, and an array of unique tags. Supported tags: `law`, `technology`, `philosophy`, `space`, `science-fiction`, `general`, `history`, `science`, `chemistry`. Choose relevant existing tags; do not extend the taxonomy without application support.

The order of the `packs` array is the default display order (subject to Kapral favorites and alternate sorting). Preserve the agreed order of existing entries; choose the position of a new pack deliberately. The manifest uses schemaVersion 1, a nonempty name, and optional string author and description. The maximum lengths are 200 UTF-16 code units for name and author and 2048 for description. Duplicate JSON keys and nonstandard JSON constants are invalid.

Limits: 200 packs, 256 KiB manifest, 512 KiB per pack, 10 MiB overall, 1–10000 questions per pack. No unsafe paths or symlinks.

## Validation and publication

Run from the repository root:

```sh
python3 -m unittest discover -s tests -v
python3 scripts/validate.py
```

Both commands run in CI on pull requests and pushes to main. Validation errors block CI; cross-pack duplicate question text is a warning. Within a pack, duplicate questions and answers are errors. Comparisons normalize case and whitespace; they do not detect semantic equivalence. Review factual accuracy, plausible distractors and explanations separately.

Keep the reference packs unchanged unless a deliberate synchronized update is required; ordinary validation applies to them.

Submit changes in a PR, inspect diagnostics, and confirm CI before merging. Correct answers are public; do not publish confidential assessment content. See the [application format documentation](https://github.com/j4kub5/kapral/blob/main/docs/quiz-libraries.md) for runtime compatibility.
