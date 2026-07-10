# Thruster, Puma & the Runtime

**Rails 8.1** · The in-container HTTP layer: Thruster proxy → Puma app server, plus the generated Dockerfile, env vars, and `/up` health check.
Docs: Thruster <https://github.com/basecamp/thruster> · Puma <https://github.com/puma/puma> · Guide <https://guides.rubyonrails.org/tuning_performance_for_deployment.html>

## Request path

```
Internet → kamal-proxy (80/443, TLS)  →  Thruster (thrust)  →  Puma (:3000)  →  Rails
                                          HTTP/2, caching,        workers ×
                                          gzip, X-Sendfile        threads
```

Thruster is added to `rails new` apps by default (the `thruster` gem) and wraps Puma via the `thrust` binary — no config file, all env-driven.

## Thruster

```dockerfile
# Generated Dockerfile CMD: Thruster boots and supervises Puma in one process
CMD ["./bin/thrust", "./bin/rails", "server"]
```

Features: HTTP/2 (+ optional h2c cleartext), automatic **Let's Encrypt TLS**, HTTP caching of public assets (64 MB default), **X-Sendfile** offload with compression, and gzip (with BREACH-mitigation jitter).

| Env var | Purpose | Default |
|---|---|---|
| `TARGET_PORT` | Puma's internal port Thruster proxies to | 3000 |
| `HTTP_PORT` / `HTTPS_PORT` | Ports Thruster listens on | 80 / 443 |
| `TLS_DOMAIN` | Domain(s) for Let's Encrypt; **unset ⇒ HTTP only** | (none) |
| `CACHE_SIZE` | HTTP asset cache size (bytes) | 64 MB |
| `MAX_REQUEST_BODY` | Max request body (bytes); 0 = unlimited | 0 |
| `X_SENDFILE_ENABLED` | Serve files via X-Sendfile | enabled |
| `GZIP_COMPRESSION_ENABLED` | Compress responses | enabled |
| `STORAGE_PATH` | Where TLS certs are cached | `./storage/thruster` |
| `HTTP_IDLE_TIMEOUT`, `HTTP_READ_TIMEOUT`, `HTTP_WRITE_TIMEOUT` | Connection timeouts | — |

All accept an optional `THRUSTER_` prefix (e.g. `THRUSTER_TARGET_PORT`). Under Kamal, kamal-proxy usually terminates TLS, so `TLS_DOMAIN` is left unset and Thruster runs h2c behind the proxy.

## Puma — `config/puma.rb`

```ruby
# Threads per worker (min, max). Default max = 3.
max_threads = ENV.fetch("RAILS_MAX_THREADS", 3)
threads ENV.fetch("PUMA_MIN_THREADS", max_threads), max_threads

# Worker processes: 0 in dev, one-per-core in prod.
if ENV["WEB_CONCURRENCY"]
  workers ENV.fetch("WEB_CONCURRENCY")   # "auto" = match CPU count
end

worker_timeout 3600 if ENV.fetch("RAILS_ENV", "development") == "development"
port ENV.fetch("PORT", 3000)
environment ENV.fetch("RAILS_ENV", "development")
plugin :tmp_restart

# Run Solid Queue inside Puma (small apps, no separate worker container):
plugin :solid_queue if ENV["SOLID_QUEUE_IN_PUMA"]

# Preload for copy-on-write memory savings across workers:
preload_app!
```

**Key runtime env vars**

| Var | Meaning |
|---|---|
| `RAILS_ENV` | `production` in containers |
| `SECRET_KEY_BASE` | Signing/encryption key; required in prod. Auto-derived from `RAILS_MASTER_KEY`/credentials when unset |
| `RAILS_MASTER_KEY` | Decrypts `config/credentials.yml.enc` (mounted as secret by Kamal) |
| `WEB_CONCURRENCY` | Puma worker count (`auto` = CPU count) |
| `RAILS_MAX_THREADS` | Threads per worker (also sizes the AR pool) |
| `RAILS_LOG_LEVEL`, `RAILS_LOG_TO_STDOUT` | Logging |
| `PORT` | Puma port (Thruster's `TARGET_PORT`) |

## Health check — `/up`

Rails mounts `Rails::HealthController#show` at `/up` (in `config/routes.rb`: `get "up" => "rails/health#show"`). Returns **200** (green page) if the app boots without exceptions, **500** otherwise. Used by kamal-proxy, Docker `HEALTHCHECK`, and load balancers. It does **not** check the DB by default — extend the controller if you need deeper checks.

## The generated Dockerfile (essentials)

```dockerfile
ARG RUBY_VERSION=3.3.x
FROM docker.io/library/ruby:$RUBY_VERSION-slim AS base
WORKDIR /rails
ENV RAILS_ENV="production" BUNDLE_DEPLOYMENT="1" BUNDLE_WITHOUT="development"

# --- build stage: gems + assets ---
FROM base AS build
RUN bundle install && bundle exec bootsnap precompile --gemfile
RUN SECRET_KEY_BASE_DUMMY=1 ./bin/rails assets:precompile   # dummy key for build

# --- final stage ---
FROM base
COPY --from=build /usr/local/bundle /usr/local/bundle
COPY --from=build /rails /rails
RUN groupadd rails && useradd rails -g rails && chown -R rails:rails db log storage tmp
USER rails:rails
ENTRYPOINT ["/rails/bin/docker-entrypoint"]   # runs db:prepare when applicable
EXPOSE 80
CMD ["./bin/thrust", "./bin/rails", "server"]
```

The base image installs **jemalloc** and sets it via `LD_PRELOAD` to reduce memory fragmentation with multithreaded Puma. `bin/docker-entrypoint` runs `./bin/rails db:prepare` on boot for the web role.

> **Gotchas & 8.1 changes**
> - Thruster + Solid trifecta + Kamal 2 are the default `rails new` stack — Redis is no longer required for cache/queue/cable.
> - `SECRET_KEY_BASE_DUMMY=1` lets `assets:precompile` run at build time without the real key; the real `SECRET_KEY_BASE` is derived from `RAILS_MASTER_KEY` at runtime.
> - Multithreaded Puma needs a thread-safe app; jemalloc (or `MALLOC_ARENA_MAX=2` fallback) is important — see `40-performance.md`.
> - `/up` returns 200 on a booted app even if the DB is down — add explicit checks if your LB should depmark unhealthy on DB loss.
> - Don't double-terminate TLS: pick **either** kamal-proxy **or** Thruster (`TLS_DOMAIN`), not both.

**See also:** `37-deployment-kamal.md`, `39-solid-trifecta.md`, `40-performance.md`
