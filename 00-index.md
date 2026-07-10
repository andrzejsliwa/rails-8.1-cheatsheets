# Ruby on Rails 8.1 — Cheatsheet / Refcard Set

> **Version:** Rails **8.1.3** (current stable, released 2026-03-24) · **Source of truth:** [guides.rubyonrails.org](https://guides.rubyonrails.org/) + [api.rubyonrails.org](https://api.rubyonrails.org/)

A complete, no-gaps quick reference for the whole framework: models, views, controllers, every component, the modern front-end + ops stack, testing, and the full API surface. Each card is standalone, dense, and copy-paste friendly.

---

## The Rails 8.1 default stack (what `rails new` gives you)

| Concern | Default |
|---|---|
| Database | **SQLite** (production-ready) |
| Asset pipeline | **Propshaft** (Sprockets is legacy) |
| JavaScript | **Import maps** + **Hotwire** (Turbo + Stimulus) |
| Background jobs | **Solid Queue** |
| Caching | **Solid Cache** |
| WebSockets | **Solid Cable** |
| Deployment | **Kamal 2** + **Thruster** |
| Testing | **Minitest** (system tests via Capybara) |
| Authentication | Built-in generator: `bin/rails generate authentication` |
| Autoloader | **Zeitwerk** |

Enable the modern defaults with `config.load_defaults 8.1` in `config/application.rb`.

## New in Rails 8.1 (highlights)

- **Active Job Continuations** — resumable multi-step jobs → [20-active-job.md](20-active-job.md)
- **Structured Event Reporting** — unified structured events with tags/context → [35-instrumentation-and-errors.md](35-instrumentation-and-errors.md)
- **Local CI** — `config/ci.rb` + `bin/ci` → [30-testing.md](30-testing.md)
- **Markdown rendering** — `render markdown:` / `respond_to` → [13-action-view-and-rendering.md](13-action-view-and-rendering.md)
- **`rails credentials:fetch`** — Kamal secret retrieval → [04-credentials-and-secrets.md](04-credentials-and-secrets.md)
- **Deprecatable Active Record associations** (`:warn`/`:raise`/`:notify`) → [09-associations.md](09-associations.md)
- **Alphabetical schema column sorting**, order-dependent-finder deprecation → [10-query-interface.md](10-query-interface.md)
- **Registry-free Kamal deploys** (Kamal 2.8+) → [37-deployment-kamal.md](37-deployment-kamal.md)
- Deprecations/removals: Sidekiq & SuckerPunch AJ adapters, `String#mb_chars`, `Benchmark.ms`, semicolon query-string separators, SQLite3 `:retries`.

---

## Table of Contents

### A · Getting Started & Tooling
- [01 — CLI & `bin/` scripts](01-cli-and-bin.md)
- [02 — Generators](02-generators.md)
- [03 — Project structure & configuration](03-project-structure-and-config.md)
- [04 — Credentials & secrets](04-credentials-and-secrets.md)

### B · Models — Active Record & Active Model
- [05 — Active Record basics](05-activerecord-basics.md)
- [06 — Migrations](06-migrations.md)
- [07 — Validations](07-validations.md)
- [08 — Callbacks](08-callbacks.md)
- [09 — Associations](09-associations.md)
- [10 — Query interface](10-query-interface.md)
- [11 — Active Model](11-active-model.md)
- [12 — Advanced Active Record (PostgreSQL, multi-DB, encryption, composite PKs)](12-advanced-activerecord.md)

### C · Views
- [13 — Action View & rendering](13-action-view-and-rendering.md)
- [14 — View helpers](14-view-helpers.md)
- [15 — Form helpers](15-form-helpers.md)

### D · Controllers & Routing
- [16 — Action Controller](16-action-controller.md)
- [17 — Action Controller advanced](17-action-controller-advanced.md)
- [18 — Routing](18-routing.md)
- [19 — API-only applications](19-api-only.md)

### E · Other Components
- [20 — Active Job](20-active-job.md)
- [21 — Action Mailer](21-action-mailer.md)
- [22 — Action Mailbox](22-action-mailbox.md)
- [23 — Action Text](23-action-text.md)
- [24 — Active Storage](24-active-storage.md)
- [25 — Action Cable](25-action-cable.md)
- [26 — Active Support core extensions](26-active-support.md)

### F · Front-End / Assets (modern stack)
- [27 — Propshaft & the asset pipeline](27-propshaft-and-assets.md)
- [28 — Import maps & JavaScript](28-importmaps-and-js.md)
- [29 — Hotwire: Turbo & Stimulus](29-hotwire-turbo-stimulus.md)

### G · Cross-Cutting Concerns
- [30 — Testing (hub / overview)](30-testing.md)
  - [30a — Model / unit tests](30a-testing-models.md)
  - [30b — Controller / integration / request tests](30b-testing-controllers-integration.md)
  - [30c — System (browser/E2E) tests](30c-testing-system.md)
  - [30d — Mailer / job / cable tests](30d-testing-mailers-jobs-cable.md)
  - [30e — View / helper / routing / generator tests](30e-testing-views-helpers-routing.md)
  - [30f — Fixtures (deep dive)](30f-fixtures.md)
- [31 — Internationalization (I18n)](31-i18n.md)
- [32 — Caching](32-caching.md)
- [33 — Security](33-security.md)
- [34 — Debugging](34-debugging.md)
- [35 — Instrumentation & error reporting](35-instrumentation-and-errors.md)
- [36 — Autoloading (Zeitwerk)](36-autoloading-zeitwerk.md)

### H · Production & Ops
- [37 — Deployment with Kamal 2](37-deployment-kamal.md)
- [38 — Thruster & runtime](38-thruster-and-runtime.md)
- [39 — The Solid trifecta (Queue / Cache / Cable)](39-solid-trifecta.md)
- [40 — Performance tuning](40-performance.md)
- [41 — Authentication](41-authentication.md)

### I · Extending Rails
- [42 — Engines & plugins](42-engines-and-plugins.md)
- [43 — Rack, custom generators & threading](43-rack-generators-threading.md)

### J · API Reference Map
- [44 — Full API map (api.rubyonrails.org)](44-api-map.md)

---

## Coverage map (official guides → cards)

Every official Rails 8.1 guide maps to at least one card above: Getting Started → 01–03; Active Record (Basics/Migrations/Validations/Callbacks/Associations/Query Interface) → 05–10; Active Model → 11; PostgreSQL/Multiple DBs/Encryption/Composite PKs → 12; Action View/Layouts/Helpers/Forms → 13–15; Action Controller (+Advanced)/Routing → 16–18; API-only → 19; Active Support Core Extensions → 26; Action Mailer/Mailbox/Text → 21–23; Active Job → 20; Active Storage → 24; Action Cable → 25; I18n → 31; Testing → 30; Debugging → 34; Configuring → 03; Command Line → 01/02; Asset Pipeline/JS → 27–29; Initialization & Autoloading → 36; Instrumentation → 35; Caching → 32; Securing → 33; Error Reporting → 35; Performance for Deployment → 40; Plugins/Engines/Rack/Generators/Threading → 42–43. Full API → 44.
