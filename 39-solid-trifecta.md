# The Solid Trifecta — Queue, Cache & Cable

**Rails 8.1** · DB-backed Active Job, cache store, and Action Cable adapter that replace Redis by default.
Docs: Queue <https://github.com/rails/solid_queue> · Cache <https://github.com/rails/solid_cache> · Cable <https://github.com/rails/solid_cable>

All three ship in `rails new` apps (production) and persist to SQL (SQLite/PostgreSQL/MySQL). By default they live in **separate databases** configured under a multi-database `config/database.yml`.

```yaml
# config/database.yml (production, SQLite example)
production:
  primary:
    <<: *default
    database: storage/production.sqlite3
  cache:
    <<: *default
    database: storage/production_cache.sqlite3
    migrations_paths: db/cache_migrate
  queue:
    <<: *default
    database: storage/production_queue.sqlite3
    migrations_paths: db/queue_migrate
  cable:
    <<: *default
    database: storage/production_cable.sqlite3
    migrations_paths: db/cable_migrate
```

## Solid Queue (Active Job backend)

```bash
bin/rails solid_queue:install   # sets queue adapter, writes config/queue.yml + bin/jobs, generates migrations
bin/rails db:prepare
bin/jobs                        # run the supervisor (worker container CMD in prod)
```

```ruby
# config/environments/production.rb
config.active_job.queue_adapter = :solid_queue
config.solid_queue.connects_to = { database: { writing: :queue } }
```

```yaml
# config/queue.yml
production:
  dispatchers:
    - polling_interval: 1
      batch_size: 500
  workers:
    - queues: "*"
      threads: 3
      processes: 1
      polling_interval: 0.1
```

**Architecture:** *Supervisor* forks *workers* (run jobs from `solid_queue_ready_executions`), *dispatchers* (move scheduled → ready, enforce concurrency), and a *scheduler* (recurring tasks). Heartbeats detect dead processes.

**Concurrency controls:**
```ruby
class DeliverJob < ApplicationJob
  limits_concurrency to: 2, key: ->(contact) { contact.account }, duration: 5.minutes
end
```

**Recurring (cron) tasks — `config/recurring.yml`:**
```yaml
production:
  cleanup:
    class: CleanupJob
    args: [42]
    schedule: "every day at 9am"
```

**Run inside Puma** (single small container) instead of a separate `bin/jobs` process:
```ruby
plugin :solid_queue if ENV["SOLID_QUEUE_IN_PUMA"]   # config/puma.rb
```

## Solid Cache (Active Support cache store)

```bash
bin/rails solid_cache:install
```
```ruby
config.cache_store = :solid_cache_store   # production.rb
config.solid_cache.connects_to = { database: { writing: :cache } }
```
```yaml
# config/cache.yml
default: &default
  store_options: &store_options
    max_age: <%= 60.days.to_i %>
    namespace: <%= Rails.env %>
production:
  database: cache
  store_options:
    <<: *store_options
    max_size: <%= 256.gigabytes %>
    # max_entries: 1_000_000        # alternative cap to max_size
    # expiry_method: :thread        # or :job
```

Disk-backed ⇒ caches **far larger** than RAM-only Redis/Memcached; SSD latency is negligible for most reads. A least-recently-written trimming task runs on writes to enforce `max_age`/`max_size`/`max_entries`. Optional encryption via `config.solid_cache.encrypt = true` (needs Active Record Encryption). Shard across DBs with `databases: [cache_shard1, cache_shard2]` (Maglev hashing).

## Solid Cable (Action Cable adapter)

```bash
bin/rails solid_cable:install    # writes config/cable.yml + db/cable_schema.rb
```
```yaml
# config/cable.yml
production:
  adapter: solid_cable
  connects_to:
    database:
      writing: cable
  polling_interval: 0.1.seconds
  message_retention: 1.day
  autotrim: true
```

Keeps pub/sub messages in a table and polls for new rows. Comparable to Redis at default polling; drop `polling_interval` toward `0.01.seconds` for Redis-like latency at the cost of DB load. `autotrim` deletes messages older than `message_retention`.

## Replacing Redis

| Concern | Old (Redis) | Rails 8.1 default |
|---|---|---|
| Background jobs | Sidekiq/Resque + Redis | **Solid Queue** (DB) |
| Cache store | `:redis_cache_store` | **Solid Cache** (DB) |
| Action Cable | `adapter: redis` | **Solid Cable** (DB) |

Removing Redis removes an operational dependency; the trade-off is added load on your SQL database — isolate it in a separate DB (as generated) and size the connection pool accordingly (`RAILS_MAX_THREADS`, see `40-performance.md`).

> **Gotchas & 8.1 changes**
> - Each solid component uses its **own database** with a dedicated `migrations_paths`; run `bin/rails db:prepare` (not just `db:migrate`) so all are created/migrated.
> - `connects_to` in `config/environments/*.rb` must reference names defined in `database.yml`, or you'll get "database not configured".
> - Worker processes need `bin/jobs` running — in Kamal add a `job` role with `cmd: bin/jobs`, or set `SOLID_QUEUE_IN_PUMA=true` for tiny apps.
> - SQLite works for all three, but for higher write throughput on queue/cable prefer PostgreSQL/MySQL.
> - Solid Cache trimming is write-triggered — a mostly-read workload may not trim promptly; use `expiry_method: :job` to offload cleanup.

**See also:** `37-deployment-kamal.md`, `40-performance.md`, `38-thruster-and-runtime.md`
