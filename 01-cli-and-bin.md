# Rails CLI & `bin/` Scripts
Rails 8.1
Scope: `rails new`, the `bin/rails` command surface, and the generated `bin/` helper scripts.
Guide: https://guides.rubyonrails.org/command_line.html

## `rails new` — create an app
```bash
rails new myapp                       # SQLite (8.1 default), Propshaft, importmap, Hotwire, Solid*
rails new myapp --database=postgresql # -d for short; sqlite3|mysql|trilogy|postgresql|oracle|sqlserver
rails new api        --api            # API-only: no views/assets/middleware for browsers
rails new myapp --css=tailwind        # tailwind|bootstrap|bulma|postcss|sass (adds cssbundling/tailwindcss)
rails new myapp --javascript=esbuild  # importmap (default) | esbuild | webpack | rollup | bun
rails new myapp --minimal             # strip most optional frameworks/boilerplate
rails new myapp --skip-solid          # skip Solid Queue/Cache/Cable setup
rails new . --name=myapp              # generate into the current directory
```

Common `--skip-*` flags (opt out of components):
```bash
--skip-git --skip-docker --skip-keeps
--skip-action-mailer --skip-action-mailbox --skip-action-text
--skip-active-record --skip-active-job --skip-active-storage
--skip-action-cable --skip-asset-pipeline --skip-javascript --skip-hotwire
--skip-jbuilder --skip-test --skip-system-test --skip-bootsnap
--skip-dev-gems --skip-brakeman --skip-rubocop --skip-ci --skip-kamal --skip-thruster
```
`rails new --help` lists every flag with current defaults.

## `bin/rails` vs `bin/rake`
- `bin/rails` is the single entry point. It dispatches to Rails **commands** *and* transparently runs **Rake tasks** (`bin/rails db:migrate` works).
- `bin/rake` still exists for pure Rake tasks but `bin/rails` is preferred everywhere.
- List them: `bin/rails --help` (commands) and `bin/rails --tasks` / `bin/rake -T` (tasks).

## `bin/` helper scripts (generated per app)
```bash
bin/setup      # bundle install, prepare DB, clear logs/tmp — idempotent first-run/onboarding
bin/dev        # boot dev processes via Procfile.dev (Foreman-style: web + JS/CSS watchers)
bin/rails      # main CLI
bin/ci         # 8.1: run the local CI pipeline defined in config/ci.rb (see 03-project-structure-and-config.md)
bin/rubocop    # lint
bin/brakeman   # security scan
bin/kamal      # deploy (Kamal 2)
bin/thrust     # wrap the server with Thruster (HTTP/2, asset caching, X-Sendfile)
```

## Server, console, runner, dbconsole
```bash
bin/rails server            # alias: s   ; -p PORT  -b IP  -e ENV  -d (daemon)
bin/rails console           # alias: c   ; --sandbox rolls back all DB writes on exit; -e ENV
bin/rails runner "Model.do" # alias: r   ; also: runner path/to/script.rb ; --skip-executor
bin/rails dbconsole         # alias: db  ; --database=NAME opens the native DB REPL
```
In the console: `app` exposes route helpers + request methods, `helper` exposes view helpers, `reload!` reloads code.

## Inspection & housekeeping
```bash
bin/rails about        # Rails/Ruby/RubyGems versions, DB adapter, schema version, env
bin/rails notes        # scan for TODO/FIXME/OPTIMIZE; -a CUSTOM to add annotations
bin/rails routes       # -c CONTROLLER, -g PATTERN (grep), -E (expanded), -u (unused)
bin/rails middleware   # print the Rack middleware stack in order
bin/rails stats        # LOC / classes / methods per component
bin/rails initializers # list initializers in run order
bin/rails secret       # generate a cryptographically secure random secret
```

## Database & tmp one-liners
```bash
bin/rails db:create db:migrate db:seed
bin/rails db:setup            # create + load schema + seed
bin/rails db:reset            # drop + setup
bin/rails db:prepare          # create if needed, then migrate (safe for deploys)
bin/rails db:rollback STEP=2
bin/rails db:migrate:status
bin/rails db:seed:replant     # truncate then reseed
bin/rails tmp:clear           # clear cache + sockets + screenshots
bin/rails tmp:cache:clear
bin/rails assets:precompile   # Propshaft; assets:clobber to wipe
bin/rails test  test/models/user_test.rb:27   # alias t; :line, :a-b range, -n /pattern/
```

## Common commands / methods
| Command | Alias | Purpose |
|---|---|---|
| `rails new` | — | scaffold a new app |
| `rails server` | `s` | boot Puma |
| `rails console` | `c` | interactive REPL (`--sandbox`) |
| `rails runner` | `r` | run code in app context |
| `rails dbconsole` | `db` | native DB shell |
| `rails generate` | `g` | run a generator (see 02-generators.md) |
| `rails destroy` | `d` | reverse a generator |
| `rails test` | `t` | run Minitest suite |
| `bin/dev` | — | run all dev processes |
| `bin/setup` | — | first-run project setup |
| `bin/ci` | — | run local CI (8.1) |

## Key API — classes & methods
- **`Rails::Command::Base`** — base class for all `bin/rails` commands. https://api.rubyonrails.org/classes/Rails/Command/Base.html
- **`Rails::Generators`** — `.invoke`, `.help`; registry of generators. https://api.rubyonrails.org/classes/Rails/Generators.html
- **`Rails::Application`** — `#config`, `#credentials`, `#secret_key_base`, `#runner`. https://api.rubyonrails.org/classes/Rails/Application.html
- **`Rails::Console`** — `app`, `helper`, `--sandbox`. https://api.rubyonrails.org/classes/Rails/Console.html

## Gotchas & 8.1 changes
- New apps default to **SQLite + Propshaft + importmaps + Hotwire + Solid Queue/Cache/Cable + Kamal 2/Thruster**; `--minimal` and the many `--skip-*` flags trim this.
- **`bin/ci`** and **`config/ci.rb`** are new in 8.1 — a first-class local CI runner (lint/security/tests) that can gate PRs.
- `rails credentials:fetch KEY` is new in 8.1 (Kamal-friendly, prints one value) — see 04-credentials-and-secrets.md.
- Prefer `bin/rails` over `bin/rake`; use `bin/*` wrappers (they set up Bootsnap/Bundler) rather than bare `rails`.
- `--api` implies a minimal middleware stack and no view/asset generators.

## See also
02-generators.md · 03-project-structure-and-config.md · 04-credentials-and-secrets.md
