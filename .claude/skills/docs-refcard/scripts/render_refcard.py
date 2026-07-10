#!/usr/bin/env python3
"""
Render a docs refcard (HTML + PDF) from a JSON content spec.

Usage:
    python render_refcard.py CONTENT.json OUTPUT.pdf

The visual style is fixed (color-coded cards, keycaps/command pills, two-column
layout) and matches the `keycap-cheatsheet` house style. Only the *content*
changes between refcards. See references/content-schema.md for the JSON schema
and references/example-rails-cli.json for a worked example.

Requires: playwright (with chromium installed). Falls back to writing just the
HTML next to the PDF path if chromium is unavailable.
"""
import sys, os, json, html, re

# Default accent palette. Section "tool" ids that aren't in the spec's own
# "palette" get colors assigned from here in first-seen order.
DEFAULT_PALETTE = [
    "#0e8a8f",  # teal
    "#b9650b",  # amber
    "#6d28d9",  # violet
    "#1f6feb",  # blue
    "#0a7d63",  # green
    "#c2255c",  # magenta
    "#475569",  # slate
]

# Fixed conventions for the two special keycap classes (kept consistent across
# every sheet so the legend always means the same thing).
MOD_STYLE = "color:#0a7d63;background:linear-gradient(#fff,#e9faf3);border-color:#9bdcc4;border-bottom-color:#79c9ad;"
PH_STYLE  = "font-style:italic;font-weight:500;color:#6b21a8;background:linear-gradient(#fff,#f6eefc);border-color:#d6bdee;border-bottom-color:#c39ee6;"

TOKEN_RE = re.compile(r"<[^>]+>|\{[^}]+\}|\S")


def cap(token: str) -> str:
    """Render one keycap. <x> -> modifier cap, {x} -> placeholder cap, else literal."""
    if token.startswith("<") and token.endswith(">"):
        return f'<span class="kbd mod">{html.escape(token[1:-1])}</span>'
    if token.startswith("{") and token.endswith("}"):
        return f'<span class="kbd ph">{html.escape(token[1:-1])}</span>'
    return f'<span class="kbd">{html.escape(token)}</span>'


def render_keys(spec: str) -> str:
    """A chord like '<localleader>ee' becomes a run of caps. ' / ' separates
    alternatives, joined by a muted slash."""
    parts = spec.split(" / ")
    chords = []
    for p in parts:
        caps = "".join(cap(t) for t in TOKEN_RE.findall(p))
        chords.append(f'<span class="chord">{caps}</span>')
    return '<span class="sep">/</span>'.join(chords)


def render_row(row: dict) -> str:
    keys = row.get("keys", "")
    desc = row.get("desc", "")
    kind = row.get("kind", "cmd")  # docs default to command pills
    if kind == "cmd":
        keyhtml = f'<code class="cmd">{html.escape(keys)}</code>'
    else:
        keyhtml = render_keys(keys)
    return (f'<div class="row"><div class="keys">{keyhtml}</div>'
            f'<div class="desc">{html.escape(desc)}</div></div>')


def render_card(sec: dict, palette: dict) -> str:
    tool = sec.get("tool", "default")
    accent = palette.get(tool, "#475569")
    tag = sec.get("tag", tool.replace("-", " ").replace("_", " ").title())
    rows = "".join(render_row(r) for r in sec.get("rows", []))
    code = ""
    if sec.get("code"):
        code = '<pre class="code">' + "<br>".join(html.escape(l) for l in sec["code"]) + "</pre>"
    note = f'<div class="note">{html.escape(sec["note"])}</div>' if sec.get("note") else ""
    tag_html = f'<span class="tag">{html.escape(tag)}</span>' if tag else ""
    return (f'<section class="card" style="--accent:{accent}">'
            f'<header><span class="ttl">{html.escape(sec.get("title",""))}</span>{tag_html}</header>'
            f'{code}{rows}{note}</section>')


def build_palette(spec: dict) -> dict:
    """Map each section's tool id to a color: explicit spec['palette'] wins,
    otherwise assign from DEFAULT_PALETTE in first-seen order."""
    out = {}
    explicit = spec.get("palette", {})
    i = 0
    for sec in spec.get("sections", []):
        t = sec.get("tool", "default")
        if t in out:
            continue
        if t in explicit:
            out[t] = explicit[t] if isinstance(explicit[t], str) else explicit[t].get("color")
            if isinstance(explicit[t], dict) and explicit[t].get("label") and "tag" not in sec:
                sec["tag"] = explicit[t]["label"]
        else:
            out[t] = DEFAULT_PALETTE[i % len(DEFAULT_PALETTE)]
            i += 1
    return out


def build_legend(spec: dict) -> str:
    items = spec.get("legend")
    if items is None:
        items = [
            {"cap": "cmd", "cls": "", "text": "command / method"},
            {"cap": "x", "cls": "ph", "text": "placeholder"},
        ]
    out = []
    for it in items:
        if it.get("cap"):
            cls = (" " + it["cls"]) if it.get("cls") else ""
            out.append(f'<span class="kbd{cls}">{html.escape(it["cap"])}</span>&nbsp;{html.escape(it.get("text",""))}')
        else:
            out.append(html.escape(it.get("text", "")))
    return "<br>".join(out)


def build_html(spec: dict) -> str:
    palette = build_palette(spec)
    page = spec.get("page", {})
    columns = int(page.get("columns", 2))
    cards = "".join(render_card(s, palette) for s in spec.get("sections", []))
    legend = build_legend(spec)
    title = html.escape(spec.get("title", "Refcard"))
    subtitle = html.escape(spec.get("subtitle", ""))
    subtitle_html = f'<div class="subtitle">{subtitle}</div>' if subtitle else ""
    footer = spec.get("footer", "")
    footer_html = f'<div class="foot">{html.escape(footer)}</div>' if footer else ""

    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
:root {{
  --ink:#1b2026; --muted:#5b6671; --line:#e3e7eb;
  --mono:"SFMono-Regular",Menlo,Consolas,"DejaVu Sans Mono",monospace;
  --sans:"Helvetica Neue",Arial,"DejaVu Sans",sans-serif;
}}
* {{ box-sizing:border-box; }}
body {{ margin:0; font-family:var(--sans); color:var(--ink); font-size:9px; line-height:1.32; }}
.wrap {{ column-count:{columns}; column-gap:11px; }}

.banner {{ column-span:all; display:flex; align-items:flex-end; justify-content:space-between;
  border-bottom:2.5px solid var(--ink); padding-bottom:7px; margin-bottom:11px; gap:16px; }}
.banner h1 {{ font-size:20px; margin:0; letter-spacing:-.3px; }}
.banner .subtitle {{ color:var(--muted); font-size:11px; margin-top:2px; }}
.banner .legend {{ text-align:right; color:var(--muted); font-size:8px; line-height:1.7; white-space:nowrap; }}
.banner .legend .kbd {{ font-size:7px; }}

.card {{ break-inside:avoid; background:#fff; border:1px solid var(--line);
  border-radius:7px; padding:8px 9px 7px; margin:0 0 9px;
  box-shadow:0 1px 2px rgba(20,30,40,.05); border-top:3px solid var(--accent); }}
.card header {{ display:flex; align-items:baseline; justify-content:space-between; margin:1px 0 6px; gap:6px; }}
.card .ttl {{ font-size:11.5px; font-weight:700; color:var(--accent); letter-spacing:-.1px; }}
.card .tag {{ font-size:7px; font-weight:700; text-transform:uppercase; letter-spacing:.7px;
  color:var(--accent); background:color-mix(in srgb,var(--accent) 11%,#fff);
  border:1px solid color-mix(in srgb,var(--accent) 28%,#fff);
  padding:1.5px 5px; border-radius:20px; white-space:nowrap; }}

.row {{ display:grid; grid-template-columns:1fr 1.15fr; gap:8px; align-items:start;
  padding:2.6px 0; border-top:1px solid #f0f2f4; }}
.row:first-of-type {{ border-top:0; }}
.desc {{ color:#39424c; }}
.chord {{ white-space:nowrap; }}
.sep {{ color:#aeb6bd; margin:0 3px; font-size:8px; }}

.kbd {{ display:inline-block; font-family:var(--mono); font-size:8px; font-weight:600;
  line-height:1; color:#222b33; padding:2.5px 4.5px; margin:1px .5px;
  background:linear-gradient(#ffffff,#eef1f4); border:1px solid #c4ccd3;
  border-bottom-width:2.5px; border-radius:4px; box-shadow:0 1px 0 rgba(0,0,0,.05); }}
.kbd.mod {{ {MOD_STYLE} }}
.kbd.ph {{ {PH_STYLE} }}

.code {{ font-family:var(--mono); font-size:7.6px; line-height:1.55; color:#cdd6df;
  background:#222b33; border-radius:5px; padding:6px 8px; margin:0 0 6px; white-space:pre-wrap; }}
.cmd {{ font-family:var(--mono); font-size:8px; color:#1f2a33;
  background:#eef1f4; border:1px solid #dde3e8; border-radius:4px; padding:1.5px 5px; }}

.note {{ margin-top:6px; padding-top:5px; border-top:1px dashed #e1e6ea;
  color:var(--muted); font-size:7.8px; line-height:1.4; }}
.foot {{ column-span:all; margin-top:3px; padding-top:6px; border-top:1px solid var(--line);
  color:var(--muted); font-size:7.5px; text-align:center; }}
</style></head><body>
<div class="wrap">
  <div class="banner">
    <div><h1>{title}</h1>{subtitle_html}</div>
    <div class="legend">{legend}</div>
  </div>
  {cards}
  {footer_html}
</div>
</body></html>"""


def main():
    if len(sys.argv) < 3:
        print("Usage: python render_refcard.py CONTENT.json OUTPUT.pdf", file=sys.stderr)
        sys.exit(2)
    content_path, out_pdf = sys.argv[1], sys.argv[2]
    with open(content_path) as f:
        spec = json.load(f)

    out_dir = os.path.dirname(os.path.abspath(out_pdf))
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)

    html_str = build_html(spec)
    out_html = os.path.splitext(out_pdf)[0] + ".html"
    with open(out_html, "w") as f:
        f.write(html_str)

    page = spec.get("page", {})
    fmt = page.get("size", "A4")
    landscape = str(page.get("orientation", "portrait")).lower().startswith("land")

    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            b = p.chromium.launch()
            pg = b.new_page()
            pg.goto("file://" + os.path.abspath(out_html))
            pg.pdf(path=out_pdf, format=fmt, landscape=landscape, print_background=True,
                   margin={"top": "11mm", "bottom": "11mm", "left": "10mm", "right": "10mm"})
            b.close()
        print(f"PDF: {out_pdf}")
        print(f"HTML: {out_html}")
    except Exception as e:
        print(f"[warn] Chromium render failed ({e}). Wrote HTML only: {out_html}", file=sys.stderr)


if __name__ == "__main__":
    main()
