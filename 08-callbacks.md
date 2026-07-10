# Active Record Callbacks

**Rails 8.1** · Lifecycle hooks: order, types, transaction callbacks, halting, and conditions.
Guide: https://guides.rubyonrails.org/active_record_callbacks.html

Callbacks are methods invoked at points in an object's create/update/destroy lifecycle. Register with a symbol (method name) or a block.

## Full lifecycle order

**Create (`create`/`save` on new record):**
```
before_validation
  → validations
after_validation
before_save
before_create
  → INSERT
after_create
after_save
after_commit / after_rollback
```

**Update (`save`/`update` on persisted record):**
```
before_validation → validations → after_validation
before_save → before_update → UPDATE → after_update → after_save
after_commit / after_rollback
```

**Destroy:**
```
before_destroy → DELETE → after_destroy → after_commit / after_rollback
```

`around_save`, `around_create`, `around_update`, `around_destroy` wrap the DB op (yield to it). Order within save: `before_save`, `around_save` (before yield), `before_create/update`, `around_create/update`, DB op, `around_*` (after yield), `after_create/update`, `around_save` (after yield), `after_save`.

## All callback macros

```ruby
class User < ApplicationRecord
  before_validation :normalize_email
  after_validation  :log_errors
  before_save    :encrypt
  around_save    :measure
  before_create  :set_token
  around_create  :wrap_create
  after_create   :send_welcome
  before_update  :audit
  around_update  :wrap_update
  after_update   :notify
  after_save     :reindex
  before_destroy :ensure_deletable
  around_destroy :wrap_destroy
  after_destroy  :cleanup_files
  after_commit   :bust_cache
  after_rollback :report_failure
  after_initialize :set_defaults    # after .new AND after load from DB
  after_find       :log_access      # after each record loaded from DB
  after_touch      :on_touch
end
```

`after_initialize` / `after_find` run outside the save cycle (object instantiation). `after_find` fires before `after_initialize` when loading from the DB.

## Transaction callbacks: after_commit / after_rollback

Run *after* the enclosing DB transaction commits/rolls back — safe for side effects (emails, jobs, external APIs) that must not fire if the transaction reverts.

```ruby
after_commit :send_email, on: :create      # :create, :update, :destroy
after_commit :flush_cache,  on: [:create, :update]
after_rollback :notify_failure

# Aliases
after_create_commit  :do_x    # == after_commit on: :create
after_update_commit  :do_y
after_destroy_commit :do_z
after_save_commit    :do_w    # create + update
```

## Halting the chain

Return-value halting was removed long ago. **Throw `:abort`** from a `before_*` callback to stop the chain and roll back:

```ruby
before_save do
  throw :abort if invalid_state?
end
```

`save` returns `false`; `save!` raises `ActiveRecord::RecordNotSaved`. A raised exception also aborts (and re-raises).

## Conditional callbacks

```ruby
before_save :normalize, if: :name_changed?
after_create :notify, unless: -> { skip_notifications? }
before_validation :set_slug, if: [:draft?, :title_present?]
after_commit :index, on: :update, if: :searchable?
```

## When callbacks DO and DON'T run

| Method | Callbacks run? |
|--------|----------------|
| `save`, `save!`, `create`, `update`, `destroy` | Yes |
| `update_all`, `delete_all`, `update_column(s)` | **No** |
| `delete`, `increment!` (partially) | Mostly no |
| `insert_all`, `upsert_all` | **No** |
| `touch` | `after_touch`, `after_commit`, `after_rollback` |
| `valid?` | validation callbacks only |

## Callback objects & relational callbacks

```ruby
# Reusable object
class NormalizeCallback
  def before_save(record) = record.email = record.email.downcase
end
before_save NormalizeCallback.new

# Association callbacks propagate on destroy
class User < ApplicationRecord
  has_many :posts, dependent: :destroy   # triggers each post's destroy callbacks
end
```

**Key API — classes & methods**
- [`ActiveRecord::Callbacks`](https://api.rubyonrails.org/classes/ActiveRecord/Callbacks.html) — full macro list & ordering.
- [`ActiveRecord::Transactions::ClassMethods`](https://api.rubyonrails.org/classes/ActiveRecord/Transactions/ClassMethods.html) — `after_commit`, `after_rollback`, `after_create_commit`, etc.
- [`ActiveSupport::Callbacks`](https://api.rubyonrails.org/classes/ActiveSupport/Callbacks.html) — underlying `set_callback` / `:abort` mechanism.
- [`ActiveModel::Dirty`](https://api.rubyonrails.org/classes/ActiveModel/Dirty.html) — `*_changed?` predicates used in `if:` conditions.

**Gotchas & 8.1 changes**
> - Exceptions raised in `after_commit`/`after_rollback` are **not** propagated by default (swallowed/logged) — the transaction already committed.
> - Use `after_commit`, not `after_save`, to enqueue jobs — otherwise the job may run before the transaction commits and read stale/absent data.
> - `throw :abort` (not `return false`) halts a chain. In `after_*` callbacks, `:abort` only rolls back if you're inside `after_destroy`/`before_*`.
> - `update_column(s)`, `update_all`, `insert_all`, `upsert_all` skip all callbacks — including transaction callbacks.
> - Ordering of multiple `after_commit` callbacks follows declaration order; keep them idempotent.

**See also**
- `07-validations.md` · `09-associations.md` · `05-activerecord-basics.md`
