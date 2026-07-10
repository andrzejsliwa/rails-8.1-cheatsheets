# Rack, Generators & Threading

**Rails 8.1** — Three low-level extension surfaces: the Rack middleware stack, custom generators/templates, and the code-execution/threading contract (Executor, Reloader, CurrentAttributes).
Guides: [Rails on Rack](https://guides.rubyonrails.org/rails_on_rack.html) · [Creating & Customizing Generators/Templates](https://guides.rubyonrails.org/generators.html) · [Threading & Code Execution](https://guides.rubyonrails.org/threading_and_code_execution.html)

---

## 1 · Rails on Rack

`Rails.application` **is** the Rack app object (`call(env) -> [status, headers, body]`). `bin/rails server` boots a `Rails::Server` (subclass of `Rack::Server`) that serves it. `config.ru` just does `run Rails.application`.

### Inspect the stack

```bash
bin/rails middleware          # lists the whole stack in execution order, ending in `run <App>.routes`
```

### Default stack (top = outermost, runs first) — Rails 8.1

```
ActionDispatch::HostAuthorization        # DNS-rebinding / Host header allow-list
Rack::Sendfile                           # X-Sendfile / X-Accel-Redirect
ActionDispatch::Static                   # serve public/ (when config.public_file_server.enabled)
ActionDispatch::Executor                 # wraps request in the app Executor (reload/AR pool)
ActionDispatch::ServerTiming             # Server-Timing header
ActiveSupport::Cache::Strategy::LocalCache::Middleware
Rack::Runtime                            # X-Runtime header
Rack::MethodOverride                     # _method => PUT/PATCH/DELETE
ActionDispatch::RequestId                # X-Request-Id / request.request_id
ActionDispatch::RemoteIp                 # request.remote_ip, spoof detection
Rails::Rack::Logger                      # request logging + tagged logging
ActionDispatch::ShowExceptions           # rescue -> public error pages
ActionDispatch::DebugExceptions          # dev error page (+ WebConsole in dev)
ActionDispatch::ActionableExceptions     # in-browser fix actions (e.g. run migrations)
ActionDispatch::Reloader                 # class reload prep/cleanup callbacks
ActionDispatch::Callbacks                # to_prepare / after-dispatch callbacks
ActiveRecord::Migration::CheckPending    # 500 if migrations pending (dev)
ActionDispatch::Cookies
ActionDispatch::Session::CookieStore
ActionDispatch::Flash
ActionDispatch::ContentSecurityPolicy::Middleware
Rack::Head                               # HEAD -> GET with empty body
Rack::ConditionalGet                     # 304 support
Rack::ETag                               # auto ETag for string bodies
Rack::TempfileReaper                     # clean up multipart tempfiles
run <YourApp>.routes                     # the router (endpoint)
```

### Editing the stack — `config.middleware`

```ruby
# config/application.rb (or config/environments/*.rb)
config.middleware.use            Rack::Deflater                        # append to bottom
config.middleware.insert_before  ActionDispatch::Static, Rack::Cors    # place above target
config.middleware.insert_after   Rack::Runtime, MyMiddleware, "arg"    # place below target
config.middleware.swap           ActionDispatch::ShowExceptions, MyErrorHandler
config.middleware.move_before    ActionDispatch::Flash, MyMiddleware
config.middleware.move_after     ActionDispatch::Executor, MyMiddleware
config.middleware.delete         Rack::Runtime                         # silent if absent
config.middleware.delete!        Rack::Runtime                         # raises if absent
```

`use`/`insert_*` accept `(klass, *args, &block)` — the args are passed to the middleware's `initialize`.

### Writing a custom middleware

```ruby
# lib/middleware/request_timer.rb
class RequestTimer
  def initialize(app, threshold_ms = 500)   # app = next middleware/endpoint
    @app, @threshold = app, threshold_ms
  end

  def call(env)
    start = Process.clock_gettime(Process::CLOCK_MONOTONIC)
    status, headers, body = @app.call(env)                # pass down the chain
    ms = (Process.clock_gettime(Process::CLOCK_MONOTONIC) - start) * 1000
    headers["X-Elapsed-Ms"] = ms.round.to_s               # decorate response
    Rails.logger.warn("SLOW #{env['PATH_INFO']} #{ms}ms") if ms > @threshold
    [status, headers, body]
  end
end
```
```ruby
config.middleware.use RequestTimer, 250
```

> Middleware is instantiated **once at boot** and is not reloaded on code changes — restart to pick up edits. Wrap any middleware running app code in the Executor (below) if it sits *outside* `ActionDispatch::Executor`.

---

## 2 · Custom Generators & Templates

```bash
bin/rails generate generator my_helper        # scaffolds lib/generators/my_helper/
```

Layout: `lib/generators/my_helper/my_helper_generator.rb` + `templates/` + `USAGE`.

### Base classes

```ruby
require "rails/generators"

class InitializerGenerator < Rails::Generators::NamedBase   # requires NAME arg -> `file_name`, `class_name`
  source_root File.expand_path("templates", __dir__)         # where template/copy_file look
  desc "Generates a config initializer named NAME"

  class_option :scope, type: :string, default: "app",
                       desc: "config scope", aliases: "-s"
  argument :provider, type: :string, default: "smtp"          # extra positional arg

  def create_initializer_file
    template "initializer.rb.tt", "config/initializers/#{file_name}.rb"
  end
end
```

- `Rails::Generators::Base` — no required argument.
- `Rails::Generators::NamedBase` — first CLI arg becomes `name`; provides `file_name`, `class_name`, `human_name`, `plural_name`, `table_name`, `class_path`, `namespaced?`.

### File-manipulation actions (Thor + Rails)

| Method | Signature / effect |
|--------|--------------------|
| `create_file` | `create_file(path, content=nil, opts={}, &block)` |
| `copy_file` | `copy_file(src, dest=src, opts)` — verbatim copy from `source_root` |
| `template` | `template(src, dest=src, opts)` — render ERB (`.tt`) with generator binding |
| `directory` | `directory(src, dest, opts)` — recursively copy/render a tree |
| `chmod` | `chmod(path, mode)` |
| `gsub_file` | `gsub_file(path, /regex/, replacement, opts)` |
| `inject_into_file` | `inject_into_file(path, *content, after:/before:)` |
| `inject_into_class` | `inject_into_class(path, ClassName, content)` |
| `insert_into_file` | alias of `inject_into_file` |
| `append_to_file` / `prepend_to_file` | add at end/start |
| `remove_file` | `remove_file(path)` |
| `create_link` | symlink |
| `in_root` / `inside(dir)` | run block in app root / a dir |
| `say_status`, `readme` | UX output |

### Application-template actions (also usable in generators)

| Method | Purpose |
|--------|---------|
| `gem(name, *args)` / `gem_group(*names){}` | add gem(s) to Gemfile |
| `add_source(url){}` | add a gem source |
| `environment(data=nil, env: nil, &block)` | insert into `config/application.rb` / env file |
| `initializer(filename, data=nil, &block)` | create `config/initializers/<filename>` |
| `route(routing_code)` | prepend to `config/routes.rb` |
| `rakefile(filename, data=nil)` | create a lib rake task |
| `generate(what, *args)` | invoke another generator |
| `rails_command(command, options={})` | run a `bin/rails` command |
| `rake(command, options={})` | run a rake task |
| `run(cmd)` / `git(cmd)` | shell / git |
| `after_bundle { }` | callback that fires once `bundle install` completes |
| `ask` / `yes?` / `no?` | interactive prompts |

### Composition & hooks

```ruby
class ApiGenerator < Rails::Generators::NamedBase
  hook_for :test_framework                     # invoke configured test gen (respects config.generators)
  hook_for :orm, as: :model                    # look up "<orm>:model" generator
  hook_for :serializer, in: :api, required: false
  def call_others
    invoke "helper", [name]                     # explicitly run another generator
    invoke_all                                   # run all hooked generators
  end
end
```

Configure which generators fire (and template defaults):

```ruby
# config/application.rb
config.generators do |g|
  g.orm            :active_record, primary_key_type: :uuid
  g.test_framework :rspec, fixture: false, view_specs: false
  g.template_engine :slim
  g.helper false
  g.stylesheets false
  g.fallbacks[:rspec] = :test_unit
end
```

### Overriding built-in generator templates

Drop a matching template under `lib/templates/<generator_path>/` to override without patching Rails:

```
lib/templates/active_record/model/model.rb.tt
lib/templates/erb/scaffold/index.html.erb.tt
lib/templates/rails/scaffold_controller/controller.rb.tt
```

### Applying a template to an app

```bash
rails new blog -m ~/template.rb              # at creation
rails new blog -m https://example.com/t.rb   # remote template
bin/rails app:template LOCATION=~/template.rb  # into an existing app
```

### Testing generators

```ruby
require "rails/generators/testing/behavior"
class MyHelperGeneratorTest < Rails::Generators::TestCase
  tests MyHelperGenerator
  destination Rails.root.join("tmp/generators")
  setup :prepare_destination

  test "generates initializer" do
    run_generator %w[payments --scope=app]
    assert_file "config/initializers/payments.rb", /PaymentsConfig/
  end
end
```
Helpers from `Rails::Generators::Testing::Assertions`: `assert_file`, `assert_no_file`, `assert_migration`, `assert_class_method`, `assert_instance_method`.

---

## 3 · Threading & Code Execution

Rails' autoloader/reloader and Active Record connection pool are **not** thread-safe unless application code runs inside the **Executor** (or **Reloader**). The framework wraps every request/job for you; you must wrap code you run in your **own** threads or processes.

### Executor — one unit of app work

```ruby
Rails.application.executor.wrap do
  # your application code (autoloading, AR queries) is now safe & pool-checked
end
```
- Re-entrant: `wrap` is a **no-op if already inside** an Executor. Idempotent.
- Runs `to_run` callbacks before, `to_complete` after (used to enable/reset the AR query cache, return connections to the pool, clear request-local caches, run `CurrentAttributes.reset`).
- Non-block form for streaming/manual boundaries: `Rails.application.executor.run!` … `state.complete!`.
- `ActionDispatch::Executor` middleware applies it to every HTTP request; Active Job wraps every job.

```ruby
# Correct pattern for a manually spawned thread
Thread.new do
  Rails.application.executor.wrap do
    User.where(active: true).find_each { |u| ... }
  end
end.join
```

### Reloader — for long-lived loops that call app code repeatedly

```ruby
loop do
  Rails.application.reloader.wrap do    # checks for code changes, then runs Executor
    process_one_message
  end
end
```
- Use the **Reloader** (not just Executor) when a process invokes app code many times over its lifetime and should pick up code reloads between iterations (dev). It runs the Executor internally.
- Extra callbacks: `before_class_unload`, `after_class_unload` (e.g. Action Cable disconnects sockets before an unload). Only checks/reloads when `config.enable_reloading` (dev) and `config.reload_classes_only_on_change` are set.
- Rack integration: `ActionDispatch::Reloader` middleware.

**Rule of thumb:** library invoking app code → `executor.wrap`; long-running process wanting reloads (web server, worker) → `reloader.wrap`.

### The load interlock

`ActiveSupport::Dependencies.interlock` serializes autoloading vs. running threads so a constant can't be redefined mid-request (prevents `User == User` being false after a reload). If a thread blocks *inside* the Executor doing non-Ruby work (I/O, sleeping) and you want to allow concurrent autoloads meanwhile:

```ruby
ActiveSupport::Dependencies.interlock.permit_concurrent_loads do
  some_blocking_io_or_external_wait
end
# also available as the middleware ActionDispatch::PermitLoadUnload / config
```
`config.allow_concurrency` / the interlock only matter when `enable_reloading` is true (development); in production classes are eager-loaded and the interlock is a no-op.

### `ActiveSupport::CurrentAttributes` — per-request/thread globals

```ruby
class Current < ActiveSupport::CurrentAttributes
  attribute :account, :user
  attribute :request_id, :user_agent, :ip_address

  resets { Time.zone = nil }                    # cleanup on reset
  def user=(user)                                # derive dependent attrs
    super
    self.account = user&.account
    Time.zone    = user&.time_zone
  end
end

Current.user = authenticated_user
Current.account         # => reachable anywhere in this request without passing args
```
- Storage is **per-thread**; each attribute is isolated by thread (uses `IsolatedExecutionState`, fiber/thread configurable).
- **Reset automatically** before/after every request and job by the Executor (`to_run`/`to_complete`), so state never leaks between units. In your own threads, the `executor.wrap` handles the reset.
- Manual: `Current.reset`, `Current.set(user: u) { ... }` (scoped), `Current.instance`.
- **Anti-pattern:** don't use it as a general global store — reserve it for a handful of genuinely request-global values (current user/account/request-id).

### Forking

`ActiveSupport::ForkTracker` fires `after_fork` hooks so children reconnect their AR pool etc. Puma/Sidekiq forking servers rely on it. If you fork manually and use AR, call `ActiveRecord::Base.connection_handler.clear_all_connections!` in the child or run within the Executor.

---

## Key API — classes & methods

- [`ActiveSupport::Executor`](https://api.rubyonrails.org/v8.1.3/classes/ActiveSupport/Executor.html) / [`ActiveSupport::ExecutionWrapper`](https://api.rubyonrails.org/v8.1.3/classes/ActiveSupport/ExecutionWrapper.html) — `wrap(&block)`, `run!`, `complete!`, `to_run`, `to_complete`, `register_hook`.
- [`ActiveSupport::Reloader`](https://api.rubyonrails.org/v8.1.3/classes/ActiveSupport/Reloader.html) — `wrap`, `to_run`, `to_complete`, `before_class_unload`, `after_class_unload`, `check!`, `reload!`.
- [`ActiveSupport::CurrentAttributes`](https://api.rubyonrails.org/v8.1.3/classes/ActiveSupport/CurrentAttributes.html) — `attribute`, `resets`, `.reset`, `.set`, `.instance`, `before_reset`, `after_reset`.
- [`ActiveSupport::Dependencies::Interlock`](https://api.rubyonrails.org/v8.1.3/classes/ActiveSupport/Dependencies/Interlock.html) — `permit_concurrent_loads`, `loading`, `running`.
- [`ActiveSupport::ForkTracker`](https://api.rubyonrails.org/v8.1.3/classes/ActiveSupport/ForkTracker.html) — `after_fork(&block)`.
- [`ActionDispatch::MiddlewareStack`](https://api.rubyonrails.org/v8.1.3/classes/ActionDispatch/MiddlewareStack.html) — `use`, `insert_before`, `insert_after`, `swap`, `move_before`, `move_after`, `delete`.
- [`Rails::Generators::Base`](https://api.rubyonrails.org/v8.1.3/classes/Rails/Generators/Base.html) — `source_root`, `desc`, `hook_for`, `class_option`, `argument`, `banner`.
- [`Rails::Generators::NamedBase`](https://api.rubyonrails.org/v8.1.3/classes/Rails/Generators/NamedBase.html) — `name`, `file_name`, `class_name`, `class_path`, `namespaced?`.
- [`Rails::Generators::Actions`](https://api.rubyonrails.org/v8.1.3/classes/Rails/Generators/Actions.html) — `gem`, `route`, `initializer`, `environment`, `generate`, `rails_command`, `after_bundle`.
- [`Rails::Rack::Logger`](https://api.rubyonrails.org/v8.1.3/classes/Rails/Rack/Logger.html), [`ActionDispatch::Executor`](https://api.rubyonrails.org/v8.1.3/classes/ActionDispatch/Executor.html), [`ActionDispatch::Reloader`](https://api.rubyonrails.org/v8.1.3/classes/ActionDispatch/Reloader.html).

---

> **Gotchas & 8.1 changes**
> - **Middleware is booted once** — code changes to a middleware require a server restart, unlike controllers/models.
> - Any thread you spawn that touches AR or autoloaded constants **must** be inside `Rails.application.executor.wrap` — otherwise you leak DB connections and risk `NameError`/deadlocks against the reload interlock.
> - Blocking I/O while holding the interlock can **stall autoloading in other threads**; wrap the blocking part in `permit_concurrent_loads`.
> - `CurrentAttributes` is reset per request/job — never rely on it persisting across a background thread you didn't wrap, and don't overload it as a dumping ground.
> - `.tt` is the modern template extension for `template`; `.erb`-style names still work but `.tt` avoids editors treating templates as real ERB.
> - Prefer `config.generators`/`hook_for` over hand-invoking generators so gems and app config stay respected.
> - In production `enable_reloading=false`, so Reloader falls back to Executor behavior and the interlock is inert — test threading assumptions in an eager-loaded environment.

**See also:** `42-engines-and-plugins.md` (Railtie/Engine `initializer`, `ActiveSupport.on_load`), and your routing & autoloading cards.
