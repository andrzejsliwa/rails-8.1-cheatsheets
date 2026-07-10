# Active Record Validations

**Rails 8.1** · Built-in & custom validators, conditions, contexts, and the errors API.
Guide: https://guides.rubyonrails.org/active_record_validations.html

Validations run on `save`/`create`/`update` (not on `save(validate: false)`, `update_all`, `update_column`, `insert_all`, or raw SQL). `valid?`/`invalid?` trigger them on demand and populate `errors`.

## Triggering & skipping

```ruby
person.valid?            # runs validations, returns bool, fills errors
person.invalid?          # !valid?
person.save              # false if invalid
person.save!             # raises ActiveRecord::RecordInvalid
person.save(validate: false)   # SKIPS validations
person.update_column(:x, 1)    # skips validations & callbacks
```

## Built-in validators

```ruby
class User < ApplicationRecord
  validates :name,  presence: true
  validates :terms, acceptance: true            # virtual attr, accept: ["1","yes"]
  validates :email, confirmation: true          # needs email_confirmation attr
  validates :email, uniqueness: { case_sensitive: false, scope: :account_id }
  validates :size,  inclusion: { in: %w[S M L] }
  validates :role,  exclusion: { in: %w[admin] }
  validates :legacy_code, format: { with: /\A[A-Z]+\z/, message: "letters only" }
  validates :name,  length: { minimum: 2, maximum: 50 }
  validates :bio,   length: { in: 1..500, too_long: "%{count} max" }
  validates :games, numericality: { greater_than: 0, only_integer: true }
  validates :priority, numericality: { in: 1..5 }
  validates :password, comparison: { greater_than: :confirmation }  # :equal_to, :less_than…
  validates :boolean_field, inclusion: [true, false]  # presence: true rejects false!

  validates_associated :posts           # validate each associated record
  validates_with GoodnessValidator      # class-based
end
```

Common shared options: `:message`, `:on`, `:if`, `:unless`, `:allow_nil`, `:allow_blank`, `:strict` (raises `StrictValidationFailed`).

## `validates` vs `validates_each`

```ruby
validates :name, :email, presence: true          # multiple attrs, multiple rules
validates_each :name, :surname do |record, attr, value|
  record.errors.add(attr, "must start uppercase") if /\A[a-z]/.match?(value)
end
```

## Custom validators

```ruby
# 1. EachValidator — reusable, use via `validates ..., <key>: true`
class EmailValidator < ActiveModel::EachValidator
  def validate_each(record, attribute, value)
    unless URI::MailTo::EMAIL_REGEXP.match?(value)
      record.errors.add(attribute, options[:message] || "is not an email")
    end
  end
end
class User < ApplicationRecord
  validates :email, email: true, presence: true
end

# 2. Whole-record validator (validates_with)
class GoodnessValidator < ActiveModel::Validator
  def validate(record)
    record.errors.add(:base, "is evil") if record.evil?
  end
end

# 3. Custom method
class Invoice < ApplicationRecord
  validate :discount_cannot_exceed_total
  private
  def discount_cannot_exceed_total
    errors.add(:discount, "greater than total") if discount > total
  end
end
```

## Conditional validation

```ruby
validates :card, presence: true, if: :paid_with_card?
validates :card, presence: true, if: -> { payment_type == "card" }
validates :x, presence: true, unless: Proc.new { |a| a.skip? }
with_options if: :admin? do |admin|
  admin.validates :level, presence: true
end
# Group multiple conditions
validates :pwd, confirmation: true, if: [:a?, :b?], unless: :c?
```

## `on:` and contexts

```ruby
class User < ApplicationRecord
  validates :email, uniqueness: true, on: :create
  validates :age, numericality: true, on: :update
  validates :ssn, presence: true, on: :account_setup   # custom context
end

user.valid?(:account_setup)   # runs default + :account_setup validations
user.save(context: :account_setup)
```

Built-in contexts: `:create`, `:update`. `:save` (default) runs on both. Custom contexts only run when explicitly requested.

## errors API

```ruby
person.valid?
person.errors                       # ActiveModel::Errors
person.errors[:name]                # ["can't be blank"]  (array of messages)
person.errors.where(:name)          # [Error objects]
person.errors.where(:name, :blank)  # filter by attr + type
person.errors.messages              # { name: ["can't be blank"] }
person.errors.full_messages         # ["Name can't be blank"]
person.errors.full_messages_for(:name)
person.errors.add(:name, :too_short, count: 3)   # symbol → i18n
person.errors.add(:base, "record-level error")    # not tied to an attribute
person.errors.added?(:name, :blank)
person.errors.include?(:name)
person.errors.any?; person.errors.count; person.errors.clear
person.errors.details               # { name: [{ error: :blank }] }
person.errors.objects               # array of Error objects
```

`errors.add(:base, ...)` for whole-record errors; symbol keys map to i18n under `activerecord.errors.models.<model>.attributes.<attr>.<key>`.

**Key API — classes & methods**
- [`ActiveModel::Validations`](https://api.rubyonrails.org/classes/ActiveModel/Validations.html) — `validate`, `validates`, `valid?`, `errors`, `validates_with`.
- [`ActiveModel::Validations::ClassMethods#validates`](https://api.rubyonrails.org/classes/ActiveModel/Validations/ClassMethods.html#method-i-validates)
- [`ActiveModel::EachValidator`](https://api.rubyonrails.org/classes/ActiveModel/EachValidator.html) · [`ActiveModel::Validator`](https://api.rubyonrails.org/classes/ActiveModel/Validator.html)
- [`ActiveModel::Errors`](https://api.rubyonrails.org/classes/ActiveModel/Errors.html) · [`ActiveModel::Error`](https://api.rubyonrails.org/classes/ActiveModel/Error.html)

**Gotchas & 8.1 changes**
> - `presence: true` rejects `false`; for booleans use `inclusion: [true, false]` or `numericality`.
> - `uniqueness` has a race condition — always back it with a DB unique index (see `06-migrations.md`).
> - `errors[:attr]` returns messages (strings); `errors.where(:attr)` returns `Error` objects — don't mix them up.
> - `save(validate: false)`, `update_all`, `update_column`, `insert_all`/`upsert_all` bypass validations entirely.
> - `belongs_to` is required by default (validates presence); use `optional: true` to allow nil. 8.1 continues deprecating the legacy `required:` option.

**See also**
- `08-callbacks.md` · `11-active-model.md` · `05-activerecord-basics.md`
