# Active Record Query Interface

**Rails 8.1** · Building queries: where/joins/includes, scopes, batching, aggregation, N+1, and the 8.1 finder deprecation.
Guide: https://guides.rubyonrails.org/active_record_querying.html

Query methods return lazy `ActiveRecord::Relation` objects; SQL runs only when the relation is enumerated, counted, or converted (`to_a`, `each`, `load`, `find`, `pluck`, `count`).

## Retrieving

```ruby
User.find(1)                  # PK, RecordNotFound if missing
User.find_by(email: "a@b.c")  # nil if none
User.find_by!(email: "x")     # raises
User.first(3); User.last(2); User.take(5)
User.where(active: true)
User.find_or_create_by(name: "Ada")
User.find_or_initialize_by(name: "Ada")
User.find_each(batch_size: 1000) { |u| ... }         # loops in batches
User.in_batches(of: 500) { |rel| rel.update_all(...) }
```

## where

```ruby
User.where(active: true, role: "admin")     # AND, hash
User.where("age > ?", 18)                    # string + bind
User.where("age > :n", n: 18)
User.where(age: 18..30)                      # BETWEEN
User.where(age: [18, 21, 30])                # IN
User.where.not(role: "guest")
User.where(role: nil)                        # IS NULL
User.where(account: account)                 # by association
User.where(active: true).or(User.where(admin: true))
User.where(active: true).and(User.where(verified: true))
Post.where(user: { active: true })           # via joined association (hash)
```

## Ordering, limit, select, distinct

```ruby
User.order(:name)                 # ASC
User.order(created_at: :desc, name: :asc)
User.order(Arel.sql("LENGTH(name) DESC"))   # raw needs Arel.sql
User.limit(10).offset(20)
User.select(:id, :name)           # partial objects (missing attrs raise)
User.select("users.*, COUNT(posts.id) AS post_count")
User.distinct
User.reorder(:id)                 # replace existing order
User.unscope(:order, :where)
User.only(:where)
User.rewhere(active: false)
```

## joins / includes / preload / eager_load

```ruby
Author.joins(:books)                          # INNER JOIN, no eager load
Author.joins(books: :reviews)                 # nested
Author.left_outer_joins(:books)               # LEFT OUTER JOIN
Author.joins("LEFT JOIN books ON ...")        # raw

Author.includes(:books)                       # solves N+1; Rails picks strategy
Author.includes(:books).where(books: {sold: true}).references(:books)
Author.preload(:books)                        # forces 2 separate queries
Author.eager_load(:books)                     # forces single LEFT OUTER JOIN
```

| Method | Query strategy | Can filter on assoc? |
|--------|---------------|----------------------|
| `joins` | INNER JOIN, no load | Yes (`where(books: {...})`) |
| `left_outer_joins` | LEFT JOIN, no load | Yes |
| `preload` | separate queries | No |
| `eager_load` | LEFT JOIN, loads | Yes |
| `includes` | preload OR eager_load (auto) | Yes with `references` |

## Aggregations & pluck

```ruby
User.count; User.count(:email)      # non-null
User.sum(:age); User.average(:age); User.minimum(:age); User.maximum(:age)
User.group(:role).count             # { "admin" => 3, ... }
User.group(:role).having("COUNT(*) > 5").count
User.pluck(:id, :name)              # [[1,"A"], ...] — no model instantiation
User.ids                            # pluck(:id)
User.pick(:name)                    # first row single value
User.where(active: true).exists?
```

## Scopes

```ruby
class Book < ApplicationRecord
  scope :published, -> { where(published: true) }
  scope :recent,    ->(n = 10) { order(created_at: :desc).limit(n) }
  scope :by_author, ->(a) { where(author: a) if a.present? }  # nil-safe: returns all
  default_scope { where(archived: false) }                    # use sparingly!
end
Book.published.recent(5)
Book.unscoped { Book.all }          # bypass default_scope
```

Class methods are an alternative to scopes and can use full Ruby control flow.

## merge, or, and, annotate, explain

```ruby
Post.joins(:author).merge(Author.active)      # merge another relation's conditions
Post.where(draft: true).or(Post.where(archived: true))
User.annotate("-- dashboard query")           # SQL comment (log/APM tagging)
User.where(active: true).explain              # EXPLAIN output
User.where(active: true).explain(:analyze)    # EXPLAIN ANALYZE (PG/MySQL)
```

## Batching

```ruby
User.find_each(start: 2000, finish: 10000, batch_size: 500, order: :asc) { |u| }
User.find_in_batches { |group| group.each { ... } }   # yields arrays
User.in_batches(of: 1000).update_all(active: false)   # yields Relations
```

Batching orders by primary key by default; keeps memory flat over huge tables.

## Locking

```ruby
book = Book.lock.find(1)                     # SELECT ... FOR UPDATE (pessimistic)
Book.transaction { book.lock!; book.update!(qty: 0) }
# Optimistic: add a lock_version:integer column → StaleObjectError on conflict
```

## N+1 detection

```ruby
# Reproduces N+1:
Author.all.each { |a| a.books.to_a }          # 1 + N queries
# Fixed:
Author.includes(:books).each { |a| a.books.to_a }

# Enforce with strict loading (raises on lazy load):
config.active_record.strict_loading_by_default = true
author.strict_loading!                         # per instance
Author.strict_loading.find(1)
```

**Key API — classes & methods**
- [`ActiveRecord::QueryMethods`](https://api.rubyonrails.org/classes/ActiveRecord/QueryMethods.html) — `where`, `select`, `order`, `joins`, `includes`, `preload`, `eager_load`, `group`, `having`, `distinct`, `annotate`.
- [`ActiveRecord::Relation`](https://api.rubyonrails.org/classes/ActiveRecord/Relation.html) — `merge`, `or`, `and`, `explain`, `load`, `to_sql`.
- [`ActiveRecord::Calculations`](https://api.rubyonrails.org/classes/ActiveRecord/Calculations.html) — `count`, `sum`, `average`, `pluck`, `pick`, `ids`.
- [`ActiveRecord::Batches`](https://api.rubyonrails.org/classes/ActiveRecord/Batches.html) — `find_each`, `find_in_batches`, `in_batches`.
- [`ActiveRecord::Scoping::Named::ClassMethods#scope`](https://api.rubyonrails.org/classes/ActiveRecord/Scoping/Named/ClassMethods.html#method-i-scope)

**Gotchas & 8.1 changes**
> - **Order-dependent finder deprecation (8.1)**: `first`, `last`, `second`, etc. without an explicit `order` (and no `implicit_order_column`) now emit a deprecation warning — results were implicitly ordered by PK. Add `.order(:id)` or set `self.implicit_order_column`.
> - **`update_all` with `WITH`, `WITH RECURSIVE`, or `DISTINCT` is deprecated in 8.1.**
> - `includes` picks preload vs eager_load automatically; add `.references(:assoc)` when you filter/order on the included table, or you'll get a `MissingAttributeError`/join error.
> - `pluck`/`select(:x)` return partial data — calling a non-selected attribute raises `ActiveModel::MissingAttributeError`.
> - `default_scope` leaks into associations, `unscoped` blocks, and `create` defaults — prefer explicit named scopes.
> - Raw SQL in `order`/`select` must be wrapped in `Arel.sql(...)` or it's blocked as unsafe.
> - `where(active: true).or(...)` requires structurally compatible relations (same joins/includes).

**See also**
- `05-activerecord-basics.md` · `09-associations.md` · `12-advanced-activerecord.md`
