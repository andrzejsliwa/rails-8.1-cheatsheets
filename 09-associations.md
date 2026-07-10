# Active Record Associations

**Rails 8.1** · All macros, key options, scoping, and the new deprecatable-associations feature.
Guide: https://guides.rubyonrails.org/association_basics.html

Associations declare relationships between models and generate helper methods for traversal/manipulation.

## The six macros

```ruby
class Author < ApplicationRecord
  belongs_to :account                          # FK on THIS table
  has_one    :profile                          # FK on other table
  has_many   :books                            # FK on other table
  has_many   :reviews, through: :books         # has_many :through
  has_one    :featured_book, through: :books   # has_one :through
  has_and_belongs_to_many :genres              # join table, no model
end
```

| Macro | FK location | Cardinality |
|-------|-------------|-------------|
| `belongs_to` | this table | 1 → parent |
| `has_one` | other table | 1 ← child |
| `has_many` | other table | many ← children |
| `has_many :through` | via join model | many-to-many w/ model |
| `has_one :through` | via join model | 1 through chain |
| `has_and_belongs_to_many` | join table (no model) | many-to-many, simple |

## Signatures & key options

```ruby
belongs_to(name, scope = nil, **options)
has_one(name, scope = nil, **options)
has_many(name, scope = nil, **options, &extension)
has_and_belongs_to_many(name, scope = nil, **options, &extension)
```

```ruby
belongs_to :author,
  class_name: "Person",       # override inferred class
  foreign_key: "author_id",
  primary_key: "id",
  optional: true,             # allow nil (belongs_to is required by default)
  counter_cache: true,        # maintains authors.books_count on Author
  polymorphic: true,          # + author_type column
  touch: true,                # bump parent updated_at on save/destroy
  inverse_of: :books,         # link both sides in memory
  dependent: :destroy,        # :destroy | :delete | :destroy_async
  default: -> { Current.user },
  strict_loading: true,
  query_constraints: [:shop_id, :author_id]  # composite FK

has_many :books,
  dependent: :destroy,        # :destroy|:destroy_async|:delete_all|:nullify|
                              # :restrict_with_exception|:restrict_with_error
  through: :contracts,
  source: :publication,       # source assoc name on join model
  source_type: "Book",        # for polymorphic through
  as: :imageable,             # polymorphic child side
  foreign_key: "writer_id",
  counter_cache: :books_count,
  inverse_of: :author,
  autosave: true,
  validate: true,
  index_errors: true,
  disable_joins: true,        # separate queries (cross-DB safe)
  strict_loading: true,
  before_add: :cb, after_add: :cb, before_remove: :cb, after_remove: :cb
```

## Polymorphic

```ruby
class Picture < ApplicationRecord
  belongs_to :imageable, polymorphic: true   # imageable_id + imageable_type
end
class Employee < ApplicationRecord
  has_many :pictures, as: :imageable
end
# migration: t.references :imageable, polymorphic: true
```

## Self-joins

```ruby
class Employee < ApplicationRecord
  has_many :subordinates, class_name: "Employee", foreign_key: "manager_id"
  belongs_to :manager, class_name: "Employee", optional: true
end
```

## Scoped associations

```ruby
class Author < ApplicationRecord
  has_many :recent_books, -> { where("published_at > ?", 1.year.ago).order(:title) },
           class_name: "Book"
  has_many :books, -> (author) { where(region: author.region) }  # instance-dependent
end
```

## Generated methods (has_many collection)

```ruby
author.books                  # Relation
author.books << book          # append (saves)
author.books.delete(book)     # unlink (per :dependent)
author.books.destroy(book)    # destroy record
author.books = [b1, b2]       # replace set
author.book_ids               # [1, 2]
author.book_ids = [1, 2]
author.books.build(attrs)     # unsaved, associated
author.books.create(attrs)    # saved
author.books.find(1) / .where(...) / .exists? / .size / .empty? / .reload
author.books.clear            # per :dependent (nullify/delete)
```

`belongs_to`/`has_one` generate: `assoc`, `assoc=`, `build_assoc`, `create_assoc`, `create_assoc!`, `reload_assoc`, `reset_assoc`.

## counter_cache

```ruby
class Book < ApplicationRecord
  belongs_to :author, counter_cache: true   # needs authors.books_count column
end
# add via migration: add_column :authors, :books_count, :integer, default: 0, null: false
```

Cache is maintained automatically on `<<`, `create`, `destroy`. Rebuild with `Author.reset_counters(id, :books)`.

## Deprecatable associations (NEW in 8.1)

Mark an association as deprecated to surface all usages during a migration/cleanup — including indirect ones (`preload`, `joins`, `includes`, nested attributes).

```ruby
class Author < ApplicationRecord
  has_many :posts, deprecated: true                       # default :warn mode
  has_many :posts, deprecated: { mode: :raise }           # raise on any use
  has_many :posts, deprecated: { mode: :notify }          # ActiveSupport::Notifications
  has_many :posts, deprecated: { mode: :warn, backtrace: true }
end
```

- Modes: **`:warn`** (default), **`:raise`**, **`:notify`**.
- Tracks explicit calls (`author.posts`) *and* indirect usage (`author.preload(:posts)`, query joins).
- Defaults: `:warn` mode, backtraces disabled (`backtrace: true` to include).
- Configure app-wide default via `config.active_record.deprecated_associations_options` (e.g. `{ mode: :warn, backtrace: false }`).

Works on all six macros (`belongs_to`, `has_one`, `has_many`, `has_and_belongs_to_many`, `:through`).

**Key API — classes & methods**
- [`ActiveRecord::Associations::ClassMethods`](https://api.rubyonrails.org/classes/ActiveRecord/Associations/ClassMethods.html) — `belongs_to`, `has_one`, `has_many`, `has_and_belongs_to_many` (full option docs + `:deprecated`).
- [`ActiveRecord::Associations::CollectionProxy`](https://api.rubyonrails.org/classes/ActiveRecord/Associations/CollectionProxy.html) — collection helpers.
- [`ActiveRecord::AssociationRelation`](https://api.rubyonrails.org/classes/ActiveRecord/AssociationRelation.html)
- [`ActiveRecord::Reflection`](https://api.rubyonrails.org/classes/ActiveRecord/Reflection.html) — `reflect_on_association`.

**Gotchas & 8.1 changes**
> - **8.1 deprecatable associations** (`deprecated: true`) — use to phase out associations before removal; catches indirect (preload/joins) usage too.
> - `belongs_to` is **required by default** (validates presence). Add `optional: true` for nullable FKs.
> - Always set `inverse_of` when you use custom `foreign_key`/`class_name` — Rails can't always infer it, causing extra queries and stale in-memory objects.
> - HABTM has no join model → no timestamps/validations on the join row. Prefer `has_many :through` for anything non-trivial.
> - `dependent: :destroy` runs child callbacks (slow, N queries); `:delete_all` is a single SQL statement but skips callbacks. `:destroy_async` enqueues Active Job.
> - `counter_cache` column must exist and be `null: false, default: 0`; updates via `update_all`/`delete_all` won't maintain it.

**See also**
- `05-activerecord-basics.md` · `06-migrations.md` · `10-query-interface.md` · `12-advanced-activerecord.md`
