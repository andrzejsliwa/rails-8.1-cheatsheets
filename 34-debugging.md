# Debugging Rails Applications

**Rails 8.1** — The `debug` gem, `Rails.logger` & tagged logging, `binding.irb`, web-console, and diagnostic commands (`routes`, `middleware`, `runner`, `about`, `notes`, `db:*`).
Official guide: <https://guides.rubyonrails.org/debugging_rails_applications.html> · CLI: <https://guides.rubyonrails.org/command_line.html>

---

## The `debug` gem (default debugger)

Ships in the default `Gemfile` (`group :development, :test`). Drop a breakpoint by adding **`debugger`**, **`binding.break`**, or **`binding.b`** to your code; execution halts and opens an `(rdbg)` prompt in the terminal running the server/console.

```ruby
class PostsController < ApplicationController
  def index
    @posts = Post.all
    debugger            # or: binding.break / binding.b
  end
end
```

```ruby
# Script the session inline via options:
debugger(do: "info")               # run a command then continue
debugger(pre: "catch StandardError") # run before stopping
debugger(if: params[:debug])       # conditional breakpoint
```

At the prompt, typing a bare expression evaluates it. Use `p`/`pp` when a name collides with a debugger command (e.g. `p headers`, `pp @posts`).

### Command table

| Command | Alias | Purpose |
|---|---|---|
| `continue` | `c` | Resume program execution |
| `next` | `n` | Step over — next line, no method descent |
| `step` | `s` | Step into method calls |
| `finish` | `fin` | Run until the current frame returns |
| `up` | | Move up one stack frame (toward caller) |
| `down` | | Move down one stack frame |
| `frame N` | `f N` | Jump to stack frame number `N` |
| `backtrace` | `bt` | Print the call stack (`bt 10`, `bt /pattern/`) |
| `info` | `i` | Local + instance variables in current frame |
| `outline` | `o`, `ls` | Methods/constants/vars available in scope |
| `list` | `l` | Show source around current line |
| `whereami` | | Reprint current file/line context |
| `edit` | | Open current file in `$EDITOR` |
| `break` | `b` | Set / list breakpoints (see below) |
| `delete` | `del` | Remove a breakpoint |
| `catch` | | Break when an exception is raised |
| `watch` | | Break when an instance variable changes |
| `quit` | `q` | Exit debugger and terminate the app |

### Breakpoints, catch, watch

```ruby
(rdbg) break                     # list all breakpoints
(rdbg) break 28                  # line 28 of current file
(rdbg) break app/models/post.rb:15
(rdbg) break Post#save           # instance method
(rdbg) break Post.find           # singleton method
(rdbg) break @post.save          # method on an expression's result

# Breakpoint options (all combinable):
(rdbg) break Post#save if: params[:debug]   # conditional
(rdbg) break Post#save pre: info             # run cmd before stopping
(rdbg) break Post#save do: bt                # run cmd, then continue

(rdbg) catch ActiveRecord::RecordInvalid     # break on raised exception
(rdbg) watch @_response_body                 # break when ivar mutates
```

### Legacy: `byebug`

Pre-`debug` debugger. Add `gem "byebug"`, drop `byebug` in code. Commands overlap (`next`, `step`, `continue`, `backtrace`, `break`, `finish`). Superseded by `debug` since Rails 7; prefer `debug` for new apps.

---

## `binding.irb` — plain REPL

No gem required (part of Ruby/IRB). Halts and opens a full IRB session with local binding — good for quick inspection without the debugger's stepping machinery.

```ruby
def create
  @post = Post.new(post_params)
  binding.irb   # opens IRB here; `exit` to resume
end
```

---

## Rails.logger & logging

```ruby
Rails.logger.debug "Attrs: #{@person.attributes.inspect}"
Rails.logger.info  "Processing request…"
Rails.logger.warn  "Deprecated path used"
Rails.logger.error "Something failed"
Rails.logger.fatal "Unrecoverable — terminating!"

logger.debug { "Expensive: #{huge.inspect}" }  # block: evaluated only if level enabled
```

Logs go to `log/#{Rails.env}.log`. Within controllers/models `logger` is available directly.

### Levels (severity 0→5)

| Level | Int | Notes |
|---|---|---|
| `:debug` | 0 | Default in **development** & **test** |
| `:info`  | 1 | Default in **production** |
| `:warn`  | 2 | |
| `:error` | 3 | |
| `:fatal` | 4 | |
| `:unknown` | 5 | Always logged |

Only messages at or above the configured level are written.

```ruby
# config/environments/production.rb
config.log_level = :warn          # sets Rails.logger.level
Rails.logger.level                # inspect at runtime
Rails.logger.level = :debug       # override on the fly (console)
```

### Tagged logging

```ruby
config.log_tags = [:request_id]                       # tag every line with request id
config.log_tags = [:request_id, ->(req){ req.host }]  # symbols call request.<sym>; procs get request

# Manual, scoped tags:
logger.tagged("BCX") { logger.info "Stuff" }          # => [BCX] Stuff
logger.tagged("BCX", "Jason") { logger.info "Stuff" } # => [BCX] [Jason] Stuff

# Build a tagged logger explicitly:
logger = ActiveSupport::TaggedLogging.new(Logger.new(STDOUT))
```

### Verbose logs (dev aids)

```ruby
# Verbose query logs — show the app line that triggered each SQL query (default on in dev):
config.active_record.verbose_query_logs = true
#   Article Load (0.2ms) SELECT … ↳ app/models/article.rb:5

config.active_job.verbose_enqueue_logs = true         # source line for each enqueued job (dev default)
config.action_dispatch.verbose_redirect_logs = true   # source line for redirects (dev default in 8.1 new apps)

# SQLCommenter — annotate SQL with runtime context:
config.active_record.query_log_tags_enabled = true
#   SELECT … /*application='Blog',controller='articles',action='index'*/
```

### View debugging helpers

```erb
<%= debug @article %>                <!-- YAML dump in a <pre> -->
<%= simple_format @article.to_yaml %>
<%= [1,2,3].inspect %>
```

---

## web-console gem

In the default dev Gemfile. Renders an interactive IRB console **in the browser** — automatically on the error page for unhandled exceptions, or on demand.

```erb
<% console %>              <!-- in any view: interactive console beside the page -->
```

```ruby
def new
  console                  # in a controller: console appears on the rendered view
  @post = Post.new
end
```

```ruby
# config/environments/development.rb
config.web_console.allowed_ips = ["127.0.0.1/8", "::1"]  # who may open the console
config.web_console.whiny_requests = true                  # log why a console was suppressed
```

Inside the console: `instance_variables`, `local_variables`, arbitrary Ruby. **Never enable in production** — it executes remote Ruby.

---

## Diagnostic commands

```bash
bin/rails about        # Ruby/RubyGems/Rails versions, DB adapter, schema version, env, middleware count
bin/rails middleware   # full Rack middleware stack, in execution order

bin/rails runner "puts User.count"        # run code in app context (non-interactive)
bin/rails runner path/to/script.rb        # run a Ruby file
bin/rails runner -e test "..."            # pick environment
bin/rails runner --skip-executor "..."    # opt out of the Rails Executor wrapping

bin/rails notes                            # scan app/config/db/lib/test for FIXME/OPTIMIZE/TODO
bin/rails notes -a TESTME,DEPRECATEME      # custom annotation tags (case-sensitive)
```

### Routes

```bash
bin/rails routes                       # all routes
bin/rails routes -g comment            # -g/--grep: filter by pattern (verb/path/name)
bin/rails routes -c Posts              # -c/--controller: routes for a controller
bin/rails routes -c Admin::PostsController
bin/rails routes -E                    # -E/--expanded: vertical, detailed layout
bin/rails routes -u                    # -u/--unused: routes with no matching action
```

### Database commands

```bash
bin/rails db:migrate                   # run pending migrations (VERSION=x to target)
bin/rails db:migrate:status            # list migrations up/down
bin/rails db:rollback                  # revert last migration (STEP=n for more)
bin/rails db:version                   # current schema version
bin/rails db:seed                      # load db/seeds.rb
bin/rails db:schema:dump               # write db/schema.rb (or structure.sql)
bin/rails db:setup                     # create DBs, load schema, seed
bin/rails db:prepare                   # setup if absent, else migrate (idempotent)
bin/rails db:reset                     # drop + recreate from schema, then seed
```

---

## Finding where a method is defined

```ruby
method(:save).source_location          # => ["/path/active_record/persistence.rb", 55]
User.instance_method(:name).source_location
User.new.method(:full_name).source_location   # nil for C methods / dynamically-defined

# In the debugger / console:
(rdbg) outline                         # what's callable in scope
```

`Method#source_location` returns `[file, line]` (or `nil` when defined in C or eval'd without a location).

---

## Key API — classes & methods

- **`Rails.logger`** → an `ActiveSupport::BroadcastLogger` (dev broadcasts STDOUT + file).
  <https://api.rubyonrails.org/classes/Rails.html#method-c-logger>
- **`ActiveSupport::Logger.new(io, level:)`** — Rails' `Logger` subclass.
  <https://api.rubyonrails.org/classes/ActiveSupport/Logger.html>
- **`ActiveSupport::TaggedLogging.new(logger)`**, **`#tagged(*tags) { … }`**, **`#push_tags(*)` / `#pop_tags(n)` / `#clear_tags!`**
  <https://api.rubyonrails.org/classes/ActiveSupport/TaggedLogging.html#method-i-tagged>
- **`ActiveSupport::BroadcastLogger.new(*loggers)`**, **`#broadcast_to(*loggers)`**, **`#stop_broadcasting_to(logger)`**
  <https://api.rubyonrails.org/classes/ActiveSupport/BroadcastLogger.html>
- **`config.log_level`**, **`config.log_tags`** — app config.
  <https://guides.rubyonrails.org/configuring.html#config-log-level>
- **`Method#source_location`** (Ruby core) — `[path, lineno]` or `nil`.
  <https://docs.ruby-lang.org/en/master/Method.html#method-i-source_location>
- **`Object#debugger`** / **`Binding#break`** (debug gem) — enter a session.
  <https://github.com/ruby/debug>

---

## Gotchas & 8.1 changes

- **`Rails.event` (new in 8.1)** — structured event reporting, distinct from `Rails.logger`. Emit with `Rails.event.notify("user.signup", user_id: 123)`, scope with `Rails.event.tagged("graphql")`, attach metadata via `Rails.event.set_context(request_id: "abc")`; register a subscriber implementing `#emit`. Prefer it over ad-hoc `logger.info` for machine-readable events. See `35-instrumentation-and-errors.md`.
- **Verbose redirect logs default on** — new 8.1 apps get `config.action_dispatch.verbose_redirect_logs = true`; existing apps must add it to `config/environments/development.rb`.
- **`Rails.logger` is a `BroadcastLogger`** (since 7.1), not a bare `Logger`. Wrapping it again or reassigning `config.logger` interacts with the broadcast; use `broadcast_to` / `stop_broadcasting_to` to add/remove sinks rather than replacing.
- **`logger.silence` is deprecated/removed** for level control on broadcast loggers — set `Rails.logger.level` instead; use blocks (`logger.debug { … }`) to avoid building strings that won't be logged.
- **`byebug` is legacy** — the default is the `debug` gem; new apps do not bundle byebug.
- **web-console evaluates remote Ruby** — never enable in production; guard with `config.web_console.allowed_ips`.
- **`Method#source_location` returns `nil`** for C-defined or dynamically-defined-without-location methods — don't assume an array.
- **`config.log_tags` symbol entries call `request.<symbol>`**; procs receive the request object. A bad symbol raises at request time.

---

## See also

- `35-instrumentation-and-errors.md` — `Rails.event`, ActiveSupport::Notifications, error reporting
- `30-testing.md` — debugging tests, `bin/rails test`
- `31-console-and-runner.md` — `bin/rails console`, sandbox, `runner`
- `10-active-record-migrations.md` — `db:migrate`, `db:rollback`, schema
- `05-routing.md` — routes DSL behind `bin/rails routes`
- `40-configuration.md` — `config.log_level`, `config.log_tags`, environment config
