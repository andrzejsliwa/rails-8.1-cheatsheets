# Performance & Deployment Tuning

**Rails 8.1** · Sizing Puma, YJIT, DB pools, memory, caching, and how to benchmark it.
Guide: <https://guides.rubyonrails.org/tuning_performance_for_deployment.html>

## The three levers (they trade off)

Optimizing one property usually costs another:

| Lever | ↑ helps | ↑ hurts |
|---|---|---|
| **Threads** per worker | throughput | latency (GIL contention) |
| **Workers** (processes) | parallelism across cores | memory |
| **YJIT** | CPU throughput/latency | memory |

Measure **throughput** (req/s) and **latency percentiles** (P50/P90/P99) — never rely on the average.

## Puma sizing

```ruby
# config/puma.rb
threads ENV.fetch("RAILS_MAX_THREADS", 3), ENV.fetch("RAILS_MAX_THREADS", 3)
workers ENV.fetch("WEB_CONCURRENCY") { 0 }
preload_app!
```

- **Threads:** default **3**; the GIL means only one thread runs Ruby at a time, so most well-optimized apps see no gain beyond ~3. More threads help only if requests spend time in I/O.
- **Workers:** `WEB_CONCURRENCY=auto` matches CPU count (unreliable on shared/cloud hosts — set explicitly there). Rule of thumb: **one worker per core** when multithreaded; you can exceed that for single-threaded apps.
- **Fewer, bigger servers win on memory:** 2 servers × 32 processes uses less memory *per core* than many small servers, thanks to copy-on-write (`preload_app!`).

## YJIT

- **On by default** in Rails 7.2+ when running Ruby 3.3+. Faster execution, more memory.
- Memory-constrained? Cap it with `--yjit-exec-mem-size` (e.g. `RUBYOPT="--yjit-exec-mem-size=64"`) before disabling YJIT entirely.

## Memory

- Use **jemalloc** to fight fragmentation under multithreaded Puma — the default Rails Dockerfile preloads it (`LD_PRELOAD`).
- No jemalloc? Set `MALLOC_ARENA_MAX=2` (glibc). Reduces fragmentation but may slow Ruby slightly.
- `preload_app!` enables copy-on-write sharing across forked workers.

## Database pool

Size the Active Record pool to at least the number of threads that can run in one process. The default `config/database.yml` ties it to threads:

```yaml
default: &default
  pool: <%= ENV.fetch("RAILS_MAX_THREADS", 3) %>
```

If a worker also runs Solid Queue / background threads, bump the pool above `RAILS_MAX_THREADS`. Watch for `ActiveRecord::ConnectionTimeoutError` (pool too small) and DB `max_connections` = `workers × pool × servers`.

## Query optimization

```ruby
User.includes(:posts).where(active: true)      # eager load — kills N+1
Order.find_each(batch_size: 1000) { |o| ... }  # batched; constant memory for big tables
Order.in_batches.update_all(status: "done")    # bulk update, no model instantiation
User.where(active: true).select(:id, :email)   # fetch only needed columns
User.count / User.exists?                        # don't load records to count/check
```

- `find_each` / `in_batches` avoid loading the whole table into memory.
- Add indexes for `where`/`order`/join columns; check `EXPLAIN`.
- Use `strict_loading` to surface accidental lazy loads: `config.active_record.strict_loading_by_default = true`.
- Consider `load_async` for parallel independent queries within a request.

## Caching layers

1. **Fragment / Russian-doll caching** in views (`cache @item`).
2. **Low-level** `Rails.cache.fetch(key, expires_in:) { ... }` — backed by **Solid Cache** (see `39-solid-trifecta.md`).
3. **HTTP caching** — Thruster caches public assets; use `fresh_when`/`stale?` + ETags for conditional GETs.
4. **SQL cache** (per-request) and `counter_cache` for association counts.

## Benchmarking & load testing

- **Micro:** `benchmark-ips`, `Benchmark.measure`, and `ActiveSupport::Benchmarkable`.
- **App-level:** run on **production-equivalent hardware**, send warmup requests before measuring, and sweep thread/worker counts to find the throughput/latency knee.
- **Load tools:** `wrk`, `k6`, `hey`, `oha` (prefer a real tool over ad-hoc scripts). Report P50/P90/P99.
- **Production A/B:** compare configs across server groups using an APM.
- **In-app profiling:** `rack-mini-profiler`, `stackprof`, `memory_profiler`, `derailed_benchmarks`; structured events via `Rails.event` (8.1) for machine-readable metrics.

> **Gotchas & 8.1 changes**
> - **Active Job Continuations** (8.1) let long jobs checkpoint and resume — critical under Kamal's ~30s shutdown so deploys don't restart big jobs from scratch.
> - **YJIT is already on** (Ruby 3.3+); don't re-enable it manually, tune `--yjit-exec-mem-size` if RAM-bound.
> - `WEB_CONCURRENCY=auto` misreads CPU count on shared cloud hosts / containers with CPU limits — set an explicit number.
> - More threads ≠ more speed under the GIL; adding threads to a CPU-bound app raises tail latency.
> - Solid Cache/Queue/Cable add DB load — size pools and consider dedicated databases (already the default multi-DB layout).

**See also:** `38-thruster-and-runtime.md`, `39-solid-trifecta.md`, `37-deployment-kamal.md`
