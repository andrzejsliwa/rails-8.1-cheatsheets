# Action Mailer

**Rails 8.1**
Defining mailers & views, layouts, previews, attachments, delivery methods, sync/async delivery, callbacks, multipart bodies, and i18n of subjects/bodies.
Guide: https://guides.rubyonrails.org/action_mailer_basics.html

## Generating & defining a mailer

```bash
bin/rails generate mailer User welcome_email
# => app/mailers/user_mailer.rb
#    app/mailers/application_mailer.rb (if missing)
#    app/views/user_mailer/welcome_email.{html,text}.erb
#    test/mailers/user_mailer_test.rb + test/mailers/previews/user_mailer_preview.rb
```

```ruby
# app/mailers/application_mailer.rb
class ApplicationMailer < ActionMailer::Base
  default from: "from@example.com"
  layout "mailer"
end

# app/mailers/user_mailer.rb
class UserMailer < ApplicationMailer
  def welcome_email
    @user = params[:user]
    @url  = "http://example.com/login"
    mail(to: @user.email, subject: "Welcome to My Awesome Site")
  end
end
```

- Mailer classes live in `app/mailers`, inherit `ActionMailer::Base` (usually via `ApplicationMailer`).
- Action methods don't need to end in `_email`; the *name* of the method is what wires up the view template.
- `mail()` renders the templates and builds/returns the `Mail::Message`; it must be called for a mail to be sent.
- Pass data in with `.with(...)` (parameterized mailers) — inside the action it is available via `params`:

```ruby
UserMailer.with(user: @user).welcome_email.deliver_later
```

## Views & templates

Templates live in `app/views/<mailer_name>/<action_name>.<format>.erb`, one per action, mirroring controllers:

```
app/views/user_mailer/welcome_email.html.erb
app/views/user_mailer/welcome_email.text.erb
```

Instance variables (`@user`, `@url`, ...) set in the action are available in the view, same as controller views. Mailer views also expose two helpers:

```erb
<%= stylesheet_link_tag mailer.name.underscore %>
<h1><%= message.subject %></h1>
```

Custom paths / names per call:

```ruby
mail(to: @user.email, subject: "Welcome",
     template_path: "notifications", template_name: "hello")
```

Or class-level: `prepend_view_path`, `append_view_path`.

Skip template rendering entirely by passing `:body`:

```ruby
mail(to: params[:user].email, subject: "Already rendered!",
     body: params[:email_body], content_type: "text/html")
```

Because mailer views run outside a request, always use `*_url` helpers (not `*_path`):

```erb
<%= link_to "welcome", welcome_url %>
```

which requires:

```ruby
config.action_mailer.default_url_options = { host: "example.com" }
```

## Layouts

```
app/views/layouts/mailer.html.erb
app/views/layouts/mailer.text.erb
```

```ruby
class UserMailer < ApplicationMailer
  layout "awesome"   # -> app/views/layouts/awesome.{html,text}.erb
end
```

Per-call override inside a `mail do |format|` block:

```ruby
format.html { render layout: "my_layout" }
```

## Multipart (HTML + text)

Having both `welcome_email.html.erb` and `welcome_email.text.erb` is enough — Action Mailer auto-builds a `multipart/alternative` message:

```ruby
class UserMailer < ApplicationMailer
  def welcome_email
    @user = params[:user]
    mail(to: @user.email, subject: "Welcome")
  end
end
```

Explicit control with a block:

```ruby
mail(to: @user.email, subject: "Welcome") do |format|
  format.html { render "another_template" }
  format.text { render plain: "hello" }
end
```

## Attachments

**Regular (file) attachments** — set before calling `mail`:

```ruby
def welcome_email
  attachments["invoice.pdf"] = File.read("/path/to/invoice.pdf")
  mail(to: @user.email, subject: "Welcome")
end
```

With explicit MIME type/encoding:

```ruby
attachments["filename.jpg"] = {
  mime_type: "application/gzip",
  encoding:  "SpecialEncoding",
  content:   SpecialEncode(File.read("/path/to/filename.jpg"))
}
```

**Inline attachments** (referenced from the body, e.g. embedded images):

```ruby
def welcome
  attachments.inline["image.jpg"] = File.read("/path/to/image.jpg")
end
```

```erb
<%= image_tag attachments["image.jpg"].url %>
<%= image_tag attachments["image.jpg"].url, alt: "My Photo", class: "photos" %>
```

## Recipients, from, headers

```ruby
mail(to: [@user1.email, @user2.email], cc: [@user3.email], bcc: [@user4.email])
mail(to: email_address_with_name(@user.email, @user.name))

class ApplicationMailer < ActionMailer::Base
  default from: email_address_with_name("notification@example.com", "Example Co")
end

class AdminMailer < ApplicationMailer
  default to: -> { Admin.pluck(:email) }   # Proc/lambda defaults are evaluated per-mail
end
```

Custom headers via `headers`:

```ruby
headers["X-Special-Domain-Specific-Header"] = "SecretValue"
```

Single-value headers (`subject`, `to`, `from`, ...) are replaced when set again; others accumulate.

## Delivery methods

Configured per environment (`config/environments/*.rb`):

```ruby
config.action_mailer.delivery_method = :smtp   # :smtp (default), :sendmail, :file, :test
config.action_mailer.perform_deliveries = true
config.action_mailer.raise_delivery_errors = true
config.action_mailer.default_options = { from: "no-reply@example.com" }
config.action_mailer.default_url_options = { host: "example.com" }
config.action_mailer.asset_host = "http://example.com"
```

**SMTP:**

```ruby
config.action_mailer.delivery_method = :smtp
config.action_mailer.smtp_settings = {
  address:         "smtp.gmail.com",
  port:            587,
  domain:          "example.com",
  user_name:       Rails.application.credentials.dig(:smtp, :user_name),
  password:        Rails.application.credentials.dig(:smtp, :password),
  authentication:  "plain",
  enable_starttls: true,
  open_timeout:    5,
  read_timeout:    5
}
```

**Sendmail:**

```ruby
config.action_mailer.delivery_method = :sendmail
config.action_mailer.sendmail_settings = {
  location: "/usr/sbin/sendmail",
  arguments: %w[-i]
}
```

**Test** (default in `config/environments/test.rb`): messages go into `ActionMailer::Base.deliveries` instead of being sent.

**Per-mail delivery options** (e.g. multi-tenant SMTP creds):

```ruby
mail(to: @user.email, subject: "Test",
     delivery_method_options: {
       user_name: params[:company].smtp_user,
       password:  params[:company].smtp_password,
       address:   params[:company].smtp_host
     })
```

## Sending: `deliver_now` vs `deliver_later`

`UserMailer.welcome_email(...)` returns an `ActionMailer::MessageDelivery` (a lazy `Delegator` around the eventually-built `Mail::Message`) — nothing is sent until you call a `deliver_*` method.

```ruby
UserMailer.with(user: @user).welcome_email.deliver_now    # synchronous, in-process
UserMailer.with(user: @user).welcome_email.deliver_now!   # skips perform_deliveries / raise_delivery_errors checks
UserMailer.with(user: @user).welcome_email.deliver_later  # enqueues an Active Job (default async, non-blocking)
UserMailer.with(user: @user).welcome_email.deliver_later! # deliver_later, but the job calls deliver_now!

UserMailer.with(user: @user).welcome_email.deliver_later(wait: 1.hour)
UserMailer.with(user: @user).welcome_email.deliver_later(wait_until: Date.tomorrow.noon)
UserMailer.with(user: @user).welcome_email.deliver_later(queue: :mailers, priority: 10)
```

`deliver_later` uses `ActionMailer::MailDeliveryJob` (an Active Job), so it inherits queue adapter, retries, and `wait`/`wait_until`/`queue`/`priority` semantics from Active Job — see `20-active-job.md`.

**Bulk enqueue (Rails 8.1+):** `deliver_all_later` enqueues many prepared messages in one round-trip to the queue backend (adapter support required; falls back to one job per message otherwise):

```ruby
messages = User.find_each.map { |u| UserMailer.with(user: u).welcome_email }
ActionMailer::MessageDelivery.deliver_all_later(messages, queue: :mailers)
```

## Callbacks

Order of execution: `before_action` → `around_action` → (render) → `after_action` → (send) → `before_deliver` → `around_deliver` → `after_deliver`.

```ruby
class InvitationsMailer < ApplicationMailer
  before_action :set_inviter_and_invitee
  before_action { @account = params[:inviter].account }

  private
    def set_inviter_and_invitee
      @inviter = params[:inviter]
      @invitee = params[:invitee]
    end
end

class UserMailer < ApplicationMailer
  after_action :set_delivery_options, :prevent_delivery_to_guests
  after_deliver :log_delivery

  private
    def set_delivery_options
      mail.delivery_method.settings.merge!(@business.smtp_settings) if @business&.has_smtp_settings?
    end

    def prevent_delivery_to_guests
      mail.perform_deliveries = false if @user&.guest?
    end

    def log_delivery
      params[:feedback]&.touch(:delivered_at)
    end
end
```

Prefer `before_action` over instance-variable assignment in `initialize`/action bodies when other callbacks or headers depend on it, since `before_action` runs before header parsing/templating.

Mailers also support `rescue_from`:

```ruby
class NotifierMailer < ApplicationMailer
  rescue_from ActiveJob::DeserializationError do
    # handle a param that couldn't be deserialized (e.g. deleted record)
  end
end
```

## Previews

```ruby
# test/mailers/previews/user_mailer_preview.rb
class UserMailerPreview < ActionMailer::Preview
  def welcome_email
    UserMailer.with(user: User.first).welcome_email
  end
end
```

- Browse a single preview: `http://localhost:3000/rails/mailers/user_mailer/welcome_email`
- Browse the index of all previews: `http://localhost:3000/rails/mailers`
- Default preview path: `test/mailers/previews`; add more with:

```ruby
config.action_mailer.preview_paths << "#{Rails.root}/lib/mailer_previews"
```

- `ActionMailer::Preview.all` — every preview class, sorted by title.
- `ActionMailer::Preview.call(email, params = {})` — returns the built mail for an email name.

## Multipart caching in mailer views

```ruby
config.action_mailer.perform_caching = true
```

```erb
<% cache do %>
  <%= @company.name %>
<% end %>
```

## Internationalization (i18n) of subjects & bodies

**Subject:** if `mail(...)` is called without `:subject`, Action Mailer looks up a translation using the pattern `<mailer_scope>.<action_name>.subject`, where `mailer_scope` defaults to the mailer's underscored name (`user_mailer`). Falls back to the humanized action name if no translation exists.

```yaml
# config/locales/en.yml
en:
  user_mailer:
    welcome_email:
      subject: "Welcome to My Awesome Site"
```

```ruby
def welcome_email
  @user = params[:user]
  mail(to: @user.email)   # subject looked up from en.user_mailer.welcome_email.subject
end
```

Supports interpolation via `default_i18n_subject(name: @user.name)`.

**Body:** templates are plain ERB views, so use `t`/`translate` exactly as in controller views:

```erb
<%# app/views/user_mailer/welcome_email.html.erb %>
<h1><%= t(".greeting", name: @user.name) %></h1>
```

The current `I18n.locale` at render time governs both subject lookup and body translations; wrap delivery in `I18n.with_locale(user.locale) { UserMailer.with(user: user).welcome_email.deliver_later }` to send in the recipient's locale (locale is captured at enqueue time for `deliver_now`, but the job runs it fresh, so wrap the whole send inside the locale block, not just the enqueue call).

## Interceptors & observers

```ruby
# config/initializers/mail_interceptors.rb
class SandboxEmailInterceptor
  def self.delivering_email(message)
    message.to = ["sandbox@example.com"]
  end
end

Rails.application.configure do
  config.action_mailer.interceptors = %w[SandboxEmailInterceptor] if Rails.env.staging?
end
```

```ruby
# config/initializers/mail_observers.rb
class EmailDeliveryObserver
  def self.delivered_email(message)
    EmailDelivery.log(message)
  end
end

Rails.application.configure do
  config.action_mailer.observers = %w[EmailDeliveryObserver]
end
```

Registered programmatically via `ActionMailer::Base.register_interceptor(...)` / `register_observer(...)` (plural `register_interceptors`/`register_observers` accept multiple).

## Testing

```ruby
# config/environments/test.rb
config.action_mailer.delivery_method = :test
```

```ruby
class UserMailerTest < ActionMailer::TestCase
  test "welcome email" do
    email = UserMailer.with(user: users(:dave)).welcome_email
    assert_emails 1 do
      email.deliver_now
    end
    assert_equal ["from@example.com"], email.from
    assert_equal ["dave@example.com"], email.to
    assert_match "Welcome", email.subject
  end
end
```

```ruby
assert_emails 1 do
  post invite_friend_url, params: { email: "friend@example.com" }
end

assert_no_emails { do_not_send_email }

assert_enqueued_email_with UserMailer, :welcome_email, params: { user: user }, args: [] do
  UserMailer.with(user: user).welcome_email.deliver_later
end
```

`ActionMailer::Base.deliveries` accumulates sent `Mail::Message` objects under the `:test` delivery method; clear with `ActionMailer::Base.deliveries.clear` between tests if not using the standard test-case teardown.

## Key API — classes & methods

| Method / config | Purpose |
|---|---|
| [`ActionMailer::Base.default`](https://api.rubyonrails.org/classes/ActionMailer/Base.html) | Class-level default headers/options (`from`, `to`, procs allowed) |
| [`ActionMailer::Base.layout`](https://api.rubyonrails.org/classes/ActionMailer/Base.html) | Set mailer layout name |
| [`ActionMailer::Base.register_interceptor(interceptor)`](https://api.rubyonrails.org/classes/ActionMailer/Base.html#method-c-register_interceptor) | Register a `delivering_email(message)` hook |
| [`ActionMailer::Base.register_observer(observer)`](https://api.rubyonrails.org/classes/ActionMailer/Base.html#method-c-register_observer) | Register a `delivered_email(message)` hook |
| [`ActionMailer::Base#mail(headers = {}, &block)`](https://api.rubyonrails.org/classes/ActionMailer/Base.html#method-i-mail) | Builds/renders the message; accepts `:subject,:to,:from,:cc,:bcc,:reply_to,:date,:return_path` |
| [`ActionMailer::Base#attachments`](https://api.rubyonrails.org/classes/ActionMailer/Base.html#method-i-attachments) | Hash-like accessor for regular/inline attachments |
| [`ActionMailer::Base#headers(args = nil)`](https://api.rubyonrails.org/classes/ActionMailer/Base.html) | Read/set arbitrary message headers |
| [`ActionMailer::MessageDelivery#deliver_now`](https://api.rubyonrails.org/classes/ActionMailer/MessageDelivery.html#method-i-deliver_now) | Deliver synchronously now |
| [`ActionMailer::MessageDelivery#deliver_now!`](https://api.rubyonrails.org/classes/ActionMailer/MessageDelivery.html#method-i-deliver_now-21) | Deliver now, skip perform/raise checks |
| [`ActionMailer::MessageDelivery#deliver_later(options = {})`](https://api.rubyonrails.org/classes/ActionMailer/MessageDelivery.html#method-i-deliver_later) | Enqueue via Active Job (`:wait,:wait_until,:queue,:priority`) |
| [`ActionMailer::MessageDelivery#deliver_later!(options = {})`](https://api.rubyonrails.org/classes/ActionMailer/MessageDelivery.html#method-i-deliver_later-21) | Enqueue; job calls `deliver_now!` |
| `ActionMailer::MessageDelivery.deliver_all_later(messages, **options)` *(Rails 8.1+)* | Bulk-enqueue multiple prepared messages in one queue round-trip |
| [`ActionMailer::MessageDelivery#message`](https://api.rubyonrails.org/classes/ActionMailer/MessageDelivery.html#method-i-message) | The underlying `Mail::Message` |
| [`ActionMailer::Preview.all`](https://api.rubyonrails.org/classes/ActionMailer/Preview.html#method-c-all) | All preview classes, sorted |
| [`ActionMailer::Preview.call(email, params = {})`](https://api.rubyonrails.org/classes/ActionMailer/Preview.html#method-c-call) | Build the mail object for a preview email |
| [`ActionMailer::Preview.emails` / `.email_exists?`](https://api.rubyonrails.org/classes/ActionMailer/Preview.html) | List/check available preview actions |
| `before_action` / `around_action` / `after_action` | Callbacks around building the message |
| `before_deliver` / `around_deliver` / `after_deliver` | Callbacks around the actual delivery step |
| `ActionMailer::Base.deliveries` | Array of sent messages under `:test` delivery method |
| [`ActionMailer::TestHelper#assert_emails`](https://api.rubyonrails.org/classes/ActionMailer/TestHelper.html#method-i-assert_emails) | Assert a count of emails delivered in a block |
| [`ActionMailer::TestHelper#assert_enqueued_email_with`](https://api.rubyonrails.org/classes/ActionMailer/TestHelper.html#method-i-assert_enqueued_email_with) | Assert a specific mailer/action/args were enqueued |

## Gotchas & 8.1 changes

- **`deliver_all_later` (new in 8.1):** enqueues a batch of already-built `MessageDelivery`/mail objects in one call, reducing round-trips to the Active Job backend for adapters with native bulk-enqueue support; adapters without it enqueue jobs individually as a fallback. Use it for newsletter-style broadcast sends instead of looping `deliver_later`.
- **Structured events (new in 8.1):** Action Mailer now emits `action_mailer.processed` and `action_mailer.delivered` structured events (via Rails' new unified event-reporting API) for observability/logging integrations — in addition to the existing `ActiveSupport::Notifications` instrumentation.
- `mail()` must actually be called in the action, or nothing is sent — a method that never calls `mail` silently produces no email and no error.
- `deliver_later` needs a working Active Job queue adapter configured (`config.active_job.queue_adapter`); with the default `:async` adapter, jobs run in-process and are lost on process restart — use a durable adapter (e.g. Solid Queue, Sidekiq) in production.
- Always use `_url` helpers, never `_path`, in mailer views/actions — there is no implicit request to derive a host from. Set `config.action_mailer.default_url_options` (and `asset_host` for images/assets).
- `attachments[...]` and `attachments.inline[...]` must be set **before** `mail(...)` is called in the action — setting them in the view or after `mail` has no effect.
- I18n subject lookup only kicks in when `:subject` is *omitted* from `mail(...)`; passing an explicit `subject:` always wins.
- Callback ordering matters: `before_action` runs before header/template setup, so use it (not raw ivar assignment) when other mailers/callbacks or `rescue_from` need to see `params` already normalized.
- Rescue mailer errors with mailer-level `rescue_from` (e.g. `ActiveJob::DeserializationError` for records deleted between enqueue and perform) rather than only at the job/controller level.
- Preview classes are dev/test-only helper classes (`ActionMailer::Preview`), not shipped mailers — they must live under a path in `config.action_mailer.preview_paths` (default `test/mailers/previews`).

## See also

- `20-active-job.md` — `deliver_later`/`deliver_later!`/`deliver_all_later` enqueue `ActionMailer::MailDeliveryJob`, an Active Job; queueing, retries, and `wait`/`wait_until` semantics come from there.
- `23-action-text.md` — Rich text bodies (`ActionText::RichText`) can be rendered into mailer views the same as controller views.
- `24-active-storage.md` — Attaching `ActiveStorage::Blob`/`Attachment` content as mail attachments (e.g. `attachments[blob.filename.to_s] = blob.download`) and generating asset URLs for inline images.
