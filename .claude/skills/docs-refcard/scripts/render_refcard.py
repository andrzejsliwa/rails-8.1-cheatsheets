#!/usr/bin/env python3
"""
Render a docs refcard (HTML + PDF) from a JSON content spec.

Usage:
    python render_refcard.py CONTENT.json OUTPUT.pdf

Fixed house style: color-coded cards, command pills / keycaps, and
syntax-highlighted code. Single-column A4 by default for readability + wrapping
(a spec may still set page.columns). Only the *content* changes between refcards.
See references/content-schema.md for the JSON schema.

Requires: playwright (with chromium) for PDF; pygments for syntax coloring.
Degrades gracefully: without chromium it writes HTML only; without pygments it
falls back to plain (uncolored) code.
"""
import sys, os, json, html, re

# ---- optional syntax highlighting via Pygments -----------------------------
try:
    from pygments import highlight as _pyg_highlight
    from pygments.formatters import HtmlFormatter
    from pygments.lexers import (RubyLexer, BashLexer, YamlLexer, JsonLexer,
                                  HtmlLexer, get_lexer_by_name)
    try:
        from pygments.lexers import ErbLexer
    except Exception:
        ErbLexer = None
    _PYG = True
    _HL_FMT = HtmlFormatter(nowrap=True)                       # emits <span class="k"> etc.
    # Token color CSS, scoped so code blocks (dark) and cmd pills (light) differ.
    CODE_CSS = HtmlFormatter(style="monokai").get_style_defs(".code")
    CMD_CSS  = HtmlFormatter(style="friendly").get_style_defs(".cmd")
    CODE_BG  = "#272822"   # monokai background
except Exception:
    _PYG = False
    _HL_FMT = None
    CODE_CSS = CMD_CSS = ""
    CODE_BG = "#222b33"

DEFAULT_PALETTE = [
    "#0e8a8f", "#b9650b", "#6d28d9", "#1f6feb", "#0a7d63", "#c2255c", "#475569",
]
MOD_STYLE = "color:#0a7d63;background:linear-gradient(#fff,#e9faf3);border-color:#9bdcc4;border-bottom-color:#79c9ad;"
PH_STYLE  = "font-style:italic;font-weight:500;color:#6b21a8;background:linear-gradient(#fff,#f6eefc);border-color:#d6bdee;border-bottom-color:#c39ee6;"

TOKEN_RE = re.compile(r"<[^>]+>|\{[^}]+\}|\S")

# ---- language detection & highlighting -------------------------------------
_SHELL_CMDS = {
    "bin", "rails", "bundle", "gem", "rake", "git", "kamal", "docker", "ruby",
    "cd", "curl", "wget", "npm", "npx", "yarn", "bun", "brew", "sudo", "echo",
    "export", "source", "chmod", "mkdir", "rm", "ls", "cat", "tail", "head",
    "grep", "find", "pip", "python", "python3", "playwright", "kubectl", "psql",
    "sqlite3", "redis-cli", "thruster", "apt", "make", "touch", "cp", "mv", "env",
}


def detect_lang(text: str) -> str:
    """Best-effort language for a snippet. Ruby is the safe default."""
    t = text.strip()
    if not t:
        return "ruby"
    if "<%" in t:
        return "erb"
    if re.search(r"</[a-zA-Z]|<(div|span|a|form|table|ul|ol|li|h[1-6]|input|button|"
                 r"label|section|nav|p|img|link|script|style|template)\b", t, re.I):
        return "html"
    sig = [ln.strip() for ln in t.splitlines() if ln.strip()]
    probe = next((ln for ln in sig if not ln.startswith("#")), sig[0])
    first = probe.split()[0] if probe else ""
    base = first.split("/")[0]
    if (probe.startswith("$") or probe.startswith("#!") or first.startswith("bin/")
            or first.startswith("./") or base in _SHELL_CMDS
            or re.match(r"^[A-Z][A-Z0-9_]+=", probe)):
        return "console"
    # JSON
    if t[0] in "{[" and re.search(r'"\w+"\s*:', t):
        return "json"
    # YAML: mostly `key:` lines, no obvious Ruby tokens
    if t.startswith("---"):
        return "yaml"
    non_c = [ln for ln in sig if not ln.startswith("#")]
    if non_c:
        keyish = sum(1 for ln in non_c if re.match(r"^\s*[\w.-]+:(\s|$)", ln)
                     or ln.lstrip().startswith("- "))
        if keyish >= max(1, len(non_c)) * 0.7 and not re.search(
                r"\b(def|end|do|class|module)\b|=>|\.\w+\(|\bdo\s*\|", t):
            return "yaml"
    return "ruby"


def _lexer(lang):
    if lang == "console":
        return BashLexer()
    if lang == "yaml":
        return YamlLexer()
    if lang == "json":
        return JsonLexer()
    if lang == "html":
        return HtmlLexer()
    if lang == "erb":
        return ErbLexer() if ErbLexer else RubyLexer()
    return RubyLexer()


def highlight_snippet(text: str, lang: str | None) -> str:
    """Return HTML for a snippet: Pygments token spans, or escaped plain text."""
    if not _PYG:
        return html.escape(text)
    lang = lang or detect_lang(text)
    try:
        out = _pyg_highlight(text, _lexer(lang), _HL_FMT)
        return out.rstrip("\n")
    except Exception:
        return html.escape(text)


# ---- rendering --------------------------------------------------------------
def render_keys(spec: str) -> str:
    def cap(token):
        if token.startswith("<") and token.endswith(">"):
            return f'<span class="kbd mod">{html.escape(token[1:-1])}</span>'
        if token.startswith("{") and token.endswith("}"):
            return f'<span class="kbd ph">{html.escape(token[1:-1])}</span>'
        return f'<span class="kbd">{html.escape(token)}</span>'
    chords = []
    for p in spec.split(" / "):
        chords.append('<span class="chord">' + "".join(cap(t) for t in TOKEN_RE.findall(p)) + "</span>")
    return '<span class="sep">/</span>'.join(chords)


def render_row(row: dict) -> str:
    keys = row.get("keys", "")
    desc = row.get("desc", "")
    kind = row.get("kind", "cmd")
    if kind == "cmd":
        keyhtml = f'<code class="cmd">{highlight_snippet(keys, row.get("lang"))}</code>'
    else:
        keyhtml = render_keys(keys)
    return (f'<div class="row"><div class="keys">{keyhtml}</div>'
            f'<div class="desc">{html.escape(desc)}</div></div>')


def _code_block(code) -> str:
    """code may be a list of lines, or {"lang":..., "lines"|"code":...}."""
    lang = None
    if isinstance(code, dict):
        lang = code.get("lang")
        lines = code.get("lines") or code.get("code") or []
    else:
        lines = code
    if isinstance(lines, str):
        text = lines
    else:
        text = "\n".join(lines)
    return f'<pre class="code">{highlight_snippet(text, lang)}</pre>'


def render_card(sec: dict, palette: dict) -> str:
    tool = sec.get("tool", "default")
    accent = palette.get(tool, "#475569")
    tag = sec.get("tag", tool.replace("-", " ").replace("_", " ").title())
    rows = "".join(render_row(r) for r in sec.get("rows", []))
    code = _code_block(sec["code"]) if sec.get("code") else ""
    note = f'<div class="note">{html.escape(sec["note"])}</div>' if sec.get("note") else ""
    tag_html = f'<span class="tag">{html.escape(tag)}</span>' if tag else ""
    return (f'<section class="card" style="--accent:{accent}">'
            f'<header><span class="ttl">{html.escape(sec.get("title",""))}</span>{tag_html}</header>'
            f'{code}{rows}{note}</section>')


def build_palette(spec: dict) -> dict:
    out, explicit, i = {}, spec.get("palette", {}), 0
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
        items = [{"cap": "cmd", "cls": "", "text": "command / method"},
                 {"cap": "x", "cls": "ph", "text": "placeholder"}]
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
    columns = int(page.get("columns", 1))          # single column by default
    cards = "".join(render_card(s, palette) for s in spec.get("sections", []))
    legend = build_legend(spec)
    title = html.escape(spec.get("title", "Refcard"))
    subtitle = html.escape(spec.get("subtitle", ""))
    subtitle_html = f'<div class="subtitle">{subtitle}</div>' if subtitle else ""
    footer = spec.get("footer", "")
    footer_html = f'<div class="foot">{html.escape(footer)}</div>' if footer else ""
    # In single-column mode, cap the reading measure so lines don't run too wide.
    wrap_max = "max-width:52rem;margin:0 auto;" if columns == 1 else ""

    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
:root {{
  --ink:#1b2026; --muted:#5b6671; --line:#e3e7eb;
  --mono:"SFMono-Regular",Menlo,Consolas,"DejaVu Sans Mono",monospace;
  --sans:"Helvetica Neue",Arial,"DejaVu Sans",sans-serif;
}}
* {{ box-sizing:border-box; }}
body {{ margin:0; font-family:var(--sans); color:var(--ink); font-size:10px; line-height:1.4; }}
.wrap {{ column-count:{columns}; column-gap:13px; {wrap_max} }}

.banner {{ column-span:all; display:flex; align-items:flex-end; justify-content:space-between;
  border-bottom:2.5px solid var(--ink); padding-bottom:7px; margin-bottom:12px; gap:16px; }}
.banner h1 {{ font-size:21px; margin:0; letter-spacing:-.3px; }}
.banner .subtitle {{ color:var(--muted); font-size:11px; margin-top:2px; }}
.banner .legend {{ text-align:right; color:var(--muted); font-size:8.5px; line-height:1.7; white-space:nowrap; }}
.banner .legend .kbd {{ font-size:7.5px; }}

.card {{ break-inside:avoid; background:#fff; border:1px solid var(--line);
  border-radius:7px; padding:9px 11px 8px; margin:0 0 10px;
  box-shadow:0 1px 2px rgba(20,30,40,.05); border-top:3px solid var(--accent); }}
.card header {{ display:flex; align-items:baseline; justify-content:space-between; margin:1px 0 7px; gap:6px; }}
.card .ttl {{ font-size:12.5px; font-weight:700; color:var(--accent); letter-spacing:-.1px; }}
.card .tag {{ font-size:7.5px; font-weight:700; text-transform:uppercase; letter-spacing:.7px;
  color:var(--accent); background:color-mix(in srgb,var(--accent) 11%,#fff);
  border:1px solid color-mix(in srgb,var(--accent) 28%,#fff);
  padding:1.5px 6px; border-radius:20px; white-space:nowrap; }}

.row {{ display:grid; grid-template-columns:minmax(38%,auto) 1fr; gap:10px; align-items:start;
  padding:3px 0; border-top:1px solid #f0f2f4; }}
.row:first-of-type {{ border-top:0; }}
.keys {{ overflow-wrap:anywhere; }}
.desc {{ color:#39424c; overflow-wrap:break-word; }}
.chord {{ white-space:nowrap; }}
.sep {{ color:#aeb6bd; margin:0 3px; font-size:8px; }}

.kbd {{ display:inline-block; font-family:var(--mono); font-size:8.5px; font-weight:600;
  line-height:1; color:#222b33; padding:2.5px 4.5px; margin:1px .5px;
  background:linear-gradient(#ffffff,#eef1f4); border:1px solid #c4ccd3;
  border-bottom-width:2.5px; border-radius:4px; box-shadow:0 1px 0 rgba(0,0,0,.05); }}
.kbd.mod {{ {MOD_STYLE} }}
.kbd.ph {{ {PH_STYLE} }}

.code {{ font-family:var(--mono); font-size:8.6px; line-height:1.6; color:#f8f8f2;
  background:{CODE_BG}; border-radius:5px; padding:7px 9px; margin:0 0 7px;
  white-space:pre-wrap; overflow-wrap:anywhere; }}
.cmd {{ font-family:var(--mono); font-size:8.6px; color:#1f2a33;
  background:#eef1f4; border:1px solid #dde3e8; border-radius:4px; padding:1.5px 5px;
  overflow-wrap:anywhere; }}

.note {{ margin-top:7px; padding-top:6px; border-top:1px dashed #e1e6ea;
  color:var(--muted); font-size:8.5px; line-height:1.5; }}
.foot {{ column-span:all; margin-top:4px; padding-top:7px; border-top:1px solid var(--line);
  color:var(--muted); font-size:8px; text-align:center; }}

/* syntax highlighting (Pygments) */
{CODE_CSS}
{CMD_CSS}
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
                   margin={"top": "11mm", "bottom": "11mm", "left": "11mm", "right": "11mm"})
            b.close()
        print(f"PDF: {out_pdf}")
        print(f"HTML: {out_html}")
    except Exception as e:
        print(f"[warn] Chromium render failed ({e}). Wrote HTML only: {out_html}", file=sys.stderr)


if __name__ == "__main__":
    main()
