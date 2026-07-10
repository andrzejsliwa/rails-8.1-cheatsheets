# Action Mailbox

**Rails 8.1**
Receiving inbound email into your app: ingress webhooks (Mailgun/Mandrill/Postmark/SendGrid/SMTP relay), the `ApplicationMailbox` routing DSL, mailbox classes, `InboundEmail` lifecycle, and testing inbound mail.
Guide: https://guides.rubyonrails.org/action_mailbox_basics.html

## How it fits together

```
Provider webhook / SMTP relay
        │  (raw RFC 822 message)
        ▼
Ingress controller (ActionMailbox::Base­Controller subclass)
        │  ActionMailbox::InboundEmail.create_and_extract_message_id!(source)
        ▼
InboundEmail  (status: pending) ── raw_email stored as an Active Storage blob
        │  after_create_commit → RoutingJob (async)
        ▼
InboundEmail#route → ApplicationMailbox.route(inbound_email)
        │  ActionMailbox::Router matches routing rules
        ▼
MatchedMailbox.receive(inbound_email)   (status → processing)
        │  before/around_processing callbacks → #process
        ▼
status → delivered | bounced | failed
        │  after_update_commit, if processed? → IncinerationJob (delayed)
        ▼
raw_email blob purged after `config.action_mailbox.incinerate_after` (default 30.days)
```

## Setup

```bash
bin/rails action_mailbox:install   # copies app/mailboxes/application_mailbox.rb,
                                    # adds `# config.action_mailbox.ingress = :relay` to production.rb,
                                    # installs Active Storage + Action Mailbox migrations
bin/rails db:migrate
```

Local dev/test UI (no real ingress needed) — the **Conductor**, mounted by the engine:

```
http://localhost:3000/rails/conductor/action_mailbox/inbound_emails
```

Lets you paste/upload a raw email or fill a simple form, then reroute or incinerate existing `InboundEmail`s.

## Ingress configuration

Set exactly one ingress in `config/environments/production.rb`:

```ruby
config.action_mailbox.ingress = :mailgun   # :mandrill, :postmark, :sendgrid, :relay
```

The base ingress controller 404s any request unless `ActionMailbox.ingress` matches that provider's name (`ActionMailbox::BaseController#ensure_configured`), so only one ingress is ever active per environment.

| Provider | `ingress =` | Credential key (`credentials.action_mailbox.*`) | Env var fallback | Webhook URL to configure |
|---|---|---|---|---|
| Mailgun | `:mailgun` | `mailgun_signing_key` | `MAILGUN_INGRESS_SIGNING_KEY` | `POST /rails/action_mailbox/mailgun/inbound_emails/mime` (must end in `mime` — Mailgun-specific) |
| Mandrill | `:mandrill` | `mandrill_api_key` | `MANDRILL_INGRESS_API_KEY` | `POST /rails/action_mailbox/mandrill/inbound_emails` (also responds to `GET` for Mandrill's webhook health check) |
| Postmark | `:postmark` | `ingress_password` | `RAILS_INBOUND_EMAIL_PASSWORD` | `POST https://actionmailbox:PASSWORD@example.com/rails/action_mailbox/postmark/inbound_emails` |
| SendGrid | `:sendgrid` | `ingress_password` | `RAILS_INBOUND_EMAIL_PASSWORD` | `POST https://actionmailbox:PASSWORD@example.com/rails/action_mailbox/sendgrid/inbound_emails` |
| SMTP relay (Postfix/Exim/Qmail or any MTA) | `:relay` | `ingress_password` | `RAILS_INBOUND_EMAIL_PASSWORD` | none (pipe to a rake task, below) — the ingress itself POSTs to `/rails/action_mailbox/relay/inbound_emails` with HTTP Basic auth (`actionmailbox` / password) |

Credentials are set with `bin/rails credentials:edit`:

```yaml
action_mailbox:
  mailgun_signing_key: xxxx      # or mandrill_api_key / ingress_password
```

Provider-specific notes:

- **Mailgun** — validates an HMAC-SHA256 signature over `timestamp+token` using the signing key; rejects requests where the timestamp is more than 2 minutes old. Requires `body-mime` param (raw RFC 822).
- **Mandrill** — POST body is a `mandrill_events` JSON array; only `event == "inbound"` entries are ingested, each pulling `msg.raw_msg`. Validates `X-Mandrill-Signature` (HMAC-SHA1 over the request URL + sorted POST params).
- **Postmark** — HTTP Basic auth. **Must** enable *"Include raw email content in JSON payload"* in the Postmark inbound webhook settings, or the required `RawEmail` param is missing (422).
- **SendGrid** — HTTP Basic auth. **Must** check *"Post the raw, full MIME message"* in the Inbound Parse settings, or the required `email` param is missing.
- **Relay/Postfix (and Exim, Qmail)** — the MTA pipes the raw message to a Rails rake task over STDIN, which POSTs it (with Basic auth) to the `:relay` ingress endpoint:

```bash
# Configure Postfix/Exim/Qmail to pipe to one of these — they all hit the same :relay ingress:
bin/rails action_mailbox:ingress:postfix URL=https://example.com/rails/action_mailbox/relay/inbound_emails INGRESS_PASSWORD=...
bin/rails action_mailbox:ingress:exim    URL=https://example.com/rails/action_mailbox/relay/inbound_emails INGRESS_PASSWORD=...
bin/rails action_mailbox:ingress:qmail   URL=https://example.com/rails/action_mailbox/relay/inbound_emails INGRESS_PASSWORD=...
```

These tasks wrap `ActionMailbox::Relayer`, which posts `Content-Type: message/rfc822` and maps the HTTP response to an SMTP-style exit/result code (`2.0.0` success, `4.x` transient failure, `5.x` permanent failure) so the MTA can requeue or bounce appropriately.

## `ApplicationMailbox` routing DSL

`app/mailboxes/application_mailbox.rb` (created by the installer):

```ruby
class ApplicationMailbox < ActionMailbox::Base
  # Regexp — matches if ANY recipient (to, cc, bcc, X-Original-To, X-Forwarded-To) matches
  routing(/^save@/i     => :forwards)
  routing(/@replies\./i => :replies)

  # String — exact (case-insensitive) match against any recipient
  routing "help@example.com" => :help

  # Proc/lambda — called with the inbound_email record, truthy return = match
  routing ->(inbound_email) { inbound_email.mail.to.size > 2 } => :multiple_recipients

  # Any object responding to #match?(inbound_email) — truthy = match
  routing CustomAddress.new => :custom

  # :all — catch-all for anything not already matched (evaluate last)
  routing :all => :backstop
end
```

- `routing` accepts a Hash and can be called multiple times (rules accumulate); the **first** matching route wins (`ActionMailbox::Router#mailbox_for` uses `Array#detect`).
- The mailbox name in `to:` maps to a class via `"#{name.to_s.camelize}Mailbox".constantize` — `:forwards` → `ForwardsMailbox`.
- If **no** route matches, `Router#route` marks the email `bounced!` and raises `ActionMailbox::Router::RoutingError`.
- Matching is against `mail.recipients` (`to + cc + bcc + X-Original-To + X-Forwarded-To`), not just `to` — a `Regexp`/`String` route can hit any of those headers.

## Mailbox classes

```bash
bin/rails generate mailbox forwards
# => app/mailboxes/forwards_mailbox.rb
#    app/mailboxes/application_mailbox.rb (only if missing)
#    test/mailboxes/forwards_mailbox_test.rb
```

```ruby
# app/mailboxes/forwards_mailbox.rb
class ForwardsMailbox < ApplicationMailbox
  before_processing :ensure_sender_is_a_user

  def process
    Forward.create! source: mail.decoded, recipient: mail.to.first
  end

  private
    def ensure_sender_is_a_user
      unless User.exists?(email_address: mail.from)
        bounce_with UserRequiredMailer.missing(inbound_email)
      end
    end
end
```

- Override `#process` — the framework calls it via `Base.receive(inbound_email) → new(inbound_email).perform_processing`, wrapped in `run_callbacks :process`.
- Callbacks: `before_processing`, `after_processing`, `around_processing` (class macros backed by `ActiveSupport::Callbacks`, `terminator:` stops the chain once `finished_processing?` is true, i.e. delivered or bounced).
- `mail` and `inbound_email` are available as instance methods inside the mailbox (`mail` is delegated to `inbound_email.mail`).

### Bouncing

```ruby
bounce_with(message)      # inbound_email.bounced! ; message.deliver_later  (async bounce email)
bounce_now_with(message)  # inbound_email.bounced! ; message.deliver_now   (sync bounce email)
bounced!                  # inbound_email.bounced!  — halts processing silently, no bounce email sent
```

`message` is the `Mail::Message`/`ActionMailer::MessageDelivery` returned by an Action Mailer method call (not yet delivered) — `bounce_with`/`bounce_now_with` deliver it for you and flip the `InboundEmail` status.

Exceptions can be handled class-wide with the standard `ActiveSupport::Rescuable` API (included in `ActionMailbox::Base`):

```ruby
class ForwardsMailbox < ApplicationMailbox
  rescue_from(ApplicationSpecificVerificationError) { bounced! }
end
```

Any *unhandled* exception raised during `#process` (or its callbacks) sets status to `failed` and re-raises.

## `InboundEmail` — states & attributes

Backed by `action_mailbox_inbound_emails` (an Active Record model, `ActionMailbox::InboundEmail`), with `raw_email` as a `has_one_attached` Active Storage blob (`message/rfc822`).

```ruby
enum :status, %i[ pending processing delivered failed bounced ]
```

| Status | Meaning |
|---|---|
| `pending` | Received by an ingress controller, scheduled for routing (`after_create_commit :route_later`). |
| `processing` | A mailbox is actively running `#process`. |
| `delivered` | `#process` completed without bouncing. |
| `bounced` | Mailbox called `bounce_with` / `bounce_now_with` / `bounced!`, or no route matched. |
| `failed` | An unhandled exception was raised during processing. |

```ruby
inbound_email.processed?   # true for delivered? || failed? || bounced?
inbound_email.mail         # => Mail::Message, memoized: Mail.from_source(source)
inbound_email.source       # => raw RFC 822 text, memoized: raw_email.download
inbound_email.message_id   # extracted from the Message-ID header, or generated if missing/invalid
inbound_email.route        # ApplicationMailbox.route(self) — invoked by RoutingJob
```

Common `Mail::Message` accessors on `mail` (standard `mail` gem, plus Action Mailbox extensions):

```ruby
mail.from / mail.to / mail.cc / mail.bcc     # arrays of address strings
mail.subject
mail.body.decoded / mail.decoded             # plain body text (shorthand)
mail.attachments                             # Mail::AttachmentsList
mail.multipart? / mail.html_part / mail.text_part
mail.date

# Action Mailbox's Mail::Message extensions (lib/action_mailbox/mail_ext):
mail.recipients            # to + cc + bcc + X-Original-To + X-Forwarded-To (String array) — used for routing
mail.recipients_addresses  # same, as Mail::Address objects
mail.from_address           # first Mail::Address in From
mail.reply_to_address       # first Mail::Address in Reply-To  (new in Rails 8.1.0)
```

**Incineration** — once `processed?`, the record (and its blob) is scheduled for deletion:

```ruby
# config/environments/production.rb
config.action_mailbox.incinerate_after = 30.days   # default; use false/never to disable scheduling logic timing
config.action_mailbox.incinerate = true             # set false to disable incineration entirely
```

Incineration runs via a delayed `ActionMailbox::IncinerationJob` (queue: `config.action_mailbox.queues[:incineration]`, default `:action_mailbox_incineration`); routing likewise runs through `ActionMailbox::RoutingJob` (queue `:action_mailbox_routing`).

## Testing inbound mail

Rails auto-generates `test/mailboxes/forwards_mailbox_test.rb` extending `ActionMailbox::TestCase`, which mixes in `ActionMailbox::TestHelper`:

```ruby
require "test_helper"

class ForwardsMailboxTest < ActionMailbox::TestCase
  test "receiving a forward routes and processes" do
    receive_inbound_email_from_mail(
      to:      "save@example.com",
      from:    users(:dave).email_address,
      subject: "Fwd: check this out",
      body:    "Some forwarded content"
    )

    assert_equal 1, Forward.count
  end

  test "unknown sender bounces" do
    inbound_email = receive_inbound_email_from_mail(from: "stranger@example.com", to: "save@example.com")
    assert inbound_email.bounced?
  end

  test "multipart email" do
    receive_inbound_email_from_mail do
      to "David Heinemeier Hansson <david@loudthinking.com>"
      from "Bilbo Baggins <bilbo@bagend.com>"
      subject "Come down to the Shire!"
      text_part { body "Please join us for a party at Bag End" }
      html_part { body "<h1>Please join us for a party at Bag End</h1>" }
    end
  end

  test "from a raw source fixture" do
    receive_inbound_email_from_fixture("welcome.eml")  # test/fixtures/files/welcome.eml
  end
end
```

- `create_inbound_email_from_*` builds and persists an `InboundEmail` (default `status: :processing`) **without** routing it — useful to test a mailbox's `#process` in isolation via `ForwardsMailbox.receive(inbound_email)`.
- `receive_inbound_email_from_*` does the same, then immediately calls `.route` — the full routing + processing path runs synchronously in the test.
- `_from_mail` accepts either keyword args (`to:`, `from:`, `subject:`, `body:`, ...) or a block using the `mail` gem's DSL (`text_part`/`html_part`, or a block parameter `|mail| mail.to "..."`).
- `_from_source` takes a raw RFC 822 string; `_from_fixture` reads an `.eml` file from `test/fixtures/files/`.
- These helpers are also usable directly inside `ActiveSupport::TestCase` by `include ActionMailbox::TestHelper`.

## Key API — classes & methods

| Method / class | Purpose |
|---|---|
| [`ActionMailbox::Base`](https://api.rubyonrails.org/classes/ActionMailbox/Base.html) | Base class for all mailboxes; inherit via `ApplicationMailbox`, not directly |
| [`ActionMailbox::Base.receive(inbound_email)`](https://api.rubyonrails.org/classes/ActionMailbox/Base.html#method-c-receive) | Entry point: `new(inbound_email).perform_processing` |
| `ActionMailbox::Base#process` | Override in subclasses — the actual handling logic |
| `ActionMailbox::Base#bounce_with(message)` / `#bounce_now_with(message)` | Mark `bounced!` and deliver a bounce mail later/now |
| `ActionMailbox::Base#bounced!` | Mark `bounced!` with no outgoing bounce email (delegates to `inbound_email`) |
| `ActionMailbox::Base#finished_processing?` | True once `delivered?` or `bounced?` — used as the callback terminator |
| `before_processing` / `after_processing` / `around_processing` | Class macros (`ActionMailbox::Callbacks`) wrapping `#process` |
| [`ActionMailbox::Base.routing(hash)`](https://api.rubyonrails.org/classes/ActionMailbox/Base.html) | Register routes on the (class-shared) `ActionMailbox::Router` |
| [`ActionMailbox::Router`](https://api.rubyonrails.org/classes/ActionMailbox/Router.html) | `#add_route(address, to:)`, `#route(inbound_email)`, `#mailbox_for(inbound_email)` |
| `ActionMailbox::Router::Route#match?(inbound_email)` | Dispatches on address type: `:all`, `String`, `Regexp`, `Proc`, or `#match?`-duck-type |
| `ActionMailbox::Router::RoutingError` | Raised when no route matches (email is `bounced!` first) |
| [`ActionMailbox::InboundEmail`](https://api.rubyonrails.org/classes/ActionMailbox/InboundEmail.html) | AR model: `#mail`, `#source`, `#processed?`, `#route`, `enum :status` |
| `ActionMailbox::InboundEmail.create_and_extract_message_id!(source, **opts)` | Used by every ingress controller to persist the raw email + extract `Message-ID` |
| `ActionMailbox::RoutingJob` / `ActionMailbox::IncinerationJob` | Active Jobs behind async routing and delayed incineration |
| `ActionMailbox::Relayer` | HTTP client used by the `action_mailbox:ingress:{postfix,exim,qmail}` rake tasks |
| [`ActionMailbox::TestHelper`](https://api.rubyonrails.org/classes/ActionMailbox/TestHelper.html#method-i-receive_inbound_email_from_mail) | `create_/receive_inbound_email_from_{mail,source,fixture}` |
| [`ActionMailbox::TestCase`](https://api.rubyonrails.org/classes/ActionMailbox/TestCase.html) | `ActiveSupport::TestCase` subclass with `TestHelper` mixed in |
| `config.action_mailbox.ingress` | `:mailgun`, `:mandrill`, `:postmark`, `:sendgrid`, or `:relay` |
| `config.action_mailbox.incinerate` / `.incinerate_after` | Toggle + delay (default `30.days`) before purging processed emails |
| `config.action_mailbox.queues[:routing]` / `[:incineration]` | Active Job queue names for the two background jobs |
| `config.action_mailbox.storage_service` | Active Storage service name for the `raw_email` blob (defaults to the app's default service) |

## Gotchas & 8.1 changes

- **8.1 adds `mail.reply_to_address`** (`Mail::Message#reply_to_address`, alongside the existing `from_address`) — returns the first `Mail::Address` in the `Reply-To` header, or `nil`. No other Action Mailbox behavior changed in 8.1 (per the official CHANGELOG — 8.1.0/8.1.1/8.1.2 otherwise list "No changes").
- Only **one** ingress can be active per environment/process — `ActionMailbox.ingress` is a single value, and every ingress controller 404s unless its own name matches it. You can't run Mailgun and Postmark ingresses simultaneously from the same `ActionMailbox.ingress` setting.
- `:relay`'s route is `/rails/action_mailbox/relay/inbound_emails` regardless of which MTA task you use — `bin/rails action_mailbox:ingress:postfix|:exim|:qmail` are just three STDIN-driven wrappers around the same `:relay` HTTP endpoint and `ActionMailbox::Relayer`; the MTA name only picks the SMTP-style exit code convention, not the URL.
- Postmark/SendGrid ingress **will 422** unless you tick the provider setting that includes the *raw* MIME/email content in the webhook payload — a very common setup mistake.
- Routing runs **asynchronously** by default (`InboundEmail#route_later` enqueues `RoutingJob`) — in tests, use `receive_inbound_email_from_*` (which calls `.route` directly, synchronously) rather than relying on the job queue, unless you're explicitly testing the async path with `perform_enqueued_jobs`.
- No matching route → the email is `bounced!` and `ActionMailbox::Router::RoutingError` is raised (not silently dropped) — make sure you have a final `routing :all => :your_catch_all_mailbox` if you don't want unmatched mail to blow up background job processing.
- `bounced!` alone sends **no** email to the original sender — pair it with `bounce_with`/`bounce_now_with` and an Action Mailer method if you want the sender notified.
- `raw_email` is stored via Active Storage — Action Mailbox is a hard dependency on Active Storage being configured (`config.active_storage.service`), even if you never attach files through your own models.
- Incineration deletes the `InboundEmail` row and its blob after `incinerate_after` — treat processed inbound emails as ephemeral; persist anything you need (attachments, parsed data) into your own models during `#process`.
- Basic-auth ingresses (Postmark/SendGrid/relay) are insecure over plain HTTP since the password travels in cleartext — always terminate TLS in front of these webhook endpoints.

## See also

- `21-action-mailer.md` — outbound mail (used for bounce notifications sent via `bounce_with`/`bounce_now_with`, and for auto-replying to inbound messages).
- `23-action-text.md` — persisting rich-text bodies parsed out of an inbound email into an `ActionText::RichText`-backed model attribute.
- `24-active-storage.md` — `InboundEmail#raw_email` is an Active Storage attachment; attachments extracted from `mail.attachments` are typically re-attached to your own models via Active Storage too.
