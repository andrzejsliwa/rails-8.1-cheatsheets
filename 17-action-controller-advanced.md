# Action Controller — Advanced

**Rails 8.1** — Rate limiting, HTTP auth, conditional GET/ETags, live streaming, parameter filtering, force SSL, verbose redirect logs.
Guide: https://guides.rubyonrails.org/action_controller_advanced_topics.html

## Rate limiting (`rate_limit`)

Built into Action Controller (added Rails 8.0). Backed by the cache store; a class-level `before_action` that counts requests per key inside a sliding window.

```ruby
rate_limit(to:, within:, by: -> { request.remote_ip },
           with: -> { head :too_many_requests }, store: cache_store,
           name: nil, **before_action_options)
```

```ruby
class SessionsController < ApplicationController
  rate_limit to: 10, within: 3.minutes, only: :create
end

class SignupsController < ApplicationController
  rate_limit to: 1000, within: 10.seconds,
    by: -> { request.domain }, with: :redirect_to_busy, only: :new
  private
    def redirect_to_busy
      redirect_to busy_url, alert: "Too many signups!"
    end
end

class APIController < ApplicationController
  LIMIT_STORE = ActiveSupport::Cache::RedisCacheStore.new(url: ENV["REDIS_URL"])
  rate_limit to: 10,  within: 3.minutes, store: LIMIT_STORE
  rate_limit to: 100, within: 5.minutes, name: "long-term"   # name: lets you stack multiple limits
end
```

| Option    | Purpose                                    | Default                              |
|-----------|--------------------------------------------|--------------------------------------|
| `to:`     | max requests (required)                    | —                                    |
| `within:` | window duration (required)                 | —                                    |
| `by:`     | discriminator lambda (the counting key)    | `-> { request.remote_ip }`           |
| `with:`   | handler when exceeded (symbol/lambda)      | `-> { head :too_many_requests }`     |
| `store:`  | cache store for counters                   | `config.action_controller.cache_store` |
| `name:`   | unique name — required to stack >1 limit   | `nil`                                |
| plus      | `only:`/`except:`/`if:`/`unless:`          | —                                    |

Requires a real cache store (Redis/Memcached/Solid Cache) in production; the default memory store is per-process and won't rate-limit across workers.

## HTTP authentication

```ruby
# Basic — class-level filter
class AdminController < ApplicationController
  http_basic_authenticate_with name: "admin", password: ENV["ADMIN_PW"], except: :index
end

# Basic — manual
authenticate_or_request_with_http_basic("MyRealm") do |user, pass|
  ActiveSupport::SecurityUtils.secure_compare(pass, expected) && user == "admin"
end
authenticate_with_http_basic { |u, p| ... }   # no 401 prompt; returns block value / nil

# Token
authenticate_or_request_with_http_token do |token, options|
  ActiveSupport::SecurityUtils.secure_compare(token, User.find_by(id: options[:id])&.api_token.to_s)
end
authenticate_with_http_token { |token, opts| ... }

# Digest
authenticate_or_request_with_http_digest("Realm") { |username| PASSWORDS[username] }
```
Includes: `ActionController::HttpAuthentication::{Basic,Digest,Token}::ControllerMethods` (already in `Base`; add to `API` if needed).

## Conditional GET / ETags

```ruby
def show
  @article = Article.find(params[:id])
  # sets ETag + Last-Modified; auto-renders 304 Not Modified if fresh
  fresh_when(@article, public: true)                    # etag: @article, last_modified: @article.updated_at
  fresh_when etag: @article, last_modified: @article.updated_at, public: true
end

def index
  @articles = Article.all
  if stale?(etag: @articles, last_modified: @articles.maximum(:updated_at))
    render json: @articles                              # only runs body when client cache is stale
  end
end
```
Combine ETag inputs with `etag { current_user.id }` at class level (mixed into the computed ETag).

## Live streaming (SSE / chunked)

```ruby
class StreamController < ApplicationController
  include ActionController::Live

  def events
    response.headers["Content-Type"] = "text/event-stream"
    sse = SSE.new(response.stream, retry: 300, event: "tick")
    10.times { |i| sse.write({ n: i }); sleep 1 }
  ensure
    sse.close                                            # ALWAYS close the stream
  end
end
```
Runs the action in a separate thread; `response.stream.write` sends chunks immediately. Needs a threaded/streaming-capable server (Puma). Not available in `ActionController::API` by default — `include ActionController::Live`.

## Parameter filtering (log redaction)

```ruby
# config/initializers/filter_parameter_logging.rb
Rails.application.config.filter_parameters += [
  :passw, :secret, :token, :_key, :crypt, :salt, :certificate, :otp, :ssn, :cvv, :cvc
]
# matching params show as [FILTERED] in logs. Use a lambda for custom masking:
config.filter_parameters << ->(k, v) { v.replace("X") if k.match?(/phone/) }
```
Redact response/redirect URLs from logs with `config.filter_redirect << "sensitive.com"`.

## Force SSL

```ruby
# config/environments/production.rb
config.force_ssl = true        # ActionDispatch::SSL middleware: redirect http->https, HSTS, secure cookies
config.assume_ssl = true       # trust upstream proxy's TLS termination (behind LB)
config.ssl_options = { hsts: { subdomains: true, expires: 1.year },
                       redirect: { exclude: ->(req) { req.path == "/up" } } }
```

## Verbose redirect logging (8.1 default in dev)

```ruby
# config/environments/development.rb  (set for NEW 8.1 apps)
config.action_dispatch.verbose_redirect_logs = true
```
Logs the source file/line that issued each `redirect_to`, so you can trace where a redirect originated. Off by default in existing/upgraded apps — add the line to opt in.

**Key API — classes & methods**
- [`ActionController::RateLimiting::ClassMethods`](https://api.rubyonrails.org/classes/ActionController/RateLimiting/ClassMethods.html) — `#rate_limit`; module [`ActionController::RateLimiting`](https://api.rubyonrails.org/classes/ActionController/RateLimiting.html).
- [`ActionController::HttpAuthentication::Basic::ControllerMethods`](https://api.rubyonrails.org/classes/ActionController/HttpAuthentication/Basic/ControllerMethods.html) — `#http_basic_authenticate_with` / `#authenticate_or_request_with_http_basic` / `#authenticate_with_http_basic`.
- [`ActionController::HttpAuthentication::Token::ControllerMethods`](https://api.rubyonrails.org/classes/ActionController/HttpAuthentication/Token/ControllerMethods.html) — `#authenticate_or_request_with_http_token`; [`ActionController::HttpAuthentication::Token`](https://api.rubyonrails.org/classes/ActionController/HttpAuthentication/Token.html)`.token_and_options`.
- [`ActionController::HttpAuthentication::Digest::ControllerMethods`](https://api.rubyonrails.org/classes/ActionController/HttpAuthentication/Digest/ControllerMethods.html) — `#authenticate_or_request_with_http_digest`.
- [`ActionController::ConditionalGet`](https://api.rubyonrails.org/classes/ActionController/ConditionalGet.html) — `#fresh_when` / `#stale?` / `#etag`.
- [`ActionController::Live`](https://api.rubyonrails.org/classes/ActionController/Live.html) / [`ActionController::Live::SSE`](https://api.rubyonrails.org/classes/ActionController/Live/SSE.html).
- [`ActionDispatch::SSL`](https://api.rubyonrails.org/classes/ActionDispatch/SSL.html) (via `config.force_ssl`).
- `config.filter_parameters`, `config.action_dispatch.verbose_redirect_logs`.

**Gotchas & 8.1 changes**
- `rate_limit` needs a shared cache store to work across processes; the in-memory default silently won't. Set `name:` to stack multiple limits on one controller.
- Verbose redirect logs default ON for new 8.1 dev apps only — opt in manually after upgrade.
- `ActionController::Live` hijacks the response into a thread; leaking `Thread.current`/DB connections is a common bug — wrap and always `stream.close` in `ensure`.
- `authenticate_with_*` (no `_or_request_`) does NOT send a 401 challenge — you handle the failure.

**See also**: `16-action-controller.md`, `18-routing.md`, `19-api-only.md`.
