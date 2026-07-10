# Rails API Map — api.rubyonrails.org

**Rails 8.1** (stable 8.1.3)
Scope: a top-down, navigable map of the entire Ruby on Rails API surface — one section per gem/module, with the workhorse public classes/mixins you actually reach for daily and a deep link to each.
Full reference: <https://api.rubyonrails.org/>

---

## How Rails' API is organized (read this first)

Rails is **modular by design**: Active Record, Active Model, Action Pack, and Action View can each be used independently, and the peripheral libraries (Action Mailer, Active Job, Action Cable, Active Storage, Action Text, Action Mailbox, Active Support, Railties) plug in on top. Most user-facing behavior is delivered through **mixins/`Concern`s** rather than deep inheritance — e.g. `ActiveRecord::Base` gets its query DSL from `QueryMethods`, its finders from `FinderMethods`, its aggregates from `Calculations`. Knowing the mixin names is how you find the actual method docs.

**Navigating api.rubyonrails.org:**
- **Search box** (top-left, or press `/`): type a class, module, or method name; results filter live.
- **Method filter**: type a search term ending in `()` — e.g. `where()`, `find_by()`, `pluck()` — to restrict results to **methods** (not classes). Great when you know the method but not the class.
- **Frame panes**: left column lists classes/files; right pane shows the selected page. Each class page lists its **included modules**, **class methods**, and **instance methods**, with "Show source" toggles.
- **URL convention** for deep links: `https://api.rubyonrails.org/classes/<Namespace>/<Class>.html` — `::` becomes `/`. READMEs live at `/files/<gem>/README_*.html`.

---

## Active Record — database-backed models & ORM

Namespaces: `ActiveRecord`, `ActiveRecord::Associations`, `ActiveRecord::ConnectionAdapters`, `ActiveRecord::Migration`, `ActiveRecord::Relation` internals. Most query methods live on **mixins** that `Relation`/`Base` include.

| Class/Module | Purpose | Link |
|---|---|---|
| `ActiveRecord::Base` | Root of all models; near-zero-config persistence layer | [link](https://api.rubyonrails.org/classes/ActiveRecord/Base.html) |
| `ActiveRecord::Relation` | Lazy, chainable query object returned by scopes/`all` | [link](https://api.rubyonrails.org/classes/ActiveRecord/Relation.html) |
| `ActiveRecord::QueryMethods` | `where`, `select`, `joins`, `includes`, `order`, `group`, `with` (CTE) | [link](https://api.rubyonrails.org/classes/ActiveRecord/QueryMethods.html) |
| `ActiveRecord::FinderMethods` | `find`, `find_by`, `first`, `last`, `take`, `exists?` | [link](https://api.rubyonrails.org/classes/ActiveRecord/FinderMethods.html) |
| `ActiveRecord::Calculations` | `count`, `sum`, `average`, `minimum`, `maximum`, `pluck` | [link](https://api.rubyonrails.org/classes/ActiveRecord/Calculations.html) |
| `ActiveRecord::Batches` | `find_each`, `find_in_batches`, `in_batches` | [link](https://api.rubyonrails.org/classes/ActiveRecord/Batches.html) |
| `ActiveRecord::Associations::ClassMethods` | `has_many`, `has_one`, `belongs_to`, `has_and_belongs_to_many` | [link](https://api.rubyonrails.org/classes/ActiveRecord/Associations/ClassMethods.html) |
| `ActiveRecord::Scoping::Named::ClassMethods` | `scope`, `default_scope` | [link](https://api.rubyonrails.org/classes/ActiveRecord/Scoping/Named/ClassMethods.html) |
| `ActiveRecord::Validations` | Validation macros + `valid?`, `errors` | [link](https://api.rubyonrails.org/classes/ActiveRecord/Validations.html) |
| `ActiveRecord::Callbacks` | Lifecycle hooks (`before_save`, `after_commit`, …) | [link](https://api.rubyonrails.org/classes/ActiveRecord/Callbacks.html) |
| `ActiveRecord::Transactions::ClassMethods` | `transaction`, `after_commit`, `after_rollback` | [link](https://api.rubyonrails.org/classes/ActiveRecord/Transactions/ClassMethods.html) |
| `ActiveRecord::Persistence` | `save`, `update`, `destroy`, `create`, `insert_all`, `upsert_all` | [link](https://api.rubyonrails.org/classes/ActiveRecord/Persistence.html) |
| `ActiveRecord::Enum` | `enum` attribute declaration + scopes/predicates | [link](https://api.rubyonrails.org/classes/ActiveRecord/Enum.html) |
| `ActiveRecord::SecureToken::ClassMethods` | `has_secure_token` | [link](https://api.rubyonrails.org/classes/ActiveRecord/SecureToken/ClassMethods.html) |
| `ActiveRecord::AttributeMethods::Dirty` | Change tracking (`changed?`, `saved_change_to_*`) | [link](https://api.rubyonrails.org/classes/ActiveRecord/AttributeMethods/Dirty.html) |
| `ActiveRecord::NestedAttributes::ClassMethods` | `accepts_nested_attributes_for` | [link](https://api.rubyonrails.org/classes/ActiveRecord/NestedAttributes/ClassMethods.html) |
| `ActiveRecord::Migration` | Schema DSL: `create_table`, `add_column`, `change` | [link](https://api.rubyonrails.org/classes/ActiveRecord/Migration.html) |
| `ActiveRecord::ConnectionAdapters::SchemaStatements` | Migration column/index/table statements | [link](https://api.rubyonrails.org/classes/ActiveRecord/ConnectionAdapters/SchemaStatements.html) |
| `ActiveRecord::QueryCache` | Per-request SQL query caching | [link](https://api.rubyonrails.org/classes/ActiveRecord/QueryCache.html) |

## Active Model — model behavior without a database

Namespaces: `ActiveModel`, `ActiveModel::Type`, `ActiveModel::Validations`. Mix these into POROs to get Active-Record-like behavior for form objects, service inputs, etc.

| Class/Module | Purpose | Link |
|---|---|---|
| `ActiveModel::Model` | One-shot mixin: attribute assignment + validations + naming | [link](https://api.rubyonrails.org/classes/ActiveModel/Model.html) |
| `ActiveModel::API` | Minimal interface for Action Pack (forms/URLs) integration | [link](https://api.rubyonrails.org/classes/ActiveModel/API.html) |
| `ActiveModel::Attributes` | `attribute :name, :type` typed attribute declarations | [link](https://api.rubyonrails.org/classes/ActiveModel/Attributes.html) |
| `ActiveModel::AttributeAssignment` | `assign_attributes` mass assignment | [link](https://api.rubyonrails.org/classes/ActiveModel/AttributeAssignment.html) |
| `ActiveModel::Validations` | `validates`, custom validators, `errors` | [link](https://api.rubyonrails.org/classes/ActiveModel/Validations.html) |
| `ActiveModel::Callbacks` | Generate `before/around/after` lifecycle hooks | [link](https://api.rubyonrails.org/classes/ActiveModel/Callbacks.html) |
| `ActiveModel::Dirty` | Change tracking for POROs | [link](https://api.rubyonrails.org/classes/ActiveModel/Dirty.html) |
| `ActiveModel::Serialization` | `serializable_hash`, `as_json` interface | [link](https://api.rubyonrails.org/classes/ActiveModel/Serialization.html) |
| `ActiveModel::Naming` | `model_name` introspection for routes/i18n | [link](https://api.rubyonrails.org/classes/ActiveModel/Naming.html) |
| `ActiveModel::Translation` | i18n for attribute/human names | [link](https://api.rubyonrails.org/classes/ActiveModel/Translation.html) |
| `ActiveModel::Conversion` | `to_model`, `to_key`, `to_param` for view helpers | [link](https://api.rubyonrails.org/classes/ActiveModel/Conversion.html) |
| `ActiveModel::SecurePassword::ClassMethods` | `has_secure_password` (bcrypt) | [link](https://api.rubyonrails.org/classes/ActiveModel/SecurePassword/ClassMethods.html) |
| `ActiveModel::Errors` | Error collection API (`add`, `full_messages`) | [link](https://api.rubyonrails.org/classes/ActiveModel/Errors.html) |
| `ActiveModel::Type` | Attribute type coercion registry | [link](https://api.rubyonrails.org/classes/ActiveModel/Type.html) |

## Action Pack — controllers, routing, HTTP

Two sub-frameworks: **Action Controller** (request handlers) and **Action Dispatch** (routing, request/response, middleware).

### Action Controller
| Class/Module | Purpose | Link |
|---|---|---|
| `ActionController::Base` | Full-stack controller (views, cookies, flash, CSRF) | [link](https://api.rubyonrails.org/classes/ActionController/Base.html) |
| `ActionController::API` | Lightweight controller base for JSON/API apps | [link](https://api.rubyonrails.org/classes/ActionController/API.html) |
| `ActionController::Metal` | Bare-metal controller for custom stacks | [link](https://api.rubyonrails.org/classes/ActionController/Metal.html) |
| `ActionController::StrongParameters` | `params.require`, `.permit`, `.expect` | [link](https://api.rubyonrails.org/classes/ActionController/StrongParameters.html) |
| `ActionController::Parameters` | Whitelisting params object | [link](https://api.rubyonrails.org/classes/ActionController/Parameters.html) |
| `ActionController::MimeResponds` | `respond_to` / format negotiation | [link](https://api.rubyonrails.org/classes/ActionController/MimeResponds.html) |
| `ActionController::Renderers` | `render json:`, custom renderers | [link](https://api.rubyonrails.org/classes/ActionController/Renderers.html) |
| `ActionController::Cookies` | `cookies` accessor (signed/encrypted) | [link](https://api.rubyonrails.org/classes/ActionController/Cookies.html) |
| `ActionController::Flash` | `flash` messages | [link](https://api.rubyonrails.org/classes/ActionController/Flash.html) |
| `ActionController::HttpAuthentication` | Basic/Digest/Token auth helpers | [link](https://api.rubyonrails.org/classes/ActionController/HttpAuthentication.html) |
| `AbstractController::Callbacks::ClassMethods` | `before_action`, `after_action`, `around_action` | [link](https://api.rubyonrails.org/classes/AbstractController/Callbacks/ClassMethods.html) |
| `ActionController::Live` | Streaming responses (SSE) | [link](https://api.rubyonrails.org/classes/ActionController/Live.html) |

### Action Dispatch
| Class/Module | Purpose | Link |
|---|---|---|
| `ActionDispatch::Routing::Mapper` | The `routes.rb` DSL: `resources`, `get`, `namespace`, `scope` | [link](https://api.rubyonrails.org/classes/ActionDispatch/Routing/Mapper.html) |
| `ActionDispatch::Request` | Incoming request wrapper (`params`, `headers`, `format`) | [link](https://api.rubyonrails.org/classes/ActionDispatch/Request.html) |
| `ActionDispatch::Response` | Outgoing response (`status`, `headers`, `body`) | [link](https://api.rubyonrails.org/classes/ActionDispatch/Response.html) |
| `ActionDispatch::Integration::RequestHelpers` | `get`/`post`/`follow_redirect!` in integration tests | [link](https://api.rubyonrails.org/classes/ActionDispatch/Integration/RequestHelpers.html) |
| `ActionDispatch::IntegrationTest` | Base class for integration/system tests | [link](https://api.rubyonrails.org/classes/ActionDispatch/IntegrationTest.html) |
| `ActionDispatch::SystemTestCase` | Capybara-driven browser system tests | [link](https://api.rubyonrails.org/classes/ActionDispatch/SystemTestCase.html) |
| `ActionDispatch::MiddlewareStack` | Inspect/insert Rack middleware | [link](https://api.rubyonrails.org/classes/ActionDispatch/MiddlewareStack.html) |
| `ActionDispatch::SSL` | Force-HTTPS / HSTS middleware | [link](https://api.rubyonrails.org/classes/ActionDispatch/SSL.html) |

## Action View — templates & view helpers

Namespaces: `ActionView`, `ActionView::Helpers`. Helpers are the daily driver.

| Class/Module | Purpose | Link |
|---|---|---|
| `ActionView::Base` | View context that renders templates | [link](https://api.rubyonrails.org/classes/ActionView/Base.html) |
| `ActionView::Helpers::FormHelper` | Model-bound `form_with`, `form_for`, field helpers | [link](https://api.rubyonrails.org/classes/ActionView/Helpers/FormHelper.html) |
| `ActionView::Helpers::FormTagHelper` | Non-model form tag helpers | [link](https://api.rubyonrails.org/classes/ActionView/Helpers/FormTagHelper.html) |
| `ActionView::Helpers::FormOptionsHelper` | `select`, `options_for_select`, collection selects | [link](https://api.rubyonrails.org/classes/ActionView/Helpers/FormOptionsHelper.html) |
| `ActionView::Helpers::UrlHelper` | `link_to`, `button_to`, `url_for` | [link](https://api.rubyonrails.org/classes/ActionView/Helpers/UrlHelper.html) |
| `ActionView::Helpers::TagHelper` | `tag`, `content_tag`, `token_list` | [link](https://api.rubyonrails.org/classes/ActionView/Helpers/TagHelper.html) |
| `ActionView::Helpers::AssetTagHelper` | `image_tag`, `javascript_include_tag`, `stylesheet_link_tag` | [link](https://api.rubyonrails.org/classes/ActionView/Helpers/AssetTagHelper.html) |
| `ActionView::Helpers::NumberHelper` | `number_to_currency`, `number_with_delimiter` | [link](https://api.rubyonrails.org/classes/ActionView/Helpers/NumberHelper.html) |
| `ActionView::Helpers::SanitizeHelper` | `sanitize`, `strip_tags` | [link](https://api.rubyonrails.org/classes/ActionView/Helpers/SanitizeHelper.html) |
| `ActionView::Helpers::TranslationHelper` | `t`, `l` view i18n | [link](https://api.rubyonrails.org/classes/ActionView/Helpers/TranslationHelper.html) |
| `ActionView::Helpers::CacheHelper` | `cache` fragment/russian-doll caching | [link](https://api.rubyonrails.org/classes/ActionView/Helpers/CacheHelper.html) |
| `ActionView::Layouts` | Layout selection (`layout`) | [link](https://api.rubyonrails.org/classes/ActionView/Layouts.html) |
| `ActionView::Rendering` | `render` template/partial resolution | [link](https://api.rubyonrails.org/classes/ActionView/Rendering.html) |

## Action Mailer — email generation & delivery

| Class/Module | Purpose | Link |
|---|---|---|
| `ActionMailer::Base` | Mailer base; define methods that build `Mail::Message` | [link](https://api.rubyonrails.org/classes/ActionMailer/Base.html) |
| `ActionMailer::MessageDelivery` | Result of a mailer call; `deliver_now` / `deliver_later` | [link](https://api.rubyonrails.org/classes/ActionMailer/MessageDelivery.html) |
| `ActionMailer::Parameterized` | `with(...)` parameterized mailers | [link](https://api.rubyonrails.org/classes/ActionMailer/Parameterized.html) |
| `ActionMailer::Preview` | Browser previews of mailers | [link](https://api.rubyonrails.org/classes/ActionMailer/Preview.html) |
| `ActionMailer::MailDeliveryJob` | Active Job used by `deliver_later` | [link](https://api.rubyonrails.org/classes/ActionMailer/MailDeliveryJob.html) |
| `ActionMailer::Callbacks` | `before_deliver` / `after_deliver` hooks | [link](https://api.rubyonrails.org/classes/ActionMailer/Callbacks.html) |

## Action Mailbox — inbound email routing

| Class/Module | Purpose | Link |
|---|---|---|
| `ActionMailbox::Base` | Base for mailboxes; `process` inbound mail | [link](https://api.rubyonrails.org/classes/ActionMailbox/Base.html) |
| `ActionMailbox::Routing` | `routing` DSL matching recipients to mailboxes | [link](https://api.rubyonrails.org/classes/ActionMailbox/Routing.html) |
| `ActionMailbox::Router` | Routes `InboundEmail`s to the right mailbox | [link](https://api.rubyonrails.org/classes/ActionMailbox/Router.html) |
| `ActionMailbox::InboundEmail` | AR model tracking received-email lifecycle | [link](https://api.rubyonrails.org/classes/ActionMailbox/InboundEmail.html) |

## Active Job — background jobs

Namespaces: `ActiveJob`, `ActiveJob::QueueAdapters`.

| Class/Module | Purpose | Link |
|---|---|---|
| `ActiveJob::Base` | Job base; define `perform`, call `perform_later` | [link](https://api.rubyonrails.org/classes/ActiveJob/Base.html) |
| `ActiveJob::Enqueuing::ClassMethods` | `perform_later`, `set(wait:, queue:)` | [link](https://api.rubyonrails.org/classes/ActiveJob/Enqueuing/ClassMethods.html) |
| `ActiveJob::Execution` | `perform_now` execution path | [link](https://api.rubyonrails.org/classes/ActiveJob/Execution.html) |
| `ActiveJob::Exceptions::ClassMethods` | `retry_on`, `discard_on` | [link](https://api.rubyonrails.org/classes/ActiveJob/Exceptions/ClassMethods.html) |
| `ActiveJob::Callbacks` | `before_perform` / `around_enqueue` hooks | [link](https://api.rubyonrails.org/classes/ActiveJob/Callbacks.html) |
| `ActiveJob::Continuation` | **New in 8.1** — interrupt & resume long jobs in steps | [link](https://api.rubyonrails.org/classes/ActiveJob/Continuation.html) |
| `ActiveJob::QueueAdapters` | Pluggable backends (Solid Queue, Sidekiq, …) | [link](https://api.rubyonrails.org/classes/ActiveJob/QueueAdapters.html) |
| `ActiveJob::ConfiguredJob` | Result of `set(...)` carrying options | [link](https://api.rubyonrails.org/classes/ActiveJob/ConfiguredJob.html) |

## Action Cable — WebSockets

| Class/Module | Purpose | Link |
|---|---|---|
| `ActionCable::Channel::Base` | Server channel; `subscribed`, `receive`, actions | [link](https://api.rubyonrails.org/classes/ActionCable/Channel/Base.html) |
| `ActionCable::Channel::Streams` | `stream_from` / `stream_for` subscriptions | [link](https://api.rubyonrails.org/classes/ActionCable/Channel/Streams.html) |
| `ActionCable::Channel::Broadcasting::ClassMethods` | `broadcast_to` from a channel | [link](https://api.rubyonrails.org/classes/ActionCable/Channel/Broadcasting/ClassMethods.html) |
| `ActionCable::Connection::Base` | Per-client connection; `connect`, identifiers | [link](https://api.rubyonrails.org/classes/ActionCable/Connection/Base.html) |
| `ActionCable::Connection::Identification::ClassMethods` | `identified_by` current-user tagging | [link](https://api.rubyonrails.org/classes/ActionCable/Connection/Identification/ClassMethods.html) |
| `ActionCable::Server::Broadcasting` | `ActionCable.server.broadcast` | [link](https://api.rubyonrails.org/classes/ActionCable/Server/Broadcasting.html) |

## Active Storage — file uploads & attachments

| Class/Module | Purpose | Link |
|---|---|---|
| `ActiveStorage::Attached::Model` | `has_one_attached`, `has_many_attached` macros | [link](https://api.rubyonrails.org/classes/ActiveStorage/Attached/Model.html) |
| `ActiveStorage::Attached::One` | Single-attachment proxy (`attach`, `attached?`) | [link](https://api.rubyonrails.org/classes/ActiveStorage/Attached/One.html) |
| `ActiveStorage::Attached::Many` | Many-attachments proxy | [link](https://api.rubyonrails.org/classes/ActiveStorage/Attached/Many.html) |
| `ActiveStorage::Blob` | Uploaded-file metadata + service key | [link](https://api.rubyonrails.org/classes/ActiveStorage/Blob.html) |
| `ActiveStorage::Attachment` | Polymorphic join between record and blob | [link](https://api.rubyonrails.org/classes/ActiveStorage/Attachment.html) |
| `ActiveStorage::Variant` | On-demand image transformations (`variant`) | [link](https://api.rubyonrails.org/classes/ActiveStorage/Variant.html) |
| `ActiveStorage::Analyzer` | Extract metadata (dimensions, duration) | [link](https://api.rubyonrails.org/classes/ActiveStorage/Analyzer.html) |
| `ActiveStorage::Previewer` | Generate previews (PDF, video) | [link](https://api.rubyonrails.org/classes/ActiveStorage/Previewer.html) |

## Action Text — rich text content

| Class/Module | Purpose | Link |
|---|---|---|
| `ActionText::Attribute::ClassMethods` | `has_rich_text` declaration | [link](https://api.rubyonrails.org/classes/ActionText/Attribute/ClassMethods.html) |
| `ActionText::RichText` | AR model storing Trix content per attribute | [link](https://api.rubyonrails.org/classes/ActionText/RichText.html) |
| `ActionText::Content` | Parsed/rendered rich-text document | [link](https://api.rubyonrails.org/classes/ActionText/Content.html) |
| `ActionText::Attachable` | Mixin to embed records into rich text | [link](https://api.rubyonrails.org/classes/ActionText/Attachable.html) |
| `ActionText::Attachment` | An embedded attachment node | [link](https://api.rubyonrails.org/classes/ActionText/Attachment.html) |

## Active Support — core extensions & utilities

Namespaces: `ActiveSupport`, `ActiveSupport::Cache`, `ActiveSupport::Notifications`, plus `core_ext` monkey-patches on Ruby core classes.

| Class/Module | Purpose | Link |
|---|---|---|
| `ActiveSupport::Concern` | Clean mixin authoring (`included`, `class_methods`) | [link](https://api.rubyonrails.org/classes/ActiveSupport/Concern.html) |
| `ActiveSupport::Callbacks` | Define/run `before/around/after` callback chains | [link](https://api.rubyonrails.org/classes/ActiveSupport/Callbacks.html) |
| `ActiveSupport::CurrentAttributes` | Per-request global state (`Current.user`) | [link](https://api.rubyonrails.org/classes/ActiveSupport/CurrentAttributes.html) |
| `ActiveSupport::Cache::Store` | Cache backend interface (`fetch`, `read`, `write`) | [link](https://api.rubyonrails.org/classes/ActiveSupport/Cache/Store.html) |
| `ActiveSupport::Notifications` | Instrumentation pub/sub (`instrument`, `subscribe`) | [link](https://api.rubyonrails.org/classes/ActiveSupport/Notifications.html) |
| `ActiveSupport::EventReporter` | **New in 8.1** — structured events via `Rails.event.notify` | [link](https://api.rubyonrails.org/classes/ActiveSupport/EventReporter.html) |
| `ActiveSupport::HashWithIndifferentAccess` | String/symbol-agnostic hash | [link](https://api.rubyonrails.org/classes/ActiveSupport/HashWithIndifferentAccess.html) |
| `ActiveSupport::TimeWithZone` | Timezone-aware time | [link](https://api.rubyonrails.org/classes/ActiveSupport/TimeWithZone.html) |
| `ActiveSupport::Duration` | `3.days`, `2.hours` arithmetic | [link](https://api.rubyonrails.org/classes/ActiveSupport/Duration.html) |
| `ActiveSupport::StringInquirer` | Query-style strings (`Rails.env.production?`) | [link](https://api.rubyonrails.org/classes/ActiveSupport/StringInquirer.html) |
| `ActiveSupport::MessageEncryptor` | Symmetric encrypt/decrypt of messages | [link](https://api.rubyonrails.org/classes/ActiveSupport/MessageEncryptor.html) |
| `ActiveSupport::MessageVerifier` | Sign/verify tamper-proof messages | [link](https://api.rubyonrails.org/classes/ActiveSupport/MessageVerifier.html) |
| `ActiveSupport::TaggedLogging` | Add contextual tags to log lines | [link](https://api.rubyonrails.org/classes/ActiveSupport/TaggedLogging.html) |
| `ActiveSupport::Deprecation` | Emit/collect deprecation warnings | [link](https://api.rubyonrails.org/classes/ActiveSupport/Deprecation.html) |
| `ActiveSupport::Inflector` | `pluralize`, `camelize`, `constantize` | [link](https://api.rubyonrails.org/classes/ActiveSupport/Inflector.html) |
| `ActiveSupport::NumberHelper` | Framework-agnostic number formatting | [link](https://api.rubyonrails.org/classes/ActiveSupport/NumberHelper.html) |

## Rails / Railties — the framework glue

| Class/Module | Purpose | Link |
|---|---|---|
| `Rails` | Top-level accessors: `Rails.env`, `.root`, `.logger`, `.cache`, `.application`, `.event` | [link](https://api.rubyonrails.org/classes/Rails.html) |
| `Rails::Application` | Boot, config, initializers, routes for the app | [link](https://api.rubyonrails.org/classes/Rails/Application.html) |
| `Rails::Engine` | Mountable mini-application (models/views/routes) | [link](https://api.rubyonrails.org/classes/Rails/Engine.html) |
| `Rails::Railtie` | Hook into Rails boot to configure the framework | [link](https://api.rubyonrails.org/classes/Rails/Railtie.html) |
| `Rails::Application::Configuration` | `config.*` settings surface | [link](https://api.rubyonrails.org/classes/Rails/Application/Configuration.html) |
| `Rails::Generators::Base` | Base for custom generators | [link](https://api.rubyonrails.org/classes/Rails/Generators/Base.html) |
| `Rails::Command` | `bin/rails` command framework | [link](https://api.rubyonrails.org/classes/Rails/Command.html) |

---

## Gotchas & 8.1 changes

- **New APIs in 8.1** to look for on the site:
  - `ActiveJob::Continuation` — job steps that can be interrupted and resumed (great for long-running jobs during deploys).
  - `ActiveSupport::EventReporter` — structured event reporting, reached via `Rails.event.notify(...)`; complements (does not replace) `ActiveSupport::Notifications`.
- **Strong Parameters**: prefer `params.expect(...)` (added 8.0) over `require(...).permit(...)` for stricter shape enforcement; the older forms still work.
- **Solid* defaults** (from 8.0, still current): default adapters are Solid Queue (Active Job), Solid Cache (`Rails.cache`), and Solid Cable (Action Cable) — database-backed, no Redis required. The class docs for the adapter interfaces live under `ActiveJob::QueueAdapters` / `ActiveSupport::Cache`.
- **Version pinning**: api.rubyonrails.org shows the latest release by default. Confirm the header reads **8.1.x**; use `/v8.1.3/` in the path (or the edge/version dropdown) to lock the version, since method signatures drift between majors.
- **Deprecations**: check each class page's "since"/deprecation notes and the release's CHANGELOG — deprecated methods are annotated inline but are easy to miss when copying from search results. Verify against the exact 8.1.3 docs rather than memory.
- **Mixins, not classes**: if a method (e.g. `where`, `find_by`, `link_to`) isn't on the class page you expect, it lives on an included module — use the `method()` search filter to jump straight to it.

## See also

- Active Record → **01–15** (models, associations, migrations, queries, validations, callbacks, enums, transactions)
- Active Model → **16** (form objects, POROs, validations)
- Action Pack / Controllers & Routing → **17–22** (controllers, strong params, routing, sessions/cookies, filters)
- Action View / Helpers → **23–26** (templates, form helpers, layouts, asset/tag helpers)
- Action Mailer → **27**; Action Mailbox → **28**
- Active Job → **29–30**
- Action Cable → **31**
- Active Storage → **32–33**
- Action Text → **34**
- Active Support → **35–40** (concerns, cache, notifications, core_ext, current attributes, message encryptor/verifier)
- Rails / Railties, engines, generators, config → **41–43**
