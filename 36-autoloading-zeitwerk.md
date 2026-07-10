# Autoloading & Zeitwerk

**Rails 8.1** — Constant autoloading, eager loading, reloading and inflections powered by Zeitwerk (classic autoloader removed).
Official guide: <https://guides.rubyonrails.org/autoloading_and_reloading_constants.html>

Rails runs Zeitwerk in `zeitwerk` mode only. The `classic` autoloader (`ActiveSupport::Dependencies`, `require_dependency`, `const_missing`-based loading) is gone.

---

## File ↔ constant mapping

Zeitwerk maps **file paths to constant paths**: directories are namespaces, filenames are constants, via `String#camelize`.

| File under an autoload path | Expected constant |
|---|---|
| `app/models/user.rb` | `User` |
| `app/controllers/users_controller.rb` | `UsersController` |
| `app/controllers/admin/payments_controller.rb` | `Admin::PaymentsController` |
| `app/models/concerns/trackable.rb` | `Trackable` (concerns/ is a root, see collapse) |
| `lib/my_gem/parser.rb` (if `lib` autoloaded) | `MyGem::Parser` |

Rules:
- One top-level constant per file, matching the filename. A file may define nested constants under it.
- Directories introduce namespaces; a `foo/` directory implies module `Foo` (unless it is a root/collapsed dir).
- Rails does **not** require an explicit `foo.rb` to define module `Foo` — Zeitwerk autovivifies namespace modules from directories (implicit namespace). Define `foo.rb` only if you need custom behavior.

---

## The three path collections

```ruby
# config/application.rb  (or per-env)
config.autoload_paths       # reloadable, autoloaded  -> Rails.autoloaders.main
config.autoload_once_paths  # autoloaded, NOT reloaded -> Rails.autoloaders.once
config.eager_load_paths     # eager-loaded at boot when eager_load = true
```

| Collection | Autoloaded | Reloaded | Eager-loaded | Managed by |
|---|---|---|---|---|
| `autoload_paths` | yes | yes | yes (if also in eager_load_paths — Rails does this for `app/*`) | `main` |
| `autoload_once_paths` | yes | **no** | yes | `once` |
| `eager_load_paths` | (subset of above) | — | yes | — |

By default all `app/*` subdirs except `assets`, `javascript`, `views` are in both `autoload_paths` and `eager_load_paths`. Engines' paths are added too.

```ruby
# Add a reloadable dir
config.autoload_paths << "#{root}/extras"
config.eager_load_paths << "#{root}/extras"   # also eager-load it in prod

# lib/ helpers (Rails 7.1+): autoload + eager-load lib, skipping subdirs
config.autoload_lib(ignore: %w[assets tasks generators])

# Non-reloadable (safe to cache in framework objects: serializers, middleware)
config.autoload_once_paths << "#{root}/app/serializers"
config.autoload_lib_once(ignore: %w[assets tasks])
```
Do **not** mutate these with `<<` after boot; set them in `config/application.rb`.

---

## Eager vs lazy loading (dev vs prod)

```ruby
config.eager_load          # false in dev/test, true in production
config.rake_eager_load     # false by default — rake tasks don't eager load
```

- **Lazy (development/test):** constants load on first reference; unused files never load.
- **Eager (production):** at boot Rails calls `Zeitwerk::Loader.eager_load_all`, loading every file under eager_load_paths. Surfaces `NameError`s at boot instead of at request time, and is required for thread safety and to discover STI subclasses / registered subclasses.

Eager-load a single directory even when `eager_load = false`:
```ruby
Rails.autoloaders.main.eager_load_dir("#{Rails.root}/app/models/shapes")
```

---

## Reloading

```ruby
config.enable_reloading    # true in dev, false in prod
# legacy alias: config.cache_classes = !enable_reloading
```

- When enabled, Rails unloads all constants managed by `main` before the next request, so code is re-autoloaded on next access.
- Console: `reload!`.
- Manual: `Rails.application.reloader.reload!` or `Rails.autoloaders.main.reload` (must be paired with a fresh `eager_load` if eager loading).

**Never cache reloadable classes/modules.** After a reload the old class object is stale:
```ruby
joe = User.new; reload!; alice = User.new
joe.class == alice.class   # => false
```
Reference reloadable constants by name at call time; configure them inside `to_prepare`:
```ruby
Rails.application.config.to_prepare do   # runs on boot AND after each reload
  ApiGateway.endpoint = "https://example.com"
end

Rails.application.config.after_initialize do  # boot only
  # ...
end
```

---

## The autoloaders — `Rails.autoloaders`

```ruby
Rails.autoloaders.main               # reloadable Zeitwerk::Loader (autoload_paths)
Rails.autoloaders.once               # non-reloadable loader (autoload_once_paths)
Rails.autoloaders.each { |l| ... }   # iterate both
Rails.autoloaders.zeitwerk_enabled?  # => true (always in 8.1)

Rails.autoloaders.log!                          # trace to $stdout
Rails.autoloaders.logger = Rails.logger         # or a custom logger
```

---

## Custom inflections & acronyms

Zeitwerk camelizes filenames; `html_parser.rb` → `HtmlParser`. To get `HTMLParser` teach the inflector.

```ruby
# Global (also affects String#camelize everywhere) — config/initializers/inflections.rb
ActiveSupport::Inflector.inflections(:en) do |inflect|
  inflect.acronym "HTML"
  inflect.acronym "SSL"
end

# Per-autoloader override (does NOT touch String#camelize)
Rails.autoloaders.each do |autoloader|
  autoloader.inflector.inflect(
    "html_parser" => "HTMLParser",
    "ssl_error"   => "SSLError",
    "mysql_adapter" => "MySQLAdapter"
  )
end

# Replace with a plain Zeitwerk inflector (no Active Support dependency)
Rails.autoloaders.each do |autoloader|
  autoloader.inflector = Zeitwerk::Inflector.new
  autoloader.inflector.inflect("html_parser" => "HTMLParser")
end
```
Put inflector overrides in `config/initializers/` for apps without a `once` loader, or in `config/application.rb` if the `once` loader is used (it loads earlier).

---

## Ignoring, collapsing, namespaces

```ruby
# Ignore paths entirely (non-Ruby, or files not following conventions)
Rails.autoloaders.main.ignore("#{Rails.root}/app/services/tmp")
Rails.autoloaders.main.ignore("#{Rails.root}/lib/tasks", "#{Rails.root}/lib/generators")

# Collapse: directory does NOT become a namespace
shapes = "#{Rails.root}/app/models/shapes"
Rails.autoloaders.main.collapse(shapes)
# app/models/shapes/circle.rb now defines Circle (not Shapes::Circle)
Rails.autoloaders.main.collapse("#{Rails.root}/app/**/concerns")  # glob ok

# Custom root namespace: map a dir to a module
module Services; end
Rails.autoloaders.main.push_dir("#{Rails.root}/app/services", namespace: Services)
# app/services/users/signup.rb defines Services::Users::Signup
```
`collapse` / `push_dir` / `ignore` belong in `config/application.rb` (before autoloaders set up).

---

## Checking & debugging

```bash
bin/rails zeitwerk:check     # eager-loads everything, reports naming mismatches
bin/rails runner 'Rails.autoloaders.main.dirs'   # inspect roots
```
`zeitwerk:check` is CI-friendly: it fails if any file doesn't define its expected constant.

---

## Key API — classes & methods

`Rails.autoloaders` → `ActiveSupport::Dependencies` accessor returning `Rails.autoloaders` (main/once).
<https://api.rubyonrails.org/classes/ActiveSupport/Dependencies.html>

`config.autoload_lib(ignore:)` / `config.autoload_lib_once(ignore:)` — add `lib` to (once) autoload + eager paths.
<https://api.rubyonrails.org/classes/Rails/Application/Configuration.html>

Zeitwerk loader methods (from the `zeitwerk` gem):

| Method | Purpose |
|---|---|
| `loader.push_dir(path, namespace: Object)` | register a root dir under a namespace |
| `loader.ignore(*paths)` | exclude paths (globs allowed) |
| `loader.collapse(*paths)` | dir contributes no namespace |
| `loader.reload` | unload + set up again (needs reloading enabled) |
| `loader.eager_load` / `Zeitwerk::Loader.eager_load_all` | force-load files |
| `loader.eager_load_dir(path)` | eager-load one directory |
| `loader.inflector.inflect(hash)` | override camelization |
| `loader.log!` / `loader.logger=` | tracing |

Guide (canonical reference for all of the above): <https://guides.rubyonrails.org/autoloading_and_reloading_constants.html>

---

## Gotchas & 8.1 changes

- **Classic autoloader is fully removed.** No `classic` mode, no `require_dependency`, no `config.autoloader=`. All apps run Zeitwerk. (Removal happened in Rails 7.0; still gone in 8.1.)
- **`Zeitwerk::NameError: expected file .../circle.rb to define constant Circle`** → filename/constant mismatch or wrong namespace. Rename the file or teach the inflector (e.g. an acronym). Run `bin/rails zeitwerk:check`.
- **`NameError (uninitialized constant Foo)` in an initializer** → referencing a reloadable constant during boot. Wrap it in `config.to_prepare` (reloadable) or `config.after_initialize` (boot-only).
- **Reloadable superclass in a non-reloaded file** (e.g. `lib/vip_user.rb` with `class VipUser < User`): the cached subclass points at a stale `User` after reload. Move the file into `autoload_once_paths`, or make the base non-reloadable, or don't cache.
- **STI / registered subclasses not found** in development: enable `config.eager_load` or `eager_load_dir` the subclasses in a `to_prepare` block — lazy loading never loads unreferenced subclasses.
- **Acronym pitfall:** avoid consecutive capitals unless an acronym is registered — `HtmlParser` autoloads out of the box, `HTMLParser` needs `inflect`/`acronym`.
- **Per-autoloader `inflect` vs `ActiveSupport::Inflector.acronym`:** the former only affects file→constant resolution; the latter also changes `String#camelize` globally (routes, generators). Choose deliberately.
- **Don't `require`/`require_dependency` autoloaded files** — let Zeitwerk manage them; mixing `require` causes "already defined" / double-load errors.
- **`config.eager_load` should be true in production** (default). Leaving it false hides `NameError`s until first request and breaks thread safety.
- Mutating `config.autoload_paths` at runtime is unsupported — configure at boot only.

---

## See also

- `35-config-environments.md` — `config.eager_load`, `config.enable_reloading`, per-env config
- `37-initializers-boot-process.md` — `to_prepare`, `after_initialize`, initialization order
- `01-project-structure.md` — `app/`, `lib/` layout and default autoload paths
- `40-engines-plugins.md` — engine autoload paths and namespacing
- `50-testing-overview.md` — `zeitwerk:check` in CI
