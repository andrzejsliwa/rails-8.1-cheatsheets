#!/usr/bin/env python3
"""
Combine several refcard specs into ONE cohesive spec (single banner, single
column). Each source spec becomes a color-coded, tagged sub-domain so the merged
card stays navigable.

Usage:
    python bin/combine.py --out active-record \
        --title "Rails 8.1 · Active Record" \
        --subtitle "Models & migrations — one reference" \
        --footer "Source: guides.rubyonrails.org · Rails 8.1.3" \
        05:Basics 06:Migrations 07:Validations 08:Callbacks \
        09:Associations 10:Query 11:"Active Model" 12:Advanced

Each positional arg is `<spec-prefix>[:Label]`. `<spec-prefix>` matches
specs/<prefix>*.json; Label (optional) is the sub-domain tag (else derived from
the source title). Writes specs/<out>.json — render it with bin/render-all.sh <out>.
"""
import sys, os, json, glob, argparse

COLORS = ["#1f6feb", "#0e8a8f", "#b9650b", "#6d28d9",
          "#0a7d63", "#c2255c", "#334155", "#a21caf"]

SPECS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "specs")


def derive_label(title: str) -> str:
    t = title.split("·")[-1].strip() if "·" in title else title.strip()
    for junk in ("Active Record ", "Active Record"):
        if t.startswith(junk) and t != "Active Record":
            t = t[len(junk):].strip()
    return t or "Section"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True, help="output spec basename (writes specs/<out>.json)")
    ap.add_argument("--title", required=True)
    ap.add_argument("--subtitle", default="")
    ap.add_argument("--footer", default="")
    ap.add_argument("sources", nargs="+", help="<spec-prefix>[:Label] ...")
    args = ap.parse_args()

    combined = {
        "title": args.title,
        "subtitle": args.subtitle,
        "footer": args.footer,
        "page": {"size": "A4", "orientation": "portrait", "columns": 1},
        "legend": [
            {"cap": "cmd", "cls": "", "text": "command / method"},
            {"cap": "x", "cls": "ph", "text": "placeholder"},
            {"text": "colored tag = sub-domain"},
        ],
        "palette": {},
        "sections": [],
    }

    for i, token in enumerate(args.sources):
        prefix, _, label = token.partition(":")
        matches = sorted(glob.glob(os.path.join(SPECS, f"{prefix}*.json")))
        if not matches:
            sys.exit(f"No spec matches prefix '{prefix}' in {SPECS}")
        spec = json.load(open(matches[0]))
        label = label.strip() or derive_label(spec.get("title", prefix))
        gid = f"grp{i}"
        color = COLORS[i % len(COLORS)]
        combined["palette"][gid] = {"label": label, "color": color}
        for sec in spec.get("sections", []):
            sec = dict(sec)          # shallow copy
            sec["tool"] = gid        # recolor by sub-domain
            sec["tag"] = label       # tag every card with its sub-domain
            combined["sections"].append(sec)

    out_path = os.path.join(SPECS, f"{args.out}.json")
    with open(out_path, "w") as f:
        json.dump(combined, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print(f"Wrote {out_path}: {len(combined['sections'])} sections from {len(args.sources)} sources")


if __name__ == "__main__":
    main()
