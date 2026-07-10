# Project Structure & Configuration
Rails 8.1
Scope: directory layout, `config/application.rb`, environments, `config.load_defaults 8.1`, initializers, `config/ci.rb`, `config/deploy.yml`, Ruby version.
Guide: https://guides.rubyonrails.org/configuring.html

## Directory layout
```
app/          controllers, models, views, helpers, jobs, mailers, channels,
              javascript/, assets/, views/layouts/  (+ app/models/concerns, controllers/concerns)
bin/          setup, dev, rails, ci, rubocop, brakeman, kamal, thrust
config/       application.rb, boot.rb, environment.rb, routes.rb,
              environments/{development,production,test}.rb,
              initializers/*.rb, locales/*.yml, credentials.yml.enc, master.key,
              database.yml, cable.yml, cache.yml, queue.yml, storage.yml,
              importmap.rb, puma.rb, deploy.yml, ci.rb (8.1)
db/           migrate/, schema.rb (or structure.sql), seeds.rb
lib/          tasks/*.rake, custom libraries, lib/templates (generator overrides)
public/       static files served as-is
test/         models/, controllers/, system/, fixtures/, test_helper.rb
config/ci.rb  local CI pipeline (8.1)
Gemfile / Gemfile.lock / .ruby-version / Dockerfile / .kamal/
```
Note: with Zeitwerk, `lib/` is NOT autoloaded by default; add dirs to `config.autoload_paths` if needed.

## `config/application.rb` — cross-environment config
```ruby
require_relative "boot"
require "rails/all"          # or cherry-pick frameworks
Bundler.require(*Rails.groups)

module Myapp
  class Application < Rails::Application
    config.load_defaults 8.1               # opt into 8.1 framework defaults
    config.autoload_lib(ignore: %w[assets tasks])

    config.time_zone = "UTC"
    config.eager_load_paths << Rails.root.join("extras")
    config.i18n.default_locale = :en
    config.generators.system_tests = nil
  end
end
```

## Environments
- `config/environments/development.rb` — reloading on, no eager load, verbose errors.
- `config/environments/production.rb` — eager load, caching, SSL, log level, asset host.
- `config/environments/test.rb` — deterministic, cache off, `eager_load` from CI env.
- Select with `RAILS_ENV=production` (or `-e`). Custom envs: copy a file and set `RAILS_ENV`.

```ruby
# config/environments/production.rb (excerpt)
config.enable_reloading = false
config.eager_load = true
config.cache_classes = true
config.assume_ssl = true
config.force_ssl = true
config.active_record.dump_schema_after_migration = false
```

## `config.load_defaults 8.1` — what it flips on
Loads all defaults up to 8.1 (newer overrides older). Notable 8.1 defaults:
| Setting | 8.1 default |
|---|---|
| `config.action_controller.action_on_path_relative_redirect` | `:raise` |
| `config.action_view.remove_hidden_field_autocomplete` | `true` |
| `config.active_record.raise_on_missing_required_finder_order_columns` | `true` |
| `config.yjit` | enabled (unless a local/dev env) |

Carried from 8.0: `Regexp.timeout = 1`, `config.action_dispatch.strict_freshness = true`.
Framework-default deltas live in `config/initializers/new_framework_defaults_8_1.rb` — flip individually when upgrading, then bump `load_defaults`.

## Common config options
```ruby
config.time_zone = "Warsaw"
config.autoload_paths  << Rails.root.join("app/services")   # eager+autoload for lib-style dirs
config.eager_load_paths << Rails.root.join("app/services")
config.active_record.schema_format = :ruby                  # or :sql -> structure.sql
config.active_record.default_timezone = :utc
config.action_controller.default_url_options = { host: "example.com" }
config.action_mailer.delivery_method = :smtp
config.i18n.available_locales = [:en, :pl]
config.credentials.content_path = "config/credentials.yml.enc"
config.credentials.key_path     = "config/master.key"
config.generators { |g| g.orm :active_record, primary_key_type: :uuid }
```

## Initializers
- Files in `config/initializers/*.rb` run **after** frameworks load, alphabetically.
- Order explicitly with `initializer "name", before:/after:` inside a Railtie/Engine.
- Inspect order: `bin/rails initializers`.
- Prefer public `config.*` setters over touching classes directly (avoids autoload/reload breakage).

## `config/ci.rb` + `bin/ci` (8.1)
A Ruby DSL for a local CI pipeline, run with `bin/ci`:
```ruby
# config/ci.rb
CI.run do
  step "Setup", "bin/setup --skip-server"
  step "Style: Ruby",   "bin/rubocop"
  step "Security: Brakeman", "bin/brakeman --no-pager"
  step "Tests: Rails",  "bin/rails test test:system"
  # optional: require GitHub PR signoff via the gh CLI
end
```

## `config/deploy.yml` (Kamal 2)
```yaml
service: myapp
image: user/myapp
servers:
  web:
    - 192.168.0.1
registry:
  username: user
  password:
    - KAMAL_REGISTRY_PASSWORD
env:
  secret:
    - RAILS_MASTER_KEY
```
Deploy: `bin/kamal setup` then `bin/kamal deploy`. Thruster fronts Puma (see 01-cli-and-bin.md).

## Ruby version & Gemfile
- `.ruby-version` pins Ruby (read by rbenv/rvm/chruby and by `ruby "x.y.z"` in the Gemfile).
- `Gemfile` groups: `:default`, `:development`, `:test`, `:production`.
```ruby
ruby file: ".ruby-version"
gem "rails", "~> 8.1.3"
```

## Key API — classes & methods
- **`Rails::Application::Configuration`** — `load_defaults(target)`, `time_zone=`, `eager_load=`, `autoload_paths`, `generators`. https://api.rubyonrails.org/classes/Rails/Application/Configuration.html
- **`Rails::Application`** — `config`, `credentials`, `secret_key_base`, `initialize!`. https://api.rubyonrails.org/classes/Rails/Application.html
- **`Rails::Railtie`** — `initializer`, `config`, `rake_tasks`; extension point. https://api.rubyonrails.org/classes/Rails/Railtie.html
- **`Rails::Engine`** — mountable app with its own paths. https://api.rubyonrails.org/classes/Rails/Engine.html
- **`Rails`** module — `Rails.root`, `Rails.env`, `Rails.application`, `Rails.logger`. https://api.rubyonrails.org/classes/Rails.html

## Gotchas & 8.1 changes
- **`config/ci.rb` + `bin/ci`** are new in 8.1 — a canonical local CI runner replacing ad-hoc scripts.
- `config.load_defaults 8.1` turns on **YJIT** in non-local envs and makes **path-relative redirects raise** — audit any `redirect_to` using relative paths.
- **`raise_on_missing_required_finder_order_columns`** defaults true: `first`/`last`/implicit-order finders on tables without a clear order can now raise. Add explicit `.order(...)`.
- `lib/` is not autoloaded by default under Zeitwerk; use `config.autoload_lib(ignore: [...])` (already in generated apps).
- Structured Event Reporting (`Rails.event.notify(...)`) is new in 8.1 for instrumentation.

## See also
01-cli-and-bin.md · 02-generators.md · 04-credentials-and-secrets.md
