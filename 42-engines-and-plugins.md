# Engines & Plugins

**Rails 8.1** — Building reusable, packageable Rails functionality: gemified plugins, mountable & full engines, isolation, migration sharing, and distribution.
Guides: [Getting Started with Engines](https://guides.rubyonrails.org/engines.html) · [Creating Rails Plugins](https://guides.rubyonrails.org/plugins.html)

An **engine** is a miniature Rails application that plugs into a host app. `Rails::Application` itself is a subclass of `Rails::Engine`, so your app *is* an engine — engines just aren't mounted at the root by default. A **plugin** is the packaging: a gem that may or may not contain an engine.

---

## Plugin / engine flavors

| Command | What you get | Use for |
|---------|--------------|---------|
| `rails plugin new NAME` | Bare gem: `lib/`, gemspec, dummy test app. No `app/`, no engine. | Core-class extensions, small helpers, rake tasks. |
| `rails plugin new NAME --full` | Engine skeleton **sharing the host namespace** (`app/`, `config/routes.rb`, no `isolate_namespace`). | Add models/controllers that blend into the host app. |
| `rails plugin new NAME --mountable` | **Isolated** engine (`isolate_namespace`, namespaced `app/`, own `ApplicationController`/`ApplicationHelper`, asset manifests, mountable at a path). | Self-contained features: admin panels, blogs, API modules, distributable gems. |

```bash
rails plugin new blorgh --mountable
rails plugin new blorgh --full
rails plugin new blorgh --dummy-path=spec/dummy   # relocate test host app
rails plugin new blorgh --skip-test --skip-git
rails plugin new blorgh -T                         # skip test files
rails plugin new --help                            # all options
```

Generated layout (mountable):

```
blorgh/
├─ blorgh.gemspec          # metadata + deps (edit the TODOs!)
├─ lib/
│  ├─ blorgh.rb            # top module; config (mattr_accessor)
│  └─ blorgh/
│     ├─ engine.rb         # class Engine < Rails::Engine; isolate_namespace Blorgh
│     └─ version.rb
├─ app/                    # controllers/models/views/... under blorgh/ subdir
├─ config/routes.rb        # Blorgh::Engine.routes.draw
├─ bin/{rails,test}
└─ test/dummy/             # a real Rails host app used to run the engine's tests
```

---

## Isolation — `isolate_namespace`

```ruby
# lib/blorgh/engine.rb
module Blorgh
  class Engine < ::Rails::Engine
    isolate_namespace Blorgh
  end
end
```

Effects of isolating under module `Blorgh`:
- **Models** live in `app/models/blorgh/` → class `Blorgh::Article`, table **`blorgh_articles`** (namespace prefixes the table).
- **Controllers/helpers** namespaced; engine gets its own `Blorgh::ApplicationController < ::ApplicationController` and `Blorgh::ApplicationHelper` (helpers are NOT shared with the host).
- **Routes** are drawn in `Blorgh::Engine.routes` and do not leak into the host router.
- URL helpers are scoped: use the `blorgh.` proxy from the app and `main_app.` from the engine (see routing below).

Without `isolate_namespace` (`--full`), models/controllers/routes merge into the host's global namespace — simpler, but collision-prone.

---

## Mounting in a host application

```ruby
# Host app Gemfile
gem "blorgh", path: "engines/blorgh"          # local
gem "blorgh", git: "https://github.com/you/blorgh.git"
gem "blorgh", "~> 1.0"                          # released gem

# Host app config/routes.rb
Rails.application.routes.draw do
  mount Blorgh::Engine, at: "/blog"                    # isolated engine
  mount Blorgh::Engine => "/blog", as: "blorgh_engine" # custom helper name
end
```

Full (non-isolated) engines are typically **not** mounted — their routes are appended to the host router automatically via `Blorgh::Engine.routes.draw`.

---

## Routing across the boundary

| Context | Reach engine routes | Reach host app routes |
|---------|--------------------|-----------------------|
| From the **host app** | `blorgh.articles_path` | `articles_path` |
| From **inside the engine** | `articles_path` (or `blorgh.articles_path`) | `main_app.root_path` |

```erb
<%= link_to "Blog",  blorgh.articles_path %>   <!-- app view -->
<%= link_to "Home",  main_app.root_path %>      <!-- engine view -->
```

`main_app` and `<engine_name>` are route-helper proxies injected because the namespace is isolated.

---

## Sharing / copying migrations

Engine migrations live in `db/migrate/` of the engine but must be **copied into the host** so they run in the host's schema:

```bash
bin/rails blorgh:install:migrations     # copy this engine's migrations into host db/migrate
bin/rails railties:install:migrations   # copy migrations from ALL mounted engines
bin/rails db:migrate                     # run them in the host
bin/rails db:migrate SCOPE=blorgh        # run only blorgh-scoped migrations
bin/rails db:migrate SCOPE=blorgh VERSION=0  # revert all blorgh migrations
```

Copied files are timestamped and annotated `# This migration comes from blorgh (originally <ver>)`. Re-running `install:migrations` skips already-copied migrations.

---

## Configuration & host↔engine hooks

```ruby
# lib/blorgh.rb — configuration point
module Blorgh
  mattr_accessor :author_class            # host sets Blorgh.author_class = "User"
end

# app/models/blorgh/article.rb — resolve host class lazily
belongs_to :author, class_name: Blorgh.author_class.to_s
```

```ruby
# Host: config/initializers/blorgh.rb
Blorgh.author_class = "User"
```

Engine `initializer` / config (in `engine.rb`):

```ruby
module Blorgh
  class Engine < ::Rails::Engine
    isolate_namespace Blorgh

    config.generators.api_only = true
    config.generators do |g|
      g.orm             :active_record
      g.test_framework  :test_unit, fixture: false
    end

    initializer "blorgh.assets" do |app|
      app.config.assets.precompile += %w[blorgh_manifest.js] if app.config.respond_to?(:assets)
    end

    # Prepend an engine load path onto the host's autoload paths
    initializer "blorgh.factories", after: "factory_bot.set_factory_paths" do
      FactoryBot.definition_file_paths << root.join("spec", "factories") if defined?(FactoryBot)
    end
  end
end
```

---

## Overriding engine pieces from the host app

- **Views:** create `app/views/blorgh/articles/index.html.erb` in the host — it wins over the engine's copy (host view paths precede engine paths).
- **Assets:** reference with the namespace, e.g. `<%= stylesheet_link_tag "blorgh/style" %>`.
- **Controllers/models:** use an overrides dir loaded via `to_prepare` so it survives reloads:

```ruby
# config/application.rb
overrides = "#{Rails.root}/app/overrides"
Rails.autoloaders.main.ignore(overrides)          # don't autoload these
config.to_prepare do
  Dir.glob("#{overrides}/**/*_override.rb").sort.each { |f| load f }
end
```
```ruby
# app/overrides/models/blorgh/article_override.rb
Blorgh::Article.class_eval { has_many :comments }
```

---

## Testing an engine

Tests run against the bundled `test/dummy` host app:

```bash
cd blorgh && bin/test
# dummy app db setup
cd test/dummy && bin/rails db:create db:migrate && cd ../..
```

```ruby
module Blorgh
  class ArticlesControllerTest < ActionDispatch::IntegrationTest
    include Engine.routes.url_helpers
    setup { @routes = Engine.routes }   # tell the test to use engine routes
  end
end
```

---

## Publishing as a gem

```bash
# blorgh.gemspec — fill in homepage/summary/description/license, add runtime deps
spec.add_dependency "rails", ">= 8.1"

bundle exec rake build      # -> pkg/blorgh-<version>.gem
bundle exec rake install    # build + install locally
bundle exec rake release    # tag, push git, push to rubygems.org
```

Consumers add the gem and (for engines) `mount` it + `bin/rails blorgh:install:migrations`.

---

## Key API — classes & methods

- [`Rails::Engine`](https://api.rubyonrails.org/v8.1.3/classes/Rails/Engine.html) — base class; `isolate_namespace(mod)`, `.routes`, `.instance`, `config`, `initializer(name, opts, &blk)`, `endpoint`, `.load_seed`, `paths`, `root`.
- [`Rails::Engine::Configuration`](https://api.rubyonrails.org/v8.1.3/classes/Rails/Engine/Configuration.html) — `generators`, `middleware`, `paths`, `eager_load_paths`, `autoload_paths`.
- [`Rails::Railtie`](https://api.rubyonrails.org/v8.1.3/classes/Rails/Railtie.html) — lighter base for non-engine plugins; `initializer`, `rake_tasks`, `console`, `runner`, `generators`, `config`.
- [`Rails::Application`](https://api.rubyonrails.org/v8.1.3/classes/Rails/Application.html) — the host app, itself a `Rails::Engine`.
- Router: [`ActionDispatch::Routing::Mapper#mount`](https://api.rubyonrails.org/v8.1.3/classes/ActionDispatch/Routing/Mapper/Base.html#method-i-mount) — `mount(app, at:, as:, via:)`.
- Config helper: `ActiveSupport::OrderedOptions` for `config.blorgh.*` namespaced settings.
- `ActiveSupport.on_load(:active_record) { ... }` / `on_load(:action_controller)` — inject behavior without eager-loading the framework.

---

> **Gotchas & 8.1 changes**
> - **`isolate_namespace` prefixes table names** (`blorgh_articles`) and disables helper sharing — set it before adding models or you'll rename tables later.
> - Migrations are **not** auto-run from the engine; you must `install:migrations` into the host. `railties:install:migrations` grabs every engine at once.
> - Use `blorgh.` / `main_app.` route proxies — plain `*_path` from the wrong side raises `NoMethodError`/`ActionController::UrlGenerationError`.
> - Load host overrides through `config.to_prepare`, not a bare `require` — a `require` runs once and is wiped by the reloader in development.
> - Fill in the gemspec TODOs (summary/description/homepage) — `gem build` / `rake release` fail on placeholder metadata.
> - Rails 8.1 keeps engines on **Zeitwerk** autoloading; don't add engine dirs to the host's `autoload_paths` manually — the engine registers its own loader.
> - Prefer [`config.autoload_lib`](https://guides.rubyonrails.org/autoloading_and_reloading_constants.html) in modern engines instead of stuffing everything into `lib/` requires.

**See also:** `43-rack-generators-threading.md` (Railtie initializers, custom generators, `ActiveSupport.on_load`), and your routing / autoloading cards.
