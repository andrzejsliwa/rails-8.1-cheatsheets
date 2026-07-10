# Testing

**Rails 8.1** — Minitest-based testing: models, controllers, integration, system tests, fixtures, parallel testing, assertions, mocking, running tests, and the new Local CI (`bin/ci`).
Official guide: <https://guides.rubyonrails.org/testing.html>

Minitest is the **default** framework. Test files live under `test/`. `test/test_helper.rb` is loaded by every test. Convention: any method starting with `test_`, or the `test "name" do … end` macro, is a runnable test.

> **This card is the hub / quick reference.** For the exhaustive, per-type treatment (every assertion with signatures, edge cases, and full examples) see the detailed testing cards:
>
> | Card | Covers |
> |---|---|
> | [30a — Model / unit tests](30a-testing-models.md) | `ActiveSupport::TestCase`, validations/callbacks/scopes, full Minitest + Active Support assertion catalog, `ActiveModel::Lint` |
> | [30b — Controller / integration / request tests](30b-testing-controllers-integration.md) | `ActionDispatch::IntegrationTest`, request helpers, response + routing assertions, JSON, uploads, auth |
> | [30c — System (browser/E2E) tests](30c-testing-system.md) | `driven_by`, full Capybara action + assertion catalog, waits/flakiness, screenshots |
> | [30d — Mailer / job / cable tests](30d-testing-mailers-jobs-cable.md) | `ActionMailer::TestHelper`, `ActiveJob::TestHelper`, `ActionCable::*::TestCase` — every assertion |
> | [30e — View / helper / routing / generator tests](30e-testing-views-helpers-routing.md) | `ActionView::TestCase`, full `assert_dom`/`assert_select` family, routing + generator assertions |
> | [30f — Fixtures (deep dive)](30f-fixtures.md) | YAML, labels, ERB, associations/HABTM/polymorphic, enums, `identify`, file/Active Storage/Action Text fixtures, config |
>
> The sections below are the condensed overview; each links out to the detailed card for its topic.

---

## Base classes & directory layout

| Base class | Dir | For |
|---|---|---|
| `ActiveSupport::TestCase` | `test/models/`, `test/lib/` | Models, POROs, jobs base |
| `ActionDispatch::IntegrationTest` | `test/controllers/`, `test/integration/` | Controller (functional) + integration/request tests |
| `ActionDispatch::SystemTestCase` | `test/system/` | Browser/E2E (Capybara + Selenium) |
| `ActionView::TestCase` | `test/helpers/`, `test/views/` | Helpers, partials, DOM |
| `ActionMailer::TestCase` | `test/mailers/` | Mailer unit tests |
| `ActiveJob::TestCase` | `test/jobs/` | Job unit tests |
| `ActionCable::Channel::TestCase` / `Connection::TestCase` | `test/channels/` | Cable |

By default tests run inside a DB transaction that rolls back after each test. Disable with `self.use_transactional_tests = false`.

---

## Model / unit tests

```ruby
require "test_helper"

class ArticleTest < ActiveSupport::TestCase
  setup    { @article = articles(:one) }   # runs before each test
  teardown { Rails.cache.clear }           # runs after each test

  test "requires a title" do
    article = Article.new
    assert_not article.save, "Saved without a title"
    assert_includes article.errors[:title], "can't be blank"
  end
end
```

---

## Controller / integration / request tests

Controller and integration tests share `ActionDispatch::IntegrationTest` (Rails routes real requests through the stack — no `ActionController::TestCase` internals needed).

```ruby
class ArticlesControllerTest < ActionDispatch::IntegrationTest
  test "create" do
    assert_difference("Article.count") do
      post articles_url, params: { article: { title: "Hi" } }
    end
    assert_redirected_to article_path(Article.last)
    follow_redirect!
    assert_response :success
    assert_equal "Article was successfully created.", flash[:notice]
  end
end
```

HTTP verbs: `get post patch put delete head`. Common options:

```ruby
get articles_url, params: { page: 2 }
post articles_url, params: { article: { title: "x" } }, as: :json
get article_url(a), headers: { "HTTP_REFERER" => "http://ex.com" }
get article_url(a), xhr: true            # AJAX
```

Objects available: `@request`, `@response`, `@controller`, `flash`, `session`, `cookies`, `response.body`, `response.parsed_body`.

---

## System tests (Capybara + Selenium)

Generate: `bin/rails generate system_test articles` → creates `test/application_system_test_case.rb` + `test/system/articles_test.rb`.

```ruby
# test/application_system_test_case.rb
require "test_helper"

class ApplicationSystemTestCase < ActionDispatch::SystemTestCase
  driven_by :selenium, using: :chrome, screen_size: [1400, 1400]
end
```

```ruby
require "application_system_test_case"

class ArticlesTest < ApplicationSystemTestCase
  test "create an article" do
    visit articles_path
    click_on "New Article"
    fill_in "Title", with: "Hello"
    fill_in "Body",  with: "World"
    click_on "Create Article"
    assert_text "Article was successfully created"
    assert_selector "h1", text: "Hello"
  end
end
```

Driver options (`using:`): `:chrome`, `:headless_chrome`, `:firefox`, `:headless_firefox`; also `driven_by :cuprite` (gem), `driven_by :rack_test` (no JS). `screen_size`/`using` are ignored by headless drivers unless supported.

Remote/Docker browser:
```ruby
driven_by :selenium, using: :headless_chrome,
  options: { browser: :remote, url: ENV["SELENIUM_REMOTE_URL"] }
```

Capybara essentials — actions: `visit`, `click_on`/`click_link`/`click_button`, `fill_in "Label", with:`, `select "x", from:`, `check`, `uncheck`, `choose`, `attach_file`, `find(css).click`. Assertions: `assert_selector`, `assert_no_selector`, `assert_text`, `assert_button`, `assert_link`, `assert_field`, `assert_current_path`, `assert_table`. Failed tests auto-capture a screenshot (`take_failed_screenshot`); manual `take_screenshot`. Transactional fixtures are shared across the app thread and the browser thread automatically.

---

## Fixtures

YAML files in `test/fixtures/`, one per table, auto-loaded into the test DB. Accessor `table_name(:label)` returns the model instance.

```yaml
# test/fixtures/articles.yml
one:
  title: Welcome
  category: web_frameworks      # references categories(:web_frameworks) by label
  published_at: <%= 3.days.ago %>   # ERB is evaluated

<% 1000.times do |n| %>
user_<%= n %>:
  email: <%= "u#{n}@ex.com" %>
<% end %>
```

```ruby
articles(:one)            # => Article instance
articles(:one, :two)      # => array
users(:david).id
```

Active Storage fixtures:
```yaml
# test/fixtures/active_storage/blobs.yml
thumb_blob: <%= ActiveStorage::FixtureSet.blob filename: "a.png" %>
```

---

## Parallel testing (built-in)

Enabled by default in `test/test_helper.rb`:

```ruby
class ActiveSupport::TestCase
  parallelize(workers: :number_of_processors)   # fork one process per CPU
  # parallelize(workers: 4, with: :threads)     # threads (JRuby/TruffleRuby, or explicit)
  # parallelize(workers: 4, threshold: 50)      # skip parallelizing tiny suites
end
```

- **Processes** (default): each worker gets its own DB (`<db>-N`). Hooks: `parallelize_setup { |worker| … }`, `parallelize_teardown { |worker| … }`.
- **Threads**: shared process/DB; use for thread-safe suites, or Windows/JRuby.
- Override worker count: `PARALLEL_WORKERS=4 bin/rails test`. Set `PARALLEL_WORKERS=0` to disable. Below `threshold` (default 50) tests run serially.

---

## Assertions

**Minitest core:** `assert` / `assert_not`, `assert_equal` / `assert_not_equal`, `assert_nil` / `assert_not_nil`, `assert_empty` / `assert_not_empty`, `assert_match` / `assert_no_match`, `assert_includes`, `assert_instance_of`, `assert_kind_of`, `assert_respond_to`, `assert_predicate`, `assert_operator`, `assert_same`, `assert_in_delta`, `assert_raises(Klass) { }`, `assert_nothing_raised`.

**Rails — change / query:**
```ruby
assert_difference("Article.count", 1)  { post articles_url, params: {…} }
assert_difference(["A.count", "B.count"], -1) { … }
assert_no_difference("Article.count")  { … }
assert_changes(-> { user.name }, from: "Jo", to: "Jane") { user.update! name: "Jane" }
assert_no_changes(-> { user.updated_at }) { … }
assert_queries_count(3)  { … }
assert_no_queries        { … }
assert_queries_match(/SELECT/) { … }
```

**Response / routing (integration):** `assert_response :success|:redirect|:missing|:error|404`, `assert_redirected_to url`, `assert_recognizes`, `assert_generates`, `assert_routing`.

**DOM (integration/view):** `assert_dom "h1", "Title"` (alias of `assert_select`), `assert_dom "a[href=?]", url`, nested `assert_dom("ul") { assert_dom "li", 3 }`, `assert_dom_equal`, `css_select`, `assert_dom_email`.

**Mailer / job:** `assert_emails(n) { }`, `assert_no_emails`, `assert_enqueued_email_with Mailer, :action, args: […]`, `assert_enqueued_jobs n`, `assert_enqueued_with(job: Job, args: […])`, `assert_performed_jobs n`, `perform_enqueued_jobs { }`.

**Cable:** `assert_broadcasts(stream, n) { }`, `assert_broadcast_on(stream, data) { }`, `assert_no_broadcasts`.

---

## Mocking / stubbing

Minitest ships `stub` and `Mock` — no extra gem needed.

```ruby
# stub: replace a method for the block's duration
Time.stub :now, Time.new(2026, 1, 1) do
  assert_equal 2026, Post.new.year
end

# Minitest::Mock
mock = Minitest::Mock.new
mock.expect(:call, "ok", [42])       # expected args
Service.stub(:client, mock) { Service.run(42) }
assert_mock mock                     # verifies all expectations met

# Time travel helpers (ActiveSupport::Testing::TimeHelpers)
travel_to(Time.zone.local(2026, 7, 9)) { assert_equal 2026, Time.current.year }
travel 1.day
freeze_time { … }
travel_back                          # or use block form to auto-reset
```

For richer mocking many teams add `mocha` or `webmock`; not bundled by default.

---

## Test helpers

```ruby
# test/test_helpers/sign_in_helper.rb
module SignInHelper
  def sign_in_as(user)
    post session_url, params: { email: user.email, password: "secret" }
  end
end

# test/test_helper.rb
Dir[Rails.root.join("test/test_helpers/**/*.rb")].each { |f| require f }
class ActionDispatch::IntegrationTest
  include SignInHelper
end
```

---

## Running tests

```bash
bin/rails test                              # all tests except system
bin/rails test test/models/article_test.rb  # one file
bin/rails test test/models/article_test.rb:6        # by line
bin/rails test test/models/article_test.rb:6-20      # line range
bin/rails test test/controllers             # a directory
bin/rails test -n test_requires_a_title      # by name (also -n "/regex/")
bin/rails test:system                        # system tests only
bin/rails test:all                           # everything incl. system + generators
bin/rails test:db                            # reset test DB then run
```

Flags: `-v` verbose · `-b` full backtrace · `-f`/`--fail-fast` · `--profile` · `-s SEED` · `-h` help.
DB prep: `bin/rails db:test:prepare` (or `db:migrate RAILS_ENV=test`).

---

## Local CI — `bin/ci` + `config/ci.rb` (NEW in 8.1)

Rails 8.1 ships a first-class **local CI** runner so small/mid apps can run their full pipeline on a multi-core dev machine instead of a cloud CI service. `bin/ci` executes the DSL in `config/ci.rb`.

```ruby
# config/ci.rb
CI.run do
  step "Setup", "bin/setup --skip-server"

  step "Style: Ruby", "bin/rubocop"

  step "Security: Gem audit",             "bin/bundler-audit"
  step "Security: Importmap audit",       "bin/importmap audit"
  step "Security: Brakeman code analysis", "bin/brakeman --quiet --no-pager"

  step "Tests: Rails", "bin/rails test"
  step "Tests: System", "bin/rails test:system"
  step "Tests: Seeds", "env RAILS_ENV=test bin/rails db:seed:replant"

  if success?
    step "Signoff: All systems go", "gh signoff"
  else
    failure "Signoff: CI failed", "Fix the issues and try again."
  end
end
```

```bash
bin/ci        # run the whole pipeline locally
```

- `step "label", "command"` runs a shell command; a non-zero exit fails that step.
- `success?` / `failure "label", "msg"` allow conditional final steps.
- Optional GitHub integration: `gh signoff` marks a PR's CI as passing (requires the `gh` CLI + the signoff extension), enabling a branch-protection-style gate driven from local runs.

---

## Key API — classes & methods

- `ActiveSupport::TestCase` — [api](https://api.rubyonrails.org/classes/ActiveSupport/TestCase.html); `parallelize(workers:, with: :processes, threshold:)`, `parallelize_setup`, `parallelize_teardown`.
- `assert_difference(expression, *args, &block)` — [api](https://api.rubyonrails.org/classes/ActiveSupport/Testing/Assertions.html#method-i-assert_difference)
- `assert_no_difference(expression, message = nil, &block)` — [api](https://api.rubyonrails.org/classes/ActiveSupport/Testing/Assertions.html#method-i-assert_no_difference)
- `assert_changes(expression, message = nil, from: UNTRACKED, to: UNTRACKED, &block)` — [api](https://api.rubyonrails.org/classes/ActiveSupport/Testing/Assertions.html#method-i-assert_changes)
- `assert_no_changes(expression, message = nil, from: UNTRACKED, &block)` — [api](https://api.rubyonrails.org/classes/ActiveSupport/Testing/Assertions.html#method-i-assert_no_changes)
- `ActionDispatch::IntegrationTest` — [api](https://api.rubyonrails.org/classes/ActionDispatch/IntegrationTest.html); `get/post/patch/put/delete/head(path, params:, headers:, xhr:, as:)`, `follow_redirect!`.
- `ActionDispatch::Assertions::ResponseAssertions#assert_response` — [api](https://api.rubyonrails.org/classes/ActionDispatch/Assertions/ResponseAssertions.html#method-i-assert_response)
- `assert_redirected_to(options = {}, message = nil)` — [api](https://api.rubyonrails.org/classes/ActionDispatch/Assertions/ResponseAssertions.html#method-i-assert_redirected_to)
- `ActionDispatch::SystemTestCase.driven_by(driver, using: :chrome, screen_size: [1400,1400], options: {}, &capabilities)` — [api](https://api.rubyonrails.org/classes/ActionDispatch/SystemTestCase.html)
- `SelectorAssertions#assert_select` / `assert_dom` — [api](https://api.rubyonrails.org/classes/Rails/Dom/Testing/Assertions/SelectorAssertions.html)
- `ActionMailer::TestHelper#assert_emails` / `assert_enqueued_email_with` — [api](https://api.rubyonrails.org/classes/ActionMailer/TestHelper.html)
- `ActiveJob::TestHelper#assert_enqueued_with` / `perform_enqueued_jobs` — [api](https://api.rubyonrails.org/classes/ActiveJob/TestHelper.html)
- `ActiveSupport::Testing::TimeHelpers#travel_to` / `freeze_time` — [api](https://api.rubyonrails.org/classes/ActiveSupport/Testing/TimeHelpers.html)

---

## Gotchas & 8.1 changes

- **Local CI is new in 8.1** — `bin/ci` + `config/ci.rb` (`CI.run`/`step`/`success?`/`failure`). Newly generated apps include stubs; existing apps must add them manually.
- **`assert_dom` is the current name**; `assert_select` still works (alias). `assert_template` / `assigns` were removed from Rails core long ago — use response body / DOM assertions instead.
- **Controller tests** should use `ActionDispatch::IntegrationTest`. `ActionController::TestCase` still exists but is discouraged for new code.
- **Parallel testing** is on by default (`workers: :number_of_processors`); a suite under the `threshold` (50 tests) runs serially. Fork mode makes N copies of the DB — schema-load speed and shared external services (e.g., a single Redis DB) can bite; scope resources per worker in `parallelize_setup`.
- **System tests** are excluded from `bin/rails test`; run via `test:system` or `test:all`. They need a real/headless browser + matching driver (`selenium-webdriver` is bundled; Chrome/Firefox must be installed).
- `use_transactional_tests` rolls back after each test — data created in `setup` is invisible to a separately-connected browser only if you bypass the shared connection; Rails' system-test integration handles this for the default setup.
- Prefer callable/lambda forms for `assert_changes`/`assert_difference` when the expression references locals; string form is `eval`'d in the test binding.

---

## See also

- `33-security.md` — Brakeman, bundler-audit, importmap audit (wired into `config/ci.rb`).
- `34-debugging.md` — debugging failing tests, `byebug`/`debug`, backtraces.
- `35-instrumentation-and-errors.md` — `ActiveSupport::Notifications`, error reporting in test env.
- `31-*` / `32-*` — Active Job & Action Mailer specifics referenced by job/mailer test helpers.
