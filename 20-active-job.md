# Active Job

**Rails 8.1**
Background job framework: defining/enqueuing jobs, queues, callbacks, retries, adapters, and the new (8.1) resumable Continuations API.
Guide: https://guides.rubyonrails.org/active_job_basics.html

Active Job is the queuing abstraction shipped with Rails; a concrete backend ("queue adapter") does the actual work. Since Rails 8.0, new apps generate with **Solid Queue** as the database-backed default production adapter (no Redis required). `ActionMailer#deliver_later` and most async framework features build on top of Active Job.

## Defining a job

```bash
bin/rails generate job guests_cleanup
bin/rails generate job guests_cleanup --queue urgent
bin/rails generate job process_payment --parent=payment_job
```

```ruby
# app/jobs/application_job.rb
class ApplicationJob < ActiveJob::Base
  # Automatically retry jobs that encountered a deadlock
  # retry_on ActiveRecord::Deadlocked

  # Most jobs are safe to ignore if the underlying records are no longer available
  # discard_on ActiveJob::DeserializationError
end

# app/jobs/guests_cleanup_job.rb
class GuestsCleanupJob < ApplicationJob
  queue_as :default

  def perform(*guests)
    guests.each(&:cleanup)
  end
end
```

`perform` accepts any number of positional args; only argument types Active Job can serialize are allowed (see Argument serialization below). The `perform` method itself is never called directly by user code besides via `perform_now`/`perform_later`.

## Enqueuing & executing

```ruby
GuestsCleanupJob.perform_later(guest)          # async, via configured adapter
GuestsCleanupJob.perform_now(guest)             # runs synchronously, in-process, bypasses queue

# set — configure before enqueuing (returns a configured job, chain perform_later)
GuestsCleanupJob.set(wait: 1.week).perform_later(guest)
GuestsCleanupJob.set(wait_until: Date.tomorrow.noon).perform_later(guest)
GuestsCleanupJob.set(queue: :another_queue).perform_later(guest)
GuestsCleanupJob.set(priority: 50).perform_later(guest)

# perform_all_later — efficient bulk enqueue (single adapter round-trip where supported)
jobs = Guest.all.map { |g| GuestsCleanupJob.new(g) }
ActiveJob.perform_all_later(jobs)
ActiveJob.perform_all_later(Guest.all.map { |g| GuestsCleanupJob.new(g).set(wait: 1.day) })
```

`perform_all_later` accepts already-instantiated job objects (possibly of different classes/queues), enqueues them in bulk, and returns `nil`. Per-job `before_enqueue`/`after_enqueue`/`around_enqueue` callbacks do **not** fire for bulk enqueuing; instead a single `enqueue_all.active_job` `ActiveSupport::Notifications` event is published.

## Queues & priority

```ruby
class GuestsCleanupJob < ApplicationJob
  queue_as :low_priority
end

class ProcessVideoJob < ApplicationJob
  queue_as do
    video = self.arguments.first
    video.owner.premium? ? :premium_videojobs : :videojobs
  end
end

class GuestsCleanupJob < ApplicationJob
  queue_with_priority 10          # lower integer = higher priority; adapter-dependent
end

class ProcessVideoJob < ApplicationJob
  queue_with_priority do
    self.arguments.first.owner.premium? ? 0 : 10
  end
end
```

```ruby
# config/application.rb — global naming
config.active_job.queue_name_prefix = Rails.env      # e.g. "production_default"
config.active_job.queue_name_delimiter = "."          # default "_"

# per-job override
class GuestsCleanupJob < ApplicationJob
  self.queue_name_prefix = nil
end
```

## Callbacks

Available hooks (each with `before_`/`after_`/`around_` variants where noted), invoked in this rough lifecycle order: `before_enqueue` → `around_enqueue` → (enqueue) → `after_enqueue`; then at run time: `before_perform` → `around_perform` → (perform) → `after_perform`; and `after_discard` when a job is discarded via `discard_on`/`retry_on` exhaustion.

```ruby
class GuestsCleanupJob < ApplicationJob
  around_perform :around_cleanup

  def perform(*guests)
    # ...
  end

  private
    def around_cleanup
      # ... do something before perform
      yield
      # ... do something after perform
    end
end

# Block form, e.g. shared instrumentation in ApplicationJob
class ApplicationJob < ActiveJob::Base
  before_enqueue { |job| $statsd.increment "#{job.class.name.underscore}.enqueue" }
end
```

## Exceptions, retries & discarding

```ruby
class RemoteServiceJob < ApplicationJob
  # exceptions, wait:, attempts:, queue:, priority:, jitter:, report:
  retry_on CustomAppException                                    # wait: 3.seconds, attempts: 5 (defaults)
  retry_on(Net::OpenTimeout, wait: :polynomially_longer, attempts: 10)
  retry_on(ActiveRecord::Deadlocked, wait: 5.seconds, queue: :low_priority)

  discard_on ActiveJob::DeserializationError                      # give up silently
  discard_on(CustomAppException, report: true)                    # report to error reporter, then discard

  rescue_from(ActiveRecord::RecordNotFound) do |exception|
    # custom handling; does not retry/discard automatically
  end

  def perform(*args)
    # ...
  end
end
```

- `retry_on(*exceptions, wait: 3.seconds, attempts: 5, queue: nil, priority: nil, jitter: JITTER_DEFAULT, report: false)` — re-enqueues the job after a delay; `wait:` accepts a duration, a `Proc`, or `:polynomially_longer` (exponential-ish backoff with jitter); re-raises once `attempts` is exhausted (unless followed up by `discard_on`/another `retry_on` for a superclass exception).
- `discard_on(*exceptions, report: false)` — swallows the exception and drops the job (fires `after_discard` callbacks). `report: true` sends it to `Rails.error` first.
- `config.active_job.retry_jitter` — global default jitter factor for `retry_on` (default `0.15`), randomizes wait time to avoid thundering-herd retries.

## Argument serialization & GlobalID

Only these types are supported natively as job arguments (everything is round-tripped through JSON-like serialization):

`NilClass`, `String`, `Integer`, `Float`, `BigDecimal`, `TrueClass`, `FalseClass`, `Symbol`, `Date`, `Time`, `DateTime`, `ActiveSupport::TimeWithZone`, `ActiveSupport::Duration`, `Hash`, `ActiveSupport::HashWithIndifferentAccess`, `Array`, `Range`, `Module`, `Class`, and any object that includes `GlobalID::Identification` (all `ActiveRecord` models, via GlobalID).

```ruby
class TrashableCleanupJob < ApplicationJob
  def perform(trashable, depth)
    trashable.cleanup(depth)
  end
end

# Pass the AR object directly — Active Job serializes it to a GlobalID string,
# and re-finds the record when the job runs. Raises ActiveJob::DeserializationError
# if the record has since been deleted.
TrashableCleanupJob.perform_later(Trashable.last, depth: 3)
```

```ruby
# Custom serializer for arbitrary value objects
class MoneySerializer < ActiveJob::Serializers::ObjectSerializer
  def serialize(money)
    super("amount" => money.amount, "currency" => money.currency)
  end

  def deserialize(hash)
    Money.new(hash["amount"], hash["currency"])
  end

  def klass
    Money   # required public method — enforced since 8.1 (see Gotchas)
  end
end

# config/initializers/custom_serializers.rb
Rails.application.config.active_job.custom_serializers << MoneySerializer
```

## Active Job Continuations (new in 8.1)

`ActiveJob::Continuable` lets a long-running job be broken into discrete, ordered **steps**. If the job is interrupted (deploy, restart, `SIGTERM`/Kamal's 30s shutdown window, etc.) it re-enqueues itself and **resumes from the last completed step / cursor position** instead of restarting from scratch.

```ruby
class ProcessImportJob < ApplicationJob
  include ActiveJob::Continuable

  def perform(import_id)
    @import = Import.find(import_id)

    step :initialize do
      @import.initialize
    end

    step :process do |step|
      @import.records.find_each(start: step.cursor) do |record|
        record.process
        step.advance! from: record.id     # persists progress; resumes here from record.id
      end
    end

    step :finalize   # method-reference form — calls a private #finalize method

    step :cooldown do |step|
      step.checkpoint!                    # safe interruption point, no cursor movement
    end
  end

  private
    def finalize
      @import.finalize
    end
end
```

- `step(step_name, start: nil, isolated: false, &block)` — block form receives the `step` object; method-reference form calls a same-named method (0 or 1 positional args, no keyword args allowed).
- `step.cursor` — arbitrary serializable value tracking progress within the step (`nil` by default); restored automatically on resume.
- `step.advance!(from: value = nil)` — advances the cursor by calling `succ` on it (raises `ActiveJob::Continuation::UnadvanceableCursorError` if the cursor doesn't respond to `succ`); pass `from:` to set a non-contiguous cursor explicitly (e.g. a record's id) instead of relying on `succ`.
- `step.set!(value)` — explicitly sets the cursor without requiring `succ`.
- `step.checkpoint!` — records an interruption-safe checkpoint without changing the cursor; triggers `ActiveJob::Continuation::Interrupt` if the queue adapter reports `stopping?` (graceful shutdown in progress), which re-enqueues the job to resume later.
- Code **outside** a `step` block re-runs on every resumption — keep it idempotent (e.g. the `Import.find` above).
- `resumptions` — readable/writable job attribute tracking how many times the job has been resumed.
- Continuation state (completed steps, current step, cursor) is persisted as part of the serialized job payload under a `continuation` key.

| Error class | Raised when |
|---|---|
| `ActiveJob::Continuation::Interrupt` | Checkpoint hit while `queue_adapter.stopping?` |
| `ActiveJob::Continuation::CheckpointError` | Checkpoint bookkeeping failure |
| `ActiveJob::Continuation::UnadvanceableCursorError` | `advance!` called on a cursor without `succ` |
| `ActiveJob::Continuation::ResumeLimitError` | `max_resumptions` exceeded |
| `ActiveJob::Continuation::InvalidStepError` | Malformed / out-of-order step definition |

Per-job tuning (class-level options, mirroring `retry_on`-style config):

```ruby
class ProcessImportJob < ApplicationJob
  include ActiveJob::Continuable

  # max_resumptions: unlimited by default
  # resume_options: { wait: 5.seconds } by default (used when re-enqueuing after interrupt)
  # resume_errors_after_advancing: true by default (retries mid-step errors automatically once cursor advanced)
end
```

## Solid Queue (default backend)

Rails 8 generates new apps with the database-backed **Solid Queue** gem as the production `queue_adapter` — no Redis needed. Configured via `config/queue.yml`:

```yaml
default: &default
  dispatchers:
    - polling_interval: 1
      batch_size: 500
  workers:
    - queues: "*"
      threads: 3
      processes: <%= ENV.fetch("JOB_CONCURRENCY", 1) %>
      polling_interval: 0.1
```

```bash
bin/jobs start          # runs Solid Queue supervisor (dispatchers + workers)
bin/rails db:prepare    # creates/migrates the queue database
```

Concurrency controls (limit simultaneous execution per key):

```ruby
class MyJob < ApplicationJob
  limits_concurrency to: 2, key: ->(contact) { contact.account }, duration: 5.minutes

  def perform(contact)
    # ...
  end
end

# Share a concurrency budget across unrelated job classes with group:
class Box::MovePostingsJob < ApplicationJob
  limits_concurrency key: ->(contact) { contact }, duration: 15.minutes, group: "ContactActions"
end
```

Recurring/scheduled jobs via `config/recurring.yml`:

```yaml
production:
  a_periodic_job:
    class: MyJob
    args: [42, { status: "custom_status" }]
    schedule: every second
  a_cleanup_task:
    command: "DeletedStuff.clear_all"
    schedule: every day at 9am
```

Enabling in development (opt-in; async adapter is the dev default):

```ruby
# config/environments/development.rb
config.active_job.queue_adapter = :solid_queue
config.solid_queue.connects_to = { database: { writing: :queue } }
```

```yaml
# config/database.yml
development:
  queue:
    <<: *default
    database: storage/development_queue.sqlite3
    migrations_paths: db/queue_migrate
```

## Alternate adapters

```ruby
# config/application.rb — global
config.active_job.queue_adapter = :sidekiq

# per-job override
class GuestsCleanupJob < ApplicationJob
  self.queue_adapter = :resque
end
```

Built-in adapters (`ActiveJob::QueueAdapters`): `:async`, `:inline`, `:test` (dev/test-oriented) plus integrations for `:sidekiq`, `:resque`, `:delayed_job`, `:que`, `:queue_classic`, `:backburner`, `:sneakers`, and `:solid_queue`. The Rails core team is not accepting PRs for new built-in adapter integrations — prefer the gem-maintained adapter for anything not already listed.

## ActionMailer integration

```ruby
UserMailer.welcome(@user).deliver_now      # synchronous
UserMailer.welcome(@user).deliver_later    # enqueues via ActionMailer::MailDeliveryJob

class ApplicationMailer < ActionMailer::Base
  ActionMailer::MailDeliveryJob.rescue_from(Exception) do |exception|
    Rails.error.report(exception)
    raise exception
  end
end
```

`I18n.locale` at the time the job/mail is *created* is captured and restored when it *runs*, so `deliver_later` sends localized content correctly even from a different-locale worker process.

## Testing

```ruby
# test/test_helper.rb (or Rails.application.config in test env)
ActiveJob::Base.queue_adapter = :test

class GuestsCleanupJobTest < ActiveJob::TestCase
  test "enqueues the cleanup job" do
    assert_enqueued_with(job: GuestsCleanupJob, args: [guest]) do
      GuestsCleanupJob.perform_later(guest)
    end
  end

  test "performs cleanup" do
    perform_enqueued_jobs do
      GuestsCleanupJob.perform_later(guest)
    end
  end
end
```

See the full testing guide for `assert_enqueued_jobs`, `assert_performed_jobs`, `perform_enqueued_jobs`, and continuation-specific test helpers.

---

## Key API — classes & methods

- [`ActiveJob::Base`](https://api.rubyonrails.org/classes/ActiveJob/Base.html) — base class; includes `Core`, `QueueAdapter`, `QueueName`, `QueuePriority`, `Enqueuing`, `Execution`, `Callbacks`, `Exceptions`, `Logging`.
- [`ActiveJob::Enqueuing#perform_later`](https://api.rubyonrails.org/classes/ActiveJob/Enqueuing/ClassMethods.html) / [`ActiveJob.perform_all_later`](https://api.rubyonrails.org/classes/ActiveJob.html#method-c-perform_all_later)
- [`ActiveJob::Execution#perform_now`](https://api.rubyonrails.org/classes/ActiveJob/Execution/ClassMethods.html)
- [`ActiveJob::Core#set`](https://api.rubyonrails.org/classes/ActiveJob/Core/ClassMethods.html)
- [`ActiveJob::QueueName.queue_as`](https://api.rubyonrails.org/classes/ActiveJob/QueueName/ClassMethods.html)
- [`ActiveJob::QueuePriority.queue_with_priority`](https://api.rubyonrails.org/classes/ActiveJob/QueuePriority/ClassMethods.html)
- [`ActiveJob::Callbacks`](https://api.rubyonrails.org/classes/ActiveJob/Callbacks.html) — `before_enqueue`, `around_enqueue`, `after_enqueue`, `before_perform`, `around_perform`, `after_perform`, `after_discard`.
- [`ActiveJob::Exceptions::ClassMethods#retry_on`](https://api.rubyonrails.org/classes/ActiveJob/Exceptions/ClassMethods.html#method-i-retry_on) — `retry_on(*exceptions, wait: 3.seconds, attempts: 5, queue: nil, priority: nil, jitter: JITTER_DEFAULT, report: false)`
- [`ActiveJob::Exceptions::ClassMethods#discard_on`](https://api.rubyonrails.org/classes/ActiveJob/Exceptions/ClassMethods.html#method-i-discard_on) — `discard_on(*exceptions, report: false)`
- [`ActiveJob::Exceptions::ClassMethods#rescue_from`](https://api.rubyonrails.org/classes/ActiveJob/Exceptions/ClassMethods.html)
- [`ActiveJob::Continuable`](https://api.rubyonrails.org/classes/ActiveJob/Continuable.html) — `step(step_name, start: nil, isolated: false, &block)`; `resumptions` accessor.
- [`ActiveJob::Continuation`](https://api.rubyonrails.org/classes/ActiveJob/Continuation.html) / `Continuation::Step` — `cursor`, `advance!(from: nil)`, `set!(value)`, `checkpoint!`; errors `Interrupt`, `CheckpointError`, `UnadvanceableCursorError`, `ResumeLimitError`, `InvalidStepError`.
- [`ActiveJob::Serializers::ObjectSerializer`](https://api.rubyonrails.org/classes/ActiveJob/Serializers/ObjectSerializer.html) — custom argument serializers; requires public `#klass`.
- [`ActiveJob::QueueAdapters`](https://api.rubyonrails.org/classes/ActiveJob/QueueAdapters.html) — built-in adapter list.
- [`ActiveJob::TestHelper`](https://api.rubyonrails.org/classes/ActiveJob/TestHelper.html) — `assert_enqueued_with`, `perform_enqueued_jobs`, etc.

## Gotchas & 8.1 changes

- **Continuations are new in 8.1** — `include ActiveJob::Continuable` plus `step` blocks let a job resume from its last checkpoint/cursor instead of restarting, which matters for graceful shutdowns (Kamal's default 30-second container stop window) and rolling deploys. Code outside a `step` block re-executes on every resume — keep it idempotent.
- **Built-in `:sidekiq` adapter is deprecated** in 8.1 — Sidekiq now ships/maintains its own Active Job adapter directly in the `sidekiq` gem; migrate off `ActiveJob::QueueAdapters::SidekiqAdapter` and stop relying on the Rails-internal shim.
- **Internal SuckerPunch adapter removed** — use the standalone `sucker_punch` gem's own adapter instead (it was deprecated in 8.0, removed in 8.1).
- **`enqueue_after_transaction_commit` per-value config removed** — you can no longer set `ActiveJob::Base.enqueue_after_transaction_commit` (or the deprecated `Rails.application.config.active_job.enqueue_after_transaction_commit`) to `:never`/`:always`/`:default`; the transactional-enqueue behavior is now fixed/simplified.
- **Custom serializers must define a public `#klass`** — enforced starting 8.1; older custom `ActiveJob::Serializers::ObjectSerializer` subclasses without it will raise/deprecate.
- **Solid Queue is the default for new apps** (since Rails 8.0), not the async in-process adapter — don't assume jobs run in-process in production; check `config/queue.yml` / `config.active_job.queue_adapter` per environment.
- **Bulk enqueue skips per-job callbacks** — `perform_all_later`/`ActiveJob.perform_all_later` does not run individual `before_enqueue`/`after_enqueue`/`around_enqueue` callbacks; only the aggregate `enqueue_all.active_job` notification fires.
- **`retry_on` vs `discard_on` ordering matters** — Active Job walks `rescue_from`-style handlers in the order declared; more specific exception classes should be registered before broader ones (e.g. don't `discard_on StandardError` above a specific `retry_on SomeError`).
- **GlobalID deserialization can fail** — if a record referenced by a `perform_later` argument is deleted before the job runs, you get `ActiveJob::DeserializationError`; commonly paired with `discard_on ActiveJob::DeserializationError`.
- **`set(priority:)` is adapter-dependent** — not all queue adapters (including the plain `:async` adapter) honor priority the same way; Solid Queue and Sidekiq Pro do.

## See also

- [21-action-mailer.md](21-action-mailer.md) — `deliver_later`, `MailDeliveryJob`, mailer-specific retry/discard hooks.
- [25-action-cable.md](25-action-cable.md) — broadcasting jobs and async delivery alongside Active Job.
- [26-active-support.md](26-active-support.md) — `ActiveSupport::Duration`, `ActiveSupport::CurrentAttributes`, notifications used by job instrumentation.
