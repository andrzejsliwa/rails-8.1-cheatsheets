# Action Controller

**Rails 8.1** — Core controller API: actions, params, strong parameters, sessions, cookies, flash, filters, responders, rescue, streaming, request/response.
Guide: https://guides.rubyonrails.org/action_controller_overview.html

Controllers inherit `ApplicationController < ActionController::Base` (full stack) or `< ActionController::API` (API-only). Public instance methods matching route actions are dispatched. Keep helpers `private`/`protected`.

## Actions & rendering

```ruby
class ArticlesController < ApplicationController
  def index
    @articles = Article.all           # implicit render "articles/index"
  end

  def show
    @article = Article.find(params[:id])
    render :edit                      # explicit template
    render json: @article, status: :created, location: @article
    render plain: "ok", status: 204
    render partial: "form", locals: { article: @article }
    head :no_content                  # response with no body
  end
end

redirect_to @article, notice: "Saved"           # 302
redirect_to root_path, status: :moved_permanently
redirect_back fallback_location: root_path       # uses Referer
```

One render/redirect per action, else `DoubleRenderError`. Use `return` or `and return`.

## Parameters & Strong Parameters

`params` is `ActionController::Parameters` (not a Hash). Query, POST body, path, and JSON bodies are merged. Values must be permitted before mass-assignment.

```ruby
params[:id]                      # scalar access
params.fetch(:page, 1)
params.dig(:user, :address, :city)

# expect — RECOMMENDED in 8.x: requires structure & filters, raises 400 (ParameterMissing) on mismatch
def user_params
  params.expect(user: [:name, :email, tags: [], address: [:city, :zip]])
end
id = params.expect(:id)          # scalar; expect(ids: []) for array

# permit / require — the classic pair
params.require(:user).permit(:name, :email)
params.permit(:name, tags: [], prefs: {})   # tags: [] => array of scalars; prefs: {} => arbitrary hash
params.permit!                   # permit everything (dangerous)
params.expect(user: [...])       # ~ require(:user).permit(...) but rejects arrays-where-hash-expected

# wrapped params: JSON body {name: "x"} auto-wrapped under controller name via ParamsWrapper
```

`expect` (added Rails 8.0) hardens against parameter-tampering payload-shape attacks that `require(...).permit(...)` allowed; prefer it in new code.

## Sessions

```ruby
session[:user_id] = user.id
session[:user_id]                # read
session.delete(:user_id)
reset_session                    # rotate whole session (do on login/logout — anti session-fixation)
```

```ruby
# config/initializers/session_store.rb
Rails.application.config.session_store :cookie_store, key: "_app_session"
# stores: :cookie_store (default, 4KB signed+encrypted), :cache_store, :active_record_store (activerecord-session_store gem)
```

## Cookies

```ruby
cookies[:name] = "value"                       # session cookie
cookies[:name] = { value: "v", expires: 1.hour, httponly: true, same_site: :lax }
cookies.permanent[:locale] = "fr"              # ~20 years
cookies.signed[:uid] = current_user.id         # tamper-proof
cookies.encrypted[:token] = secret             # signed + encrypted (read as cookies.encrypted[:token])
cookies.permanent.signed[:uid] = ...           # chainable
cookies.delete(:name)
```

## Flash

```ruby
flash[:notice] = "Saved"          # available on the NEXT request (after redirect)
flash.now[:alert] = "Oops"        # available in THIS request only (after render)
redirect_to root_path, notice: "Hi", alert: "Warn"   # notice:/alert: are shortcuts
flash.keep                        # carry all through another redirect
flash.keep(:notice)
```
Register extra types: `add_flash_types :info, :warning` → gives `redirect_to x, info: "..."` + view helper `info`.

## Filters (callbacks)

```ruby
before_action :require_login
before_action :set_article, only: %i[show edit update destroy]
after_action  :log_access
around_action :with_timing

skip_before_action :require_login, only: :index
skip_before_action :verify_authenticity_token, only: :webhook

before_action { |c| c.send(:load_thing) }      # block form
before_action AuthFilter                        # class form (defines .before/.after/.around)

private
  def require_login
    redirect_to login_path unless logged_in?     # returning false/rendering/redirecting HALTS the chain
  end
  def with_timing
    t = Time.now; yield; Rails.logger.info(Time.now - t)
  end
```
Options: `only:`, `except:`, `if:`, `unless:`, `prepend: true`. Halted chain skips the action and later `before_action`s (afters run only if not halted).

## Responders

```ruby
def show
  @article = Article.find(params[:id])
  respond_to do |format|
    format.html                         # show.html.erb
    format.json { render json: @article }
    format.any(:xml, :atom) { ... }
  end
end
```
`respond_with` / class-level `respond_to` live in the **responders** gem (extracted from core).

## Exception handling

```ruby
rescue_from ActiveRecord::RecordNotFound, with: :not_found
rescue_from User::NotAuthorized do |ex|
  redirect_to root_path, alert: ex.message
end

private
  def not_found
    render file: "public/404.html", status: :not_found, layout: false
  end
```
Handlers checked bottom-up; most specific class last.

## Sending files & data

```ruby
send_data pdf_bytes, filename: "report.pdf", type: "application/pdf", disposition: "attachment"
send_file "/path/to/file.pdf", type: "application/pdf", disposition: "inline",
          filename: "doc.pdf", status: 200
# streaming an enumerable body:
self.response_body = Enumerator.new { |y| rows.each { |r| y << r.to_csv } }
```
`send_file` uses `Rack::Sendfile` + `X-Sendfile`/`X-Accel-Redirect` when the front server supports it.

## Request & Response

```ruby
request.method  request.get?  request.post?  request.xhr?  request.format
request.headers["Authorization"]   request.remote_ip   request.host   request.ssl?
request.query_parameters   request.request_parameters   request.path_parameters
request.body                       # IO of raw body

response.status = 201
response.headers["X-Custom"] = "1"
response.content_type = "application/json"
response.set_header("Cache-Control", "no-store")
```

**Key API — classes & methods**
- [`ActionController::Base`](https://api.rubyonrails.org/classes/ActionController/Base.html) / [`ActionController::API`](https://api.rubyonrails.org/classes/ActionController/API.html) — controller superclasses.
- [`ActionController::Parameters`](https://api.rubyonrails.org/classes/ActionController/Parameters.html) — `#expect` / `#permit` / `#require` / `#fetch` / `#dig`.
- [`ActionController::Metal`](https://api.rubyonrails.org/classes/ActionController/Metal.html) — `#params`, `#session`, `#cookies`, `#flash`, `#request`, `#response`.
- [`AbstractController::Callbacks::ClassMethods`](https://api.rubyonrails.org/classes/AbstractController/Callbacks/ClassMethods.html) — `#before_action` / `#after_action` / `#around_action` / `#skip_before_action`.
- [`ActionController::Rescue::ClassMethods`](https://api.rubyonrails.org/classes/ActionController/Rescue/ClassMethods.html) — `#rescue_from`.
- [`ActionController::DataStreaming`](https://api.rubyonrails.org/classes/ActionController/DataStreaming.html) — `#send_data` / `#send_file`.
- [`ActionController::MimeResponds`](https://api.rubyonrails.org/classes/ActionController/MimeResponds.html) — `#respond_to`.
- [`ActionController::Flash::ClassMethods`](https://api.rubyonrails.org/classes/ActionController/Flash/ClassMethods.html) — `#add_flash_types`.
- [`ActionDispatch::Request`](https://api.rubyonrails.org/classes/ActionDispatch/Request.html), [`ActionDispatch::Response`](https://api.rubyonrails.org/classes/ActionDispatch/Response.html), [`ActionDispatch::Cookies`](https://api.rubyonrails.org/classes/ActionDispatch/Cookies.html), [`ActionDispatch::Flash`](https://api.rubyonrails.org/classes/ActionDispatch/Flash.html).

**Gotchas & 8.1 changes**
- Prefer `params.expect` over `require(...).permit(...)` — it rejects malformed shapes (array where hash expected) with 400 instead of yielding unexpected structures.
- **Leading-bracket param parsing removed**: `[foo]=bar` now parses to `{ "[foo]" => "bar" }`, not `{ "foo" => "bar" }`. `config.action_dispatch.ignore_leading_brackets` is deprecated.
- **Semicolon query separators removed**: `a=1;b=2` treats `;` as literal value, not a separator.
- Redirects are verbose in development for new apps (see card 17).
- `respond_with`/class-level `respond_to` require the `responders` gem — not in core.
- Only `public` methods are dispatchable actions; never render/redirect twice per action.

**See also**: `17-action-controller-advanced.md`, `18-routing.md`, `19-api-only.md`.
