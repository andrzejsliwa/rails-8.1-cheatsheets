# Model / Unit Testing

**Rails 8.1** (v8.1.3)
Scope: unit-testing Active Record & Active Model objects with `ActiveSupport::TestCase` — structure, lifecycle, transactional isolation, validations, callbacks, scopes, enums, associations, and the full Minitest + Rails assertion catalog.
Guide: https://guides.rubyonrails.org/testing.html

---

## Test file structure

Model tests live in `test/models/` and inherit from `ActiveSupport::TestCase`. `rails generate model Article` scaffolds `test/models/article_test.rb` automatically.

```ruby
require "test_helper"                    # loads config/environment + test framework

class ArticleTest < ActiveSupport::TestCase
  # The `test` macro (preferred) — reads well, auto-defines `test_...` method
  test "should be valid with a title" do
    article = Article.new(title: "Hello")
    assert article.valid?
  end

  # Equivalent classic method form
  def test_should_be_valid_with_a_title
    assert Article.new(title: "Hello").valid?
  end
end
```

The `test "desc" do` macro just defines a method named `test_desc` (spaces → underscores). Two macros with the same description raise at load time. A `test` block with no body is auto-skipped (reported as skipped, not passed).

```bash
bin/rails test                                  # all tests
bin/rails test test/models/article_test.rb      # one file
bin/rails test test/models/article_test.rb:6    # one line
bin/rails test test/models -n test_the_truth    # by name
bin/rails test test/models                       # whole dir
```

---

## setup / teardown

Run before/after **every** test in the class. Available as blocks, method-name symbols, or a defined `setup`/`teardown` method. Multiple registrations run in **registration order** (teardown runs in the order registered too — Rails does not reverse them).

```ruby
class ArticleTest < ActiveSupport::TestCase
  setup do                       # block form
    @article = articles(:one)    # fixture accessor
  end

  setup :load_defaults           # symbol form → calls #load_defaults

  def setup                      # method form (call super if subclassing)
    super
    @now = Time.current
  end

  teardown do
    Rails.cache.clear
  end

  private
    def load_defaults
      @category = categories(:news)
    end
end
```

Ordering: parent-class `setup` callbacks run before child-class ones; `teardown` after the test body. Registering the same hook multiple times is allowed and each runs.

---

## Transactional tests (data rollback)

By default each test runs inside a DB transaction that is **rolled back** when the test finishes, so fixtures/inserts never leak between tests. This is why tests don't need to clean up their own rows.

```ruby
class ArticleTest < ActiveSupport::TestCase
  self.use_transactional_tests = false   # disable — you must clean up manually
end
```

Notes / gotchas:
- Rollback happens on the connection; code that opens a **separate** connection (other thread/process, e.g. a real browser in system tests) won't see uncommitted data — system tests disable this.
- Nested transactions in your code become savepoints; `after_commit`/`after_rollback` callbacks may not fire as in production. Use `test_helper`'s transaction awareness or explicit tools to test commit callbacks.
- `self.use_instantiated_fixtures = true` pre-instantiates every fixture as an `@fixture_name` instance variable (legacy, off by default; the `fixtures(:name)` accessor is preferred).

---

## Testing validations

```ruby
test "title is required" do
  article = Article.new(title: nil)
  assert article.invalid?                                 # or: assert_not article.valid?
  assert_predicate article, :invalid?                     # nicer failure message
  assert_includes article.errors[:title], "can't be blank"
  assert_equal ["Title can't be blank"], article.errors.full_messages
  assert article.errors.of_kind?(:title, :blank)          # error type, not message text
end

test "valid record has no errors" do
  article = articles(:one)
  assert_predicate article, :valid?
  assert_empty article.errors
end

test "uniqueness" do
  dup = Article.new(slug: articles(:one).slug)
  assert dup.invalid?
  assert_includes dup.errors[:slug], "has already been taken"
end
```

`errors[:attr]` returns an array (empty if valid). `errors.full_messages` returns humanized strings. Prefer `of_kind?`/error symbols over exact message text so i18n changes don't break tests.

---

## Testing scopes, class/instance methods, enums

```ruby
test "published scope excludes drafts" do
  assert_includes Article.published, articles(:published)
  assert_not_includes Article.published, articles(:draft)
  assert_equal [articles(:published)], Article.published.to_a
end

test "instance method" do
  assert_equal "HELLO", articles(:one).shout
end

# enum status: { draft: 0, published: 1 }
test "enum" do
  article = articles(:draft)
  assert_predicate article, :draft?
  article.published!
  assert_predicate article, :published?
  assert_equal "published", article.status
  assert_includes Article.published, article
end
```

---

## Testing persistence, callbacks & DB effects

Use `assert_difference` / `assert_changes` to assert side effects of saving.

```ruby
test "create inserts a row" do
  assert_difference "Article.count", 1 do
    Article.create!(title: "New")
  end
end

test "destroy removes a row" do
  assert_difference "Article.count", -1 do
    articles(:one).destroy
  end
end

test "multiple counters at once" do
  assert_difference ["Article.count", "Comment.count"], 1 do
    articles(:one).comments.create!(body: "hi")   # +1 comment; article count via callback
  end
end

test "before_save callback normalizes title" do
  article = Article.create!(title: "  spaced  ")
  assert_equal "spaced", article.reload.title
end

test "state transition" do
  article = articles(:draft)
  assert_changes -> { article.status }, from: "draft", to: "published" do
    article.publish!
  end
end

test "counter cache" do
  assert_difference -> { articles(:one).reload.comments_count }, 1 do
    articles(:one).comments.create!(body: "hi")
  end
end
```

---

## Testing associations

```ruby
test "has_many comments" do
  article = articles(:one)
  assert_respond_to article, :comments
  assert_kind_of Comment, article.comments.first
  assert_difference -> { article.comments.count }, 1 do
    article.comments.create!(body: "x")
  end
end

test "dependent: :destroy cascades" do
  article = articles(:with_comments)
  assert_difference "Comment.count", -article.comments.count do
    article.destroy
  end
end

test "belongs_to loads without N+1" do
  assert_no_queries { articles(:one).author } if articles(:one).association(:author).loaded?
end
```

---

## Minitest core assertions

Every `assert_*` has a `refute_*` twin; Rails also aliases `refute` as `assert_not`. `msg` is always an optional trailing failure message.

| Assertion | Signature | Use |
|---|---|---|
| `assert` | `assert(test, msg=nil)` | `test` is truthy |
| `assert_not` / `refute` | `assert_not(test, msg=nil)` | `test` is falsy (nil/false) |
| `assert_equal` | `assert_equal(exp, act, msg=nil)` | `exp == act` |
| `assert_not_equal` / `refute_equal` | `assert_not_equal(exp, act, msg=nil)` | `exp != act` |
| `assert_nil` | `assert_nil(obj, msg=nil)` | `obj.nil?` |
| `assert_not_nil` / `refute_nil` | `assert_not_nil(obj, msg=nil)` | `!obj.nil?` |
| `assert_empty` | `assert_empty(obj, msg=nil)` | `obj.empty?` |
| `assert_not_empty` / `refute_empty` | `assert_not_empty(obj, msg=nil)` | `!obj.empty?` |
| `assert_includes` | `assert_includes(coll, obj, msg=nil)` | `coll.include?(obj)` |
| `assert_not_includes` / `refute_includes` | `assert_not_includes(coll, obj, msg=nil)` | `!coll.include?(obj)` |
| `assert_match` | `assert_match(matcher, obj, msg=nil)` | `matcher =~ obj` (Regexp/String) |
| `assert_no_match` / `refute_match` | `assert_no_match(matcher, obj, msg=nil)` | no match |
| `assert_instance_of` | `assert_instance_of(cls, obj, msg=nil)` | `obj.class == cls` (exact) |
| `assert_not_instance_of` | `assert_not_instance_of(cls, obj, msg=nil)` | class not exactly `cls` |
| `assert_kind_of` | `assert_kind_of(cls, obj, msg=nil)` | `obj.is_a?(cls)` (incl. subclasses) |
| `assert_not_kind_of` | `assert_not_kind_of(cls, obj, msg=nil)` | not a kind of `cls` |
| `assert_respond_to` | `assert_respond_to(obj, meth, msg=nil)` | `obj.respond_to?(meth)` |
| `assert_not_respond_to` / `refute_respond_to` | `assert_not_respond_to(obj, meth, msg=nil)` | doesn't respond |
| `assert_predicate` | `assert_predicate(obj, meth, msg=nil)` | `obj.send(meth)` is truthy (e.g. `:valid?`) |
| `assert_not_predicate` / `refute_predicate` | `assert_not_predicate(obj, meth, msg=nil)` | predicate falsy |
| `assert_operator` | `assert_operator(o1, op, o2, msg=nil)` | `o1.send(op, o2)` truthy (e.g. `:>`) |
| `assert_not_operator` / `refute_operator` | `assert_not_operator(o1, op, o2, msg=nil)` | operator falsy |
| `assert_same` | `assert_same(exp, act, msg=nil)` | same object identity (`equal?`) |
| `assert_not_same` / `refute_same` | `assert_not_same(exp, act, msg=nil)` | different identity |
| `assert_in_delta` | `assert_in_delta(exp, act, delta=0.001, msg=nil)` | `|exp-act| <= delta` (floats) |
| `assert_not_in_delta` / `refute_in_delta` | `assert_not_in_delta(exp, act, delta=0.001, msg=nil)` | outside delta |
| `assert_in_epsilon` | `assert_in_epsilon(exp, act, epsilon=0.001, msg=nil)` | relative-error tolerance |
| `assert_not_in_epsilon` / `refute_in_epsilon` | `assert_not_in_epsilon(exp, act, epsilon=0.001, msg=nil)` | outside epsilon |
| `assert_raises` | `assert_raises(*exp, match: nil) { }` | block raises one of `exp`; returns the exception |
| `assert_throws` | `assert_throws(sym, msg=nil) { }` | block `throw`s `sym` |
| `assert_output` | `assert_output(stdout=nil, stderr=nil) { }` | block writes matching stdout/stderr |
| `assert_silent` | `assert_silent { }` | block writes nothing to stdout/stderr |
| `assert_mock` | `assert_mock(mock)` | all `mock.expect`ations were met |
| `flunk` | `flunk(msg=nil)` | always fail (placeholder / guard) |
| `pass` | `pass(msg=nil)` | always pass (counts one assertion) |
| `skip` | `skip(msg=nil, bt=…)` | skip remainder of test, report as skipped |

Example with returned exception:

```ruby
error = assert_raises(ActiveRecord::RecordInvalid) { Article.create!(title: nil) }
assert_match(/Title can't be blank/, error.message)
```

---

## Rails Active Support / Active Record assertions

Added by `ActiveSupport::Testing::Assertions` and (for query counting) `ActiveRecord::Assertions::QueryAssertions` — both mixed into `ActiveSupport::TestCase`.

| Assertion | Signature | Use |
|---|---|---|
| `assert_difference` | `assert_difference(expressions, difference=1, msg=nil) { }` | expression(s) change by `difference`. Accepts String, lambda, Array, or Hash (`{expr => delta}`) |
| `assert_no_difference` | `assert_no_difference(expressions, msg=nil) { }` | expression(s) unchanged |
| `assert_changes` | `assert_changes(expression, msg=nil, from: UNTRACKED, to: UNTRACKED) { }` | value changes (optionally `from:`→`to:`); expr is String or proc |
| `assert_no_changes` | `assert_no_changes(expression, msg=nil, from: UNTRACKED) { }` | value stays the same |
| `assert_nothing_raised` | `assert_nothing_raised { }` | block raises nothing (rarely needed — a raise already fails the test) |
| `assert_raise` | `assert_raise(*exp, match: nil) { }` | alias of `assert_raises` |
| `assert_queries_count` | `assert_queries_count(count=nil, include_schema: false) { }` | exactly `count` SQL queries (any positive count when omitted) |
| `assert_no_queries` | `assert_no_queries(include_schema: false) { }` | zero SQL queries |
| `assert_queries_match` | `assert_queries_match(pattern, count: nil, include_schema: false) { }` | ≥1 (or `count`) queries match Regexp `pattern` |
| `assert_no_queries_match` | `assert_no_queries_match(pattern, include_schema: false) { }` | no query matches `pattern` |
| `assert_error_reported` | `assert_error_reported(error_class=StandardError) { }` | block reports an error via `Rails.error` |
| `assert_no_error_reported` | `assert_no_error_reported { }` | no error reported |

```ruby
assert_difference "Article.count" => 1, "Comment.count" => 2 do
  create_article_with_two_comments
end

assert_changes -> { article.reload.status }, from: "draft", to: "published" do
  article.publish!
end

assert_queries_count(1) { Article.published.load }
assert_no_queries { articles(:one).title }             # attribute access, no SQL
assert_queries_match(/SELECT .* FROM .articles./, count: 1) { Article.first }
```

---

## ActiveModel::Lint::Tests

Verifies a plain object conforms to the Active Model API required by Action Pack (form helpers, URL/partial lookup). It checks **semantics, not correctness** (e.g. `valid?` could always return `true` and still pass). `include` it and expose the object as `@model`.

```ruby
require "test_helper"

class TokenLintTest < ActiveSupport::TestCase
  include ActiveModel::Lint::Tests

  setup do
    @model = Token.new    # must respond to `to_model` returning a compliant object
  end
end
```

Generated `test_*` methods check the object responds to: `to_model`, `errors[]` (returns array), `model_name` (+ `.human/.singular/.plural`), `persisted?` (boolean), `to_key` (nil unless persisted, else enumerable), `to_param` (nil unless persisted), and `to_partial_path` (String). The easiest way to satisfy these is `include ActiveModel::Model` (or `ActiveModel::API`) in the class under test.

---

> [!WARNING] Gotchas & 8.1 changes
> - **Query assertions live in `ActiveRecord::Assertions::QueryAssertions`**, not `ActiveSupport::Testing::Assertions`. They're available in `ActiveSupport::TestCase` (which requires the AR frameworks in a Rails app) but not in a bare Minitest test. `include_schema:` (default `false`) controls whether `SCHEMA`/metadata queries are counted.
> - Prefer `assert_queries_count` / `assert_no_queries` over the older `assert_queries`/`assert_no_queries` argument styles from earlier Rails — the `*_count` names and `assert_queries_match` are the current API.
> - `assert_predicate model, :invalid?` gives a far better failure message than `assert model.invalid?` (shows the object). Same for `:valid?`.
> - Assert on `errors.of_kind?(:attr, :blank)` or error symbols rather than exact message strings so locale/i18n changes don't break tests.
> - Transactional rollback means `after_commit` callbacks don't run mid-test by default; assert commit-time behavior with dedicated tooling rather than expecting the callback inside the transaction.
> - `assert_nothing_raised` is usually redundant — any unhandled exception already fails the test; reserve it for clarifying intent around a specific block.
> - `assert_not` is Rails' alias for Minitest's `refute`; both are available. The `test "..." do` macro raises on duplicate descriptions and auto-skips empty bodies.
> - `self.use_instantiated_fixtures` and non-transactional tests (`self.use_transactional_tests = false`) are opt-outs — leave the transactional default on for speed and isolation.

---

## Key API — classes & methods

- [`ActiveSupport::TestCase`](https://api.rubyonrails.org/classes/ActiveSupport/TestCase.html) — base class; `test`, `setup`, `teardown`, fixture accessors.
- [`ActiveSupport::Testing::Assertions`](https://api.rubyonrails.org/classes/ActiveSupport/Testing/Assertions.html) — `assert_difference`, `assert_no_difference`, `assert_changes`, `assert_no_changes`, `assert_nothing_raised`, `assert_raise`, `assert_not`, `assert_error_reported`.
- [`ActiveRecord::Assertions::QueryAssertions`](https://api.rubyonrails.org/classes/ActiveRecord/Assertions/QueryAssertions.html) — `assert_queries_count`, `assert_no_queries`, `assert_queries_match`, `assert_no_queries_match`.
- [`ActiveModel::Lint::Tests`](https://api.rubyonrails.org/classes/ActiveModel/Lint/Tests.html) — API-conformance test suite for custom models.
- [`ActiveModel::Errors`](https://api.rubyonrails.org/classes/ActiveModel/Errors.html) — `[]`, `full_messages`, `of_kind?`, `added?`, `empty?`.
- [`ActiveRecord::TestFixtures`](https://api.rubyonrails.org/classes/ActiveRecord/TestFixtures.html) — `use_transactional_tests`, `use_instantiated_fixtures`, `fixtures`.
- [Minitest::Assertions](https://docs.seattlerb.org/minitest/Minitest/Assertions.html) — the full core catalog above.

---

## See also

- `30-testing.md` — testing overview, runner, test types.
- `30f-fixtures.md` — fixtures, accessors, `use_instantiated_fixtures`.
- `07-validations.md` — validations reference (what you assert against).
- `08-callbacks.md` — lifecycle callbacks (what you test firing).
- `09-associations.md` — associations (what you test loading/cascading).
