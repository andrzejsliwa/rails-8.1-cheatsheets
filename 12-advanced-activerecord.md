# Advanced Active Record

**Rails 8.1** · PostgreSQL types, multiple databases & sharding, encryption, composite primary keys.
Guides: https://guides.rubyonrails.org/active_record_postgresql.html · https://guides.rubyonrails.org/active_record_multiple_databases.html · https://guides.rubyonrails.org/active_record_encryption.html · https://guides.rubyonrails.org/active_record_composite_primary_keys.html

## PostgreSQL types

```ruby
create_table :items do |t|
  t.jsonb    :settings, default: {}
  t.uuid     :external_id
  t.inet     :ip
  t.cidr     :network
  t.macaddr  :mac
  t.string   :tags, array: true, default: []
  t.integer  :scores, array: true
  t.daterange :duration
  t.numrange  :price_band
  t.tsrange   :availability
  t.interval  :length
  t.money     :amount
  t.point     :location
  t.bit       :flags, limit: 8
  t.enum      :status, enum_type: "order_status", default: "pending"  # native enum
end
```

```ruby
# Array queries
Item.where("? = ANY(tags)", "sale")
Item.where("tags @> ARRAY[?]::varchar[]", ["a", "b"])
# JSONB
Item.where("settings ->> 'theme' = ?", "dark")
Item.where("settings @> ?", { premium: true }.to_json)
# store_accessor over jsonb
class Item < ApplicationRecord
  store_accessor :settings, :theme, :locale
end
```

Native enum type via migration: `create_enum :order_status, %w[pending shipped]`, then `t.enum :status, enum_type: "order_status"`. Full-text search: `to_tsvector`/`to_tsquery` in `where`.

## Multiple databases

### Config (`config/database.yml`) — 3-tier

```yaml
production:
  primary:
    database: my_primary
    adapter: postgresql
  primary_replica:
    database: my_primary
    adapter: postgresql
    replica: true
  animals:
    database: my_animals
    adapter: postgresql
    migrations_paths: db/animals_migrate
  animals_replica:
    database: my_animals
    replica: true
```

### connects_to

```ruby
class ApplicationRecord < ActiveRecord::Base
  primary_abstract_class
  connects_to database: { writing: :primary, reading: :primary_replica }
end

class AnimalsRecord < ApplicationRecord
  self.abstract_class = true
  connects_to database: { writing: :animals, reading: :animals_replica }
end

class Dog < AnimalsRecord; end   # uses animals DB
```

Connect via **abstract classes**, not per-model — connections are pooled and multiply otherwise.

### connected_to (manual switching)

```ruby
ActiveRecord::Base.connected_to(role: :reading) { User.first }        # replica
ActiveRecord::Base.connected_to(role: :writing) { User.create!(...) }
ActiveRecord::Base.connected_to(role: :reading, prevent_writes: true) { ... }
AnimalsRecord.connected_to(role: :reading) { Dog.first }              # granular
```

### Horizontal sharding

```ruby
class ShardRecord < ApplicationRecord
  self.abstract_class = true
  connects_to shards: {
    default:   { writing: :primary,       reading: :primary_replica },
    shard_one: { writing: :primary_shard_one, reading: :primary_shard_one_replica }
  }
end

ShardRecord.connected_to(role: :writing, shard: :shard_one) { Person.create! }
```

Automatic shard switching (per-request):

```ruby
config.active_record.shard_selector = { lock: true, class_name: "ShardRecord" }
config.active_record.shard_resolver = ->(request) { Tenant.find_by!(host: request.host).shard }
```

### Read replicas — automatic role switching

```bash
bin/rails g active_record:multi_db   # generates the middleware initializer
```

```ruby
config.active_record.database_selector = { delay: 2.seconds }
config.active_record.database_resolver = ActiveRecord::Middleware::DatabaseSelector::Resolver
config.active_record.database_resolver_context =
  ActiveRecord::Middleware::DatabaseSelector::Resolver::Session
```

GET/HEAD → replica; POST/PUT/PATCH/DELETE and reads within `delay` of a write → primary ("read your own write").

### db:*:<name> tasks

```bash
bin/rails db:create:animals
bin/rails db:migrate:animals
bin/rails db:rollback:animals
bin/rails db:schema:dump:animals
bin/rails db:setup:animals
bin/rails g migration CreateDogs name:string --database animals   # → db/animals_migrate
```

Cross-cluster associations need `disable_joins: true` (see `09-associations.md`). Set `database_tasks: false` on external DBs Rails shouldn't manage.

## Active Record Encryption

Encrypts attribute values at rest (application-level), transparently decrypting on read.

```bash
bin/rails db:encryption:init   # prints keys for credentials
```

```yaml
# config/credentials.yml.enc (via bin/rails credentials:edit)
active_record_encryption:
  primary_key: ...
  deterministic_key: ...
  key_derivation_salt: ...
```

```ruby
class Article < ApplicationRecord
  encrypts :content                                   # non-deterministic (default)
  encrypts :email, deterministic: true                # queryable, same input→same ciphertext
  encrypts :token, downcase: true
  encrypts :name, ignore_case: true                   # case-insensitive queries
end

Article.create!(email: "a@b.c")
Article.find_by(email: "a@b.c")   # only works with deterministic: true
```

Config:

```ruby
config.active_record.encryption.support_unencrypted_data = true   # read legacy plaintext
config.active_record.encryption.extend_queries = true
config.active_record.encryption.encrypt_fixtures = true
```

- **Deterministic** encryption is queryable (`find_by`, unique indexes) but leaks equality. **Non-deterministic** is more secure but not searchable.
- Encrypted columns need enough length for ciphertext + metadata (roughly the base overhead of the encryption envelope) — use `:text`.
- Key rotation supported via multiple keys; the newest encrypts, all decrypt.

## Composite primary keys

```ruby
class Order < ApplicationRecord
  self.primary_key = [:shop_id, :id]
end
# migration:
create_table :orders, primary_key: [:shop_id, :id] do |t|
  t.integer :shop_id
  t.bigint  :id
end
```

```ruby
Order.find([shop_id, id])          # find by composite key (array)
order.id                           # => [shop_id, id]  (composite id)
Order.where(shop_id: 1, id: 2)

# Associations with composite FKs use :query_constraints
class BookReview < ApplicationRecord
  belongs_to :book, query_constraints: [:author_id, :book_id]
end
```

**Key API — classes & methods**
- [`ActiveRecord::ConnectionHandling#connects_to`](https://api.rubyonrails.org/classes/ActiveRecord/ConnectionHandling.html#method-i-connects_to) · `#connected_to` · `#connected_to_many`
- [`ActiveRecord::Middleware::DatabaseSelector`](https://api.rubyonrails.org/classes/ActiveRecord/Middleware/DatabaseSelector.html) · [`::ShardSelector`](https://api.rubyonrails.org/classes/ActiveRecord/Middleware/ShardSelector.html)
- [`ActiveRecord::Encryption::EncryptableRecord#encrypts`](https://api.rubyonrails.org/classes/ActiveRecord/Encryption/EncryptableRecord/ClassMethods.html#method-i-encrypts)
- [`ActiveRecord::Store#store_accessor`](https://api.rubyonrails.org/classes/ActiveRecord/Store/ClassMethods.html)
- Composite keys: [`ActiveRecord::ModelSchema#primary_key=`](https://api.rubyonrails.org/classes/ActiveRecord/ModelSchema/ClassMethods.html)

**Gotchas & 8.1 changes**
> - **SQLite3 `:retries` option was removed in 8.1** — configure busy handling via `timeout`/`journal_mode` in `database.yml` instead.
> - **MySQL `:unsigned_float` / `:unsigned_decimal` removed in 8.1** — use `unsigned: true` on `:float`/`:decimal`.
> - Connect models through **abstract classes** with `connects_to`; per-model connections exhaust the pool.
> - Deterministic encryption is required for `find_by`/unique indexes but is less secure — never use it for high-entropy secrets you only ever read by PK.
> - `prevent_writes: true` guards the *reading* role; a stray write raises `ActiveRecord::ReadOnlyError`.
> - Composite PK `record.id` returns an **array** — code assuming a scalar id (URL helpers, caches) needs updating.
> - `db:encryption:init` keys belong in encrypted credentials or ENV, never committed plaintext.

**See also**
- `05-activerecord-basics.md` · `06-migrations.md` · `09-associations.md` · `10-query-interface.md`
