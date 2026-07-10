# Instrumentation & Error Reporting

**Rails 8.1** — `ActiveSupport::Notifications` (instrument/subscribe), standard hook events, `LogSubscriber`, `Rails.error` reporting, and the **new `Rails.event` Structured Event Reporting**.
Guides: [Active Support Instrumentation](https://guides.rubyonrails.org/active_support_instrumentation.html) · [Error Reporting](https://guides.rubyonrails.org/error_reporting.html) · [8.1 Release Notes](https://guides.rubyonrails.org/8_1_release_notes.html)

---

## ActiveSupport::Notifications

Pub/sub bus that Rails uses internally for all framework instrumentation. Emit named events with a payload; subscribers receive timing + payload.

```ruby
# Emit a custom event (measures the block, publishes on completion)
ActiveSupport::Notifications.instrument "my.custom.event", this: :data do
  do_your_stuff
end

# Emit without a block (fire-and-forget; no duration measured)
ActiveSupport::Notifications.instrument "my.custom.event", this: :data
```

Naming convention: `"event.library"` (e.g. `sql.active_record`, `tweet.twitter`). Rails matches on the reverse-DNS-ish suffix.

### Subscribing

```ruby
# 1) Block with a single Event object (preferred)
ActiveSupport::Notifications.subscribe "process_action.action_controller" do |event|
  event.name        # => "process_action.action_controller"
  event.duration    # => 10   (wall-clock, milliseconds)
  event.allocations # => 1826
  event.payload     # => { ... }
end

# 2) Block with 5 positional args (legacy 5-arg form)
ActiveSupport::Notifications.subscribe "process_action.action_controller" do |name, started, finished, unique_id, payload|
  # started/finished are Time objects (Time.now) -> subject to clock drift
end

# 3) Regexp pattern -> subscribe to many events; nil -> everything
ActiveSupport::Notifications.subscribe(/action_controller/) { |event| ... }

# Monotonic clock: started/finished are Float seconds from a monotonic source
ActiveSupport::Notifications.monotonic_subscribe "sql.active_record" do |name, started, finished, id, payload|
  duration = finished - started   # safe, immune to system clock changes
end

# Scoped subscription for the duration of a block, then auto-unsubscribed
callback = ->(event) { ... }
ActiveSupport::Notifications.subscribed(callback, "sql.active_record") do
  User.count
end
```

### Unsubscribing

```ruby
subscriber = ActiveSupport::Notifications.subscribe("render.action_view") { |e| ... }
ActiveSupport::Notifications.unsubscribe(subscriber)   # by subscriber object
ActiveSupport::Notifications.unsubscribe("render.action_view")  # by event name (all subs)
```

### `ActiveSupport::Notifications::Event`

| Method | Meaning |
|---|---|
| `name` | Event name |
| `payload` | Hash passed to `instrument` (+ `:exception`/`:exception_object` on error) |
| `duration` | Wall-clock elapsed time in **milliseconds** |
| `time` | Start timestamp (`Time`) |
| `end` | End timestamp (`Time`) |
| `allocations` | Object allocations during the event |
| `cpu_time` | CPU time consumed (ms) |
| `idle_time` | Time spent idle / waiting (ms) |
| `children` | Nested events instrumented inside this one |

On exception, the payload gains `:exception => [class_name, message]` and `:exception_object => <the instance>`.

---

## Standard Rails hook events

Subscribe to any of these; payload keys listed. (Selected — full list in the guide.)

| Event | Key payload fields |
|---|---|
| `sql.active_record` | `:sql, :name, :binds, :type_casted_binds, :async, :connection, :transaction, :affected_rows, :row_count, :cached` |
| `instantiation.active_record` | `:record_count, :class_name` |
| `start_transaction.active_record` | `:transaction, :connection` |
| `transaction.active_record` | `:transaction, :outcome` (`:commit`/`:rollback`/`:restart`/`:incomplete`)`, :connection` |
| `start_processing.action_controller` | `:controller, :action, :request, :params, :headers, :format, :method, :path` |
| `process_action.action_controller` | above + `:response, :status, :view_runtime, :db_runtime` |
| `redirect_to.action_controller` | `:status, :location, :request` |
| `send_file.action_controller` | `:path` |
| `send_stream.action_controller` | `:filename, :type, :disposition` |
| `rate_limit.action_controller` | `:request, :count, :to, :within, :by, :name, :scope, :cache_key` |
| `render_template.action_view` | `:identifier, :layout, :locals` |
| `render_partial.action_view` | `:identifier, :locals` |
| `render_collection.action_view` | `:identifier, :count, :cache_hits` |
| `render_layout.action_view` | `:identifier` |
| `deliver.action_mailer` | `:mailer, :message_id, :subject, :to, :from, :bcc, :cc, :date, :mail, :perform_deliveries` |
| `process.action_mailer` | `:mailer, :action, :args` |
| `enqueue.active_job` / `enqueue_at.active_job` | `:adapter, :job` |
| `perform_start.active_job` | `:adapter, :job` |
| `perform.active_job` | `:adapter, :job, :db_runtime` |
| `enqueue_retry.active_job` | `:job, :adapter, :error, :wait` |
| `discard.active_job` | `:adapter, :job, :error` |
| `cache_read.active_support` | `:key, :store, :hit, :super_operation` |
| `cache_write.active_support` | `:key, :store` |
| `cache_delete.active_support` | `:key, :store` |
| `cache_increment` / `cache_decrement.active_support` | `:key, :store, :amount` |
| `cache_exist?.active_support` | `:key, :store` |

---

## LogSubscriber pattern

Turn instrumentation events into log output. Subclass `ActiveSupport::LogSubscriber`; each public method matches an event's base name.

```ruby
class OrderLogSubscriber < ActiveSupport::LogSubscriber
  def process_order(event)              # handles "process_order.store"
    info do
      "Order #{event.payload[:id]} processed in #{event.duration.round(1)}ms"
    end
  end

  # Optional: color output; declare which log level this subscriber uses
  def logger
    Rails.logger
  end
end

# Attach the subscriber to a namespace ("store" => events "*.store")
OrderLogSubscriber.attach_to :store
```

`info`/`debug`/`warn` take blocks so message strings are only built when the level is active. Use `event.duration`, `event.payload`, `event.allocations` inside handlers.

---

## Rails.error — Error Reporting API

`Rails.error` is an `ActiveSupport::ErrorReporter`. Rails automatically wraps HTTP requests, jobs, and runner invocations in it, so unhandled errors are reported to all subscribers. Errors listed in `ActionDispatch::ExceptionWrapper.rescue_responses` (e.g. `RecordNotFound` → 404) are excluded from automatic reporting.

```ruby
# handle: run block, REPORT + SWALLOW errors, continue. Returns block value or fallback.
result = Rails.error.handle { 1 + "1" }        # => nil (TypeError reported, swallowed)
user   = Rails.error.handle(fallback: -> { User.anonymous }) { User.find(params[:id]) }

# record: run block, REPORT then RE-RAISE. Following code does NOT run on error.
Rails.error.record { do_risky_thing }

# report: manually report a rescued exception
begin
  risky
rescue => e
  Rails.error.report(e)
end

# unexpected: signal a "should never happen" bug. Prod: returns nil & continues;
# dev/test: raises so you notice.
Rails.error.unexpected("[BUG] editing a published article")
```

### Options

| Option | `handle` | `record` | `report` | Meaning |
|---|---|---|---|---|
| `severity:` | `:warning` | `:error` | `:warning` if handled else `:error` | `:error` / `:warning` / `:info` |
| `handled:` | `true` | `false` | `true` | Was the error caught/expected? |
| `context:` | `{}` | `{}` | `{}` | Extra hash merged into reports |
| `source:` | `"application"` | `"application"` | `"application"` | Origin tag for filtering |
| `fallback:` | `-> { … }` | — | — | Value returned when the block raises |

Filter by error class — only the given classes (and descendants) are reported; anything else raises normally:

```ruby
Rails.error.handle(IOError, severity: :info) { risky }  # TypeError would raise, not report
Rails.error.record(TimeoutError, NetworkError) { call_api }
```

### Context & subscribers

```ruby
# Global context merged into every subsequent report on this execution
Rails.error.set_context(section: "checkout", user_id: @user.id)
Rails.error.set_context(a: 1)
Rails.error.handle(context: { b: 2 }) { raise }   # reported context => {a: 1, b: 2}

# Custom subscriber: any object responding to #report(...)
class ErrorSubscriber
  def report(error, handled:, severity:, context:, source:)
    MyService.notify(error, handled: handled, level: severity, context: context)
  end
end

Rails.error.subscribe(ErrorSubscriber.new)     # multiple subs run in registration order
Rails.error.unsubscribe(ErrorSubscriber)        # by class or instance

# Silence a subscriber for a block
Rails.error.disable(ErrorSubscriber) { risky }  # this sub gets no reports here
```

Gems like Sentry/Honeybadger auto-register a subscriber via a Railtie initializer.

---

## Rails.event — Structured Event Reporting (NEW in 8.1)

**Marquee 8.1 feature.** `Rails.event` (an `ActiveSupport::EventReporter`) is a unified interface for emitting **structured** events — richer and more machine-friendly than log strings, distinct from `ActiveSupport::Notifications` (which is about timing/instrumentation). Ideal for analytics, audit trails, and structured observability pipelines.

```ruby
# Emit a structured event: name + arbitrary key/value payload
Rails.event.notify("user.signup", user_id: 123, email: "user@example.com")

# Tag events for the duration of a block (nests)
Rails.event.tagged("graphql") do
  # event carries tags: { graphql: true }
  Rails.event.notify("user.signup", user_id: 123, email: "user@example.com")
end

# Global context added to every event on this execution
Rails.event.set_context(request_id: "abc123", shop_id: 456)
```

### Event schema (hash passed to `#emit`)

| Key | Contents |
|---|---|
| `:name` | Event identifier (e.g. `"user.signup"`) |
| `:payload` | Hash of the event's data |
| `:tags` | Tag hash from surrounding `tagged` blocks (e.g. `{ graphql: true }`) |
| `:context` | Hash from `set_context` |
| `:source_location` | Hash with `:filepath` and `:lineno` where the event was emitted |
| `:timestamp` | When the event was emitted |

### Subscribers

Subscribers are plain objects that implement `#emit(event)`. Unlike `Notifications`, they receive the full structured event hash.

```ruby
class EventLogSubscriber
  def emit(event)
    payload = event[:payload].map { |k, v| "#{k}=#{v}" }.join(" ")
    loc = event[:source_location]
    Rails.logger.info("[#{event[:name]}] #{payload} at #{loc[:filepath]}:#{loc[:lineno]}")
  end
end

Rails.event.subscribe(EventLogSubscriber.new)
```

---

## Key API — classes & methods

**[`ActiveSupport::Notifications`](https://api.rubyonrails.org/classes/ActiveSupport/Notifications.html)**
```ruby
instrument(name, payload = {})                                   # block optional
subscribe(pattern = nil, callback = nil, &block)                 # String | Regexp | nil
monotonic_subscribe(pattern = nil, callback = nil, &block)       # monotonic clock times
subscribed(callback, pattern = nil, monotonic: false, &block)    # scoped to block
unsubscribe(subscriber_or_name)
publish(name, *args)
```
- [`ActiveSupport::Notifications::Event`](https://api.rubyonrails.org/classes/ActiveSupport/Notifications/Event.html) — `duration`, `payload`, `allocations`, `cpu_time`, `idle_time`, `time`, `end`, `children`
- [`ActiveSupport::LogSubscriber`](https://api.rubyonrails.org/classes/ActiveSupport/LogSubscriber.html) — `.attach_to(namespace)`, `info`/`debug`/`warn` (block form)

**[`ActiveSupport::ErrorReporter`](https://api.rubyonrails.org/classes/ActiveSupport/ErrorReporter.html)** (`Rails.error`)
```ruby
handle(*error_classes, severity: :warning, context: {}, fallback: nil, source: DEFAULT_SOURCE)
record(*error_classes, severity: :error, context: {}, source: DEFAULT_SOURCE)
report(error, handled: true, severity: handled ? :warning : :error, context: {}, source: DEFAULT_SOURCE)
unexpected(error, severity: :warning, context: {}, source: DEFAULT_SOURCE)
subscribe(subscriber);  unsubscribe(subscriber);  disable(subscriber, &block)
set_context(**context)
```

**`ActiveSupport::EventReporter`** (`Rails.event`, new in 8.1)
```ruby
notify(name, **payload)      # emit a structured event
tagged(*tags, &block)        # add tags to events inside the block (nests)
set_context(**context)       # context merged into every event
subscribe(subscriber)        # subscriber must respond to #emit(event)
```

---

## Gotchas & 8.1 changes

- **`Rails.event` Structured Event Reporting is the headline 8.1 addition.** Do not confuse it with `ActiveSupport::Notifications`: `Notifications` = timing/instrumentation (subscribers get `Event` with `duration`); `Rails.event` = structured business/analytics events (subscribers implement `#emit` and get a full event hash with `:tags`, `:context`, `:source_location`). Different subscriber contract (`#emit` vs block).
- **5-arg `subscribe` vs monotonic:** the classic 5-arg block yields `Time` objects for `started`/`finished` — subject to system clock changes. Use `monotonic_subscribe` (Float seconds, monotonic clock) when computing durations yourself. The single-arg `Event` form's `duration` is already correct.
- **`instrument` without a block** publishes immediately with no duration — only use the block form when you want timing.
- **`handle` swallows, `record` re-raises.** Code after a `record` block does not run on error. Both accept a class filter; unmatched errors propagate normally instead of being reported.
- **`report` default severity depends on `handled:`** — `:warning` when handled, `:error` when not.
- **Auto-report exclusions:** exceptions mapped in `ActionDispatch::ExceptionWrapper.rescue_responses` (404s, etc.) are NOT auto-reported, since they aren't server errors.
- **Custom error subscribers must accept keyword args** `handled:`, `severity:`, `context:`, `source:` on `#report` — missing keywords raise `ArgumentError` when Rails invokes them.
- **`unexpected` is environment-sensitive:** silent (`nil`) in production, raises in dev/test — good for asserting invariants without paging on-call.
- Payload objects are referenced, not copied — don't mutate payloads inside subscribers.

---

## See also

- `34-debugging.md` — logging, `debug` gem, backtraces
- `30-testing.md` — asserting on instrumentation & error reports in tests
- `31-active-job.md` — `enqueue.active_job` / `perform.active_job` events
- `20-caching.md` — `cache_*.active_support` events
- `10-action-controller.md` — `process_action` / request lifecycle events
