# Security

**Rails 8.1** — CSRF, strong params, SQL-injection & XSS avoidance, CSP, rate limiting, secure headers, session/cookie security, permitted redirects, encrypted credentials, mass-assignment.
Official guide: <https://guides.rubyonrails.org/security.html> · Controller/params: <https://guides.rubyonrails.org/action_controller_overview.html>

---

## CSRF protection

CSRF verification is on by default (`config.action_controller.default_protect_from_forgery = true`, wired into `ApplicationController` for HTML/JS non-GET requests). Tokens are injected into every `form_with`/`form_tag` automatically.

```ruby
class ApplicationController < ActionController::Base
  protect_from_forgery with: :exception            # default in generated apps
end
```

```erb
<%# layout <head> — required for Turbo / fetch / AJAX %>
<%= csrf_meta_tags %>
<%# emits: <meta name="csrf-param" content="authenticity_token">
         <meta name="csrf-token"  content="THE-TOKEN"> %>
```

`with:` strategy when a request is unverified:

| Value | Behavior |
|-------|----------|
| `:exception` | Raise `ActionController::InvalidAuthenticityToken` (recommended) |
| `:reset_session` | Reset the session and continue |
| `:null_session` | Serve an empty session for the request (no writeback) — for APIs |

```ruby
protect_from_forgery with: :exception, prepend: true          # run before other before_actions
skip_forgery_protection only: :webhook                        # e.g. token-authed API endpoints
protect_from_forgery with: :null_session, if: -> { request.format.json? }
```

Per-form / manual tokens: `form_authenticity_token`, `verified_request?`. GET requests are never CSRF-checked — never mutate state on GET.

---

## Strong parameters (mass-assignment protection)

Prefer **`params.expect`** (Rails 8.x) — it requires *and* permits in one call and returns **400 Bad Request** on a malformed shape, instead of the user-triggerable 500 that `require`+`permit` could raise.

```ruby
# PREFERRED (8.x) — expect the whole nested shape:
def user_params
  params.expect(user: [:name, :email, :admin])
end

params.expect(:id)                       # scalar; 400 if missing
params.expect(log_entry: {})             # arbitrary hash of scalars under :log_entry
params.expect(tags: [])                  # array of scalars
params.expect(                           # deep nesting; [[...]] = array of hashes
  :name, emails: [],
  friends: [[ :name, family: [:name], hobbies: [] ]]
)

# Legacy two-step (still supported):
params.require(:user).permit(:name, :email, :admin)
params.permit(:page, :sort)              # optional/top-level keys
params.permit(tags: [], options: {})     # array of scalars / hash of scalars
```

- `expect!(*filters)` — like `expect` but raises `ActionController::ExpectedParameterMissing`.
- **Avoid `params.permit!`** — permits *all* current and future keys (mass-assignment hole).
- `require`/`expect` raise `ActionController::ParameterMissing` (→ 400) when the key is absent.

---

## SQL-injection avoidance

Never string-interpolate user input into SQL. Use bind parameters, hash conditions, or `sanitize_sql`.

```ruby
# VULNERABLE
User.where("name = '#{params[:name]}'")

# SAFE — hash conditions (auto-parameterized/quoted)
User.where(name: params[:name])

# SAFE — positional / named placeholders
User.where("zip = ? AND qty >= ?", zip, qty)
User.where("zip = :zip AND qty >= :qty", zip: zip, qty: qty)

# SAFE — chained
User.where(zip: zip).where("qty >= ?", qty)
```

Manual escaping when you must build fragments: `sanitize_sql(["name = ?", n])`, `sanitize_sql_for_conditions`, `sanitize_sql_like(str)` (escapes `%`/`_` for LIKE), `connection.quote(val)`, `quote_column_name`. Order/column names come from user input? Use an allow-list, not interpolation.

```ruby
dir = params[:dir] == "asc" ? "asc" : "desc"    # allow-list, never interpolate raw
```

Regex validators: use `\A`…`\z` (string anchors), **not** `^`…`$` (line anchors — bypassable with newlines).

---

## XSS & output sanitization

ERB `<%= %>` auto-escapes (HTML-safe by default). Only mark trusted strings safe.

```erb
<%= h(user_input) %>                  <%# explicit escape; h == html_escape %>
<%= raw(trusted_html) %>              <%# NO escaping — dangerous %>
<%= trusted_html.html_safe %>         <%# same: marks String safe, skips escaping %>
<%= sanitize(user_html) %>            <%# allow-list scrub of tags/attrs %>
<%= sanitize(user_html, tags: %w[a b i em strong], attributes: %w[href title]) %>
<%= strip_tags(user_html) %>          <%# remove all tags %>
<%= strip_links(user_html) %>
```

Rules: prefer **allow-lists** over deny-lists; never `raw`/`html_safe` user data; `sanitize` uses Rails HTML Sanitizer (Nokogiri) with a safe default list. Configure defaults via `config.action_view.sanitized_allowed_tags` / `sanitized_allowed_attributes`.

### Content Security Policy — `config/initializers/content_security_policy.rb`

```ruby
Rails.application.config.content_security_policy do |policy|
  policy.default_src :self, :https
  policy.font_src    :self, :https, :data
  policy.img_src     :self, :https, :data
  policy.object_src  :none
  policy.script_src  :self, :https
  policy.style_src   :self, :https
  policy.report_uri  "/csp-violation-report-endpoint"
end

# nonce for inline <script>/<style> (works with importmap/jsbundling):
Rails.application.config.content_security_policy_nonce_generator =
  ->(request) { request.session.id.to_s }
Rails.application.config.content_security_policy_nonce_directives = %w[script-src style-src]
# report-only rollout:
Rails.application.config.content_security_policy_report_only = true
```

```ruby
# Per-controller override / disable:
class PostsController < ApplicationController
  content_security_policy { |p| p.upgrade_insecure_requests true }
  content_security_policy false, only: :legacy   # disable entirely
end
# dynamic (multi-tenant) values via lambda:
policy.base_uri :self, -> { "https://#{current_user.domain}.example.com" }
```

```erb
<%= javascript_include_tag "app", nonce: true %>
<%= tag.script "…", nonce: content_security_policy_nonce %>
```

---

## Rate limiting — `rate_limit` (Action Controller)

Built-in, backed by the cache store (use a shared store like Redis/`SolidCache` in production; the default memory store is per-process).

```ruby
rate_limit(to:, within:, by: -> { request.remote_ip },
           with: -> { raise TooManyRequests }, store: cache_store,
           name: nil, scope: nil, **options)   # + only:/except:
```

```ruby
class SessionsController < ApplicationController
  rate_limit to: 10, within: 3.minutes, only: :create
end

# custom identity + handler:
rate_limit to: 1000, within: 10.seconds,
  by: -> { request.domain }, with: :redirect_to_busy, only: :new

# multiple named limits (tiered):
rate_limit to: 3,  within: 2.seconds, name: "short-term"
rate_limit to: 10, within: 5.minutes, name: "long-term"
```

| Option | Meaning |
|--------|---------|
| `to:` / `within:` | Max requests per time window (both required) |
| `by:` | Callable → discriminator key (default `request.remote_ip`) |
| `with:` | Callable/handler when exceeded (default raises `TooManyRequests`) |
| `store:` | Cache store (default `config.action_controller.cache_store`) |
| `name:` | Distinguish multiple limits on one controller |
| `scope:` | Share a limit across controllers (default = controller path) |
| `only:`/`except:` | Standard action filters |

Exceeding the limit raises `ActionController::TooManyRequests`, rescued by Action Dispatch into a **429 Too Many Requests** response.

---

## Secure / default HTTP headers

`config.action_dispatch.default_headers` (defaults):

```ruby
config.action_dispatch.default_headers = {
  "X-Frame-Options"                   => "SAMEORIGIN",
  "X-XSS-Protection"                  => "0",
  "X-Content-Type-Options"            => "nosniff",
  "X-Permitted-Cross-Domain-Policies" => "none",
  "Referrer-Policy"                   => "strict-origin-when-cross-origin"
}

# customize / add:
config.action_dispatch.default_headers["X-Frame-Options"] = "DENY"
config.action_dispatch.default_headers["Custom-Header"]   = "Value"
```

Force TLS + HSTS (also flags cookies `secure`, redirects HTTP→HTTPS):

```ruby
config.force_ssl = true
config.ssl_options = { hsts: { subdomains: true, preload: true, expires: 1.year } }
```

Log filtering (defaults include `:passw`, `:secret`, `:token`, `:_key`, `:crypt`, `:salt`, `:certificate`, `:otp`, `:ssn`):

```ruby
config.filter_parameters << :credit_card
```

---

## Session & cookie security

Default session store is the **encrypted** `ActionDispatch::Session::CookieStore` (signed+encrypted with `secret_key_base`; ~4 KB limit; client cannot read/tamper). Don't store secrets in cookies.

```ruby
# config/initializers/session_store.rb
Rails.application.config.session_store :cookie_store,
  key: "_app_session", secure: true, httponly: true, same_site: :lax
```

```ruby
cookies.signed[:user_id]    = current_user.id          # tamper-evident, readable client-side
cookies.encrypted[:token]   = secret                   # opaque + tamper-evident
cookies.permanent.signed[:pref] = "dark"               # 20-year expiry
cookies[:c] = { value: "v", secure: true, httponly: true, same_site: :strict, expires: 1.hour }
cookies.delete(:c)
```

Attributes: **`secure`** (HTTPS-only), **`httponly`** (no JS access — blocks XSS cookie theft), **`same_site`** (`:lax`/`:strict`/`:none` — CSRF defense-in-depth). Call `reset_session` after login/logout to prevent **session fixation**.

Cookie/secret rotation (backward-compatible key rollover):

```ruby
Rails.application.config.action_dispatch.signed_cookie_digest = "SHA256"
Rails.application.config.action_dispatch.cookies_rotations.tap do |c|
  c.rotate :signed, digest: "SHA1"
end
```

---

## Permitted redirects (open-redirect protection)

Since Rails 7, `redirect_to` **refuses external hosts by default** (raises `ActionController::Redirecting::UnsafeRedirectError`).

```ruby
redirect_to params[:return_to]                       # blocked if off-host
redirect_to params[:return_to], allow_other_host: true          # explicit opt-in (validate first!)
redirect_back fallback_location: root_path, allow_other_host: false
```

```ruby
config.action_controller.raise_on_open_redirects = true   # default (mainline apps)
```

Never redirect to a raw user-supplied URL without an allow-list of hosts.

---

## Encrypted credentials

Encrypted with `config/master.key` (or `RAILS_MASTER_KEY` env var). Commit `*.enc`, **never** commit `*.key`.

```bash
bin/rails credentials:edit                      # decrypt+edit default config/credentials.yml.enc
EDITOR="code --wait" bin/rails credentials:edit
bin/rails credentials:show
bin/rails secret                                # generate a random secret_key_base
bin/rails credentials:fetch kamal.registry_password   # 8.1: read one key from CLI (deploy)

# per-environment credentials (own key each):
bin/rails credentials:edit --environment production
#   -> config/credentials/production.yml.enc  +  config/credentials/production.key
```

```yaml
# inside the encrypted file:
secret_key_base: 492f...
aws:
  access_key_id: 123
  secret_access_key: abc
```

```ruby
Rails.application.credentials.secret_key_base
Rails.application.credentials.aws[:access_key_id]
Rails.application.credentials.dig(:aws, :secret_access_key)
Rails.application.credentials.aws!.access_key_id   # bang → raise if missing
```

---

## Passwords — `has_secure_password` (bcrypt)

Requires the `bcrypt` gem. Hashes with bcrypt, adds `password`/`password_confirmation` accessors, validates presence + max 72 bytes.

```ruby
class User < ApplicationRecord
  has_secure_password                      # needs password_digest column
  # has_secure_password :recovery_password, validations: false
end

user.authenticate("secret")               # => user or false
User.authenticate_by(email: e, password: p)  # constant-time; avoids user-enumeration timing
```

`bin/rails generate authentication` scaffolds a session-based auth flow using `has_secure_password` + `authenticate_by`. Password reset tokens (`generates_token_for`) default to 15-minute expiry.

---

## Key API — classes & methods

- `rate_limit(to:, within:, by:, with:, store:, name:, scope:, **opts)` — <https://api.rubyonrails.org/classes/ActionController/RateLimiting/ClassMethods.html#method-i-rate_limit>
- `params.expect(*filters)` / `expect!(*filters)` — <https://api.rubyonrails.org/classes/ActionController/Parameters.html#method-i-expect>
- `params.require(key)` — <https://api.rubyonrails.org/classes/ActionController/Parameters.html#method-i-require>
- `params.permit(*filters)` / `permit!` — <https://api.rubyonrails.org/classes/ActionController/Parameters.html#method-i-permit>
- `protect_from_forgery(options = {})` — <https://api.rubyonrails.org/classes/ActionController/RequestForgeryProtection/ClassMethods.html#method-i-protect_from_forgery>
- `skip_forgery_protection(options = {})` — <https://api.rubyonrails.org/classes/ActionController/RequestForgeryProtection/ClassMethods.html#method-i-skip_forgery_protection>
- `redirect_to(target, allow_other_host:, **)` — <https://api.rubyonrails.org/classes/ActionController/Redirecting.html#method-i-redirect_to>
- `sanitize(html, tags:, attributes:)` — <https://api.rubyonrails.org/classes/ActionView/Helpers/SanitizeHelper.html#method-i-sanitize>
- `content_security_policy(&block)` — <https://api.rubyonrails.org/classes/ActionController/Base.html> (see `ActionDispatch::ContentSecurityPolicy`)
- `has_secure_password(attribute = :password, validations: true)` — <https://api.rubyonrails.org/classes/ActiveModel/SecurePassword/ClassMethods.html#method-i-has_secure_password>
- `authenticate_by(attributes)` — <https://api.rubyonrails.org/classes/ActiveRecord/SecurePassword/ClassMethods.html#method-i-authenticate_by>
- `sanitize_sql(condition)` / `sanitize_sql_like` — <https://api.rubyonrails.org/classes/ActiveRecord/Sanitization/ClassMethods.html>
- `Rails.application.credentials` — <https://api.rubyonrails.org/classes/Rails/Application.html#method-i-credentials>

---

## Gotchas & 8.1 changes

- **`params.expect` is now the preferred API** over `params.require(...).permit(...)`. `expect` returns 400 on malformed input, whereas the legacy `require`/`permit` pairing could be coerced into a user-triggered **500**. Migrate strong-params to `expect`.
- **`params.permit!`** stays dangerous — mass-assigns all current *and future* attributes. Never call it on user params.
- **`credentials:fetch KEY`** (Rails 8.1) reads a single credential from the CLI (e.g. `kamal.registry_password`) for deploy tooling without dumping the whole file.
- **Open-redirect guard is on by default** (`raise_on_open_redirects`): cross-host `redirect_to` raises `UnsafeRedirectError` unless you pass `allow_other_host: true`. Legacy apps loading old `config.load_defaults` may not enforce it.
- `X-XSS-Protection` default is **`"0"`** (feature disabled) — modern browsers dropped the auditor; rely on CSP instead.
- CSRF `with: :null_session` (not the old default) is the API-friendly strategy; `:exception` is the app default.
- `has_secure_password` enforces the **72-byte bcrypt limit** — longer passwords are rejected (validation), not silently truncated.
- Use `authenticate_by` (not `find_by` + `authenticate`) to avoid **timing-based user enumeration**.
- Cache-store-backed `rate_limit` is only global if the store is shared (Redis/SolidCache); the default per-process memory store won't rate-limit across app servers.

---

## See also

- `32-action-controller.md` — controllers, filters, params basics
- `34-active-record-querying.md` — query building & parameterization
- `35-configuration.md` — `config.*` options, `load_defaults`, environments
- `36-credentials-secrets.md` — credentials & master key deep dive
- `37-authentication.md` — `has_secure_password`, sessions, auth generator
- `38-action-view-helpers.md` — output escaping, `sanitize`, tag helpers
