# Import Maps & JavaScript

**Rails 8.1** — shipping JavaScript with import maps (default) or a bundler.
Guides: <https://guides.rubyonrails.org/working_with_javascript_in_rails.html> · importmap-rails: <https://github.com/rails/importmap-rails>

Import maps are the **default** JS approach in Rails 7+/8.1. They map logical module names to versioned files loaded directly by the browser via `<script type="module">` + a JSON import map — **no Node.js, no bundling, no transpilation**. For TS/JSX or heavy dependency trees, opt into a bundler (`jsbundling-rails`).

## Where JS lives

```
app/javascript/
  application.js                 # entry point (pinned as "application")
  controllers/                   # Stimulus controllers (pin_all_from)
    application.js
    index.js
config/importmap.rb              # the pin declarations
```

## config/importmap.rb

```ruby
pin "application", preload: true
pin "@hotwired/turbo-rails", to: "turbo.min.js"
pin "@hotwired/stimulus", to: "stimulus.min.js"
pin "@hotwired/stimulus-loading", to: "stimulus-loading.js"
pin_all_from "app/javascript/controllers", under: "controllers"

pin "react"                                          # version auto-detected
pin "react", to: "https://ga.jspm.io/npm:react@19.1.0/index.js"
pin "admin", to: "admin.js"                           # local file admin.js

# Preload control
pin "@github/hotkey", preload: false
pin "md5", preload: "application"
pin "util", preload: ["application", "alternate"]

# Subresource Integrity (SRI)
enable_integrity!
pin "application"                                     # hash auto-calculated
pin "cdn_pkg", integrity: "sha384-abc123..."
pin "no_sri", integrity: false
pin_all_from "app/javascript/controllers", integrity: true
```

- `pin name, to:, preload:, integrity:` — declare a single module.
- `pin_all_from dir, under:, to:, preload:, integrity:` — map a whole directory.

## bin/importmap CLI

```bash
bin/importmap pin react react-dom          # add package(s)
bin/importmap pin react --from unpkg       # CDN: jspm(default)|jsdelivr|unpkg
bin/importmap pin react --download         # vendor into vendor/javascript
bin/importmap unpin react
bin/importmap update react                 # bump to latest
bin/importmap outdated                     # check npm for newer versions
bin/importmap audit                        # security vulnerability scan
bin/importmap packages                     # list pinned packages
bin/importmap json                         # print the generated import map JSON
bin/importmap pristine                     # reset downloaded packages to clean state
```

## View helpers

```erb
<%= javascript_importmap_tags %>              <%# default entry point "application" %>
<%= javascript_importmap_tags "alternate" %>  <%# alternate entry point %>
```

`javascript_importmap_tags` emits three things: the `<script type="importmap">` JSON, `<link rel="modulepreload">` for preloaded pins, and `<script type="module">import "application"</script>`. In legacy browsers an es-module-shims polyfill is loaded.

```erb
<%# load an extra module only on some pages %>
<% content_for :head do %>
  <%= javascript_import_module_tag "checkout" %>
<% end %>
```

## Config & controller helpers

```ruby
# config/application.rb (or environment)
config.importmap.sweep_cache = true                       # reload map on file change (dev)
config.importmap.paths << Engine.root.join("config/importmap.rb")   # engines
config.importmap.cache_sweepers << Engine.root.join("app/assets/javascripts")
config.assets.integrity_hash_algorithm = "sha256"        # Propshaft SRI algorithm
```

```ruby
class ApplicationController < ActionController::Base
  stale_when_importmap_changes   # include the import map in ETag/cache-key
end
```

## Bundling alternatives (`jsbundling-rails`)

Opt out of import maps when you need transpilation (TypeScript, JSX) or a single bundle:

```bash
rails new app --javascript esbuild   # esbuild | bun | rollup | webpack
# or add later:
bundle add jsbundling-rails && rails javascript:install:esbuild
```

- Adds a `build` script to `package.json`; output lands in `app/assets/builds/`, then Propshaft fingerprints it.
- Use `<%= javascript_include_tag "application", type: "module", "data-turbo-track": "reload" %>` (not `javascript_importmap_tags`).
- `bin/dev` runs the Rails server + a JS watch process (`yarn build --watch`) via `Procfile.dev`.
- Hooks into `assets:precompile` to build for production.

| Approach | Node needed? | Transpiles? | Output |
|---|---|---|---|
| importmap-rails (default) | No | No | per-module, browser-loaded |
| jsbundling-rails (esbuild/bun/rollup/webpack) | Yes | Yes | bundled to `app/assets/builds` |

## Gotchas & 8.1 changes

- **Import maps are the default**; esbuild/bun/webpack/rollup are opt-in via `--javascript`. Webpacker is dead/legacy.
- Import maps don't transpile — no TypeScript/JSX; ship browser-ready ESM only.
- Every pinned module = its own HTTP request. Use `preload:` (and HTTP/2) rather than fearing many small files; add explicit `preload` for critical modules.
- `pin_all_from "app/javascript/controllers", under: "controllers"` is what auto-registers Stimulus controllers — keep the `under:` in sync with import paths.
- SRI requires `enable_integrity!` in `importmap.rb` (and Propshaft's `config.assets.integrity_hash_algorithm` for local files).
- Downloaded (`--download`) packages go to `vendor/javascript` and are committed; remember to `bin/importmap update` to refresh them.

## Key API — classes & methods

- `Importmap::Map#pin`, `#pin_all_from`, `#preloaded_module_paths` — <https://github.com/rails/importmap-rails/blob/main/lib/importmap/map.rb>
- `ActionView::Helpers` `javascript_importmap_tags`, `javascript_import_module_tag` (from importmap-rails)
- `#javascript_include_tag`, `#javascript_path` — `ActionView::Helpers::AssetTagHelper`, <https://api.rubyonrails.org/v8.1.3/classes/ActionView/Helpers/AssetTagHelper.html>
- `stale_when_importmap_changes` — importmap-rails controller concern.

## See also

- `27-propshaft-and-assets.md` — how pinned/bundled JS gets digested & served.
- `29-hotwire-turbo-stimulus.md` — Turbo & Stimulus modules pinned above.
