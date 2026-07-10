# Routing

**Rails 8.1** — The routing DSL: resources, nesting, member/collection, constraints, concerns, namespace/scope, custom & direct helpers, globbing, mount, draw.
Guide: https://guides.rubyonrails.org/routing.html

Routes live in `config/routes.rb` inside `Rails.application.routes.draw do ... end`. First match wins (top-to-bottom).

## Resourceful routing

```ruby
resources :photos            # index new create show edit update destroy (7 routes)
resource  :profile           # singular: no index, no :id  (show/new/edit/create/update/destroy)
resources :photos, :books    # multiple at once
```

| Verb            | Path                | Action  | Helper                    |
|-----------------|---------------------|---------|---------------------------|
| GET             | /photos             | index   | `photos_path`             |
| GET             | /photos/new         | new     | `new_photo_path`          |
| POST            | /photos             | create  | `photos_path`             |
| GET             | /photos/:id         | show    | `photo_path(id)`          |
| GET             | /photos/:id/edit    | edit    | `edit_photo_path(id)`     |
| PATCH/PUT       | /photos/:id         | update  | `photo_path(id)`          |
| DELETE          | /photos/:id         | destroy | `photo_path(id)`          |

Restrict: `only: %i[index show]`, `except: :destroy`.

## Nested & shallow

```ruby
resources :magazines do
  resources :ads                       # /magazines/:magazine_id/ads/:id
end

resources :articles, shallow: true do  # collection routes nested, member routes flat
  resources :comments                  # /articles/:article_id/comments  and  /comments/:id
end
resources :articles do
  resources :comments, shallow: true
end

scope shallow_path: "sekret" do ... end   # path prefix for shallow member routes
scope shallow_prefix: "sekret" do ... end # helper name prefix
```
Avoid nesting deeper than one level — use shallow.

## Member & collection routes

```ruby
resources :photos do
  member     { get :preview }          # /photos/:id/preview  -> preview_photo_path
  collection { get :search }           # /photos/search       -> search_photos_path
  get :stats, on: :member              # shorthand
  get :archived, on: :collection
  get :featured, on: :new              # /photos/new/featured
end
```

## Constraints

```ruby
resources :photos, constraints: { id: /[A-Z]\d{5}/ }
get "photos/:id", to: "photos#show", id: /\d+/              # inline segment constraint

constraints(id: /\d+/) { resources :photos; resources :books }   # block form

# request-based
constraints subdomain: "admin" do
  resources :dashboards
end
get "/feed", to: "feeds#show", constraints: { format: "json" }

# object / lambda with #matches?(request)
class Allowlist
  def matches?(req) = IPS.include?(req.remote_ip)
end
get "*path", to: "admin#index", constraints: Allowlist.new
get "*path", to: "admin#index", constraints: ->(req) { req.format == :json }
```

## Concerns

```ruby
concern :commentable  { resources :comments }
concern :imageable    { resources :images, only: :index }

resources :articles, concerns: %i[commentable imageable]
resources :messages,  concerns: :commentable
namespace :admin do
  concerns :commentable                      # inside namespace/scope
end
```

## namespace / scope / module

```ruby
namespace :admin do                # path /admin + module Admin:: + helper admin_*
  resources :articles
end                                # /admin/articles -> Admin::ArticlesController, admin_articles_path

scope module: "admin" do           # module only: /articles -> Admin::ArticlesController, articles_path
  resources :articles
end
resources :articles, module: "admin"          # shorthand

scope "/admin" do                  # path only: /admin/articles -> ArticlesController
  resources :articles
end
resources :articles, path: "/admin/articles"  # shorthand

scope "admin", as: "admin" do      # path + helper prefix, no module
  resources :photos
end

scope ":account_id", as: "account", constraints: { account_id: /\d+/ } do
  resources :articles              # account_article_path(@account, @article)
end
```

## Non-resourceful & options

```ruby
get   "profile", to: "users#show"
match "photos", to: "photos#show", via: %i[get post]      # or via: :all
get   "photos(/:id)", to: "photos#show"                   # optional segment
post  "search" => "search#create"                         # hash-rocket form

resources :photos, controller: "images"                   # -> ImagesController
resources :photos, as: "pics"                             # helper pics_path
resources :photos, param: :slug                            # params[:slug] not :id, /:slug in path
resources :photos, path_names: { new: "make", edit: "change" }
resources :photos, path: "fotos"                           # localized path segment
```

## defaults

```ruby
get "photos/:id", to: "photos#show", defaults: { format: "json" }
defaults format: :json do
  resources :photos
  resources :articles
end
```

## Wildcard globbing

```ruby
get "photos/*other", to: "photos#unknown"          # /photos/a/b/c -> params[:other] = "a/b/c"
get "books/*section/:title", to: "books#show"
get "*pages", to: "pages#show", format: false      # don't strip .ext into params[:format]
```

## root, redirect, mount

```ruby
root "home#index"                                  # top-level; put near top of file
namespace(:admin) { root "dashboards#show" }       # admin_root_path

get "/stories",        to: redirect("/articles")
get "/stories/:name",  to: redirect("/articles/%{name}")
get "/stories/:name",  to: redirect(status: 302) { |p, req| "/articles/#{p[:name].pluralize}" }

mount Sidekiq::Web => "/sidekiq"                    # Rack app; strips matched prefix
mount ActionCable.server => "/cable"
get "/up", to: ->(env) { [200, {}, ["ok"]] }        # inline Rack
```

## Custom URL helpers — direct & resolve

```ruby
direct :homepage do
  "https://rubyonrails.org"                         # -> homepage_url
end
direct(:commentable) { |m| [m, anchor: dom_id(m)] }

resource :basket
resolve("Basket") { [:basket] }                     # form_with(model: @basket) -> /basket
```

## Splitting files with draw

```ruby
# config/routes.rb
Rails.application.routes.draw do
  draw(:admin)          # loads config/routes/admin.rb
end
# config/routes/admin.rb
namespace(:admin) { resources :reports }
```

## Inspecting

```bash
bin/rails routes                 # all routes
bin/rails routes --expanded      # one block per route
bin/rails routes -g comment      # grep helper/path/controller
bin/rails routes -c photos       # by controller (accepts admin/photos)
bin/rails routes --unused        # routes with no matching action
```
```ruby
app.photos_path                  # in console
Rails.application.routes.url_helpers.photo_url(1, host: "example.com")
```

**Key API — classes & methods**
- [`ActionDispatch::Routing::Mapper`](https://api.rubyonrails.org/classes/ActionDispatch/Routing/Mapper.html) — `#resources` / `#resource` / `#root` / `#match` / `#get`/`#post`/….
- [`Mapper::Resources`](https://api.rubyonrails.org/classes/ActionDispatch/Routing/Mapper/Resources.html) — `#member` / `#collection` / `#shallow` / `#concern` / `#concerns`.
- [`Mapper::Scoping`](https://api.rubyonrails.org/classes/ActionDispatch/Routing/Mapper/Scoping.html) — `#namespace` / `#scope` / `#constraints` / `#defaults`.
- [`Mapper::CustomUrls`](https://api.rubyonrails.org/classes/ActionDispatch/Routing/Mapper/CustomUrls.html) — `#direct` / `#resolve`.
- [`Mapper::Base`](https://api.rubyonrails.org/classes/ActionDispatch/Routing/Mapper/Base.html) — `#mount` / `#draw`.
- `Mapper::Redirection#redirect` (`redirect` docs: [`ActionDispatch::Routing::Redirection`](https://api.rubyonrails.org/classes/ActionDispatch/Routing/Redirection.html)).
- [`ActionDispatch::Routing::UrlFor`](https://api.rubyonrails.org/classes/ActionDispatch/Routing/UrlFor.html), [`ActionDispatch::Routing::PolymorphicRoutes`](https://api.rubyonrails.org/classes/ActionDispatch/Routing/PolymorphicRoutes.html)`#polymorphic_path`.

**Gotchas & 8.1 changes**
- **Routing to multiple paths removed** in 8.1 (`match ["/a", "/b"], ...` no longer supported — declare separate routes).
- `resource` (singular) has NO `index` and NO `:id` segment; helpers are singular (`profile_path`).
- `namespace` = path + module + helper prefix; `scope module:` adds only the module; `scope "/path"` adds only the path. Mixing them is the usual source of "uninitialized constant" / wrong-helper bugs.
- `root` matches greedily by position — define it before catch-alls/globs.
- Wildcard segments capture `.` into `:format` unless `format: false`.
- URL generation outside requests (mailers, jobs, console) needs `host:` or `default_url_options`.

**See also**: `16-action-controller.md`, `17-action-controller-advanced.md`, `19-api-only.md`.
