# Active Model

**Rails 8.1** · Model behaviors (validations, attributes, dirty, serialization) without a database.
Guide: https://guides.rubyonrails.org/active_model_basics.html

Active Model extracts Active Record's non-persistence behaviors into mixins so plain Ruby objects (form objects, service objects, API wrappers) gain the same API.

## ActiveModel::Model / API

`include ActiveModel::Model` gives attribute assignment via hash, validations, `to_model`, conversion (`to_key`, `to_param`), and naming — everything needed to use a PORO with `form_with`.

```ruby
class ContactForm
  include ActiveModel::Model

  attr_accessor :name, :email, :message

  validates :name, :message, presence: true
  validates :email, format: { with: URI::MailTo::EMAIL_REGEXP }
end

form = ContactForm.new(name: "Ada", email: "a@b.c")
form.valid?          # => false
form.errors[:message]
```

`ActiveModel::API` is the lighter core (assignment, conversion, naming, validation, translation); `ActiveModel::Model` = `API` + a couple extras. Both work with `form_with`/`form_for`.

## Attributes API

Typed attributes with defaults and casting — no DB column required.

```ruby
class Order
  include ActiveModel::Model
  include ActiveModel::Attributes

  attribute :quantity, :integer, default: 1
  attribute :price,    :decimal, precision: 10, scale: 2
  attribute :ship_at,  :datetime
  attribute :gift,     :boolean, default: false
  attribute :tags,     :string, array: true   # (Postgres-style types too)
end

o = Order.new(quantity: "5", gift: "1")
o.quantity   # => 5 (Integer)
o.gift       # => true
o.attributes # => {"quantity"=>5, ...}
```

Custom type:

```ruby
class MoneyType < ActiveModel::Type::Integer
  def cast(value) = super(value.to_s.gsub(/[$,]/, "").to_i * 100)
end
ActiveModel::Type.register(:money, MoneyType)
attribute :cost, :money
```

## Validations without a DB

Include the mixin directly:

```ruby
class Person
  include ActiveModel::Validations
  attr_accessor :name
  validates :name, presence: true
end
```

Full validators/contexts/errors API from `07-validations.md` apply. `ActiveModel::Model` already includes `Validations`.

## Dirty tracking

```ruby
class Person
  include ActiveModel::Dirty
  define_attribute_methods :name        # or use ActiveModel::Attributes
  attr_reader :name
  def name=(v) = (name_will_change! unless v == @name; @name = v)
end

p.changed?              # any attribute changed?
p.changed               # ["name"]
p.changes               # { "name" => [nil, "Ada"] }
p.name_changed?         # true
p.name_change           # [old, new]
p.name_was              # old value
p.name_previously_changed?  # after save/changes_applied
p.previous_changes
p.restore_attributes    # revert
p.changes_applied       # mark current state as clean (after "save")
```

Active Record models get this automatically (`ActiveModel::Dirty` is mixed in).

## Serialization

```ruby
class Person
  include ActiveModel::Serialization
  attr_accessor :name, :age
  def attributes = { "name" => nil, "age" => nil }   # keys serialized
end
p.serializable_hash                 # {"name"=>"Ada","age"=>30}

# JSON
class Contact
  include ActiveModel::Serializers::JSON
  attr_accessor :name
  def attributes = { "name" => nil }
end
c.as_json                           # {"name"=>"Ada"}
c.to_json
c.from_json('{"name":"Grace"}')     # populate from JSON
```

## Other useful mixins

```ruby
include ActiveModel::Naming          # Model.model_name.human, .param_key, .route_key
include ActiveModel::Conversion      # to_model, to_key, to_param, to_partial_path
include ActiveModel::Translation     # human_attribute_name, i18n scoping
include ActiveModel::Callbacks       # define_model_callbacks :create, etc.
include ActiveModel::AttributeMethods
```

## has_secure_password

Backed by `bcrypt` (add gem `bcrypt`). Needs a `password_digest` column (AR) or attribute (Active Model).

```ruby
class User < ApplicationRecord
  has_secure_password                       # :password + :password_confirmation
  has_secure_password :recovery, validations: false   # second digest, no validators
end

user = User.new(password: "secret", password_confirmation: "secret")
user.password_digest         # bcrypt hash
user.authenticate("secret")  # => user | false
user.authenticate("wrong")   # => false
user.authenticate_password("secret")   # explicit alias
```

Adds: presence validation of `password` on create, confirmation match, and a 72-byte max length (bcrypt limit). Also `has_secure_token` for random tokens:

```ruby
class User < ApplicationRecord
  has_secure_token                     # :token column, 24 chars
  has_secure_token :auth_token, length: 36
end
user.regenerate_token
```

**Key API — classes & methods**
- [`ActiveModel::Model`](https://api.rubyonrails.org/classes/ActiveModel/Model.html) · [`ActiveModel::API`](https://api.rubyonrails.org/classes/ActiveModel/API.html)
- [`ActiveModel::Attributes`](https://api.rubyonrails.org/classes/ActiveModel/Attributes.html) · [`ActiveModel::Type`](https://api.rubyonrails.org/classes/ActiveModel/Type.html)
- [`ActiveModel::Dirty`](https://api.rubyonrails.org/classes/ActiveModel/Dirty.html)
- [`ActiveModel::Serialization`](https://api.rubyonrails.org/classes/ActiveModel/Serialization.html) · [`ActiveModel::Serializers::JSON`](https://api.rubyonrails.org/classes/ActiveModel/Serializers/JSON.html)
- [`ActiveModel::SecurePassword::ClassMethods#has_secure_password`](https://api.rubyonrails.org/classes/ActiveModel/SecurePassword/ClassMethods.html#method-i-has_secure_password)

**Gotchas & 8.1 changes**
> - `has_secure_password` requires the `bcrypt` gem and a `password_digest` field; passwords over 72 bytes are rejected (bcrypt truncation guard).
> - `ActiveModel::Model` objects are never persisted — `persisted?` returns `false`, so `form_with` posts to the create path by default.
> - `ActiveModel::Attributes` needs an explicit `attribute :x, :type`; without it, dirty tracking needs manual `define_attribute_methods` + `*_will_change!`.
> - The built-in Rails 8.1 auth generator (`bin/rails g authentication`) produces a `User` with `has_secure_password` + sessions — prefer it over hand-rolling.

**See also**
- `07-validations.md` · `08-callbacks.md` · `05-activerecord-basics.md`
