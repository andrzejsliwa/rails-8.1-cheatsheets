# API-only Applications

**Rails 8.1** — `--api` apps: slimmed middleware, `ActionController::API`, serialization, versioning, CORS, JSON rendering.
Guide: https://guides.rubyonrails.org/api_app.html

## Generating / converting

```bash
rails new my_api --api           # slim middleware, ActionController::API, no views/helpers/assets
```
Convert an existing app:
```ruby
# config/application.rb
config.api_only = true
# app/controllers/application_controller.rb
class ApplicationController < ActionController::API
end
```
`config.api_only = true` also sets `config.debug_exception_response_format = :api` (JSON error bodies in dev instead of the HTML debug page).

## Middleware stack (`bin/rails middleware`)

Included in API apps: `ActionDispatch::HostAuthorization`, `Rack::Sendfile`, `ActionDispatch::Static`, `ActionDispatch::Executor`, `ActionDispatch::ServerTiming`, `ActiveSupport::Cache::Strategy::LocalCache::Middleware`, `Rack::Runtime`, `ActionDispatch::RequestId`, `ActionDispatch::RemoteIp`, `Rails::Rack::Logger`, `ActionDispatch::ShowExceptions`, `ActionDispatch::DebugExceptions`, `ActionDispatch::ActionableExceptions`, `ActionDispatch::Reloader`, `ActionDispatch::Callbacks`, `ActiveRecord::Migration::CheckPending`, `Rack::Head`, `Rack::ConditionalGet`, `Rack::ETag`.

**Excluded vs full stack** (no browser session/cookies/flash): `ActionDispatch::Cookies`, `ActionDispatch::Session::{CookieStore,CacheStore,MemCacheStore}`, `ActionDispatch::Flash`, `Rack::MethodOverride`, `ActionDispatch::ContentSecurityPolicy`, etc.

Add middleware back when needed:
```ruby
config.middleware.use Rack::MethodOverride
config.middleware.use ActionDispatch::Cookies
config.middleware.use ActionDispatch::Session::CookieStore
config.middleware.delete Rack::Sendfile          # or remove one
```

## `ActionController::API`

Leaner than `Base` — no layouts, view rendering, cookies, flash, CSRF, or HTTP-caching-for-browsers. Included modules: `UrlFor`, `Redirecting`, `ApiRendering`, `Renderers::All`, `ConditionalGet`, `BasicImplicitRender`, `StrongParameters`, `DataStreaming`, `Callbacks`, `Rescue`, `Instrumentation`, `ParamsWrapper`, `Head`.

Re-add capabilities selectively:
```ruby
class ApplicationController < ActionController::API
  include ActionController::HttpAuthentication::Token::ControllerMethods
  include ActionController::Cookies          # requires the Cookies middleware
  include AbstractController::Translation     # t()/l()
end
```

## Rendering JSON

```ruby
class GroupsController < ApplicationController
  def index
    render json: Group.all                                  # Array/Relation -> JSON
  end

  def create
    group = Group.new(group_params)
    if group.save
      render json: group, status: :created, location: group
    else
      render json: { errors: group.errors }, status: :unprocessable_entity
    end
  end

  private
    def group_params
      params.expect(group: [:name, :description])
    end
end
```
JSON request bodies (`Content-Type: application/json`) are auto-parsed into `params`. `render json:` calls `to_json` (honors model `as_json`/`serializable_hash`).

## Serialization patterns

```ruby
# 1. Override as_json on the model
class Group < ApplicationRecord
  def as_json(opts = {}) = super(only: %i[id name], methods: %i[member_count])
end

# 2. Jbuilder view — app/views/groups/show.json.jbuilder
json.extract! @group, :id, :name, :created_at
json.members @group.members, :id, :email

# 3. ActiveModel::Serializers / alba / blueprinter (gems)
render json: GroupSerializer.new(@group).to_json
```

## Versioning

```ruby
# config/routes.rb
namespace :api, defaults: { format: :json } do
  namespace :v1 do
    resources :groups          # /api/v1/groups -> Api::V1::GroupsController
  end
  namespace :v2 do
    resources :groups
  end
end

# Header/Accept-based versioning via a routing constraint:
namespace :api, defaults: { format: :json } do
  scope module: :v1, constraints: ApiVersion.new(1) do
    resources :groups
  end
end
class ApiVersion
  def initialize(v) = @v = v
  def matches?(req) = req.headers["Accept"].to_s.include?("application/vnd.myapp.v#{@v}")
end
```

## CORS

```ruby
# Gemfile
gem "rack-cors"
# config/initializers/cors.rb
Rails.application.config.middleware.insert_before 0, Rack::Cors do
  allow do
    origins "example.com", "app.example.com"
    resource "*", headers: :any, methods: %i[get post put patch delete options head],
             expose: %w[Authorization], credentials: false
  end
end
```
`--api` apps ship this initializer commented out. `origins "*"` is incompatible with `credentials: true`.

## Errors, auth, caching

```ruby
rescue_from ActiveRecord::RecordNotFound do |e|
  render json: { error: "not_found" }, status: :not_found
end

# token auth (see card 17)
authenticate_or_request_with_http_token { |token, _| ApiKey.active.exists?(token: token) }

# HTTP caching works (Rack::ConditionalGet + Rack::ETag are in the stack)
def show
  group = Group.find(params[:id])
  render json: group if stale?(group, public: true)
end

# rate limiting works in API apps too (card 17)
rate_limit to: 100, within: 1.minute
```

**Key API — classes & methods**
- [`ActionController::API`](https://api.rubyonrails.org/classes/ActionController/API.html) — API controller superclass.
- [`ActionController::Renderers::All`](https://api.rubyonrails.org/classes/ActionController/Renderers/All.html) — `#render` (`render json:`, `render xml:`).
- [`ActionController::StrongParameters`](https://api.rubyonrails.org/classes/ActionController/StrongParameters.html) — `#params` (`params.expect`).
- [`ActionController::ConditionalGet`](https://api.rubyonrails.org/classes/ActionController/ConditionalGet.html) — `#stale?` / `#fresh_when`.
- [`ActionController::DataStreaming`](https://api.rubyonrails.org/classes/ActionController/DataStreaming.html) — `#send_data` / `#send_file`.
- [`ActionDispatch::MiddlewareStack`](https://api.rubyonrails.org/classes/ActionDispatch/MiddlewareStack.html) (`config.middleware.use`/`.delete`/`.insert_before`).
- `config.api_only`, `config.debug_exception_response_format`.

**Gotchas & 8.1 changes**
- No cookies/session/flash/CSRF middleware by default — use token/JWT auth, not `protect_from_forgery` (there's nothing to forge without cookie sessions). Add the middleware back if you truly need sessions.
- `render json: model.errors` returns a `{field: [msgs]}` shape; wrap it (`{errors: ...}`) for a stable API contract.
- `config.api_only = true` flips dev error responses to JSON (`:api`) — no HTML debug page.
- Same 8.1 param-parsing removals apply (leading brackets, semicolon separators — see card 16).
- `rate_limit`, conditional GET/ETags, and `send_file` all work in `ActionController::API`; live streaming and cookies must be `include`d.

**See also**: `16-action-controller.md`, `17-action-controller-advanced.md`, `18-routing.md`.
