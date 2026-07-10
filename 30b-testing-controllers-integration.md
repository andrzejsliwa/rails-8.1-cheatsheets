# Controller & Integration Testing — Rails 8.1

**Scope:** Functional/controller, request, and integration tests in Rails **8.1.3** — `ActionDispatch::IntegrationTest`, HTTP request helpers, response/routing assertions, JSON/API testing, file uploads, sessions, and authentication.
**Guide:** https://guides.rubyonrails.org/testing.html

---

## 1. IntegrationTest vs. the legacy ActionController::TestCase

Rails funnels **all** controller-level HTTP testing through `ActionDispatch::IntegrationTest`. Generated controller/scaffold tests subclass it. It drives a real request through the **full middleware stack + router** (Rack env → routing → controller → response), so tests exercise the same path a browser hits.

```ruby
require "test_helper"

class ArticlesControllerTest < ActionDispatch::IntegrationTest
  setup    { @article = articles(:one) }        # fixtures available
  teardown { Rails.cache.clear }

  test "index renders" do
    get articles_url                              # use *_url / *_path route helpers
    assert_response :success
  end
end
```

| Concept | Base class | Notes |
|---|---|---|
| **Integration test** | `ActionDispatch::IntegrationTest` | Full stack + router; multiple requests/sessions; **preferred** |
| **Functional test** | (historically `ActionController::TestCase`) | "Functional test" now = a controller-focused integration test |
| **Legacy** | `ActionController::TestCase` | **Discouraged** — still ships but not the recommended path |

`ActionController::TestCase` differences (legacy): calls take a bare `params:`/`session:`/`flash:` hash and an action symbol (`get :show, params: {...}`) instead of a URL; it bypasses routing and middleware. Prefer `IntegrationTest` for new tests.

**Removed from core** (extract to gems if needed): `assert_template` and `assigns(...)` were removed in Rails 5 and remain gone in 8.1 — assert on rendered output (`assert_dom`/`assert_response`) or observable behavior, not instance vars / template names. Use the `rails-controller-testing` gem to restore them (not recommended).

---

## 2. Request helpers — full signatures

All verbs delegate to `Session#process`; they share one signature:

```ruby
get(path, params: nil, headers: nil, env: nil, xhr: false, as: nil)
post   (path, params:, headers:, env:, xhr:, as:)
patch  (path, params:, headers:, env:, xhr:, as:)
put    (path, params:, headers:, env:, xhr:, as:)
delete (path, params:, headers:, env:, xhr:, as:)
head   (path, params:, headers:, env:, xhr:, as:)
options(path, params:, headers:, env:, xhr:, as:)

# underlying primitive:
process(method, path, params: nil, headers: nil, env: nil, xhr: false, as: nil)
# => returns the integer response status
```

| Arg | Type | Purpose |
|---|---|---|
| `path` | String / route helper | URL to hit (e.g. `articles_url`, `"/articles/1"`) |
| `params:` | Hash / String | Request params (query for GET, body for POST). String = raw encoded body |
| `headers:` | Hash | Rack env headers, e.g. `{ "HTTP_REFERER" => "..." }`, `{ "Accept" => "application/json" }` |
| `env:` | Hash | Extra Rack env entries |
| `xhr:` | Boolean | Simulate `XMLHttpRequest` (sets `X-Requested-With`, adds JS accept) |
| `as:` | Symbol | Encode body + set `Content-Type`/`Accept` (`:json`, `:xml`, `:url_encoded_form`, `:multipart_form`, or custom registered) |

```ruby
get articles_url
post articles_url, params: { article: { title: "Hello" } }
patch article_url(@article), params: { article: { title: "Updated" } }
delete article_url(@article)
get article_url(@article), xhr: true, params: { filter: "active" }
get article_url(@article), headers: { "HTTP_REFERER" => "http://example.com/from" }
post articles_url, params: { article: { title: "T" } }, as: :json
```

### follow_redirect! and redirects

```ruby
follow_redirect!(headers: {}, **args)   # follows ONE redirect; raises unless last response was 3xx
```
- Preserves the original verb for **307/308**; otherwise re-issues as **GET**.
- Auto-sets `HTTP_REFERER` to the previous URL unless you pass it.
- Returns the resulting status code.

```ruby
post articles_url, params: { article: { title: "Hello", body: "Body" } }
assert_response :redirect
follow_redirect!
assert_response :success
assert_dom "h1", "Hello"
```
There is no `redirect_to?` predicate — assert with `assert_redirected_to` (see §5).

---

## 3. Sessions, HTTPS, multiple users

```ruby
open_session                 # => a fresh ActionDispatch::Integration::Session (cookies/session isolated)
open_session { |sess| ... }  # block form, yields the new session
https!(flag = true)          # make subsequent requests use HTTPS (rack.url_scheme = "https")
https?                       # => bool
host!("my.example.com")      # set Host for generated URLs
host                         # last request host (default "www.example.com")
reset!                       # wipe cookies/session/state for a clean session
cookies                      # jar of cookies from the last response
```

A single test keeps **one implicit session** — `session`, `cookies`, and `flash` persist across successive requests, so login-then-act flows work. Use `open_session` for concurrent distinct users:

```ruby
test "two users" do
  alice = open_session
  bob   = open_session
  alice.post session_url, params: { email: "alice@x.com", password: "pw" }
  bob.post   session_url, params: { email: "bob@x.com",   password: "pw" }
  alice.get dashboard_url
  assert_equal 200, alice.response.status   # each session has its own response/cookies
end
```

---

## 4. Response & request objects

After a request these are populated:

```ruby
response   # ActionDispatch::TestResponse  (also @response)
request    # ActionDispatch::Request       (also @request)
@controller# controller instance that handled it

response.status        # => Integer, e.g. 200
response.body          # => String (raw body)
response.parsed_body   # => parsed per Content-Type: Hash for JSON, Nokogiri doc for HTML
response.media_type    # => "application/json" (type without charset)
response.content_type  # => "application/json; charset=utf-8" (full header)
response.headers       # => Hash of response headers; response.headers["Location"]
response.location      # => redirect target URL

flash[:notice]         # flash set by the action
session[:user_id]      # session written by the action
cookies[:remember]     # cookie jar (read cookies set by response; set to seed request)
```

```ruby
get articles_url, as: :json
assert_response :success
assert_equal "application/json", response.media_type
json = response.parsed_body          # Array/Hash, no manual JSON.parse
assert_equal 3, json.length
assert_equal "Hello", json.first["title"]
```

---

## 5. Response assertion catalog

```ruby
assert_response(type, message = nil)
assert_redirected_to(url_options = {}, options = {}, message = nil)
```

| Call | Passes when |
|---|---|
| `assert_response :success` | status in **200–299** |
| `assert_response :redirect` | status in **300–399** |
| `assert_response :missing` | status **404** |
| `assert_response :error` | status in **500–599** |
| `assert_response 201` | exact integer code |
| `assert_response :created` | symbolic code via `Rack::Utils::SYMBOL_TO_STATUS_CODE` |
| `assert_redirected_to path` | last response redirects to that URL/route/object |

**`assert_redirected_to` targets** — route helper, hash, model, string, or regex; optional `status:`:

```ruby
assert_redirected_to article_path(@article)
assert_redirected_to @article                      # model → its show path
assert_redirected_to controller: "weblog", action: "index"
assert_redirected_to "/some/path"
assert_redirected_to %r(\Ahttp://example.org)
assert_redirected_to "/moved", status: :moved_permanently
```

### Common status symbols (`Rack::Utils::SYMBOL_TO_STATUS_CODE`)

| Symbol | Code | | Symbol | Code |
|---|---|---|---|---|
| `:ok` | 200 | | `:bad_request` | 400 |
| `:created` | 201 | | `:unauthorized` | 401 |
| `:accepted` | 202 | | `:forbidden` | 403 |
| `:no_content` | 204 | | `:not_found` | 404 |
| `:moved_permanently` | 301 | | `:method_not_allowed` | 405 |
| `:found` | 302 | | `:not_acceptable` | 406 |
| `:see_other` | 303 | | `:conflict` | 409 |
| `:not_modified` | 304 | | `:unprocessable_content` | 422 |
| `:temporary_redirect` | 307 | | `:too_many_requests` | 429 |
| `:permanent_redirect` | 308 | | `:internal_server_error` | 500 |
| | | | `:service_unavailable` | 503 |

> **422:** Rack/Rails now canonicalize `:unprocessable_content`. The old `:unprocessable_entity` alias still resolves to 422 for back-compat (see Gotchas).

---

## 6. Routing assertion catalog

```ruby
assert_generates (expected_path, options, defaults = {}, extras = {}, message = nil)
assert_recognizes(expected_options, path, extras = {}, msg = nil)
assert_routing   (path, options, defaults = {}, extras = {}, message = nil)
with_routing(config = nil) { |set| ... }
```

| Assertion | Direction | Checks |
|---|---|---|
| `assert_generates` | options → path | The options build the given URL |
| `assert_recognizes` | path → options | The URL routes to the given controller/action (`{path:, method:}` for verbs) |
| `assert_routing` | both ways | Round-trips: recognizes **and** generates |
| `with_routing` | — | Swaps in a temporary `RouteSet` for the block |

```ruby
assert_generates "/items",        controller: "items", action: "index"
assert_generates "/items/list/1", { controller: "items", action: "list", id: "1" }

assert_recognizes({ controller: "items", action: "index" }, "/items")
assert_recognizes({ controller: "items", action: "create" },
                  { path: "/items", method: :post })

assert_routing "/home",             controller: "home",    action: "index"
assert_routing "/entries/show/23",  controller: "entries", action: "show", id: "23"

with_routing do |set|
  set.draw { resources :users }
  assert_equal "/users", users_path
end
```

---

## 7. assert_difference / assert_no_difference around requests

```ruby
test "creating an article increments count" do
  assert_difference("Article.count", 1) do
    post articles_url, params: { article: { title: "New", body: "Body" } }
  end
  assert_redirected_to article_url(Article.last)
end

test "invalid data does not persist" do
  assert_no_difference("Article.count") do
    post articles_url, params: { article: { title: "" } }
  end
  assert_response :unprocessable_content
end

# multiple expressions:
assert_difference ["Article.count", "-User.credits(@u)"], +1 do
  post articles_url, params: { article: { title: "X" } }
end
```

---

## 8. JSON / API testing

```ruby
test "create via JSON" do
  assert_difference("Article.count") do
    post articles_url, params: { article: { title: "API" } }, as: :json
  end
  assert_response :created
  assert_equal "application/json", response.media_type
  body = response.parsed_body            # already a Hash
  assert_equal "API", body["title"]
end

test "unprocessable JSON" do
  post articles_url, params: { article: { title: "" } }, as: :json
  assert_response :unprocessable_content
  assert_includes response.parsed_body["errors"], "Title can't be blank"
end
```
`as: :json` sets both request `Content-Type: application/json` (encodes `params`) and an appropriate `Accept`. `response.parsed_body` parses based on the **response** Content-Type.

---

## 9. File uploads — fixture_file_upload

```ruby
fixture_file_upload(path, mime_type = nil, binary = false)   # alias: file_fixture_upload
```
Provided by `ActionDispatch::TestProcess::FixtureFile`. Returns a `Rack::Test::UploadedFile`. `path` is resolved relative to `test/fixtures/files` (or `file_fixture_path`). Pass `:binary`/`true` for binary handling on Windows.

```ruby
test "upload avatar" do
  file = fixture_file_upload("avatars/david.png", "image/png")
  patch user_url(@user), params: { user: { avatar: file } }
  assert_response :success
  assert @user.reload.avatar.attached?          # Active Storage
end
```

---

## 10. Headers, referer, XHR, authentication

```ruby
# Custom headers / referer
get articles_url, headers: { "HTTP_REFERER" => "http://test.host/back" }

# XHR (AJAX)
get articles_url, xhr: true
assert_equal true, request.xhr?

# HTTP Basic auth header
post articles_url,
  headers: { Authorization:
    ActionController::HttpAuthentication::Basic.encode_credentials("user", "pw") }

# Token auth
get admin_url,
  headers: { Authorization:
    ActionController::HttpAuthentication::Token.encode_credentials("SECRET") }
```

### Sign-in helper pattern (integration)

Log in through the real endpoint so the session cookie is set for later requests:

```ruby
# test/test_helper.rb  (or a SessionTestHelper module)
module SignInHelper
  def sign_in_as(user, password: "secret")
    post session_url, params: { email: user.email, password: password }
    follow_redirect! if response.redirect?
    user
  end
end

class ActionDispatch::IntegrationTest
  include SignInHelper
end

# in a test:
test "dashboard requires login" do
  get dashboard_url
  assert_redirected_to new_session_url

  sign_in_as(users(:alice))
  get dashboard_url
  assert_response :success
end
```
With the Rails 8 auth generator, the session is a DB-backed `Session` record; signing in via `post session_url` sets the signed cookie the middleware reads on the next request. See `41-authentication.md`.

---

## 11. Asserting on rendered HTML (brief)

```ruby
get articles_url
assert_dom "h1", "Articles"                       # preferred (assert_select is the alias)
assert_dom "ul.list" do
  assert_dom "li", count: 3
end
assert_select "a[href=?]", article_path(@article) # legacy alias, still works
```
`assert_dom`/`assert_select` run against `response.body`. **Full DOM/Selector reference → `30e-testing-views-helpers-routing.md`.**

---

## Key API — classes & methods

- `ActionDispatch::IntegrationTest` — https://api.rubyonrails.org/classes/ActionDispatch/IntegrationTest.html
- `ActionDispatch::Integration::RequestHelpers` (`get/post/…/follow_redirect!`) — https://api.rubyonrails.org/classes/ActionDispatch/Integration/RequestHelpers.html
- `ActionDispatch::Integration::Session` (`process`, `open_session`, `https!`, `host!`, `cookies`, `reset!`) — https://api.rubyonrails.org/classes/ActionDispatch/Integration/Session.html
- `ActionDispatch::Assertions::ResponseAssertions` (`assert_response`, `assert_redirected_to`) — https://api.rubyonrails.org/classes/ActionDispatch/Assertions/ResponseAssertions.html
- `ActionDispatch::Assertions::RoutingAssertions` (`assert_generates`, `assert_recognizes`, `assert_routing`, `with_routing`) — https://api.rubyonrails.org/classes/ActionDispatch/Assertions/RoutingAssertions.html
- `ActionDispatch::TestProcess::FixtureFile` (`fixture_file_upload`) — https://api.rubyonrails.org/classes/ActionDispatch/TestProcess/FixtureFile.html
- `ActionDispatch::TestResponse` (`parsed_body`, `media_type`, `status`, `body`) — https://api.rubyonrails.org/classes/ActionDispatch/TestResponse.html
- `ActionController::TestCase` (legacy) — https://api.rubyonrails.org/classes/ActionController/TestCase.html

---

## Gotchas & 8.1 changes

- **`:unprocessable_content` vs `:unprocessable_entity`** — 422's canonical Rack symbol is now `:unprocessable_content`. `:unprocessable_entity` still maps to 422 (kept as an alias), but new code (and the scaffold generator) uses `:unprocessable_content`. Both work with `assert_response`.
- **`ActionController::TestCase` is discouraged** — kept for back-compat, but write controller tests as `ActionDispatch::IntegrationTest`. Legacy calls (`get :action, params:`) skip routing/middleware.
- **`assert_template` and `assigns` were removed from core** (since Rails 5). Don't assert on template names or controller instance variables — assert on the response (`assert_dom`, `assert_response`, `parsed_body`). Restore only via the `rails-controller-testing` gem.
- **Use `response.parsed_body`, not `JSON.parse(response.body)`** — it respects Content-Type and returns Nokogiri for HTML.
- **`follow_redirect!` re-issues as GET** except for 307/308 (verb preserved). Chained redirects need multiple calls (or `follow_redirect!` in a loop).
- **`media_type` vs `content_type`** — `media_type` strips the charset; assert against `media_type` to avoid `; charset=utf-8` mismatches.
- **Session persistence** — `session`/`cookies`/`flash` carry across requests within one test; use `open_session` for isolated concurrent users, and `reset!` to clear.
- **Route helpers need a host** — prefer `*_url` in integration tests; default host is `www.example.com`. Use `host!` to change it.
- **`fixture_file_upload` path** — relative to `test/fixtures/files`, not the test file. Pass a MIME type explicitly for reliable `content_type`.

---

## See also

- `30-testing.md` — testing overview, Minitest, fixtures, running tests
- `30e-testing-views-helpers-routing.md` — full `assert_dom`/`assert_select` DOM assertions, view & helper tests
- `16-action-controller.md` — controllers, params, responders, status codes
- `18-routing.md` — routes, route helpers, constraints
- `41-authentication.md` — Rails 8 authentication generator & session model
