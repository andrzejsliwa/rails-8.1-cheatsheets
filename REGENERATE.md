# Regenerating this reference set

This runbook documents how the **Rails 8.1 cheatsheets** (Markdown) and the
**PDF refcards** were produced, and exactly how to rebuild them — for the current
version or a future Rails release.

There are two independent deliverables:

1. **Markdown cheatsheets** — `*.md` in this directory (the source of truth).
2. **PDF/HTML refcards** — `refcards/*.pdf` (+ `.html`), rendered from the Markdown
   via the `docs-refcard` skill.

You can regenerate them independently: Part 1 rebuilds the docs; Part 2 only needs
the docs to exist.

---

## 0. Context & provenance

- **Target:** whatever is the *current stable* Rails at generation time. This set
  was built for **Rails 8.1.3** (released 2026-03-24), verified against the
  official guides and API docs.
- **Sources of truth (always fetch live — do not rely on model memory):**
  - Guides — <https://guides.rubyonrails.org/>
  - API — <https://api.rubyonrails.org/>
  - Release notes — <https://guides.rubyonrails.org/8_1_release_notes.html>
- **Why the split:** the Markdown is the durable, grep-able reference; the PDFs are
  a styled, printable view generated from it. Editing a `.md` and re-rendering
  keeps them in sync.

---

## 1. Regenerate the Markdown cheatsheets

### 1.0 Collect the input data (data-collection plan)

The Markdown is generated **from primary documentation**, never from model memory.
This is the concrete procedure for gathering that input.

**Which inputs, per card** — recorded in [`SOURCES.md`](SOURCES.md), a manifest of
every card → its primary guide URL, plus the global list of guides, external
sources, and the API deep-link count. The cards are self-documenting: each header
carries a `Guide:` URL and each "Key API" section deep-links the exact
`api.rubyonrails.org` pages used. Regenerate the manifest anytime:
```bash
refcards/bin/list-sources.sh > SOURCES.md
```

**Enumerate the surface (discovery):**
1. Fetch the guides home page <https://guides.rubyonrails.org/> → authoritative
   table of contents (defines the card list; one guide → one card).
2. Fetch the release notes `…/<ver>_release_notes.html` → the version delta: new
   features, new defaults, deprecations, removals.
3. Fetch the API home <https://api.rubyonrails.org/> → the module list (drives
   card 44 and every card's "Key API" section).

**Tooling:**
- **WebFetch** is the primary collector — it fetches a URL, converts to Markdown,
  and answers a prompt against it. Responses cache ~15 min. Use a *targeted*
  prompt per page, e.g.:
  > "List every public method/option in this guide with a one-line description and
  > any code signature; note anything marked new/deprecated/removed in <ver>."
- **context7 MCP** (`resolve-library-id` → `rails`, then `query-docs`) is an
  alternate/cross-check source for API and code snippets.
- Avoid raw `curl` for guides (client-rendered bits); WebFetch handles conversion.

**URL-derivation patterns** (so you can go straight to a page):
- Guide: `https://guides.rubyonrails.org/<slug>.html` (slugs are in `SOURCES.md`,
  e.g. `active_record_querying`, `action_controller_overview`, `testing`).
- Release notes: `https://guides.rubyonrails.org/<major>_<minor>_release_notes.html`.
- API class page: `https://api.rubyonrails.org/classes/<Namespace>/<Class>.html`
  (e.g. `ActionController/Parameters.html`); module index: `.../classes/<Module>.html`.

**Per-card collection loop:**
1. From `SOURCES.md`, open the card's primary guide page (WebFetch + the prompt above).
2. Open the relevant API class pages to capture **exact** method signatures (don't
   paraphrase from memory) and to populate/verify the "Key API" deep links.
3. Cross-reference the release notes for that component; capture `<ver>` changes.
4. For topics **without a core guide**, use the external sources (also in
   `SOURCES.md`): Hotwire (`turbo.hotwired.dev`, `stimulus.hotwired.dev`), Kamal
   (`kamal-deploy.org`), the Solid gems / Thruster / Capybara / `debug` READMEs on
   GitHub. Card 44 additionally crawls each `api.rubyonrails.org` module index.

**Version pinning / accuracy caveats:**
- Guide and API URLs serve the **current stable** docs. To pin to an exact release,
  read the tagged gem source at `github.com/rails/rails` (tag `v<ver>`) or a
  versioned docs mirror, and treat the live guide as "latest".
- Always flag deprecated/removed APIs as such; never present them as current.
- Re-fetch (don't reuse stale) when regenerating for a new version — defaults move
  between releases (e.g. Sprockets→Propshaft, Redis→Solid).

### 1a. Confirm the current version and guide list
- Find the current stable release (RubyGems / rubyonrails.org releases).
- Fetch the guides home page to get the authoritative table of contents, and the
  release notes for the version's new features, new defaults, and deprecations.
- Note the default stack (this is what `config.load_defaults <ver>` enables). For
  8.1: SQLite, Propshaft, import maps + Hotwire, Solid Queue/Cache/Cable, Kamal 2 +
  Thruster, Minitest, built-in `bin/rails generate authentication`, Zeitwerk.

### 1b. Card list (52 files)
One card per topic, grouped A–J. Numbering is stable; the testing series uses
`30a`–`30f` so inserting it never renumbers the rest.

| Group | Cards |
|---|---|
| A · Getting Started & Tooling | 01 cli-and-bin · 02 generators · 03 project-structure-and-config · 04 credentials-and-secrets |
| B · Models (Active Record/Model) | 05 activerecord-basics · 06 migrations · 07 validations · 08 callbacks · 09 associations · 10 query-interface · 11 active-model · 12 advanced-activerecord |
| C · Views | 13 action-view-and-rendering · 14 view-helpers · 15 form-helpers |
| D · Controllers & Routing | 16 action-controller · 17 action-controller-advanced · 18 routing · 19 api-only |
| E · Other Components | 20 active-job · 21 action-mailer · 22 action-mailbox · 23 action-text · 24 active-storage · 25 action-cable · 26 active-support |
| F · Front-End / Assets | 27 propshaft-and-assets · 28 importmaps-and-js · 29 hotwire-turbo-stimulus |
| G · Cross-Cutting | 30 testing (hub) · **30a–30f** testing deep-dives (models · controllers-integration · system · mailers-jobs-cable · views-helpers-routing · fixtures) · 31 i18n · 32 caching · 33 security · 34 debugging · 35 instrumentation-and-errors · 36 autoloading-zeitwerk |
| H · Production & Ops | 37 deployment-kamal · 38 thruster-and-runtime · 39 solid-trifecta · 40 performance · 41 authentication |
| I · Extending Rails | 42 engines-and-plugins · 43 rack-generators-threading |
| J · API Reference Map | 44 api-map |

Plus `00-index.md` (master TOC + coverage map) and `README.md`.

### 1c. Per-card format (house style)
Every topic card has: `# Title` + a `Rails <ver>` line + one-line scope + a
`Guide:`/`Official guide:` URL; dense sections with fenced code; a
**Key API — classes & methods** section deep-linking api.rubyonrails.org; a
**Gotchas & <ver> changes** callout; and a **See also** line cross-linking siblings.

### 1d. Method (how these were written)
Fan out one authoring pass per group (A–J), each agent instructed to **verify every
snippet against the live guide + API page** (not memory), flag deprecated/removed
APIs as such, and write the group's `.md` files. Then a consistency pass adds
api.rubyonrails.org deep links anywhere the "Key API" section only named classes.
This is parallelizable but can also be done card-by-card by hand.

### 1e. Verification (run from this directory)
```bash
# 1. All numbered cards present (00–44 + 30a–30f) + README
ls -1 *.md | wc -l                      # expect 52

# 2. Every internal card link resolves
for src in *.md; do
  grep -oE "\]\(([0-9]{2}[a-z]?-[a-z0-9-]+\.md)(#[a-z0-9-]+)?\)" "$src" \
  | sed -E 's/\]\(([^)#]+).*/\1/' | sort -u \
  | while read f; do [ -f "$f" ] || echo "BROKEN in $src -> $f"; done
done

# 3. Every card has the required sections
for f in [0-9][0-9]*-*.md; do
  for s in "Key API" "See also" "Gotchas" "guides.rubyonrails.org" "api.rubyonrails.org"; do
    grep -qi "$s" "$f" || echo "$f missing: $s"
  done
done

# 4. Currency: legacy tech must appear only as legacy, never as the default
grep -rin "sprockets\|webpacker\|rails-ujs" *.md   # inspect: each hit should say legacy/replaced/removed
```

---

## 2. Regenerate the PDF refcards

The PDFs are rendered from `refcards/specs/*.json` (one curated content spec per
card) by the `docs-refcard` skill's renderer. Editing a `.md` does **not**
auto-update a PDF — you re-curate/adjust that card's spec, then re-render.

### 2a. One-time environment setup
Homebrew's Python is PEP-668 "externally managed", so the renderer runs in a
project-local venv with Playwright + Chromium (for PDF) and Pygments (syntax
highlighting):
```bash
cd refcards
bin/setup.sh          # creates refcards/.venv, installs playwright, downloads chromium (~150 MB)
```
(`refcards/.venv/` is a build artifact — safe to delete or gitignore.)

### 2b. Render everything
```bash
cd refcards
bin/render-all.sh              # render all specs → refcards/*.pdf (+ .html)
bin/render-all.sh 18-routing   # or render a single card by basename
```
Each PDF gets a matching `.html` sibling. If Chromium is unavailable the renderer
writes the `.html` only (open it in a browser and Print → PDF).

### 2c. Editing / adding a card
- **Tweak content:** edit `refcards/specs/<name>.json`, then
  `bin/render-all.sh <name>`.
- **Bootstrap a new card from a Markdown doc** (starter, then curate):
  ```bash
  python3 ../.claude/skills/docs-refcard/scripts/md_to_spec.py \
      ../<name>.md --title "Rails 8.1 · <Topic>" > refcards/specs/<name>.json
  # then edit specs/<name>.json down to the best 30–70 entries, set palette, render
  ```

### 2d. Spec conventions (recap; full schema in the skill)
- `title` = `"Rails 8.1 · <Topic>"`; `footer` cites the source guide + version.
- One doc `##` → one card (`section`). Rows default to `kind:"cmd"` (mono pill);
  put multi-line snippets in the card `code` array; keep rows to one-liners.
- `palette`: one group id per component/area, using the project color set
  `#1f6feb #0e8a8f #b9650b #6d28d9 #0a7d63 #c2255c #475569`.
- Layout is **single-column A4 portrait** (`page.columns:1`) for readability +
  wrapping. A spec may raise `columns` for a denser sheet.
- Code is **syntax-highlighted** (Pygments): language is auto-detected per snippet;
  set `"lang"` on a `code` block or `cmd` row to force it.

### 2e. Verification
```bash
cd refcards
ls specs/*.json | wc -l                              # expect 50 specs
for f in specs/*.json; do .venv/bin/python -c "import json;json.load(open('$f'))" || echo "BAD $f"; done
ls *.pdf | wc -l                                     # expect 50 PDFs
for f in *.pdf; do file "$f" | grep -q "PDF document" || echo "NOT PDF: $f"; done
```

> The 50 specs cover cards 01–44 + 30a–30f. `00-index.md` and `README.md` are
> navigation, not refcards, so they have no spec.

---

## 3. The `docs-refcard` skill

Rendering is powered by a reusable project skill at
`.claude/skills/docs-refcard/`:

- `SKILL.md` — the read-docs → curate-spec → render workflow.
- `scripts/render_refcard.py CONTENT.json OUT.pdf` — the renderer (fixed keycap
  house style; needs playwright+chromium, HTML fallback otherwise).
- `scripts/md_to_spec.py CARD.md` — Markdown → starter spec (you then curate).
- `references/content-schema.md` — the JSON schema.
- `references/example-rails-cli.json` — a curated worked example.

A sibling skill `.claude/skills/keycap-cheatsheet/` renders keyboard-shortcut
sheets in the same style.

---

## 4. Updating for a new Rails version (e.g. 8.2 / 9.0)

1. Re-run **Part 1a** to confirm the new version, its guide list, and its release
   notes (new defaults, new features, deprecations/removals).
2. Update each affected `.md`: bump the `Rails <ver>` line, adjust the default
   stack, add a card if a new guide appeared, and refresh the
   **Gotchas & <ver> changes** callouts. Re-run the **1e** checks.
3. Update `00-index.md` (version banner, "new in <ver>" box, coverage map) and
   this file's version references.
4. For PDFs: update the changed `specs/*.json` titles/footers to the new version
   and any changed content, then **Part 2b** re-render. Re-run the **2e** checks.

---

## 5. File map

```
<project root>/                     # e.g. /home/andrzejsliwa/rails
├── .claude/skills/                 # docs-refcard + keycap-cheatsheet skills
├── 00-index.md, README.md          # navigation
├── 01..44 (+30a–30f) *.md          # 50 topic cards
├── REGENERATE.md                   # this runbook
├── SOURCES.md                      # input-data manifest (card → source doc)
└── refcards/
    ├── *.pdf, *.html               # 50 rendered refcards (+ HTML siblings)
    ├── specs/*.json                # 50 curated content specs (edit these)
    ├── .venv/                       # build artifact (playwright+chromium) — gitignorable
    └── bin/
        ├── setup.sh                # one-time venv + chromium install
        ├── render-all.sh           # render all (or one) spec → PDF
        └── list-sources.sh         # regenerate SOURCES.md from the cards
```
