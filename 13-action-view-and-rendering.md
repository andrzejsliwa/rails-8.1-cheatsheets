# Action View & Rendering

**Rails 8.1** · Scope: rendering responses & templates from controllers/views — `render`, layouts, partials, collections, `content_for`/`yield`, markdown (8.1), streaming, formats.
Guide: <https://guides.rubyonrails.org/layouts_and_rendering.html> · <https://guides.rubyonrails.org/action_view_overview.html>

---

## `render` — what to send

By convention a controller action with no explicit `render` auto-renders `app/views/<controller>/<action>.html.erb`. Only **one** render/redirect per action (guard with `return` — see Gotchas).

```ruby
render :edit                       # action template, same controller
render "products/show"             # template by path (other controller)
render template: "products/show"   # explicit form
render partial: "product"          # a partial (_product.html.erb)
render inline: "<%= @x %>"         # inline ERB (discouraged)
render plain: "OK"                 # text/plain, no layout
render html: helpers.tag.strong("hi")  # html_safe string, no layout
render json: @product              # calls to_json; content-type application/json
render xml:  @product              # calls to_xml
render markdown: @page             # NEW 8.1 — text/markdown (see below)
render Comment.new                 # renderable object responding to #render_in
render file: Rails.root.join("public/404.html"), layout: false  # raw, no ERB
render_to_string(:show)            # same opts, returns String instead of responding
```

### Options (combine freely)

| Option | Meaning |
|---|---|
| `:status` | `:ok`, `:created`, `:unprocessable_entity`, `422`, … (204/205/304 & 1xx drop body) |
| `:layout` | `"admin"`, `false` (none), symbol/`Proc` for dynamic pick |
| `:content_type` | override MIME, e.g. `"application/rss"` |
| `:formats` | `:json` or `[:json, :xml]` — which template format to look up |
| `:variants` | `:mobile` → looks up `index.html+mobile.erb`, falls back to base |
| `:locals` | hash of locals (esp. for partials) |
| `:location` | sets `Location:` header |
| `:status` + `:location` | common with `head` |

```ruby
render :new, status: :unprocessable_entity   # classic failed-form re-render
render :show, formats: :json, layout: false
head :no_content                             # headers only, empty body
head :created, location: photo_path(@photo)
```

---

## `render markdown:` + markdown format (NEW in 8.1)

8.1 registers a `text/markdown` MIME type (`:md`) and a **markdown renderer**. Combine with `respond_to` to serve a `.md` variant of a resource. The value is a String or any object responding to `#to_markdown`.

```ruby
class Page < ApplicationRecord
  def to_markdown = body           # object contract for render markdown:
end

class PagesController < ApplicationController
  def show
    @page = Page.find(params[:id])
    respond_to do |format|
      format.html                  # renders show.html.erb
      format.md { render markdown: @page }   # GET /pages/1.md
    end
  end
end
```

> `.md`/`.markdown` **template handlers** (writing views as `show.html.md`) are NOT built in — use a gem (`markdown_views`, `sitepress/markdown-rails`). The 8.1 feature is the controller-side `render markdown:` + `:md` MIME.

---

## `respond_to` & formats

```ruby
def index
  @products = Product.all
  respond_to do |format|
    format.html                              # index.html.erb
    format.json { render json: @products }
    format.md   { render markdown: @products.map(&:to_markdown).join("\n") }
    format.any(:xml, :atom)
  end
end
```

Format chosen from the request `Accept:` header or URL extension (`.json`, `.md`). Templates are named `action.<format>.<handler>` (e.g. `show.json.jbuilder`, `feed.atom.builder`, `show.html.erb`).

---

## Layouts

Lookup order: `app/views/layouts/<controller>.html.erb` → `app/views/layouts/application.html.erb`. Layout inheritance follows controller inheritance.

```ruby
class ProductsController < ApplicationController
  layout "inventory"                                  # all actions
  layout "store", only: [:show], except: [:index]     # conditional
  layout :choose_layout                               # method name
  layout ->(c) { c.request.xhr? ? "popup" : "application" }  # Proc
end
```

```erb
<%# layouts/application.html.erb %>
<head><title><%= yield :title %></title><%= yield :head %></head>
<body><%= yield %></body>                <!-- main view content -->
```

### `content_for`, `provide`, `yield`

```erb
<% content_for :title, "Dashboard" %>          <!-- appends across calls -->
<% content_for :head do %><meta name="x" content="y"><% end %>

<% provide :title, "Dashboard" %>              <!-- like content_for but flushes;
                                                    required for streaming -->
```

```erb
<%# in layout: conditional yield with fallback %>
<title><%= content_for?(:title) ? yield(:title) : "MyApp" %></title>
```

`yield` = unnamed buffer (the view body). `yield :name` = named buffer filled by `content_for`/`provide`. **Nested layouts**: end a layout with `<%= render template: "layouts/application" %>`.

---

## Partials

Filename starts with `_`; referenced without it.

```erb
<%= render "menu" %>                     <!-- _menu.html.erb in current dir -->
<%= render "application/menu" %>         <!-- shared partial -->
<%= render partial: "form", locals: { zone: @zone } %>
<%= render partial: "customer", object: @new_customer %>   <!-- local `customer` -->
<%= render @customer %>                  <!-- infers _customer, local `customer` -->
<%= render "shared/error", status: :bad %>  <!-- extra keys become locals (8.x) -->
```

Optional locals — check presence with `local_assigns`:

```erb
<% if local_assigns[:full] %><%= simple_format article.body %><% end %>
```

### Collections

```erb
<%= render partial: "product", collection: @products %>
<%= render @products %>                             <!-- shorthand -->
<%= render partial: "product", collection: @products, as: :item %>
<%= render @products, spacer_template: "product_ruler" %>
<%= render(@products) || "No products yet." %>      <!-- nil on empty collection -->
<%= render [customer, employee] %>                  <!-- heterogeneous -->
```

Inside the partial you get the element local plus a **counter** `product_counter` (0-based) and `product_iteration` (an `ActionView::PartialIteration` with `#index`, `#size`, `#first?`, `#last?`).

### Partial layouts

```erb
<%= render partial: "article", layout: "box" %>                        <!-- _box.html.erb -->
<%= render partial: "product", collection: @products, layout: "row" %> <!-- layout per item -->
```

---

## Streaming

`render stream: true` renders the **layout first**, flushing chunks as the body renders — so `<head>` (CSS/JS) reaches the browser before slow queries finish. (Distinct from Turbo Streams and from `ActionController::Live`.)

```ruby
def dashboard
  @report = Report.expensive
  render stream: true
end
```

Rules when streaming:
- Use `provide`/`content_for`/`yield` for layout↔template data — **instance vars set in the template won't reach the layout**.
- Headers/cookies/session/flash are committed on first flush; can't change them mid-render.
- Reserve for genuinely expensive actions.

---

## Key API — classes & methods

- `ActionController::Rendering#render(options)` — <https://api.rubyonrails.org/classes/ActionController/Rendering.html#method-i-render>
- `ActionController::MimeResponds#respond_to` — <https://api.rubyonrails.org/classes/ActionController/MimeResponds.html#method-i-respond_to>
- `AbstractController::Callbacks` / `head(status, options = {})` — <https://api.rubyonrails.org/classes/ActionController/Head.html#method-i-head>
- `ActionView::Helpers::RenderingHelper#render` — <https://api.rubyonrails.org/classes/ActionView/Helpers/RenderingHelper.html#method-i-render>
- `ActionView::Helpers::CaptureHelper#content_for` / `#provide` / `#content_for?` — <https://api.rubyonrails.org/classes/ActionView/Helpers/CaptureHelper.html>
- `AbstractController::Streaming` — <https://api.rubyonrails.org/classes/ActionController/Streaming.html>
- `ActionView::PartialIteration` — <https://api.rubyonrails.org/classes/ActionView/PartialIteration.html>

---

## Gotchas & 8.1 changes

- **8.1:** `render markdown:` + `:md`/`text/markdown` MIME are new; object must supply a String or respond to `#to_markdown`. `.md` *template handlers* still need a gem.
- **Double render error** (`AbstractController::DoubleRenderError`): `render`/`redirect_to` don't halt the method. Add `return` after them (`render :x and return`).
- `redirect_to` defaults to `302`; use `status: :moved_permanently` (301) for permanent; `redirect_back(fallback_location:)` for Referer.
- Failed form re-render idiom is `render :new, status: :unprocessable_entity` — Turbo needs the 4xx status to replace the form.
- `render html:` escapes unless the string is `html_safe`; `render plain:` never adds a layout.
- Propshaft is the default asset pipeline in 8.1 (Sprockets is legacy); asset tag helpers (`stylesheet_link_tag`, `javascript_include_tag`) resolve through it + import maps.

## See also

- `14-view-helpers.md` — tag/asset/URL/number/text/i18n helpers
- `15-form-helpers.md` — `form_with`, fields, nested attributes, Turbo
