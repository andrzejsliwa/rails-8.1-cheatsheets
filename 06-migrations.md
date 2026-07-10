# Active Record Migrations

**Rails 8.1** · Versioned schema changes: generators, column types, reversibility, indexes, foreign keys, seeds.
Guide: https://guides.rubyonrails.org/active_record_migrations.html

Migrations are Ruby classes describing schema deltas, tracked in `schema_migrations`. Files live in `db/migrate/` named `YYYYMMDDHHMMSS_description.rb`.

## Generators

```bash
bin/rails g migration AddPartNumberToProducts part_number:string
bin/rails g migration AddDetailsToProducts part_number:string:index price:decimal{10,2}
bin/rails g migration RemoveNameFromUsers name:string
bin/rails g migration CreateProducts name:string 'price:decimal{10,2}'
bin/rails g migration AddUserRefToProducts user:references          # belongs_to + FK + index
bin/rails g migration CreateJoinTableCustomerProduct customer product
bin/rails g model Product name:string category:references
```

Magic names Rails understands: `AddXToY`, `RemoveXFromY`, `CreateY`, `AddUserRefToY`, `CreateJoinTable...`. All auto-generate a reversible `change`.

## Anatomy — change / up / down

```ruby
class CreateProducts < ActiveRecord::Migration[8.1]
  def change
    create_table :products do |t|
      t.string  :name, null: false
      t.decimal :price, precision: 10, scale: 2, default: 0
      t.references :category, null: false, foreign_key: true
      t.timestamps
    end
  end
end
```

Use `up`/`down` when a change is not auto-reversible:

```ruby
def up
  execute "UPDATE products SET price = 0 WHERE price IS NULL"
  change_column_null :products, :price, false
end

def down
  change_column_null :products, :price, true
end
```

`reversible` blocks and `revert` let you mix declarative + imperative:

```ruby
def change
  reversible do |dir|
    dir.up   { execute "..." }
    dir.down { execute "..." }
  end
  revert do
    # inverse of another migration's operations
  end
end
```

## Column types

| Type | Notes |
|------|-------|
| `:string` | limit 255 default (varchar) |
| `:text` | long text |
| `:integer`, `:bigint` | `:bigint` default for PK/FK |
| `:float`, `:decimal` | `:decimal` for money (`precision:`, `scale:`) |
| `:boolean` | |
| `:date`, `:time`, `:datetime` | |
| `:binary`, `:blob` | |
| `:json`, `:jsonb` | jsonb PostgreSQL |
| `:uuid` | PostgreSQL |
| `:virtual` | generated columns (`type:`, `as:`, `stored:`) |

Column options: `null:`, `default:`, `limit:`, `precision:`, `scale:`, `comment:`, `if_not_exists:`, `index: true`, `collation:`.

## Table / column operations

```ruby
create_table :x, id: :uuid, primary_key: :guid, if_not_exists: true
create_table :x, id: false                  # no PK (join/composite)
create_join_table :customers, :products      # customers_products
drop_table :products
rename_table :old, :new

add_column    :products, :sku, :string, null: false, default: ""
change_column :products, :price, :decimal, precision: 12, scale: 2  # NOT reversible
change_column_null    :products, :name, false
change_column_default :products, :qty, from: nil, to: 0
rename_column :products, :sku, :part_number
remove_column :products, :sku, :string       # supply type/opts for reversibility
```

## Indexes

```ruby
add_index :products, :name
add_index :products, [:a, :b], unique: true, name: "idx_ab"
add_index :products, :email, unique: true, where: "active", algorithm: :concurrently
add_index :docs, :body, using: :gin           # PostgreSQL
remove_index :products, :name
remove_index :products, column: [:a, :b]
```

`algorithm: :concurrently` (PostgreSQL) needs `disable_ddl_transaction!` at the top of the migration.

## Foreign keys & references

```ruby
add_reference :products, :supplier, foreign_key: true, index: true
add_reference :products, :taggable, polymorphic: true      # *_type + *_id
add_belongs_to :products, :user, foreign_key: true         # alias

add_foreign_key :articles, :authors
add_foreign_key :articles, :users, column: :author_id, on_delete: :cascade,
                primary_key: "id", validate: false
remove_foreign_key :articles, :authors
remove_foreign_key :articles, column: :author_id
```

## Running & reversibility

```bash
bin/rails db:migrate                 # up to latest, dumps schema
bin/rails db:migrate VERSION=2024...
bin/rails db:rollback STEP=3
bin/rails db:migrate:redo STEP=1
bin/rails db:migrate:up   VERSION=...
bin/rails db:migrate:down VERSION=...
```

Irreversible → raise `ActiveRecord::IrreversibleMigration` in `down`, or use `up`/`down`.

## strong_migrations note

Not built in. The community gem [`strong_migrations`](https://github.com/ankane/strong_migrations) catches unsafe operations (adding a NOT NULL column with default on large tables, `change_column` type changes, non-concurrent indexes, backfills in the same migration as a schema change) and suggests safe rewrites. Recommended for zero-downtime deploys on Postgres/MySQL.

## Seeds

`db/seeds.rb` runs via `bin/rails db:seed` (and `db:setup`, `db:prepare` on fresh DBs):

```ruby
["Action", "Comedy"].each { |n| Category.find_or_create_by!(name: n) }
Category.insert_all([{name: "Drama"}, {name: "Sci-Fi"}]) # fast, no callbacks
```

**Key API — classes & methods**
- [`ActiveRecord::Migration`](https://api.rubyonrails.org/classes/ActiveRecord/Migration.html) — `change`, `up`, `down`, `reversible`, `revert`, `disable_ddl_transaction!`.
- [`ActiveRecord::ConnectionAdapters::SchemaStatements`](https://api.rubyonrails.org/classes/ActiveRecord/ConnectionAdapters/SchemaStatements.html) — `create_table`, `add_column`, `add_index`, `add_foreign_key`, `add_reference`.
- [`ActiveRecord::ConnectionAdapters::TableDefinition`](https://api.rubyonrails.org/classes/ActiveRecord/ConnectionAdapters/TableDefinition.html) — `t.string`, `t.references`, `t.timestamps`.

**Gotchas & 8.1 changes**
> - `Migration[8.1]` version pin controls behavior compatibility — never lower it retroactively.
> - `change_column` (type change) and raw `execute` are **not** auto-reversible; provide `down` or `reversible`.
> - **MySQL `t.unsigned_float` / `t.unsigned_decimal` were removed in 8.1** — use `unsigned: true` on `:float`/`:decimal` instead.
> - Generated `schema.rb` now lists **columns alphabetically** (8.1); do a one-time schema regenerate on upgrade.
> - Backfilling data in a schema migration locks large tables — separate into a data migration or use `strong_migrations`.

**See also**
- `05-activerecord-basics.md` · `09-associations.md` · `12-advanced-activerecord.md`
