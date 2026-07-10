# Content spec schema (docs refcard)

The renderer (`scripts/render_refcard.py`) takes one JSON file. Same shape as the
`keycap-cheatsheet` schema; the difference is that **docs refcards default rows to
`kind: "cmd"`** (monospace command/method pills) rather than keycaps.

```jsonc
{
  "title": "Rails 8.1 · CLI & Generators",   // required — big banner title
  "subtitle": "Command line quick reference", // optional — muted line under title
  "footer": "Source: guides.rubyonrails.org · Rails 8.1.3",  // optional — centered
  "page": {                                   // optional
    "size": "A4",                             // "A4" | "Letter"
    "orientation": "portrait",                // "portrait" | "landscape"
    "columns": 1                              // newspaper columns (default 1 = single column)
  },
  "palette": {                                // group id -> color (+ optional label)
    "new":        { "label": "rails new",   "color": "#1f6feb" },
    "generators": { "label": "generate",    "color": "#0e8a8f" },
    "db":         { "label": "db",          "color": "#b9650b" }
    // a bare string also works: "console": "#6d28d9"
  },
  "legend": [                                 // optional; defaults to cmd + placeholder
    { "cap": "cmd", "cls": "",   "text": "= command / method" },
    { "cap": "x",   "cls": "ph", "text": "placeholder" },
    { "text": "free text with no cap" }
  ],
  "sections": [ /* cards, see below */ ]
}
```

## Section (one card) — map one doc `##` heading to one card

```jsonc
{
  "tool": "generators",              // required — must be a palette group id
  "title": "Generators",             // required — card heading
  "tag": "generate",                 // optional — pill label (defaults to palette label, else id)
  "code": [                          // optional — lines in a dark, syntax-highlighted block
    "bin/rails g model Article title:string body:text",
    "bin/rails g scaffold Post name:string"
  ],
  // "code" may also be an object to force the language:
  //   "code": { "lang": "yaml", "lines": ["production:", "  adapter: sqlite3"] }
  // Otherwise the language is auto-detected (ruby | console | erb | yaml | json | html).
  "rows": [ /* see below */ ],
  "note": "Prefix with bin/ to use the app's bundled binstubs."  // optional footnote
}
```

## Row

```jsonc
{
  "keys": "bin/rails db:migrate",    // the command / method / config key
  "desc": "Run pending migrations",  // short description (3-7 words)
  "kind": "cmd",                     // "cmd" (monospace pill, DEFAULT) | "keys" (keycaps)
  "lang": "console"                  // optional — force highlighting language (else auto-detected)
}
```

### `kind: "cmd"` (the docs default)
The `keys` string renders verbatim as a single monospace pill — do **not** tokenize.
Write placeholders readably as plain text: `find_each(batch_size: N)`,
`belongs_to :author, optional: true`, `git rebase -i {base}`.

### `kind: "keys"` (only for real keyboard shortcuts)
Tokenized into keycaps: `<name>` → green modifier cap (brackets stripped),
`{name}` → purple italic placeholder cap (braces stripped), any other char → one
literal cap; ` / ` (spaced slash) separates alternative chords. Example:
`"<C-w>v"` → caps `C-w` `v`. Rarely needed for documentation refcards.

## Curation rules (why this is not a dump)

- Keep the 30–70 entries a practitioner actually reaches for; drop prose.
- One `##` doc section → one card. Fold `###` subsections in, or make a `note`.
- Multi-line examples go in `code`; keep `rows` to one-liners.
- Color by component/area (reuse group ids across a set), not per row.
- Set `footer` to cite the source doc + version.

## Full working example

See `references/example-rails-cli.json` — a curated spec built from the Rails 8.1
CLI docs. Copy its structure when building a new one.
