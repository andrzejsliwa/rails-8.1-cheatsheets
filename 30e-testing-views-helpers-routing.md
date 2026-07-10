# Testing Views, Helpers & Routing — Rails 8.1

Reference card for **Ruby on Rails 8.1** (v8.1.3). Covers **helper tests** (`ActionView::TestCase`), the full **`assert_dom`/`assert_select` DOM assertion family** (from the `rails-dom-testing` gem), **routing tests** (`ActionDispatch::Assertions::RoutingAssertions`), and **generator tests** (`Rails::Generators::TestCase`).

Guide: <https://guides.rubyonrails.org/testing.html> · API: <https://api.rubyonrails.org/>

> **8.1 orientation.** View/helper/routing unit tests still ship and work, but the community default has shifted toward **system tests** (Capybara, real browser) for end-to-end UI coverage and **request/integration tests** for controller behavior. Reach for these unit-level tests when a helper or route has logic worth isolating; don't rebuild an entire page's behavior out of `assert_dom` calls.

---

## Helper tests — `ActionView::TestCase`

Helper tests live in `test/helpers/*_helper_test.rb`, inherit from `ActionView::TestCase`, and can call helper methods directly (both your custom helpers and all built-in Action View helpers such as `link_to`, `pluralize`, `number_to_currency`).

```ruby
# test/helpers/users_helper_test.rb
require "test_helper"

class UsersHelperTest < ActionView::TestCase
  test "returns the user's full name as a link" do
    user = users(:david)
    assert_dom_equal %{<a href="/users/#{user.id}">David Heinemeier Hansson</a>},
                     link_to_user(user)
  end

  test "built-in helpers are available" do
    assert_equal "2 people", pluralize(2, "person")
  end
end
```

The helper module under test is **auto-included** based on the test class name (`UsersHelperTest` → `UsersHelper`). Include others manually with `include`.

### What the test case gives you

| Method / object | Purpose |
|---|---|
| `render(options = {}, locals = {}, &block)` | Render a template/partial into `rendered`; e.g. `render partial: "articles/article", locals: { article: a }`. |
| `rendered` | The rendered output. In 7.1+ it is a wrapper: `rendered.html` (Nokogiri doc), `rendered.json`, or a registered parser. Also stringifies. |
| `register_parser(format, callable)` | Register a parser for `rendered.<format>` (e.g. `:rss`). |
| `view` / `_view` | The view context (`ActionView::Base`) the helpers run against. |
| `controller` | A stub `TestController` (an `ActionController::Base`) backing the view. |
| `output_buffer` / `@output_buffer` | The buffer helpers concatenate into; set/read it to test helpers that use `concat`/`safe_concat`. |
| `params` | Accessor over the controller's params — assign to stub request params (`params[:id] = 1`). |
| `request` | The stub `ActionDispatch::TestRequest`; set `request.host`, headers, etc. |
| `flash`, `session` | Stub `flash`/`session` hashes available to the view. |
| `assert_dom` / `assert_dom_equal` / `css_select` | Full DOM assertion family (below) works against `rendered` or any HTML string/fragment. |

**Stubbing `params`/`request`** — because a real request never runs, set them before invoking the helper:

```ruby
test "current-page link is marked active" do
  params[:controller] = "articles"
  params[:action]     = "index"
  request.host = "example.com"
  assert_dom_equal %{<a class="active" href="/articles">Articles</a>}, nav_link("Articles", articles_path)
end
```

**Testing `concat`-style helpers via `@output_buffer`:**

```ruby
test "helper writes to the output buffer" do
  render_badge("New")           # helper calls concat(...)
  assert_dom_equal %{<span class="badge">New</span>}, @output_buffer.to_s
end
```

**Rendering partials** and asserting on structured output:

```ruby
test "renders the article partial" do
  article = Article.create!(title: "Hello, world")
  render partial: "articles/article", locals: { article: article }
  assert_pattern { rendered.html.at("main h1") => { content: "Hello, world" } }
end

test "renders JSON" do
  render formats: :json, partial: "articles/article", locals: { article: article }
  assert_pattern { rendered.json => { title: "Hello, world" } }
end
```

---

## DOM assertions — the `assert_dom` / `assert_select` family

Provided by the **`rails-dom-testing`** gem (`Rails::Dom::Testing::Assertions`), mixed into view, helper, controller, integration, mailer, and system tests. In modern Rails the canonical name is **`assert_dom`**; **`assert_select` is an alias** kept for compatibility — same signature and behavior.

### `assert_dom` / `assert_select` signature

```ruby
assert_dom(selector, *equality_args, &block)
assert_dom(element, selector, *equality_args, &block)   # scoped to a Nokogiri element
assert_select(...)                                       # alias, identical
```

- `selector` — a CSS selector **String**, or a `HTML::Selector`, or (2-arg form) a Nokogiri element/`NodeSet` to search within.
- Selector supports **substitution** `?` for values: `assert_dom "a[href=?]", articles_path` — the `?` is safely substituted (String matched literally, Regexp matched as pattern). Multiple `?` consume successive args.
- The **equality** argument constrains what a match means (see table). Omit it to assert "at least one match exists".
- A **block** runs nested assertions **scoped to the matched elements** (each match becomes the new root). Block may take `|elements|` to iterate matches manually.

### Equality argument forms

| Form | Meaning |
|---|---|
| *(omitted)* | At least one element matches the selector. |
| `String` | Match, and the element's **text** equals this string exactly. |
| `Regexp` | Match, and the element's text matches the pattern. |
| `Integer` (e.g. `4`) | Exactly this many elements match. |
| `Range` (e.g. `2..5`) | Number of matches falls in the range. |
| `true` | At least one element matches (explicit form of the default). |
| `false` | **No** element matches (assert absence). |
| `count: n` | Exactly `n` matches. |
| `minimum: n` / `maximum: n` | At least / at most `n` matches (combinable). |
| `text: "..."` | Matched element's plain text equals the string. |
| `text: /re/` | Matched element's text matches the Regexp. |
| `html: "..."` / `html: /re/` | Matched element's **inner HTML** (markup preserved) equals / matches. |

```ruby
# Text equality
assert_dom "title", "Welcome to the Rails Testing Guide"

# Count as bare integer, Range, or option
assert_dom "li.menu_item", 4
assert_dom "li.menu_item", 2..5
assert_dom "li.menu_item", count: 4, minimum: 1

# Absence
assert_dom "div.error", false

# Regexp / text: / html:
assert_dom "p.notice", text: /saved/
assert_dom "div#body", html: /<em>emphasis<\/em>/

# Substitution
assert_dom "a[href=?]", article_path(@article)
```

### Nested block form

```ruby
assert_dom "ul.navigation" do          # scope = the <ul>
  assert_dom "li.menu_item", minimum: 1
end

# Iterate matches manually
assert_dom "ol" do |elements|
  elements.each do |element|
    assert_dom element, "li", 4        # each <ol> must contain exactly 4 <li>
  end
end
```

### Other members of the family

| Method | Signature | Purpose |
|---|---|---|
| `css_select` | `css_select(selector)` / `css_select(element, selector)` | Returns the **array of matching Nokogiri elements** (no assertion) — inspect matches directly. |
| `assert_dom_equal` | `assert_dom_equal(expected, actual, message = nil)` | Compare two HTML strings for **structural equivalence** (attribute order / whitespace insensitive). Alias: `assert_select_equal` historically; primary compat name is `assert_equal`-style. |
| `assert_dom_not_equal` | `assert_dom_not_equal(expected, actual, message = nil)` | Negation of the above. |
| `assert_dom_encoded` / `assert_select_encoded` | `assert_dom_encoded(element = nil, &block)` | Decode HTML-**encoded** content (e.g. an escaped fragment inside an element) and run DOM assertions against the decoded markup. Useful for feeds / CDATA. |
| `assert_dom_email` / `assert_select_email` | `assert_dom_email(&block)` | Select the **HTML body of the most recently delivered email** and run DOM assertions against it. |
| `document_root_element` | `document_root_element` | The root Nokogiri node the assertions run against; **override** it in a test case to point the family at custom HTML (helper tests point it at `rendered`). |

```ruby
assert_dom_equal '<a href="http://example.com">Read more</a>',
                 link_to("Read more", "http://example.com")

matches = css_select "ul.navigation li"   # => [#<Nokogiri::XML::Element>, ...]
assert_equal 3, matches.size

assert_dom_email do
  assert_dom "small", "Please click the 'Unsubscribe' link"
end

assert_dom_encoded do
  assert_dom "title", "RSS entry title"
end
```

---

## Routing tests — `ActionDispatch::Assertions::RoutingAssertions`

Available in controller/integration tests (and any `ActionDispatch::IntegrationTest`). Verify that paths **recognize** into params and that params **generate** into paths.

| Assertion | Signature | Direction |
|---|---|---|
| `assert_generates` | `assert_generates(expected_path, options, defaults = {}, extras = {}, message = nil)` | options → path |
| `assert_recognizes` | `assert_recognizes(expected_options, path, extras = {}, msg = nil)` | path → options |
| `assert_routing` | `assert_routing(path, options, defaults = {}, extras = {}, message = nil)` | **both** directions |
| `with_routing` | `with_routing(config = nil) { |set| ... }` | Swap the route set inside the block to test alternate route definitions. |

```ruby
# options generate the path
assert_generates "/items", controller: "items", action: "index"
assert_generates "/items/list/1", controller: "items", action: "list", id: "1"

# path is recognized into options (HTTP verb via {path:, method:})
assert_recognizes({ controller: "items", action: "create" },
                  { path: "items", method: :post })

# extras = query-string params that are not part of the path pattern
assert_recognizes({ controller: "items", action: "list", id: "1", view: "print" },
                  "items/list/1", { view: "print" })

# round-trip
assert_routing "/home", controller: "home", action: "index"
assert_routing "/entries/show/23", controller: "entries", action: "show", id: "23"
```

**Format** — assert the `:format` param round-trips:

```ruby
assert_routing "/articles/1.json", controller: "articles", action: "show", id: "1", format: "json"
```

**Named routes / path helpers** — path helpers are usable directly; combine with `with_routing` to test a custom route set:

```ruby
with_routing do |set|
  set.draw { resources :users }
  assert_equal "/users",   users_path
  assert_routing "/users", controller: "users", action: "index"
end
```

**Constraints** — a path that violates a constraint should **not** recognize; assert it raises:

```ruby
# routes: get "/photos/:id", to: "photos#show", constraints: { id: /\d+/ }
assert_recognizes({ controller: "photos", action: "show", id: "1" }, "/photos/1")
assert_raises(ActionController::RoutingError) { assert_recognizes({}, "/photos/abc") }
```

**Mounted engines** — routing assertions run against the host app's route set; test an engine's routes from inside the **engine's** dummy app / test suite (its own route set), since `assert_recognizes` uses the app the test is defined in. Use the engine's mounted prefix when asserting host paths (e.g. `assert_routing "/blog/articles", ...`).

---

## Generator tests — `Rails::Generators::TestCase`

For testing custom generators. Inherit from `Rails::Generators::TestCase`, declare the generator, set a scratch `destination`, and clean it before each run.

```ruby
require "test_helper"
require "generators/awesome/awesome_generator"

class AwesomeGeneratorTest < Rails::Generators::TestCase
  tests Awesome::AwesomeGenerator
  destination Rails.root.join("tmp/generators")
  setup :prepare_destination

  test "generates the initializer" do
    run_generator %w[Widget --skip-routes]
    assert_file "config/initializers/widget.rb", /Widget\.configure/
    assert_migration "db/migrate/create_widgets.rb"
  end
end
```

### Setup / run

| Method | Purpose |
|---|---|
| `tests(GeneratorClass)` | Declare the generator under test (class-level). |
| `destination(path)` | Set the directory files are generated into (class-level). |
| `prepare_destination` | Wipe & recreate the destination; wire via `setup :prepare_destination`. |
| `run_generator(args = [], config = {})` | Run the generator; `args` is the CLI argv array. Returns captured stdout. |
| `generator(args = [], options = {}, config = {})` | Build a generator instance without running (for finer control). |

### Assertions

| Assertion | What it checks |
|---|---|
| `assert_file(relative, *contents)` | File exists; optional `contents` are Strings (substring), Regexps, or a **block** yielding the file body. |
| `assert_no_file(relative)` | File does **not** exist. |
| `assert_migration(relative, *contents)` | A migration matching the (timestamp-agnostic) name exists; supports contents/block. |
| `assert_no_migration(relative)` | No such migration exists. |
| `assert_directory(relative, &block)` | Directory exists; block can assert on its entries. |
| `assert_no_directory(relative)` | Directory does **not** exist. |
| `assert_class_method(method, content) { \|m\| ... }` | The given source `content` defines a class method `method`; block asserts on the method body. |
| `assert_instance_method(method, content) { \|m\| ... }` | Source defines instance method `method`; block asserts on the body. Alias: `assert_method`. |
| `assert_field_type(type, klass)` | Maps a generator field type to the expected column class (migration field mapping). |
| `assert_field_default_value(type, value)` | Asserts the default value for a field type. |
| `assert_migration(...) { \|m\| ... }` | Block form yields migration body for finer content assertions. |

**Content-block assertions** — pass a block to `assert_file`/`assert_migration`/`assert_class_method` to drill into the generated body:

```ruby
test "migration body" do
  run_generator %w[Widget name:string]
  assert_migration "db/migrate/create_widgets.rb" do |migration|
    assert_match(/create_table :widgets/, migration)
    assert_class_method :change, migration do |change|
      assert_match(/t\.string :name/, change)
    end
  end
end

test "generated model has an instance method" do
  run_generator %w[Widget]
  assert_file "app/models/widget.rb" do |content|
    assert_instance_method :to_s, content do |body|
      assert_match(/name/, body)
    end
  end
end
```

---

## Key API — classes & methods

- **`ActionView::TestCase`** — <https://api.rubyonrails.org/classes/ActionView/TestCase.html> · behavior: `ActionView::TestCase::Behavior` (`render`, `rendered`, `view`, `controller`, `output_buffer`, `params`, `request`).
- **`Rails::Dom::Testing::Assertions::SelectorAssertions`** (gem **`rails-dom-testing`**) — <https://api.rubyonrails.org/classes/Rails/Dom/Testing/Assertions/SelectorAssertions.html> · `assert_dom`/`assert_select`, `css_select`, `assert_dom_encoded`/`assert_select_encoded`, `assert_dom_email`/`assert_select_email`, `document_root_element`.
- **`Rails::Dom::Testing::Assertions::DomAssertions`** — <https://api.rubyonrails.org/classes/Rails/Dom/Testing/Assertions/DomAssertions.html> · `assert_dom_equal`, `assert_dom_not_equal`.
- **`ActionDispatch::Assertions::RoutingAssertions`** — <https://api.rubyonrails.org/classes/ActionDispatch/Assertions/RoutingAssertions.html> · `assert_generates`, `assert_recognizes`, `assert_routing`, `with_routing`.
- **`Rails::Generators::TestCase`** — <https://api.rubyonrails.org/classes/Rails/Generators/TestCase.html> · `tests`, `destination`, `run_generator`, `assert_file`, `assert_migration`, `assert_directory`, `assert_class_method`, `assert_instance_method`, and their negations.
- **`Rails::Generators::Testing::Assertions`** — <https://api.rubyonrails.org/classes/Rails/Generators/Testing/Assertions.html> · the assertion module backing the generator test case.

---

## Gotchas & 8.1 changes

- **`assert_select` → `assert_dom`.** `assert_dom` is the canonical name across the `assert_*` family (`assert_dom_equal`, `assert_dom_encoded`, `assert_dom_email`); the `assert_select*` names are kept as **aliases**. Same signatures — prefer the `assert_dom` spelling in new tests.
- **`assert_template` and `assigns` are removed from core.** You can no longer assert "which template rendered" or read controller ivars in functional tests. Assert on **rendered output** (`assert_dom`, `assert_response`, `assert_redirected_to`) or on observable state (DB rows, flash, JSON body) instead. (The `rails-controller-testing` gem re-adds them if you truly need them — generally discouraged.)
- **View tests are less common now.** For UI behavior prefer **system tests** (`ApplicationSystemTestCase`, Capybara + headless browser) and **integration/request tests**; reserve `ActionView::TestCase` for helpers and partials with real logic.
- **`rendered` is a wrapper, not a String** (7.1+). Use `rendered.html` (Nokogiri), `rendered.json`, or a `register_parser` format; it still stringifies for `assert_dom`/regex matches.
- **Helper auto-inclusion** follows the test class name (`FooHelperTest` → `FooHelper`). If your helper name doesn't match, `include` it explicitly.
- **No live request in helper tests** — `params`, `request`, `session`, `flash` are stubs you must populate before calling helpers that read them.
- **`css_select` returns matches (no failure); `assert_dom` asserts.** Use `css_select` to inspect, `assert_dom` to fail the test.
- **Substitution `?`** in selectors is the safe way to interpolate URLs/values — it escapes and matches literally, unlike string interpolation into the selector.
- **Generator tests need a clean scratch dir** — always wire `setup :prepare_destination`, and point `destination` at `tmp/` so real app files are never touched. `assert_migration` ignores the timestamp prefix, matching by migration base name.
- **Routing `extras`** are query-string params not encoded in the path pattern; pass them so `assert_recognizes`/`assert_generates` don't treat them as mismatches.

---

## See also

- `30-testing.md` — testing overview, Minitest, fixtures, test types.
- `30b-testing-controllers-integration.md` — functional/request/integration tests, `assert_response`, `assert_redirected_to`.
- `13-action-view-and-rendering.md` — templates, partials, `render`.
- `14-view-helpers.md` — built-in and custom view helpers.
- `18-routing.md` — route definition, constraints, named routes, engines.
- `43-rack-generators-threading.md` — writing custom generators, Rack, threading.
