# Content spec schema

The renderer (`scripts/render_cheatsheet.py`) takes one JSON file. Top-level shape:

```jsonc
{
  "title": "Clojure · LazyVim",            // required — big banner title
  "subtitle": "…",                          // optional — muted line under title
  "footer": "…",                            // optional — centered footer line
  "page": {                                 // optional
    "size": "A4",                           // "A4" | "Letter"
    "orientation": "portrait",              // "portrait" | "landscape"
    "columns": 2                            // number of newspaper columns
  },
  "palette": {                              // group id -> color (+ optional label)
    "conjure": { "label": "Conjure", "color": "#0e8a8f" },
    "paredit": { "label": "nvim-paredit", "color": "#b9650b" }
    // a bare string also works: "git": "#c2255c"
  },
  "legend": [                               // optional; defaults to literal+placeholder
    { "cap": "leader", "cls": "mod", "text": "= Space" },
    { "cap": "k",       "cls": "",    "text": "literal key" },
    { "cap": "x",       "cls": "ph",  "text": "placeholder" },
    { "text": "free text with no cap" }
  ],
  "sections": [ /* cards, see below */ ]
}
```

## Section (one card)

```jsonc
{
  "tool": "conjure",                 // required — must be a palette group id
  "title": "REPL · start & connect", // required — card heading
  "tag": "Conjure",                  // optional — pill label (defaults to palette label, else the id)
  "code": [                          // optional — lines in a dark monospace block
    "clojure -M:repl/headless    # comment"
  ],
  "rows": [ /* see below */ ],
  "note": "…"                        // optional — muted footnote under the rows
}
```

## Row

```jsonc
{
  "keys": "<localleader>ee",   // chord string (see token rules)
  "desc": "Form under cursor", // short description
  "kind": "keys"               // "keys" (caps, default) | "cmd" (monospace pill)
}
```

## Key chord token rules (for `kind: "keys"`)

The chord string is tokenized into caps:

| Token in string | Renders as | Example |
|---|---|---|
| `<name>` | green **modifier** cap, brackets stripped | `<leader>` → `leader` |
| `{name}` | purple italic **placeholder** cap, braces stripped | `{mark}` → `mark` |
| any other character | one **literal** cap per character | `gd` → `g` `d` |
| ` / ` (spaced slash) | separates alternative chords | `>e / <e` |

So `"<localleader>em{mark}"` → caps `localleader` `e` `m` `mark`, and
`"]d / [d"` → two chords (`]` `d`) and (`[` `d`) joined by a faint slash.

For commands the user *types* rather than chords (`:Mason`, `git rebase -i`),
use `"kind": "cmd"` — it renders as a single monospace pill, untokenized.

## Full working example

See `references/example-clojure-lazyvim.json` — the exact spec that produces the
reference Clojure/LazyVim sheet. Copy its structure when building a new one.
