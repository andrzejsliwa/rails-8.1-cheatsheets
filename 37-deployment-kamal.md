# Kamal 2 Deployment

**Rails 8.1** · Deploy any Dockerized Rails app to bare VMs/servers with zero-downtime, SSL, and rollbacks.
Docs: <https://kamal-deploy.org> · Guide: <https://guides.rubyonrails.org/getting_started.html#deploying-to-production>

Kamal 2 is the **default deploy stack** for apps created with `rails new` (alongside Thruster + the Solid trifecta). `rails new` generates `Dockerfile`, `.dockerignore`, `config/deploy.yml`, `.kamal/secrets`, and `bin/kamal`. Kamal uses SSH + Docker only — no agent installed on servers.

## Bootstrap

```bash
bundle exec kamal init          # generate deploy.yml + .kamal/secrets (already present in new Rails apps)
bin/kamal setup                 # first-time: install Docker, boot proxy/accessories, build, push, deploy
bin/kamal deploy                # subsequent deploys (build → push → rolling restart)
```

## `config/deploy.yml`

```yaml
service: myapp
image: your-user/myapp

servers:
  web:
    - 192.168.0.1
  # A non-web role that skips the proxy (e.g. dedicated job host):
  job:
    hosts:
      - 192.168.0.2
    cmd: bin/jobs

proxy:
  ssl: true                     # kamal-proxy auto-provisions Let's Encrypt certs
  host: app.example.com
  healthcheck:
    path: /up                   # Rails' built-in health endpoint
    interval: 3

registry:
  server: ghcr.io               # omit for Docker Hub
  username: your-user
  password:
    - KAMAL_REGISTRY_PASSWORD   # resolved from .kamal/secrets

builder:
  arch: amd64                   # match target servers; use [amd64, arm64] for multi-arch

env:
  clear:
    RAILS_LOG_LEVEL: info
  secret:
    - RAILS_MASTER_KEY

accessories:
  db:
    image: postgres:17
    host: 192.168.0.1
    port: "127.0.0.1:5432:5432"
    env:
      secret:
        - POSTGRES_PASSWORD
    directories:
      - data:/var/lib/postgresql/data

# Run commands inside the deployed image:
aliases:
  console: app exec --interactive --reuse "bin/rails console"
  shell:   app exec --interactive --reuse "bash"
  logs:    app logs -f
  dbc:     app exec --interactive --reuse "bin/rails dbconsole"
```

## Secrets — `.kamal/secrets`

Never commit real secrets. This file maps env var names to values pulled from your shell, a password manager, or Rails credentials. `rails credentials:fetch` (new in 8.1) lets Kamal read a value straight out of encrypted credentials without an external secret manager.

```bash
# .kamal/secrets
KAMAL_REGISTRY_PASSWORD=$KAMAL_REGISTRY_PASSWORD          # from ENV
RAILS_MASTER_KEY=$(cat config/master.key)                # from file
# 8.1: pull a value out of encrypted credentials
POSTGRES_PASSWORD=$(bin/rails credentials:fetch postgres_password)
# Or via a password-manager adapter (1Password, Bitwarden, LastPass, Doppler):
# SECRETS=$(kamal secrets fetch --adapter 1password --account myacct --from MyVault/myapp KAMAL_REGISTRY_PASSWORD RAILS_MASTER_KEY)
```

## Registry-free deploys (Kamal 2.8+, default in 8.1)

Basic single-/multi-server deploys no longer require Docker Hub or GHCR. Kamal can build the image and push it directly to the target servers (or a local registry accessory it manages), so a plain `config/deploy.yml` works with no `registry:` credentials for simple setups. External registries remain supported and recommended for larger fleets/CI. Verify the exact `registry:` shorthand for your version with `kamal config`.

## Key commands — CLI

| Command | Purpose |
|---|---|
| `kamal setup` | First run: bootstrap Docker, boot proxy + accessories, build, push, deploy |
| `kamal deploy` | Full deploy: build → push → rolling restart (health-checked) |
| `kamal redeploy` | Deploy **without** re-bootstrapping proxy/accessories or pruning (faster) |
| `kamal rollback [VERSION]` | Revert to a prior version (git SHA); `kamal app containers` lists them |
| `kamal app boot/stop/start/logs/exec/containers` | Manage the app container(s); `exec --interactive --reuse "bin/rails c"` |
| `kamal accessory boot/reboot/stop/logs/exec/remove [NAME|all]` | Manage db/redis/etc. accessories |
| `kamal proxy boot/reboot/status/logs` | Manage kamal-proxy (ports 80/443, TLS, health checks) |
| `kamal env push` | Push env vars to servers without a full deploy |
| `kamal secrets fetch/print/extract` | Resolve secrets from adapters |
| `kamal logs [-f] [-r role]` | Tail combined app logs |
| `kamal details` | Show running containers across all hosts |
| `kamal config` | Print merged config incl. resolved secrets |
| `kamal prune` | Remove old images/containers |
| `kamal lock acquire/release/status` | Deploy lock (auto-managed; release a stuck lock manually) |
| `kamal build push/create/details` | Image build ops |
| `kamal audit` | Recent deploy activity log |
| `kamal remove` | Tear everything down |

Useful flags: `-c/--config-file`, `-d/--destination` (multi-env, e.g. `-d staging` → `deploy.staging.yml`), `-h/--hosts`, `-r/--roles`, `--version`, `--reuse`, `-p/--primary`, `-v/--verbose`.

## Zero-downtime

kamal-proxy boots the new container, waits for `/up` to return 200, then atomically shifts traffic and drains the old one. Combine with **Active Job Continuations** (8.1) so long-running jobs resume from their last completed step across the 30s shutdown window Kamal enforces. Run migrations pre-deploy or via a hook (`.kamal/hooks/pre-deploy`).

> **Gotchas & 8.1 changes**
> - Kamal 2 replaced Traefik with **kamal-proxy**; TLS is per-host via `proxy.ssl/host`, no `labels`/`traefik` blocks.
> - Registry-free deploys arrived in **Kamal 2.8** and are the 8.1 default for simple apps — no Docker Hub account needed to start.
> - `rails credentials:fetch KEY` (8.1) prints a single credential to stdout for use inside `.kamal/secrets`.
> - `builder.arch` **must** match your servers; a Mac (arm64) building for amd64 servers needs `arch: amd64` (or QEMU/multi-arch), else containers won't boot.
> - Secrets in `.kamal/secrets` are shell-interpolated at deploy time — keep the file out of git (it's `.gitignore`d by default; only variable *names* are safe to commit).
> - Health check path is `/up`; if you change it, update both `proxy.healthcheck.path` and the Rails route.

**See also:** `38-thruster-and-runtime.md`, `39-solid-trifecta.md`, `40-performance.md`
