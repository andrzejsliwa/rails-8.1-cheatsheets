# Caching

**Rails 8.1** — Fragment/Russian-doll/low-level caching, cache keys & versioning, Solid Cache (default store), other stores, HTTP caching & conditional GET, counter caches, SQL query cache.
Official guide: <https://guides.rubyonrails.org/caching_with_rails.html>

---

## Enabling caching

```bash
bin/rails dev:cache      # toggles development caching (creates/removes tmp/caching-dev.txt)
```

```ruby
# config/environments/development.rb
config.action_controller.perform_caching = true   # fragment/page/action caching only
# NOTE: perform_caching does NOT affect Rails.cache (low-level) — that is always on.
```

| Environment | Default store |
|---|---|
| development | `:memory_store` (or `:null_store` when caching disabled) |
| test | `:null_store` |
| production | `:solid_cache_store` (Rails 8.x default) |

---

## Fragment caching (`cache` helper)

```erb
<%# expires when product.cache_key_with_version changes %>
<% cache product do %>
  <%= render product %>
<% end %>

<%# conditional %>
<% cache_if admin?, product do %>...<% end %>
<% cache_unless logged_in?, product do %>...<% end %>

<%# explicit / composite key %>
<% cache [ "v2", product, current_user.locale ] do %>...<% end %>
<% cache(product, skip_digest: true) do %>...<% end %>   # opt out of template digest
<% cache product, expires_in: 5.minutes do %>...<% end %>
```

Key looks like `views/products/show:<template-digest>/products/233-20140225082222765838000`.
The `<template-digest>` (MD5 of the template + its dependencies) auto-busts the fragment when the view markup changes.

### Collection caching (batched multi-read)

```erb
<%= render partial: "products/product", collection: @products, cached: true %>
<%# custom per-item key %>
<%= render partial: "products/product", collection: @products,
           cached: ->(product) { [ I18n.locale, product ] } %>
```

---

## Russian-doll caching

Nest `cache` blocks; inner fragments are reused when the outer regenerates. Wire model
`updated_at` bubbling with `touch: true`:

```ruby
class Product < ApplicationRecord
  has_many :games
end
class Game < ApplicationRecord
  belongs_to :product, touch: true   # updating a game touches its product
end
```

```erb
<% cache product do %>            <%# outer %>
  <%= render product.games %>     <%# each game cached individually %>
<% end %>
```

### Template dependencies (cache-digest awareness)

```erb
<%# implicit: derived from render calls automatically %>
<%= render @topic %>

<%# explicit — for helper-hidden renders %>
<%# Template Dependency: todolists/todolist %>
<%= render_sortable_todolists @project.todolists %>

<%# Template Dependency: events/* %>   (wildcard, whole directory)
<%# Template Collection: notification %> (helper wraps cache for a collection)
<%# Helper Dependency Updated: Jul 28, 2015 at 7pm %>  (force bust external dep)
```

---

## Low-level caching — `Rails.cache`

```ruby
Rails.cache.fetch("key", expires_in: 12.hours) { expensive! }  # read-or-compute-and-write
Rails.cache.write("greeting", "Hello", expires_in: 1.hour)
Rails.cache.read("greeting")            # => "Hello" or nil
Rails.cache.delete("greeting")
Rails.cache.exist?("greeting")          # => true/false
Rails.cache.delete_matched("views/*")   # supported by file/redis stores
Rails.cache.increment("counter", 1)     # atomic (redis/mem_cache/solid)
Rails.cache.decrement("counter", 1)
Rails.cache.read_multi("a", "b")        # => { "a" => .., "b" => .. }
Rails.cache.write_multi("a" => 1, "b" => 2, expires_in: 1.hour)
Rails.cache.fetch_multi("a", "b") { |k| compute(k) }  # fills misses via block
Rails.cache.cleanup   # purge expired entries
Rails.cache.clear     # wipe the whole store
```

**`fetch` options:** `expires_in:`, `expires_at:`, `version:`, `force: true` (skip read, always
recompute), `skip_nil: true` (don't cache nils), `race_condition_ttl:` (serve stale + extend
during regeneration to avoid dogpiling), `compress:`, `compress_threshold:`, `namespace:`.

```ruby
Rails.cache.fetch("today", race_condition_ttl: 10.seconds, expires_in: 1.hour) { slow! }
```

Cache primitives, **not** Active Record objects:

```ruby
# GOOD — cache ids, reload records fresh
ids = Rails.cache.fetch("super_admin_ids", expires_in: 12.hours) { User.super_admins.pluck(:id) }
User.where(id: ids).to_a
```

---

## Cache keys & versioning

```ruby
product.cache_key                # => "products/233"          (stable, no timestamp)
product.cache_version            # => "20140225082222765838000" (from updated_at)
product.cache_key_with_version   # => "products/233-20140225082222765838000"
```

Recycled keys: `cache_key` is stable and `cache_version` travels *inside* the entry, so an updated
record reuses the same slot instead of leaving orphaned entries (Rails' recyclable-key scheme).
Toggle globally with `config.active_record.cache_versioning` (default `true`).

Keys may be strings, arrays, hashes, or anything responding to `cache_key`/`to_param`:

```ruby
Rails.cache.read(site: "mysite", owners: [owner_1, owner_2])
```

---

## Solid Cache (default store, Rails 8.x)

Database-backed cache (SSD-friendly), bundled and enabled by default. Skip with `rails new app --skip-solid`.

```ruby
# config/environments/production.rb
config.cache_store = :solid_cache_store
```

```yaml
# config/database.yml — dedicated cache DB
production:
  primary: { <<: *default, database: storage/production.sqlite3 }
  cache:
    <<: *default
    database: storage/production_cache.sqlite3
    migrations_paths: db/cache_migrate
```

```yaml
# config/cache.yml
default: &default
  store_options:
    max_age:   <%= 60.days.to_i %>
    max_size:  <%= 256.megabytes %>
    namespace: <%= Rails.env %>

production:
  <<: *default
  databases: [ cache_shard1, cache_shard2 ]   # sharding across DBs
  encrypt: true                               # transparent encryption
```

Solid Cache is a **FIFO** cache (evicts oldest by `max_age`/`max_size`), not strict LRU.

---

## Other cache stores

```ruby
config.cache_store = :memory_store, { size: 64.megabytes }          # in-process, per-process, LRU
config.cache_store = :file_store, "/path/to/cache"                  # host-shared, needs cleanup
config.cache_store = :mem_cache_store, "h1:11211", "h2:11211"       # Dalli; MEMCACHE_SERVERS env
config.cache_store = :redis_cache_store, { url: ENV["REDIS_URL"] }  # needs redis gem
config.cache_store = :null_store                                    # no-op (test/dev)
config.cache_store = :solid_cache_store                             # default (production)
```

| Store | Shared across processes? | Notes |
|---|---|---|
| `:memory_store` | No | Bounded (`size:`), LRU eviction; per-process |
| `:file_store` | Same host only | Requires periodic cleanup; supports `delete_matched` |
| `:mem_cache_store` | Yes (cluster) | Dalli gem; supports connection pooling |
| `:redis_cache_store` | Yes | LRU/TTL eviction; supports `delete_matched`, error_handler |
| `:solid_cache_store` | Yes (DB) | **Default**; durable, SSD-backed, encryptable, shardable |
| `:null_store` | — | Nothing persists (per-request in dev) |

```ruby
# Connection pooling (mem_cache / redis)
config.cache_store = :mem_cache_store, "cache.example.com",
  { pool: { size: 32, timeout: 1 } }   # pool: false to disable

# Redis with resilient error handling
config.cache_store = :redis_cache_store, {
  url: ENV["REDIS_URL"], connect_timeout: 30, read_timeout: 0.2, write_timeout: 0.2,
  reconnect_attempts: 2,
  error_handler: ->(method:, returning:, exception:) { Sentry.capture_exception(exception, level: "warning") }
}
```

Global write options: `config.cache_store = :redis_cache_store, { expires_in: 1.day, compress: true, compress_threshold: 1.kilobyte, namespace: "myapp" }`.

---

## HTTP caching & conditional GET

`fresh_when` / `stale?` set `ETag` + `Last-Modified`; Rails auto-returns `304 Not Modified` when
the request's `If-None-Match` / `If-Modified-Since` still match.

```ruby
def show
  @product = Product.find(params[:id])

  # Simple: sets headers, auto-304 if fresh, else renders default template
  fresh_when last_modified: @product.published_at.utc, etag: @product

  # Custom body when stale
  if stale?(@product)                              # shorthand for etag: + last_modified:
    respond_to { |f| f.html; f.json { render json: @product } }
  end

  # Explicit validators
  fresh_when etag: @product, last_modified: @product.updated_at.utc, public: true
end
```

**`fresh_when(object=nil, etag:, weak_etag:, strong_etag:, last_modified:, public: false, cache_control: {}, template:)`**
`stale?` takes the same options and returns `true` when the client cache is stale.

- `:etag`/`:weak_etag` → weak validator `W/"..."` (default; semantically-equal responses share it).
- `:strong_etag` → byte-for-byte validator (needed for range requests). `response.strong_etag = body`.
- `:public` → allows proxy/CDN caching (else `Cache-Control: private`).
- `:template` → template digest to mix into the ETag; `template: false` to exclude.

```ruby
# Expiry / Cache-Control
expires_in 1.hour, public: true, stale_while_revalidate: 60.seconds, must_revalidate: true
expires_now                             # Cache-Control: no-cache

# Never-changing content
def index
  http_cache_forever(public: true) { render }   # last_modified 2011-01-01, expires ~100 yrs
end
```

`expires_in(seconds, options={})` options: `:public`, `:must_revalidate`, `:stale_while_revalidate`,
`:stale_if_error`, `:immutable` (+ arbitrary directives). `http_cache_forever(public: false)`.

---

## Counter caches

```ruby
class Comment < ApplicationRecord
  belongs_to :post, counter_cache: true   # maintains posts.comments_count
end
# migration: add_column :posts, :comments_count, :integer, default: 0, null: false
```

```ruby
post.comments_count            # read cached count, no COUNT query
Post.reset_counters(post.id, :comments)          # recompute from rows
Post.update_counters(post.id, comments_count: 1) # manual delta
# counter_cache: { active: false } to backfill without live updates during migration
```

---

## SQL query caching

Identical SQL within a single action/request returns the cached result set (no second DB hit).
Enabled automatically per request; also inside jobs and around explicit blocks:

```ruby
def index
  @products = Product.all   # hits DB
  @products = Product.all   # served from query cache (same request)
end

# manual control
Product.cache { Product.first; Product.first }   # 1 query
Product.uncached { Product.first; Product.first } # 2 queries; bypass query cache
```

---

## Key API — classes & methods

- `ActiveSupport::Cache::Store#fetch(name, options=nil, &block)` — <https://api.rubyonrails.org/classes/ActiveSupport/Cache/Store.html#method-i-fetch>
- `#read`, `#write(name, value, options=nil)`, `#delete`, `#exist?`, `#read_multi`, `#write_multi`, `#fetch_multi`, `#delete_matched`, `#increment`, `#decrement`, `#cleanup`, `#clear` — <https://api.rubyonrails.org/classes/ActiveSupport/Cache/Store.html>
- `ActionController::ConditionalGet#fresh_when` — <https://api.rubyonrails.org/classes/ActionController/ConditionalGet.html#method-i-fresh_when>
- `ActionController::ConditionalGet#stale?` — <https://api.rubyonrails.org/classes/ActionController/ConditionalGet.html#method-i-stale-3F>
- `#expires_in`, `#expires_now`, `#http_cache_forever` — <https://api.rubyonrails.org/classes/ActionController/ConditionalGet.html>
- `ActionView::Helpers::CacheHelper#cache` / `#cache_if` / `#cache_unless` — <https://api.rubyonrails.org/classes/ActionView/Helpers/CacheHelper.html#method-i-cache>
- `ActiveRecord::Integration#cache_key` / `#cache_version` / `#cache_key_with_version` — <https://api.rubyonrails.org/classes/ActiveRecord/Integration.html#method-i-cache_key_with_version>
- `ActiveRecord::CounterCache::ClassMethods#reset_counters` / `#update_counters` — <https://api.rubyonrails.org/classes/ActiveRecord/CounterCache/ClassMethods.html>
- `ActiveRecord::QueryCache::ClassMethods#cache` / `#uncached` — <https://api.rubyonrails.org/classes/ActiveRecord/QueryCache/ClassMethods.html>

---

## Gotchas & 8.1 changes

- **Solid Cache is the default `config.cache_store` in production** (Rails 8.x). It is DB-backed and
  bundled by default; opt out with `rails new app --skip-solid`. Configure via `config/cache.yml`
  and a `cache:` DB in `database.yml`. Eviction is FIFO by `max_age`/`max_size`, not strict LRU.
- **`Rails.cache` (low-level) ignores `config.action_controller.perform_caching`** — it is always
  active. `dev:cache` only toggles fragment/action caching.
- **Never cache Active Record objects** — cache ids/primitives and reload; stale associations and
  marshaling issues otherwise.
- **Weak ETags are the default.** Use `strong_etag:` when byte-exactness matters (e.g. range
  requests); weak ETags can't validate partial content.
- **Redis has no default key expiry** — dedicate a Redis instance with `maxmemory-policy allkeys-lru`
  for use as a cache, or entries never evict.
- **Recyclable cache keys**: `cache_key` is stable and the version lives inside the entry
  (`cache_versioning` default `true`); don't disable unless you understand the orphaned-entry churn.
- `page_caching` and `action_caching` were removed from core long ago — they live in the external
  `actionpack-page_caching` / `actionpack-action_caching` gems. Prefer fragment + HTTP caching.
- The 8.1 release notes contain no breaking changes to the caching APIs described here.

---

## See also

- `31-active-support-core-ext.md` — `ActiveSupport::Cache` internals, `Time`/`Duration` helpers
- `30-solid-trifecta.md` — Solid Cache / Solid Queue / Solid Cable setup
- `12-active-record-querying.md` — query cache, `counter_cache`, `touch`
- `21-action-controller.md` — controller responses, `respond_to`
- `22-action-view.md` — partials, collection rendering, `cache` helper in views
- `41-configuration.md` — `config.cache_store`, per-environment config
