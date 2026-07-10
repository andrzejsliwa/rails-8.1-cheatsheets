---
name: keycap-cheatsheet
description: >-
  Generate polished, print-ready cheat sheets as PDF (and HTML) in a fixed
  "keycap" house style — keyboard keys rendered as raised 3D caps, content laid
  out in color-coded cards across columns, with a header legend. Use this
  skill WHENEVER the user wants a cheat sheet, quick-reference card, keyboard
  shortcut reference, keybinding sheet, command reference, or asks to make a
  reference "in that cheat-sheet style" / "the same style as before" — for ANY
  tool or domain (Vim/Neovim, tmux, Git, shells, IDEs, keyboard-driven apps,
  CLI tools, etc.), not just the original example. Trigger it even if the user
  doesn't say the exact word "cheat sheet" but clearly wants a styled,
  keycap-emphasized reference they can keep or print.
---

# Keycap Cheat Sheet

Produce a cheat sheet in a consistent, attractive house style. The **style is
fixed** (so every sheet looks like part of the same set); only the **content**
changes. The workflow is: write a JSON content spec → run the renderer → present
the PDF.

## The look (what stays constant)

- Keys are rendered as **raised keycaps**. Three cap flavors, consistent everywhere:
  - **Literal keys** (e.g. `g`, `d`, `>`, `)`): plain light caps.
  - **Modifier / named keys** wrapped in angle brackets (e.g. `<leader>`, `<localleader>`, `<C-w>`): green caps, shown without the brackets.
  - **Placeholders** wrapped in braces (e.g. `{mark}`, `{motion}`): purple italic caps, shown without the braces.
- Content is grouped into **color-coded cards**. Each card has a colored top
  border + title + an uppercase pill tag naming its group/tool.
- A **header banner** with title, subtitle, and a small legend explaining the cap colors.
- Two-column flowing layout on A4 by default; cards never split across columns.

## How to build a sheet

1. **Gather the content.** If facts could be stale or version-specific (plugin
   keybindings, tool defaults), verify with web search first — accuracy is the
   whole point of a reference card.

2. **Write a JSON content spec.** Save it as `content.json`. The schema is in
   `references/content-schema.md`; a complete real example is
   `references/example-clojure-lazyvim.json` — read it to see the shape, then
   adapt. The essentials:
   - `title`, `subtitle`, optional `footer`.
   - `palette`: map each group id → `{ "label": "...", "color": "#hex" }`.
   - `legend`: the cap-color key shown top-right (include `<leader>`/etc. lines
     only if the sheet uses modifier caps).
   - `sections`: each is a card with `tool` (a palette id), `title`, optional
     `code` (lines shown in a dark code block), and `rows`.
   - Each row is `{ "keys": "...", "desc": "...", "kind": "keys"|"cmd" }`.
     Use `kind: "cmd"` for things typed as commands (`:LazyExtras`, `git rebase`)
     — they render as a monospace pill instead of caps. Default is `"keys"`.

3. **Write key chords using the token conventions** so they render as the right caps:
   - Wrap modifier/named keys in `<...>` and placeholders in `{...}`.
   - Everything else is split into one cap per character: `gd` → `g` `d`.
   - Show alternatives by separating chords with ` / ` (spaces required):
     `">e / <e"` renders two chord groups joined by a faint slash.
   - Examples: `"<localleader>ee"`, `"<leader>ca"`, `">)"`, `"]d / [d"`, `"<localleader>em{mark}"`.

4. **Render it:**
   ```bash
   python scripts/render_cheatsheet.py content.json /mnt/user-data/outputs/<name>.pdf
   ```
   This writes the PDF (and a sibling `.html`). It uses Playwright/Chromium for
   crisp keycap shadows; if Chromium is unavailable it writes the HTML only.

5. **Verify before presenting.** Rasterize page 1 and look at it
   (`pdf2image` → PNG → view). Check that caps render correctly, nothing
   overflows, and cards are balanced. Fix the spec and re-render if needed.

6. **Present** the PDF with `present_files`.

## Tuning

- Page: set `"page": { "size": "A4", "orientation": "landscape", "columns": 3 }`
  for a denser single-page landscape sheet. `Letter` is also valid.
- Keep descriptions short (a few words) — this is a scannable reference, not prose.
- Keep each card to a coherent group so the color-coding carries meaning.
- To match an existing set exactly, reuse the same `palette` colors and tag labels.

## Dependencies

`playwright` with Chromium installed, plus `pdf2image` (+ poppler) for the
verification screenshot. Both are typically already present in the environment.
