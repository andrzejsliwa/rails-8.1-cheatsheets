# Fixtures

**Rails 8.1** — Fixtures: sample test data as YAML, one file per table, auto-loaded into the test database before each test. Covers YAML syntax, ERB, associations (belongs_to/has_many/HABTM/polymorphic/self-referential), `$LABEL`, enums, composite keys, file/binary fixtures, Active Storage & Action Text, accessors, and config.
Official guide: <https://guides.rubyonrails.org/testing.html> (Fixtures) · API: <https://api.rubyonrails.org/classes/ActiveRecord/FixtureSet.html>

Fixtures are a way of organizing sample data to test against. They are **database-independent**, written in **YAML**, and live in `test/fixtures/` — **one file per table** (`users.yml` → `users` table). They are loaded straight into the DB via bulk `INSERT`, **skipping model validations and callbacks**.

---

## How fixtures work

At the start of a fixture-backed test run, Rails does three things per fixture file:

1. **Remove** any existing data from the table matching the file name.
2. **Load** the fixture data into the table (bulk insert, no AR object instantiation by default).
3. **Dump** the fixture data into an **accessor method** named after the table (`users(:david)`).

By default every fixture file in `test/fixtures/**/*.yml` is loaded (`fixtures :all`). Fixtures are wrapped in a transaction that is **rolled back after each test** (`use_transactional_tests = true`), so tests never permanently mutate the data.

---

## Basic YAML syntax

```yaml
# test/fixtures/web_sites.yml
# lo & behold! I am a YAML comment!
rubyonrails:
  id: 1
  name: Ruby on Rails
  url: http://www.rubyonrails.org

google:
  id: 2
  name: Google
  url: http://www.google.com
```

Each top-level key is a **label** (the fixture name). Indented `key: value` pairs are column values. Records are separated by blank lines. Comments use `#`.

### Omitting the id (recommended)

Leave out `id:` and Rails derives a **stable, deterministic** id from the label via `ActiveRecord::FixtureSet.identify(label)` — a CRC32 hash producing an integer `< 2**30`. This lets you wire foreign keys **by label** without ever hardcoding ids.

```yaml
# test/fixtures/users.yml
david:
  name: David Heinemeier Hansson
  birthday: 1979-10-15
  profession: Systems development

steve:
  name: Steve Ross Kellock
  birthday: 1974-09-27
  profession: guy with keyboard
```

**Autofilled timestamps**: if the table has `created_at`/`created_on`/`updated_at`/`updated_on`, they default to `Time.now` unless you set them explicitly.

---

## Special keys: `DEFAULTS` and `_fixture`

Use a YAML anchor/merge for shared attributes. `DEFAULTS` is conventional but any anchor works:

```yaml
DEFAULTS: &DEFAULTS
  created_on: <%= 3.weeks.ago.to_fs(:db) %>
  admin: false

first:
  name: Smurf
  <<: *DEFAULTS

second:
  name: Fraggle
  <<: *DEFAULTS
  admin: true          # override
```

`_fixture` is a **reserved config record** (not inserted): set the model class and ignore anchor-only records.

```yaml
_fixture:
  model_class: User        # used esp. by `rails db:fixtures:load` outside tests
  ignore:
    - base                 # don't insert the `base` anchor record

base: &base
  admin: false

admin:
  <<: *base
  admin: true
```

---

## ERB in fixtures

Fixture files are run through ERB before being parsed as YAML — `<%= %>` and `<% %>` both work.

Generate many records with a loop:

```yaml
<% 1000.times do |n| %>
user_<%= n %>:
  username: <%= "user#{n}" %>
  email: <%= "user#{n}@example.com" %>
<% end %>
```

Inject dynamic values (use sparingly — dynamic values are a code smell):

```yaml
photo:
  name: kitten.png
  sha: <%= file_sha 'files/kitten.png' %>
```

### Helper methods via `context_class`

ERB in fixtures evaluates inside `ActiveRecord::FixtureSet.context_class`. Mix a module into it to expose helpers (put this in `test_helper.rb`):

```ruby
module FixtureFileHelpers
  def file_sha(path)
    OpenSSL::Digest::SHA256.hexdigest(File.read(Rails.root.join("test/fixtures", path)))
  end
end
ActiveRecord::FixtureSet.context_class.include FixtureFileHelpers
```

Helpers defined this way are shared across all fixtures. (Methods defined *inside* one fixture file are **not** visible to other fixtures, preventing inter-test coupling.)

---

## Associations

### belongs_to / has_many by label

Reference the **label** of the associated fixture; Rails resolves it to the hashed foreign key. Cross-file references are fine.

```yaml
# test/fixtures/categories.yml
web_frameworks:
  name: Web Frameworks
```

```yaml
# test/fixtures/articles.yml
first:
  title: Welcome to Rails!
  category: web_frameworks    # sets category_id via identify(:web_frameworks)
```

Bidirectional example:

```yaml
# pirates.yml
reginald:
  name: Reginald the Pirate
  monkey: george

# monkeys.yml
george:
  name: George the Monkey
  pirate: reginald
```

### HABTM / has_many :through — inline list

List associated labels comma-separated on the owning fixture; Rails populates the **join table automatically** — no join-table fixture file needed.

```yaml
# monkeys.yml
george:
  name: George the Monkey
  fruits: apple, orange, grape

# fruits.yml
apple:
  name: apple
orange:
  name: orange
grape:
  name: grape
```

If you *do* need explicit join-table rows (e.g. join model with extra columns), create the join fixture file and reference both sides by label:

```yaml
# monkeys_fruits.yml  (plain HABTM join table)
george_apple:
  monkey: george
  fruit: apple
```

### Polymorphic belongs_to

Give the label **plus the class name in parentheses**: `record: label (ClassName)`. Rails sets both the `_id` and `_type` columns.

```yaml
# comments.yml
apple:
  name: apple
  eater: george (Monkey)      # eater_id + eater_type = "Monkey"
```

Active Storage / Action Text use the same `record: first (Article)` form.

### Self-referential (ordered fixtures)

For tree/self-referential rows with FK constraints, use an **ordered map** (`!omap`) so parents load before children, and set explicit ids:

```yaml
--- !omap
- parent:
    id: 1
    parent_id: NULL
    title: Parent
- child:
    id: 2
    parent_id: 1
    title: Child
```

---

## `$LABEL` interpolation

Inside a fixture, `$LABEL` is replaced with that record's label — handy for deriving unique values.

```yaml
geeksomnia:
  name: Geeksomnia's Account
  subdomain: $LABEL              # => "geeksomnia"
  email: $LABEL@example.com      # => "geeksomnia@example.com"
```

---

## Enums

Use the **enum label** (not the integer) directly in the fixture:

```ruby
class Article < ApplicationRecord
  enum :status, { draft: 0, published: 1, archived: 2 }
end
```

```yaml
first:
  title: Welcome
  status: published        # stored as 1
```

---

## Composite primary keys

For composite keys, resolve the associated id-tuple with `ActiveRecord::FixtureSet.composite_identify(label, primary_key)`:

```yaml
# books.yml
alices_adventure_in_wonderland:
  author_id: <%= ActiveRecord::FixtureSet.identify(:lewis_carroll) %>
  title: "Alice's Adventures in Wonderland"

# book_orders.yml
alices_adventure_in_wonderland_in_books:
  author: lewis_carroll
  book_id: <%= ActiveRecord::FixtureSet.composite_identify(
             :alices_adventure_in_wonderland, Book.primary_key)[:id] %>
  shop: book_store
  order_id: <%= ActiveRecord::FixtureSet.composite_identify(
             :books, Order.primary_key)[:id] %>
```

`identify` also takes a column-type arg — e.g. `ActiveRecord::FixtureSet.identify(:boaty_mcboatface, :uuid)` returns an RFC 4122 v5 (SHA-1) UUID for `uuid` primary keys.

---

## Binary & file fixtures

`file_fixture(name)` returns a `Pathname` into `file_fixture_path` (default `test/fixtures/files/`), for reading raw file bytes in tests:

```ruby
# reads test/fixtures/files/dog.png
blob = file_fixture("dog.png").read
assert_equal "image/png", Marcel::MimeType.for(blob)
```

```ruby
class ActiveSupport::TestCase
  self.file_fixture_path = "test/fixtures/files"   # customize location
end
```

Binary column data in a YAML fixture — read bytes via ERB:

```yaml
flowers:
  name: nature
  data: <%= File.read(Rails.root.join("test/fixtures/files/nature.jpg")).inspect %>
```

---

## Active Storage fixtures

Create blob rows with `ActiveStorage::FixtureSet.blob` (yields a YAML fragment), then attach polymorphically. Files are looked up in `file_fixture_path`.

```yaml
# test/fixtures/active_storage/blobs.yml
first_thumbnail_blob: <%= ActiveStorage::FixtureSet.blob filename: "first.png" %>
```

```yaml
# test/fixtures/active_storage/attachments.yml
first_thumbnail_attachment:
  name: thumbnail
  record: first (Article)
  blob: first_thumbnail_blob
```

<https://api.rubyonrails.org/classes/ActiveStorage/FixtureSet.html>

## Action Text fixtures

Rich text is stored in `action_text_rich_texts`; reference the owning record polymorphically:

```yaml
# test/fixtures/action_text/rich_texts.yml
first_content:
  record: first (Article)
  name: content
  body: <div>Hello, from <strong>a fixture</strong></div>
```

---

## Accessing fixtures in tests

Fixtures are exposed as a method named after the table:

```ruby
class WebSiteTest < ActiveSupport::TestCase
  test "find one" do
    assert_equal "Ruby on Rails", web_sites(:rubyonrails).name
  end

  test "find several -> array" do
    assert_equal 2, web_sites(:rubyonrails, :google).length
  end

  test "no args -> all" do
    assert_equal 2, web_sites.length
  end
end
```

`web_sites(:rubyonrails)` returns a **real, loaded `WebSite` Active Record object**. Generic accessor: `fixture(:web_sites, :rubyonrails)`. Instance-variable style (`@rubyonrails`) requires `self.use_instantiated_fixtures = true`.

Rename the accessor (e.g. when class name ≠ table) with `fixture_accessor`, or the accessor is set implicitly by `set_fixture_class`.

---

## Configuration options

| Option / method | Default | Purpose |
|---|---|---|
| `fixtures :all` | on (in generated `test_helper.rb`) | Load every file in `fixture_paths`. |
| `fixtures :users, :articles` | — | Load only the named fixture sets for this test class. |
| `ActiveRecord::TestFixtures.fixture_paths` | `["test/fixtures"]` | **Array** of dirs to load fixtures from (8.x; replaced singular `fixture_path`). Set in `test_helper.rb`. |
| `set_fixture_class users: Customer` | — | Map a fixture file to a non-conventional model class. |
| `self.fixture_class_names` | `{}` | Hash form of the same mapping (`self.fixture_class_names["users"] = "Customer"`). |
| `_fixture: { model_class: User }` | — | Per-file model class (in YAML; used by `db:fixtures:load`). |
| `self.use_transactional_tests` | `true` | Wrap each test in a rolled-back transaction. Set `false` to disable (data persists — must clean up yourself). |
| `self.use_instantiated_fixtures` | `false` | Also build `@label` / `@table['label']` instance vars. `:no_instances` builds only the hash. Slower. |
| `self.pre_loaded_fixtures` | `false` | With instantiated fixtures, load all rows once up front for speed. Requires transactional tests. |
| `ActiveSupport::TestCase.file_fixture_path` | `test/fixtures/files` | Dir for `file_fixture`. |

Load fixtures into the **development/prod DB** (not just tests):

```bash
bin/rails db:fixtures:load                          # all
bin/rails db:fixtures:load FIXTURES=users,articles  # subset
bin/rails db:fixtures:load FIXTURES_DIR=custom       # different dir under db/fixtures
```

---

## Key API — classes & methods

- **`ActiveRecord::FixtureSet`** — the fixture engine. <https://api.rubyonrails.org/classes/ActiveRecord/FixtureSet.html>
  - `.identify(label, column_type = :integer)` — deterministic id (CRC32, `< 2**30`; or SHA-1 UUID for `:uuid`). <https://api.rubyonrails.org/classes/ActiveRecord/FixtureSet.html#method-c-identify>
  - `.composite_identify(label, key)` — id-tuple for composite primary keys.
  - `.context_class` — module ERB in fixtures evaluates against; `include` helpers here.
  - `.create_fixtures`, `.reset_cache` — low-level loading.
- **`ActiveRecord::TestFixtures`** — the test-side concern: `fixtures`, `set_fixture_class`, `fixture_paths`, `use_transactional_tests`, `use_instantiated_fixtures`, `pre_loaded_fixtures`, `file_fixture`, `fixture_accessor`. <https://api.rubyonrails.org/classes/ActiveRecord/TestFixtures.html>
- **`ActiveStorage::FixtureSet`** — `.blob(filename:, ...)` for blob fixtures. <https://api.rubyonrails.org/classes/ActiveStorage/FixtureSet.html>

---

## Gotchas & 8.1 notes

- **Validations & callbacks are skipped.** Fixtures bulk-`INSERT` straight into the DB — `before_save`, `validates`, `has_secure_password` digesting, `normalizes`, etc. do **not** run. Set derived columns explicitly (e.g. precompute a `BCrypt` digest via ERB).
- **`fixture_paths` (plural, array) replaced the singular `fixture_path`** — the old `self.fixture_path = "..."` accessor is removed in modern Rails; use `self.fixture_paths = ["test/fixtures"]`.
- **Id-hash collisions**: `identify` hashes to `< 2**30`, so two distinct labels can theoretically collide, causing FK mismatches or PK violations. Rare, but if you see phantom duplicate-key errors, assign explicit ids.
- **Changing a label changes its id.** Any fixture referenced by explicit `identify(:old_label)` calls or external data breaks when you rename the label — the FK no longer lines up. Prefer label references everywhere so renames stay consistent.
- **One file per table, not per model.** STI subclasses share one file named after the base-class table; use a `type:` column and/or `set_fixture_class` to place rows.
- **ERB runs before YAML parsing** — a raw `%` or unescaped `:` from ERB output can corrupt the YAML; quote/`.inspect` interpolated strings.
- **Non-transactional tests** (`use_transactional_tests = false`) leave fixture rows in the DB between tests — you own cleanup, and ordering can leak state.
- **`_fixture` and anchor-only records** (`&anchor`) must be listed under `_fixture: ignore:` or they get inserted as real rows.
- Polymorphic/Active Storage/Action Text fixtures need the **`record: label (ClassName)`** form — omitting the class leaves `*_type` NULL.

---

## See also

- `30-testing.md` — testing overview, base classes, running tests, parallelization.
- `30a-testing-models.md` — model tests that consume these fixtures.
- `24-active-storage.md` — attachments, blobs, variants.
- `23-action-text.md` — rich text and Trix.
