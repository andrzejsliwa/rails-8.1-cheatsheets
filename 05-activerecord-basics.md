# Active Record Basics

**Rails 8.1** · CRUD, conventions, connection, and `bin/rails db:*` tasks for the ORM layer.
Guide: https://guides.rubyonrails.org/active_record_basics.html

Active Record is the M in MVC: an ORM mapping classes to tables, instances to rows, and attributes to columns. Default adapter in Rails 8.1 is **SQLite3**.

## Naming & schema conventions

| Concept | Convention | Example |
|---------|-----------|---------|
| Model class | Singular, CamelCase | `BookClub` |
| Table | Plural, snake_case | `book_clubs` |
| Primary key | `id` (bigint) | |
| Foreign key | `singularized_table_id` | `book_club_id` |
| Join table (HABTM) | Both tables, alpha order | `authors_books` |
| Timestamps | `created_at`, `updated_at` | auto-managed |
| Optimistic lock | `lock_version` (integer) | |
| STI type column | `type` (string) | |
| Counter cache | `<assoc>_count` | `comments_count` |

Override conventions:

```ruby
class Product < ApplicationRecord
  self.table_name  = "my_products"
  self.primary_key = "product_id"
  self.implicit_order_column = "created_at" # order-dependent finders (8.1)
end
```

## CRUD

```ruby
# Create
user = User.new(name: "Ada")           # unsaved
user.save                               # INSERT, returns true/false
user = User.create(name: "Ada")         # new + save
User.create!(name: "Ada")               # raises RecordInvalid on failure
User.create([{name: "A"}, {name: "B"}]) # bulk

# Read
User.find(1)                            # by PK, raises RecordNotFound
User.find([1, 2])                       # array of records
User.find_by(name: "Ada")               # first match or nil
User.find_by!(name: "Ada")              # raises if none
User.first; User.last; User.take        # take = no ordering
User.all                                # Relation (lazy)
User.where(active: true).order(:name)

# Update
user.update(name: "Grace")              # assign + save, true/false
user.update!(name: "Grace")             # raises on failure
user.name = "Grace"; user.save
User.update(1, name: "X")               # by id
User.update_all(active: false)          # single UPDATE, skips validations/callbacks

# Delete
user.destroy                            # runs callbacks, returns record
user.destroy!                           # raises on failure
User.destroy_by(active: false)          # find + destroy each
User.delete(1)                          # single DELETE, no callbacks
User.delete_all                         # bulk DELETE, no callbacks
```

`save`/`update` return `false` on validation failure; bang methods raise `ActiveRecord::RecordInvalid`.

## Persistence state helpers

```ruby
user.new_record?   # true before save
user.persisted?    # true if saved and not destroyed
user.destroyed?
user.reload        # reload from DB, discards changes
user.previously_new_record?
```

## Connection

Configured in `config/database.yml` (per-environment). Rails 8.1 default:

```yaml
default: &default
  adapter: sqlite3
  pool: <%= ENV.fetch("RAILS_MAX_THREADS") { 5 } %>
  timeout: 5000
development:
  <<: *default
  database: storage/development.sqlite3
```

```ruby
ActiveRecord::Base.connection            # current adapter connection
ApplicationRecord.connection_db_config   # DatabaseConfig object
ActiveRecord::Base.connection_pool.stat
```

## Schema dump

```ruby
# config/application.rb — :ruby (default) or :sql
config.active_record.schema_format = :ruby
```

- `:ruby` → `db/schema.rb` (portable). **8.1: columns dumped alphabetically.**
- `:sql` → `db/structure.sql` (adapter-specific, for DB features Ruby can't express).

## `bin/rails db:*` tasks

```bash
bin/rails db:create            # create databases from config
bin/rails db:drop
bin/rails db:migrate           # run pending migrations, dump schema
bin/rails db:rollback STEP=2
bin/rails db:migrate:status
bin/rails db:schema:load       # load schema.rb into empty DB (fast)
bin/rails db:schema:dump
bin/rails db:seed              # run db/seeds.rb
bin/rails db:setup             # create + schema:load + seed
bin/rails db:reset             # drop + setup
bin/rails db:prepare           # create if needed, migrate/load, seed if fresh
bin/rails db:version
bin/rails db:fixtures:load
bin/rails runner "puts User.count"
```

Use `db:schema:load` for fresh setups (not `db:migrate` from zero). Use `db:prepare` in deploy/CI — idempotent.

**Key API — classes & methods**
- [`ActiveRecord::Base`](https://api.rubyonrails.org/classes/ActiveRecord/Base.html) — root of every model (via `ApplicationRecord`).
- [`ActiveRecord::Persistence`](https://api.rubyonrails.org/classes/ActiveRecord/Persistence.html) — `save`, `save!`, `update`, `destroy`, `create`, `update_all`, `delete_all`.
- [`ActiveRecord::FinderMethods`](https://api.rubyonrails.org/classes/ActiveRecord/FinderMethods.html) — `find`, `find_by`, `first`, `last`, `take`, `exists?`.
- [`ActiveRecord::ModelSchema`](https://api.rubyonrails.org/classes/ActiveRecord/ModelSchema.html) — `table_name`, `primary_key`, `columns`, `implicit_order_column`.

**Gotchas & 8.1 changes**
> - **Schema columns now sorted alphabetically** in `schema.rb` — expect a large diff on first `db:migrate` after upgrading; commit it once.
> - **Order-dependent finders deprecated**: `.first`/`.last`/`.second` without an explicit `order` (and no `implicit_order_column`) emit a deprecation warning. Add `.order(:id)` or set `implicit_order_column`.
> - `update_all`/`delete_all` skip validations, callbacks, and `updated_at`. Use `touch_all` if you need timestamps.
> - `create` (non-bang) silently returns an unsaved record on validation failure — check `persisted?`.

**See also**
- `06-migrations.md` · `07-validations.md` · `09-associations.md` · `10-query-interface.md` · `12-advanced-activerecord.md`
