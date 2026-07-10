#!/usr/bin/env python3
"""
Bootstrap a refcard content spec from a Markdown documentation file.

Usage:
    python md_to_spec.py CARD.md [--title "Custom Title"] > content.json

This is a *starter* — it over-includes on purpose. Heuristics:
  - first `# H1`            -> spec.title
  - first prose line after  -> spec.subtitle (bold/links stripped)
  - a `Guide:`/`Official guide:` line -> appended to footer
  - each `##` / `###`       -> one card (section); heading text = card title
  - fenced ```code```       -> the card's dark `code` block
  - Markdown tables         -> `cmd` rows (col0 = keys, remaining cols = desc)
  - `- `code` — desc`       -> `cmd` rows
  - other bullets           -> folded into the card `note`

Then EDIT the output down to the 30-70 highest-value entries and set the palette.
Meta sections ("See also", "Key API", "Gotchas") are kept but usually trimmed.
"""
import sys, os, json, re

LINK_RE = re.compile(r"\[([^\]]+)\]\([^)]*\)")
CODE_SPAN_RE = re.compile(r"`([^`]+)`")
SLUG_RE = re.compile(r"[^a-z0-9]+")


def strip_md(text: str) -> str:
    text = LINK_RE.sub(r"\1", text)          # [label](url) -> label
    text = text.replace("**", "").replace("__", "")
    text = text.replace("`", "")
    return text.strip()


def slug(text: str) -> str:
    s = SLUG_RE.sub("-", text.lower()).strip("-")
    return "-".join(s.split("-")[:3]) or "section"


def first_code_span(text: str):
    m = CODE_SPAN_RE.search(text)
    return m.group(1) if m else None


def parse(md: str, forced_title=None):
    lines = md.splitlines()
    spec = {"title": forced_title or "Refcard", "subtitle": "", "footer": "",
            "page": {"size": "A4", "orientation": "portrait", "columns": 2},
            "palette": {}, "sections": []}
    got_title = bool(forced_title)
    got_subtitle = False
    sections = spec["sections"]
    cur = None
    in_code = False
    code_buf = []
    i = 0
    n = len(lines)

    def new_card(title):
        card = {"tool": slug(title), "title": strip_md(title), "rows": [], "code": [], "note": ""}
        sections.append(card)
        return card

    while i < n:
        line = lines[i]
        stripped = line.strip()

        # fenced code blocks
        if stripped.startswith("```") or stripped.startswith("~~~"):
            if not in_code:
                in_code = True
                code_buf = []
            else:
                in_code = False
                if cur is None:
                    cur = new_card("Overview")
                if cur["code"]:
                    cur["code"].append("")
                cur["code"].extend(code_buf)
            i += 1
            continue
        if in_code:
            code_buf.append(line)
            i += 1
            continue

        # headings
        if stripped.startswith("# ") and not got_title:
            spec["title"] = strip_md(stripped[2:])
            got_title = True
            i += 1
            continue
        if stripped.startswith("### "):
            cur = new_card(stripped[4:])
            i += 1
            continue
        if stripped.startswith("## "):
            cur = new_card(stripped[3:])
            i += 1
            continue
        if stripped.startswith("# ") and got_title:
            cur = new_card(stripped[2:])
            i += 1
            continue

        # subtitle / guide capture (before any card)
        if cur is None and stripped and not stripped.startswith(("---", ">", "|", "-", "*")):
            low = stripped.lower()
            if low.startswith(("guide:", "official guide:")):
                url = strip_md(stripped.split(":", 1)[1])
                spec["footer"] = ("Source: " + url).strip()
            elif not got_subtitle:
                spec["subtitle"] = strip_md(stripped)
                got_subtitle = True
            i += 1
            continue

        # tables -> rows
        if stripped.startswith("|"):
            # header row if the NEXT line is a separator
            is_header = (i + 1 < n and re.match(r"^\s*\|[\s:|-]+\|?\s*$", lines[i + 1] or ""))
            cells = [c.strip() for c in stripped.strip("|").split("|")]
            if re.match(r"^[\s:|-]+$", stripped.strip("|")):
                i += 1
                continue  # separator
            if is_header:
                i += 2  # skip header + separator
                continue
            if cur is None:
                cur = new_card("Reference")
            keys = strip_md(cells[0]) if cells else ""
            desc = " · ".join(strip_md(c) for c in cells[1:] if c.strip())
            cur["rows"].append({"keys": keys, "desc": desc, "kind": "cmd"})
            i += 1
            continue

        # bullets
        m = re.match(r"^\s*[-*]\s+(.*)$", line)
        if m:
            body = m.group(1)
            code = first_code_span(body)
            if cur is None:
                cur = new_card("Notes")
            if code:
                rest = body.split("`" + code + "`", 1)[1] if ("`" + code + "`") in body else ""
                desc = strip_md(re.sub(r"^\s*[—:-]+\s*", "", rest))
                cur["rows"].append({"keys": code, "desc": desc, "kind": "cmd"})
            else:
                extra = strip_md(body)
                cur["note"] = (cur["note"] + " " + extra).strip() if cur["note"] else extra
            i += 1
            continue

        i += 1

    # tidy: drop empty code/note keys
    for s in sections:
        if not s.get("code"):
            s.pop("code", None)
        if not s.get("note"):
            s.pop("note", None)
    if not spec["subtitle"]:
        spec.pop("subtitle", None)
    if not spec["footer"]:
        spec.pop("footer", None)
    return spec


def main():
    args = [a for a in sys.argv[1:]]
    forced_title = None
    if "--title" in args:
        k = args.index("--title")
        forced_title = args[k + 1]
        del args[k:k + 2]
    if not args:
        print("Usage: python md_to_spec.py CARD.md [--title TITLE] > content.json", file=sys.stderr)
        sys.exit(2)
    with open(args[0]) as f:
        md = f.read()
    spec = parse(md, forced_title)
    print(json.dumps(spec, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
