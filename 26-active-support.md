# Active Support

**Rails 8.1** — Core extensions to Ruby core classes, `Concern`, `CurrentAttributes`, `Notifications`, caching, `Duration`, plus new-in-8.1 Structured Event Reporting (`Rails.event`).
Guide: https://guides.rubyonrails.org/active_support_core_extensions.html · https://guides.rubyonrails.org/active_support_instrumentation.html

Active Support is loaded by every Rails app and is usable standalone (`require "active_support/all"`). It patches Ruby core classes ("core extensions"), adds utility classes (`Duration`, `TimeWithZone`, `HashWithIndifferentAccess`, `SafeBuffer`), and provides cross-cutting infrastructure (instrumentation, caching, notifications, structured events).

## Object / Kernel — cheat table

| Method | Purpose |
|---|---|
| `blank?` / `present?` | `nil`, `false`, empty, or whitespace-only → `blank?` true |
| `presence` | `self` if `present?`, else `nil` — `host = config[:host].presence \|\| "localhost"` |
| `try(method, *args)` / `try!` | Call method if receiver responds (or is non-nil); `try!` raises `NoMethodError` if method missing but object non-nil |
| `duplicable?` | Whether `dup`/`clone` is allowed (`nil`, `true`, `false`, numerics are not in older Rubies; mostly moot on modern Ruby) |
| `deep_dup` | Recursive `dup` for Hash/Array/nested objects |
| `acts_like?(:string)` | Duck-typing check; classes declare via `acts_like_string?` etc. |
| `to_param` / `to_query(key)` | URL/query-string serialization |
| `with_options(options) { \|o\| ... }` | Factor out repeated method args — see below |
| `instance_values` / `instance_variable_names` | Hash / Array introspection of ivars |
| `in?(collection)` | `x.in?([1,2,3])` ≈ `[1,2,3].include?(x)` |
| `class_eval(&block)` | Instance-level `class_eval` |

```ruby
class Account < ApplicationRecord
  with_options dependent: :destroy do |assoc|
    assoc.has_many :customers
    assoc.has_many :products
    assoc.has_many :invoices
  end
end
```

`delegate` / `delegate_missing_to` (on `Module`):

```ruby
class Person
  delegate :name, :name=, :age, to: :profile
  delegate :street, to: :address, prefix: true, allow_nil: true   # => person.address_street
  delegate :chief_executive_officer, to: :company, prefix: :ceo    # => person.ceo_chief_executive_officer
  delegate_missing_to :profile                                     # forward any undefined method
end
```
`delegate` options: `to:` (required, method/ivar/`:class` name), `prefix: true|Symbol`, `allow_nil: true` (return `nil` instead of raising if target is `nil`), `private: true`.

## String

| Method | Purpose |
|---|---|
| `blank?`, `present?`, `presence` | See Object |
| `squish` / `squish!` | Collapse whitespace runs, strip ends |
| `remove(pattern)` / `remove!` | Delete all matches of pattern/regex |
| `truncate(len, omission:, separator:)` | Ellipsis-truncate to length |
| `truncate_bytes(bytesize)` | Truncate respecting multi-byte chars |
| `truncate_words(count, omission:)` | Truncate by word count |
| `inquiry` | `"production".inquiry.production?` → `true` (`StringInquirer`) |
| `starts_with?` / `ends_with?` | Aliases of `start_with?`/`end_with?` |
| `at`, `from(pos)`, `to(pos)`, `first(n)`, `last(n)` | Substring helpers |
| `pluralize` / `singularize` | Inflection (locale-aware) |
| `camelize` / `camelize(:lower)` | `"active_record".camelize` → `"ActiveRecord"` |
| `underscore` | `"ActiveRecord".underscore` → `"active_record"` |
| `titleize` / `humanize` | Display formatting |
| `dasherize`, `demodulize`, `deconstantize` | `"Foo::Bar".demodulize` → `"Bar"`; `deconstantize` → `"Foo"` |
| `parameterize(separator: "-", preserve_case: false)` | URL slug |
| `tableize` / `classify` | `"Post".tableize` → `"posts"`; inverse via `classify` |
| `constantize` / `safe_constantize` | Resolve string to a constant (`safe_` returns `nil` on failure) |
| `foreign_key(separate_class_name_and_id_with_underscore = true)` | `"Message".foreign_key` → `"message_id"` |
| `upcase_first` | Capitalize only first char |
| `to_date` / `to_time` / `to_datetime` | Parse via `Date._parse` |
| `html_safe` | Mark `ActiveSupport::SafeBuffer` (skips HTML-escaping in views) |
| `indent(amount, indent_string = nil, indent_empty_lines = false)` | Add leading whitespace to every line |

```ruby
"  Hello   World  ".squish        # => "Hello World"
"CamelCase".underscore             # => "camel_case"
"1_000_000".to_i                   # plain Ruby, but Active Support adds e.g. numeric parsing helpers elsewhere
"visitors".pluralize(1)            # => "visitor"
```

**Deprecated in 8.1**: `String#mb_chars` and `ActiveSupport::Multibyte::Chars` are deprecated — see Gotchas below.

## Array

| Method | Purpose |
|---|---|
| `to(index)` / `from(index)` | Slice up to / from an index (negative allowed) |
| `including(*elements)` | Return array with elements appended (uniq-ish union) |
| `excluding(*elements)` / `without` | Return copy without given elements |
| `second`..`fifth`, `second_to_last`, `third_to_last` | Positional accessors beyond `first`/`last` |
| `extract!  { \|e\| ... }` | Remove & return matching elements (mutates) |
| `extract_options!` | Pops a trailing Hash of options off an args array |
| `to_sentence(words_connector:, last_word_connector:)` | `["a","b","c"].to_sentence` → `"a, b, and c"` |
| `to_fs` / `to_param` | `"/"`-joined string (route-friendly) |
| `to_xml` | XML serialization (structural) |
| `in_groups(n, fill_with: nil)` / `in_groups_of(n)` | Chunk into groups |

## Hash

| Method | Purpose |
|---|---|
| `with_indifferent_access` | Returns `HashWithIndifferentAccess` — string/symbol key equivalence |
| `stringify_keys` / `symbolize_keys` (+ `!`) | Key-type conversion |
| `deep_stringify_keys` / `deep_symbolize_keys` | Recursive versions |
| `deep_transform_keys { }` / `deep_transform_values { }` | Recursive transforms |
| `deep_merge(other)` / `deep_merge!` | Merge nested hashes recursively |
| `deep_dup` | Recursive dup |
| `except(*keys)` / `slice(*keys)` (+ `!`) | Subtract / keep given keys |
| `extract!(*keys)` | Remove & return a sub-hash of given keys |
| `compact_blank` | Remove keys whose value is `blank?` |
| `to_query(namespace = nil)` | URL query-string serialization |
| `assert_valid_keys(*valid)` | Raise `ArgumentError` on unknown key |

## Enumerable

| Method | Purpose |
|---|---|
| `index_by { \|e\| ... }` | Build a Hash keyed by block result: `people.index_by(&:id)` |
| `index_with(default) { \|e\| ... }` | Hash with elements as keys, block/`default` as values |
| `many?` | `size > 1` (optionally with a block, like `any?`) |
| `exclude?(obj)` | `!include?(obj)` |
| `including` / `excluding` | Same semantics as Array versions, works on any Enumerable |
| `pluck(*keys)` | `people.pluck(:name)` — extracts values without loading an AR relation (works on Array-of-Hash too) |
| `pick(*keys)` | Like `pluck` but only the first element's values |
| `sum`, `minimum`/`maximum` via `each_with_object` | (native Ruby `sum`; AS adds block-based numeric coercion in edge cases) |

## Numeric / Integer

```ruby
5.minutes                # => 5 minutes (ActiveSupport::Duration)
2.days.ago
3.kilobytes               # => 3072 (bytes; 1024-based: kilobytes/megabytes/gigabytes/terabytes/petabytes/exabytes)
1.year.since(Time.current)
45.ordinalize             # => "45th"
7.multiple_of?(7)         # => true
17.ordinal                # => "th"
1234567.to_fs(:delimited)               # => "1,234,567"
1234567.to_fs(:currency)                # => "$1,234,567.00"
0.4225.to_fs(:percentage, precision: 2) # => "42.25%"
1234.to_fs(:human_size)                 # bytes → "1.21 KB" style
1234.to_fs(:human)                      # "1.23 Thousand"
```
`Numeric#duration` helpers: `seconds`, `minutes`, `hours`, `days`, `weeks`, `fortnights`, `months`, `years` (the latter two only via `Integer`). All return `ActiveSupport::Duration`.

## ActiveSupport::Duration

```ruby
duration = 2.days + 3.hours          # => 2 days, 3 hours (Duration, supports arithmetic)
duration.to_i                        # => seconds as integer (194400)
duration.parts                       # => { days: 2, hours: 3 }
duration.iso8601                     # => "P2DT3H"
ActiveSupport::Duration.parse("P1Y2M3D")  # inverse of iso8601
duration.since(time)                 # add to a Time
duration.ago                         # subtract from Time.current
1.month.since(Time.current)          # calendar-aware (not fixed 30 days)
```
`Duration` overrides `+`, `-`, `*`, `/`, comparison, and knows the difference between calendar parts (`month`, `year`) and exact seconds — beware mixing `Duration` with raw seconds in equality checks (`1.day == 24.hours` is true; `1.month == 30.days` is false).

## Time / Date / DateTime

```ruby
Time.current                    # Time.zone.now (respects Rails app time zone); Date.current respects too
Time.zone = "Warsaw"
Time.zone.now
5.days.ago
Date.today.beginning_of_month
Time.current.end_of_day
date.advance(years: 1, months: 2, days: 3)
date.next_week(:wednesday)
date.prev_month
Time.current.all_day            # => Range (beginning_of_day..end_of_day)
Time.current.all_week           # => Range covering the week (default start Monday, configurable)
Date.current.on_weekday? / on_weekend?
Time.current.compare_with_coercion
```
Periods with `beginning_of_*` / `end_of_*` / `next_*` / `prev_*` / `all_*`: `day, week, month, quarter, year`. `DateTime`/`Time`/`TimeWithZone` share this API via `Calculations` mixins.

`ActiveSupport::TimeWithZone` is what `Time.zone.now`, `t.in_time_zone`, and AR datetime columns return — behaves like `Time` but zone-aware; `to_time` converts to a system-local `Time` (see 8.1 removal note below).

## ActiveSupport::Concern

```ruby
module Trashable
  extend ActiveSupport::Concern

  included do
    scope :trashed, -> { where(trashed: true) }
    before_save :do_something
  end

  class_methods do
    def some_class_method
    end
  end

  def instance_method
  end
end

class Post < ApplicationRecord
  include Trashable
end
```
`Concern` resolves the classic "module dependency" problem: `included do ... end` code runs in the *including class's* context after all dependencies (declared via `include OtherConcern` at the top of the module) are satisfied; raises `ActiveSupport::Concern::MultipleIncludedBlocks` if `included` is called twice. `class_methods do ... end` is sugar for defining a nested `ClassMethods` module that gets `extend`ed automatically. Also supports `prepended do ... end` for `prepend`.

## ActiveSupport::CurrentAttributes

Per-request/per-job global singleton state (replaces thread-local hacks); auto-reset between requests/jobs.

```ruby
class Current < ActiveSupport::CurrentAttributes
  attribute :request_id, :user_agent, :ip_address
  attribute :account, :user

  resets { Time.zone = nil }

  def user=(user)
    super
    self.account = user&.account
    Time.zone   = user&.time_zone
  end
end

# in ApplicationController
before_action do
  Current.user = authenticate
  Current.request_id = request.request_id
end

Current.user                       # anywhere in the request: models, mailers, jobs
Current.set(user: guest_user) { perform_something }   # scoped override, restored after block
Current.attributes                 # => { user_agent: ..., ... } duplicate hash
Current.reset                      # clears all attributes (called automatically by Rails around requests/jobs)
```
Class methods: `attribute(*names, default:)`, `resets`/`after_reset(&block)`, `before_reset(&block)`, `instance` (thread-current singleton). Instance methods: `set(attrs) { }`, `reset`, `attributes`. Keep `Current` attributes limited to a few request-scoped values (user, tenant, request id) — it is convenient but easy to abuse as a global-variable substitute.

## ActiveSupport::Notifications

Publish/subscribe instrumentation used throughout Rails internals (`sql.active_record`, `process_action.action_controller`, etc.).

```ruby
ActiveSupport::Notifications.instrument("my.custom_event", extra: :data) do
  do_something
end

ActiveSupport::Notifications.subscribe("my.custom_event") do |name, started, finished, unique_id, payload|
  duration = finished - started
end

# Rails 6+ event-object style — cleaner, avoids arity juggling
ActiveSupport::Notifications.subscribe("my.custom_event") do |event|
  event.name; event.duration; event.payload; event.allocations
end

ActiveSupport::Notifications.subscribed(callback, "sql.active_record") { block }   # scoped subscription, auto-unsubscribed after block
ActiveSupport::Notifications.monotonic_subscribe("my.custom_event") { |*args| }     # use when precise elapsed time matters (avoids wall-clock skew)
```
Regex subscription: `subscribe(/render/) { }` matches any event name containing `render`. `instrument` payload is mutated in-place if the block adds keys before it returns — useful for reporting outcome (e.g. `payload[:exception]`).

## Caching — ActiveSupport::Cache::Store

```ruby
Rails.cache.write("city", "Duckburgh")
Rails.cache.read("city")
Rails.cache.delete("city")
Rails.cache.exist?("city")

Rails.cache.fetch("city") { "Duckburgh" }                 # write-through: computes+stores on miss
Rails.cache.fetch("city", expires_in: 12.hours, race_condition_ttl: 10.seconds) { compute }
Rails.cache.fetch("city", force: true) { compute }        # force a re-fetch (bypasses+overwrites cache)
Rails.cache.fetch("city", skip_nil: true) { nil }          # don't cache nil results

Rails.cache.fetch_multi("city", "country") { |key| compute(key) }
Rails.cache.read_multi("city", "country")
Rails.cache.write_multi("city" => "Duckburgh")
Rails.cache.delete_matched("city/*")                      # store-dependent (not supported by all stores)
Rails.cache.increment("counter"); Rails.cache.decrement("counter")

Rails.cache.fetch(["users", user, "avatar"]) { ... }       # composite keys via cache_key/cache_key_with_version
```
Built-in stores: `MemoryStore`, `FileStore`, `RedisCacheStore`, `MemCacheStore`, `NullStore` (dev/test no-op), `SolidCacheStore` (default in new Rails 8 apps, DB-backed). Config: `config.cache_store = :redis_cache_store, { url: ... }`. Options common to `fetch`/`write`: `expires_in`, `expires_at`, `race_condition_ttl`, `compress`, `namespace`.

## Structured Event Reporting — `Rails.event` (NEW in 8.1)

`ActiveSupport::EventReporter`, exposed as `Rails.event`, is a **new, separate** pub/sub mechanism for emitting structured, machine-parseable events (vs. `ActiveSupport::Notifications`, which is start/finish span-oriented and log-oriented). Introduced in Rails 8.1 by Adrianna Chang (Shopify).

```ruby
# Emit an event with a name + structured payload
Rails.event.notify("user.signup", user_id: 123, email: "user@example.com")

# Tag a block of events — tags nest (stack-based)
Rails.event.tagged("graphql") do
  Rails.event.notify("user.signup", user_id: 123, email: "user@example.com")
end

# Request/job-scoped context, merged into every subsequent event (set e.g. in middleware/before_action)
Rails.event.set_context(request_id: "abc123", shop_id: 456)
Rails.event.context                # => current context Hash
Rails.event.clear_context

# Debug-only events (only emitted when debug mode is active)
Rails.event.with_debug do
  Rails.event.debug("sql.query", sql: "SELECT * FROM users WHERE id = ?", binds: [123])
end
Rails.event.debug_mode?
```

Registering a subscriber (e.g. in an initializer):
```ruby
class LogSubscriber
  def emit(event)
    payload = event[:payload].map { |k, v| "#{k}=#{v}" }.join(" ")
    loc = event[:source_location]
    Rails.logger.info("[#{event[:name]}] #{payload} at #{loc[:filepath]}:#{loc[:lineno]}")
  end
end

Rails.event.subscribe(LogSubscriber.new)
Rails.event.unsubscribe(LogSubscriber)
Rails.event.subscribers    # registered subscriber list
```
Emitted event hash keys: `:name`, `:payload`, `:tags`, `:context`, `:timestamp` (nanosecond precision), `:source_location` (`:filepath`, `:lineno`, `:label`). Subscribers must implement `#emit(event)`.

## `Object#with_options` (recap) and other Module/Class helpers

```ruby
class_attribute :paginates_per, default: 30, instance_writer: false
mattr_accessor :queue_adapter
attr_internal_accessor :configuration
module_parent                      # containing module of the current module/class
```

---

**Key API — classes & methods**

- [`ActiveSupport::Notifications`](https://api.rubyonrails.org/v8.1.3/classes/ActiveSupport/Notifications.html) — `.instrument(name, payload = {}) { }`, `.subscribe(pattern = nil, callback = nil) { }`, `.subscribed(callback, pattern) { }`, `.monotonic_subscribe`, `.unsubscribe`
- [`ActiveSupport::Notifications::Event`](https://api.rubyonrails.org/v8.1.3/classes/ActiveSupport/Notifications/Event.html) — `#duration`, `#payload`, `#allocations`, `#children`
- [`ActiveSupport::EventReporter`](https://api.rubyonrails.org/v8.1.3/classes/ActiveSupport/EventReporter.html) — `#notify(name, payload = nil, **kwargs)`, `#debug(name, payload = nil, **kwargs)`, `#tagged(*tags) { }`, `#set_context(hash)`, `#context`, `#clear_context`, `#with_debug { }`, `#debug_mode?`, `#subscribe(subscriber, &filter)`, `#unsubscribe(subscriber)`, `#subscribers`
- [`ActiveSupport::CurrentAttributes`](https://api.rubyonrails.org/v8.1.3/classes/ActiveSupport/CurrentAttributes.html) — `.attribute(*names, default:)`, `.resets/.after_reset(&block)`, `.before_reset(&block)`, `.instance`, `#set(attrs) { }`, `#reset`, `#attributes`
- [`ActiveSupport::Concern`](https://api.rubyonrails.org/v8.1.3/classes/ActiveSupport/Concern.html) — `included(&block)`, `prepended(&block)`, `class_methods(&block)`
- [`ActiveSupport::Cache::Store`](https://api.rubyonrails.org/v8.1.3/classes/ActiveSupport/Cache/Store.html) — `#fetch(name, options = nil) { }`, `#write`, `#read`, `#delete`, `#fetch_multi`, `#read_multi`, `#delete_matched`, `#increment`/`#decrement`
- [`ActiveSupport::Duration`](https://api.rubyonrails.org/v8.1.3/classes/ActiveSupport/Duration.html) — `.build(seconds)`, `.parse(iso8601)`, `#iso8601`, `#parts`, `#since`/`#ago`
- [`Object#with_options`](https://api.rubyonrails.org/v8.1.3/classes/Object.html#method-i-with_options)
- [`Module#delegate`](https://api.rubyonrails.org/v8.1.3/classes/Module.html#method-i-delegate) / [`#delegate_missing_to`](https://api.rubyonrails.org/v8.1.3/classes/Module.html#method-i-delegate_missing_to)
- Core ext entry points: [`String`](https://api.rubyonrails.org/v8.1.3/classes/String.html), [`Array`](https://api.rubyonrails.org/v8.1.3/classes/Array.html), [`Hash`](https://api.rubyonrails.org/v8.1.3/classes/Hash.html), [`Enumerable`](https://api.rubyonrails.org/v8.1.3/classes/Enumerable.html), [`Numeric`](https://api.rubyonrails.org/v8.1.3/classes/Numeric.html), [`Integer`](https://api.rubyonrails.org/v8.1.3/classes/Integer.html), [`Date`](https://api.rubyonrails.org/v8.1.3/classes/Date.html) / [`DateAndTime::Calculations`](https://api.rubyonrails.org/v8.1.3/classes/DateAndTime/Calculations.html)

**Gotchas & 8.1 changes**

- **Structured Event Reporting is new in 8.1.** `Rails.event` (`ActiveSupport::EventReporter`) is a *distinct* pub/sub system from `ActiveSupport::Notifications` — it's designed for structured, machine-consumable events (analytics, observability pipelines) rather than start/finish instrumentation spans. Don't conflate the two: `Notifications.instrument` wraps a block and measures duration; `Rails.event.notify` fires a single point-in-time structured event. Subscribers implement `#emit(event)`, not `#call`/`#start`/`#finish`.
- **`String#mb_chars` and `ActiveSupport::Multibyte::Chars` are deprecated in 8.1.** Modern Ruby `String` is UTF-8/multibyte-aware natively, making the old `Chars` proxy (`"日本語".mb_chars.reverse.to_s`) largely redundant — prefer plain `String` methods (`Unicode`-aware since Ruby has native encoding support) or `ActiveSupport::Inflector` helpers where needed. Expect removal in a future major version; audit any `.mb_chars` calls now.
- **Time/Duration removals in 8.1**: passing a `Time` object to `Time#since`, `Benchmark.ms`, `Time` addition with `ActiveSupport::TimeWithZone`, and timezone-preserving `to_time` behavior were removed after a deprecation cycle. `config.active_support.to_time_preserves_timezone` is itself deprecated (the timezone-preserving behavior is now default/settled).
- **`ActiveSupport::Configurable` is deprecated** in 8.1 — prefer explicit `class_attribute`/plain Ruby accessors over the `config_accessor` DSL in new code.
- `Rails.cache.fetch` swallows a block's `nil` return by default (caches it as an actual `nil`), causing repeat cache hits of "nothing" — pass `skip_nil: true` if that's undesirable.
- `Duration` equality is seconds-based for fixed units but calendar-aware for `month`/`year` — `2.weeks == 14.days` is `true`, but don't assume `1.month == 30.days`.
- `CurrentAttributes` is convenient global state — easy to leak between threads/tests if you forget `Current.reset` in test teardown (Rails handles this automatically around requests/jobs, but manual scripts/rake tasks must reset explicitly).

**See also**

- [20-active-job.md](./20-active-job.md) — jobs are a common place to set `Current` attributes and emit `Rails.event` context per job execution
- [25-action-cable.md](./25-action-cable.md) — connection/channel code often relies on `CurrentAttributes` and `ActiveSupport::Notifications` for broadcast instrumentation
- [24-active-storage.md](./24-active-storage.md) — uses `ActiveSupport::Notifications` events (e.g. `service_upload.active_storage`) for instrumentation
