---
name: docs-refcard
description: >-
  Turn a documentation project into polished, print-ready PDF reference cards
  ("refcards") in the fixed "keycap" house style — color-coded cards across
  columns with a header banner, code blocks, and commands/API rendered as
  monospace pills or keycaps. Use this skill WHENEVER the user wants to generate
  a PDF/HTML refcard, cheat sheet, or quick-reference FROM existing documentation
  — a folder of Markdown guides, a README, API docs, or a docs site — for ANY
  library, framework, CLI, or language (Rails, React, Postgres, Docker, kubectl,
  etc.). Trigger it when the user says "make a refcard/cheat sheet from these
  docs", "turn this documentation into a PDF card", "refcard for <topic> from the
  guide", or "same cheat-sheet style but from this project". For keyboard-shortcut
  sheets specifically, prefer the sibling `keycap-cheatsheet` skill; this one is
  tuned for command/API/code-heavy documentation.
---

# Docs Refcard

Generate a reference card (PDF + HTML) **from documentation** in a consistent,
attractive house style. The **style is fixed** (every card looks like part of one
set); only the **content** changes. Shares the visual language of the
`keycap-cheatsheet` skill, but the source is *docs* (Markdown/README/API), and
content is dominated by **commands, methods, config keys, and code** rather than
keyboard chords.

Workflow: **read the docs → curate a JSON content spec → run the renderer → present the PDF.**

## The look (what stays constant)

- Content is grouped into **color-coded cards**. Each card has a colored top
  border, a bold title, and an uppercase pill tag naming its group/component.
- A **header banner** with title, subtitle, and a small legend (top-right).
- **Single-column** A4 layout by default (best readability + text wrapping); a spec
  may set `page.columns` higher for a denser sheet. Cards never split across columns.
- **Syntax-highlighted code** — code blocks (dark theme) and command pills (light
  theme) are colored via Pygments. Language is auto-detected (Ruby/ERB/YAML/JSON/
  shell) per snippet; set `lang` explicitly on a `code` block or `cmd` row to force it.
- Three ways to show a "key" per row (the `kind` field):
  - `kind: "cmd"` → a **monospace pill** — the default for docs. Use for methods,
    commands, config keys, API calls: `params.expect(...)`, `bin/rails db:migrate`,
    `has_many`, `config.load_defaults 8.1`.
  - `kind: "keys"` → **keycaps** (one raised cap per character; `<mod>` = green cap,
    `{placeholder}` = purple italic cap). Use only for real keyboard shortcuts.
  - A card-level `code` block → lines in a dark monospace box, for a snippet that
    doesn't fit the key/desc row shape.

## How to build a refcard from documentation

1. **Read the source docs.** Point at the file(s): a Markdown card, a README
   section, an API page. If a docs *project* is given (e.g. a folder like
   `rails-8.1-cheatsheets/`), pick the doc(s) that match the requested topic.
   **Verify anything version-sensitive** against the primary source — accuracy is
   the whole point of a reference card.

2. **Curate — do not dump.** A refcard is *selective*. From a long doc, keep the
   30–70 highest-value entries a practitioner reaches for. Drop prose, "See also",
   and meta sections. Prefer the canonical method/command + a 3–7 word description.

3. **Write a JSON content spec** and save it as `content.json` next to your work
   (use the scratchpad dir for temp files). Schema:
   `references/content-schema.md`; a full worked example built from real docs:
   `references/example-rails-cli.json` — read it to see the shape, then adapt.
   Essentials:
   - `title`, `subtitle` (e.g. the library + version), optional `footer` (cite the source).
   - `palette`: map each group id → `{ "label": "...", "color": "#hex" }`. Use one
     group per component/area (e.g. `generators`, `db`, `console`).
   - `legend`: for a docs refcard, describe the row conventions, e.g.
     `{ "cap": "cmd", "cls": "", "text": "= command / method" }` plus a placeholder line.
   - `sections`: each is a card — `tool` (a palette id), `title`, optional `code`
     (dark block), and `rows`. Map **one doc `##` section → one card**.
   - Each row: `{ "keys": "…", "desc": "…", "kind": "cmd" }`. **Default to `"cmd"`**
     for docs; use placeholders `{arg}` inside a cmd string as plain text.

4. **Optional scaffold — `scripts/md_to_spec.py`.** To bootstrap from a Markdown
   card, run it to emit a *starter* spec (headings→cards, fenced code→`code`
   blocks, tables and `` - `code` — desc `` bullets→`cmd` rows). Then **edit the
   result down** — the converter over-includes on purpose; you curate. It is a
   time-saver, not the final artifact.
   ```bash
   python scripts/md_to_spec.py path/to/10-query-interface.md > content.json
   ```

5. **Render.**
   ```bash
   python scripts/render_refcard.py content.json out/rails-query-interface.pdf
   ```
   Writes the PDF and a sibling `.html`. Needs **playwright + chromium**
   (`pip install playwright && playwright install chromium`); if chromium is
   unavailable it still writes the `.html` (open/print to PDF from a browser).

6. **Present** the PDF path (and HTML fallback). Offer to batch more cards from
   the same project or tweak palette/columns.

## Batching a whole docs project

When asked to refcard an entire project, loop per source doc: build one
`content.json` per topic and render to `out/<nn>-<slug>.pdf`. Keep palette
group ids stable across cards so the set looks unified. Report the list of PDFs.

## Content conventions (docs-tuned)

- One doc `##` heading → one card; fold `###` into that card or make it a `note`.
- Rows are `kind: "cmd"` unless the row is a literal keyboard shortcut.
- Put multi-line examples in the card `code` block; keep rows to one-liners.
- Placeholders in a cmd render as plain text — write them readably, e.g.
  `find_each(batch_size: N)`, `belongs_to :author`.
- Color a card by its component/area, not per row; reuse group ids across the set.
- Always set `footer` to cite the source doc + version (e.g. "Rails 8.1 · guides.rubyonrails.org").
