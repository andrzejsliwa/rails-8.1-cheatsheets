# Ruby on Rails 8.1 Cheatsheets

A complete set of reference cards ("refcards") for **Ruby on Rails 8.1.3** — the current stable release. Covers the full framework, its workflows, tooling, testing, the modern front-end + ops stack, and the entire public API surface.

## How to use

Start at **[00-index.md](00-index.md)** — the master table of contents, the default-stack overview, and a "new in 8.1" summary.

- **51 cards**, numbered `00`–`44` (with a detailed testing sub-series `30a`–`30f`), grouped A–J (Getting Started → Models → Views → Controllers → Components → Front-End → Cross-Cutting → Ops → Extending → API Map).
- **Testing is covered in depth:** `30` is the hub; `30a`–`30f` give per-type deep dives (model, controller/integration, system, mailer/job/cable, view/helper/routing/generator) plus a full fixtures card — each with the complete assertion catalog for that test type.
- Each card links to its matching official guide and to the relevant [api.rubyonrails.org](https://api.rubyonrails.org/) class pages.
- Cards are plain Markdown: grep them, copy snippets, or read them in any editor / Markdown viewer.

## Sources

Everything is written against the official Rails 8.1.3 documentation:
- Guides — https://guides.rubyonrails.org/
- API reference — https://api.rubyonrails.org/
- 8.1 release notes — https://guides.rubyonrails.org/8_1_release_notes.html

Deprecated or removed APIs are flagged as such; the default stack reflects `config.load_defaults 8.1`.
