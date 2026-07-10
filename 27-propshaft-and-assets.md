# Propshaft & the Asset Pipeline

**Rails 8.1** — organizing, digesting & serving static assets with the default pipeline.
Guide: <https://guides.rubyonrails.org/asset_pipeline.html>

Propshaft is the **default** asset pipeline in Rails 8.x (Sprockets is legacy). It does **not** transpile or bundle — it assumes assets are already browser-ready. It only: (1) serves files from your asset paths, (2) fingerprints them with a content digest, and (3) rewrites `url(...)` references in CSS. Transpilation/bundling is delegated to `jsbundling-rails` / `cssbundling-rails` / `importmap-rails`.

## Directory layout

```
app/assets/
  images/         # image_tag "logo.png"       -> app/assets/images/logo.png
  stylesheets/    # stylesheet_link_tag "application"
  javascripts/    # (with importmap, JS usually lives in app/javascript instead)
public/assets/    # precompiled + digested output (production)
public/assets/.manifest.json   # logical name -> digested name map
```

Any file under a configured asset path is served and digested — there is no `require`/manifest allowlist like Sprockets. Precompilation copies **everything** in the paths.

## Digesting / fingerprinting

Every asset gets a content hash appended: `styles.css` -> `styles-a1b2c3d4.css`. Change the content, the name changes, caches bust automatically. The `public/assets/.manifest.json` maps logical -> digested names; helpers resolve through it.

```json
{ "application.css": "application-6d58c9e6.css", "logo.png": "logo-f3e8c9b2.png" }
```

- Pre-digested files matching `-[digest].digested.js` are recognized and **not** re-digested.
- CSS `url()` is rewritten at precompile time:
  `background: url("/bg/pattern.svg")` -> `url("/assets/bg/pattern-2169cbef.svg")`
- In JS served through Propshaft use the macro `RAILS_ASSET_URL("/icons/trash.svg")` -> `"/assets/icons/trash-54g9cbef.svg"`.

## View helpers

```erb
<%= stylesheet_link_tag "application", "data-turbo-track": "reload" %>
<%= javascript_include_tag "main", type: "module" %>
<%= image_tag "icons/rails.png", alt: "Rails" %>
<%= asset_path "smile.png" %>          <%# => /assets/smile-<digest>.png %>
<%= asset_url  "smile.png" %>          <%# absolute, honors asset_host %>
<%= image_url  "logo.png" %>           <%# absolute URL %>
```

In stylesheets that are **not** processed by a bundler, reference assets by root-relative path and let Propshaft rewrite: `url("/logo.png")` (Propshaft finds `logo.png` in the paths and digests it).

## Configuration

```ruby
# config/application.rb or environment file
config.assets.paths << Emoji.images_path        # add a load path
config.assets.excluded_paths = [Rails.root.join("app/assets/stylesheets")] # Sass inputs
config.asset_host = ENV["CDN_HOST"]             # CDN / asset host
config.public_file_server.headers = { "Cache-Control" => "public, max-age=31536000" }
config.assets.integrity_hash_algorithm = "sha256"  # SRI hashes for pins (see card 28)
```

## Precompile & tasks

```bash
RAILS_ENV=production rails assets:precompile
# Build without real secrets (Docker/CI):
RAILS_ENV=production SECRET_KEY_BASE_DUMMY=1 rails assets:precompile
rails assets:clobber            # delete public/assets + .manifest.json
rails assets:reveal             # (Propshaft) list logical -> resolved paths
rails assets:reveal:full        # full disk paths
```

Precompile: copies assets to `public/assets/`, rewrites CSS urls, writes `.manifest.json`.

## CSS bundling options (`--css`)

At app creation choose a CSS toolchain (or add later). Two families:

| Flag / gem | Node needed? | Notes |
|---|---|---|
| `--css tailwind` → `tailwindcss-rails` | **No** | Standalone Tailwind binary; watches in dev, hooks precompile |
| `--css bootstrap` / `bulma` / `postcss` / `sass` → `cssbundling-rails` | **Yes (Node/Bun)** | Adds `build:css` script in `package.json` |

```bash
rails new app --css tailwind      # or bootstrap | bulma | postcss | sass
bin/dev                           # runs Rails + CSS watch (Procfile.dev)
```

Both write output CSS that Propshaft then fingerprints and serves. `cssbundling-rails` hooks into `assets:precompile` (runs `yarn build:css`).

## Migration from Sprockets (legacy)

```bash
bundle remove sprockets sprockets-rails sass-rails
```

1. Delete `app/assets/config/manifest.js` and any `//= require` directives.
2. Remove `config.assets.paths << Rails.root.join("app","assets")` overrides.
3. Replace Sass/ERB asset helpers in CSS: `image-url("logo.png")` → `url("/logo.png")`; `asset-path` → plain root path.
4. Add `propshaft` gem (default in new apps). For transpilation add `jsbundling-rails`/`cssbundling-rails`.

| | Sprockets (legacy) | Propshaft (default) |
|---|---|---|
| Load order | `//= require` directives | manual `<link>`/`<script>` order or ES modules |
| Transpile/bundle | built-in | external tools only |
| Precompile scope | selective (manifest) | all files in paths |
| Fingerprint | yes | yes |

## Key API — classes & methods

- `ActionView::Helpers::AssetUrlHelper#asset_path` / `#asset_url` — <https://api.rubyonrails.org/v8.1.3/classes/ActionView/Helpers/AssetUrlHelper.html>
- `#image_tag`, `#image_url` — `ActionView::Helpers::AssetTagHelper`, <https://api.rubyonrails.org/v8.1.3/classes/ActionView/Helpers/AssetTagHelper.html>
- `#stylesheet_link_tag`, `#javascript_include_tag` — same module
- `Propshaft::Assembly`, `Propshaft::Resolver` (gem internals; resolve logical → digested)

## Gotchas & 8.1 changes

- **Propshaft is default; Sprockets is legacy.** New apps have no `sprockets-rails` unless `--asset-pipeline sprockets`.
- Running `assets:precompile` in **development** writes `.manifest.json`, which flips Rails into serving precompiled assets (stops live file-watching). Fix with `rails assets:clobber`.
- No dependency management: assets must be listed/ordered yourself or via ES module imports / a bundler.
- Propshaft won't transpile TS/JSX/SCSS — pair with a bundler. `.sass`/`.scss` are **not** compiled by Propshaft.
- Everything in the paths is exposed publicly after precompile — don't drop secrets in `app/assets`.
- `--skip-asset-pipeline` opts out entirely.

## See also

- `28-importmaps-and-js.md` — JS delivery, import maps, jsbundling.
- `29-hotwire-turbo-stimulus.md` — Turbo/Stimulus assets & `data-turbo-track`.
