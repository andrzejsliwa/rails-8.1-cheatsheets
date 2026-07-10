# Action Cable

**Rails 8.1** · WebSocket channels, connections, broadcasting, and the Solid Cable pub/sub adapter.
Guide: https://guides.rubyonrails.org/action_cable_overview.html

Action Cable integrates WebSockets with the rest of a Rails app (models, views, jobs). A **Connection**
authenticates the socket; **Channels** are long-lived, controller-like objects a client subscribes to;
**broadcasting** pushes data from anywhere in the app (models, jobs, controllers) to subscribed clients
over named "streams." Since **Rails 8.0**, new apps get **Solid Cable** (DB-backed) instead of Redis by
default — this carries into 8.1 unchanged apart from small fixes (see Gotchas).

## Connection — authentication & identification

`app/channels/application_cable/connection.rb`:

```ruby
module ApplicationCable
  class Connection < ActionCable::Connection::Base
    identified_by :current_user   # declares a connection identifier

    def connect
      self.current_user = find_verified_user
      logger.add_tags "ActionCable", current_user.name
    end

    private
      def find_verified_user
        if (verified_user = User.find_by(id: cookies.encrypted[:user_id]))
          verified_user
        else
          reject_unauthorized_connection
        end
      end
  end
end
```

- `identified_by :current_user` — creates an attribute accessor (`current_user=`/`current_user`) that
  becomes available on every subsequent `Channel` instance; also used to find/disconnect all connections
  for a given identifier (e.g. force-disconnect a banned user).
- `connect` (protected) — runs once when the socket is opened; do authentication here, not authorization.
- `disconnect` (protected) — runs on close; cleanup (e.g. mark user offline).
- `reject_unauthorized_connection` — raises and closes the socket with a 404, refusing the handshake.
- `cookies`, `request`, `env` — access to the original HTTP request that opened the socket.
- `rescue_from` — global exception handling for the connection (via `ActiveSupport::Rescuable`).

## Channels — subscriptions & streaming

`app/channels/application_cable/channel.rb` is the shared parent:

```ruby
module ApplicationCable
  class Channel < ActionCable::Channel::Base
  end
end
```

A concrete channel:

```ruby
class ChatChannel < ApplicationCable::Channel
  def subscribed
    # reject if unauthorized:
    # reject unless current_user.member_of?(params[:room])
    stream_from "chat_#{params[:room]}"
  end

  def unsubscribed
    # cleanup, e.g. stop_all_streams is called automatically too
  end

  # Public methods are callable from the client via `perform`
  def receive(data)
    ActionCable.server.broadcast("chat_#{params[:room]}", data)
  end
end
```

Model/GlobalID-based streaming avoids manual name-building:

```ruby
class PostsChannel < ApplicationCable::Channel
  def subscribed
    post = Post.find(params[:id])
    stream_for post                 # broadcasting name derived from post's GlobalID
  end
end

# Broadcast to it:
PostsChannel.broadcast_to(@post, @comment)
```

- `subscribed` — called when a consumer successfully subscribes; set up streams here.
- `unsubscribed` — called on unsubscribe/disconnect; free external resources.
- `stream_from(broadcasting, coder: nil, &callback)` — subscribes the channel's connection to a named
  broadcasting; optional callback lets you transform/filter each message before `transmit`.
- `stream_for(model, coder: nil, &callback)` — like `stream_from`, but derives the broadcasting name from
  `model` via GlobalID (`ChannelName.broadcasting_for(model)`). **8.1: accepts an array/composite** —
  `stream_for [group, group.owner]` — to build one broadcasting from multiple objects.
- `stop_all_streams` — unsubscribes from every stream on the channel (called automatically on unsubscribe).
- `transmit(data, via: nil)` — sends a hash directly to the current subscriber's client, wrapped with the
  channel identifier.
- `reject` — inside `subscribed`, rejects the subscription (client gets `rejected()`).
- `perform_action(data)` — dispatches an incoming client action (`data["action"]`) to the matching public
  method; called internally, not typically overridden.
- `defer_subscription_confirmation!` / `subscription_confirmation_sent?` / `subscription_rejected?` —
  control/inspect the async confirmation handshake (useful when confirming depends on slow setup work).
- `periodically(callback = nil, every:)` — schedules a recurring task on the channel's worker; accepts a
  method name (symbol), a block, or a `Proc`; runs while subscribed, stopped automatically on unsubscribe.

```ruby
class AppearanceChannel < ApplicationCable::Channel
  def subscribed
    current_user.appear
  end

  def unsubscribed
    current_user.disappear
  end

  periodically :ping, every: 3.minutes  # or: periodically every: 3.minutes { transmit_progress }

  def ping
    transmit action: :ping
  end
end
```

## Broadcasting

Two equivalent entry points — call from anywhere: models, controllers, jobs, console, rake tasks.

```ruby
# Free-form, by broadcasting name (string):
ActionCable.server.broadcast("chat_#{room}", { body: "Hello!", sent_by: "Paul" })

# Scoped to a channel + model, via stream_for's GlobalID convention:
WebNotificationsChannel.broadcast_to(current_user, title: "New things!", body: "All the news")
PostsChannel.broadcast_to(@post, @comment)
```

- `ActionCable.server.broadcast(broadcasting, message)` — publishes `message` (any JSON-serializable hash)
  to every subscriber currently streaming `broadcasting` on this or any other server process, via the
  configured pub/sub adapter.
- `Channel.broadcast_to(model, message)` (class method) — convenience wrapper that resolves the
  broadcasting name for `model` the same way `stream_for` would, then calls `.broadcast`.
- `Channel.broadcasting_for(model_or_array)` — returns the broadcasting name string without broadcasting;
  useful for building the same name a client-side stream should subscribe to.

Typical pattern: broadcast from an `after_create_commit`/`after_update_commit` model callback (see Turbo
Streams below for the higher-level helper that wraps this).

## Client side — `@rails/actioncable`

```js
// app/javascript/channels/consumer.js
import { createConsumer } from "@rails/actioncable"
export default createConsumer()
// createConsumer("wss://cable.example.com/cable") // explicit URL
// createConsumer(() => getComputedURL())          // dynamic URL via function
```

```js
import consumer from "./consumer"

const chat = consumer.subscriptions.create({ channel: "ChatChannel", room: "BestRoom" }, {
  initialized() {},                 // once, at creation
  connected()    {},                 // subscription confirmed on server
  disconnected() {},                 // socket closed
  rejected()     {},                 // server rejected the subscription
  received(data) {                   // handle a broadcast payload
    console.log(data)
  },
})

// Calls the `receive` public method on the server-side channel:
chat.perform("receive", { sent_by: "Paul", body: "Hello" })
// shorthand for perform is also commonly wrapped as chat.send(...) in custom code
```

`ActionCable.logger.enabled = true` turns on client-side debug logging.

## `config/cable.yml` & server config

```yaml
# Generated by default for new Rails 8.1 apps (via `bin/rails solid_cable:install`)
development:
  adapter: async

test:
  adapter: test

production:
  adapter: solid_cable
  connects_to:
    database:
      writing: cable          # separate `cable` database/connection
  polling_interval: 0.1.seconds
  message_retention: 1.day
```

Other adapters, still fully supported:

```yaml
# Redis
production:
  adapter: redis
  url: <%= ENV.fetch("REDIS_URL") { "redis://localhost:6379/1" } %>
  channel_prefix: myapp_production
  ssl_params:
    ca_file: "/path/to/ca.crt"

# PostgreSQL LISTEN/NOTIFY
production:
  adapter: postgresql
```

`config/application.rb` / environment configs:

```ruby
config.action_cable.url = "wss://example.com/cable"     # tell clients where to connect
config.action_cable.mount_path = "/cable"                # in-process mount (default)
config.action_cable.allowed_request_origins = [
  "https://example.com", %r{https://.*\.example\.com}
]
config.action_cable.disable_request_forgery_protection = true  # only if mounting standalone
config.action_cable.worker_pool_size = 4
```

Solid Cable extra tuning (in `cable.yml`, beyond adapter/connects_to/polling_interval/message_retention):

| Key | Default | Meaning |
|---|---|---|
| `autotrim` | `true` | Auto-delete expired messages past `message_retention` |
| `trim_batch_size` | `100` | Rows deleted per trim batch |
| `use_skip_locked` | `true` | Use `FOR UPDATE SKIP LOCKED` when trimming |
| `silence_polling` | `true` | Suppress AR log noise from the polling query |

## Turbo Streams integration (turbo-rails)

Turbo Streams rides on top of Action Cable to broadcast HTML fragment updates without hand-written
channels/JSON.

```erb
<%# app/views/todos/show.html.erb %>
<%= turbo_stream_from @todo %>
<%# renders a <turbo-cable-stream-source> that subscribes via Turbo::StreamsChannel %>
```

```ruby
class Todo < ApplicationRecord
  broadcasts_to ->(todo) { [todo.list, "todos"] }   # custom stream (async, via ActiveJob)
  # or simply:
  broadcasts                                         # stream = model_name.plural, on create/update/destroy
end
```

Model-level instance methods (each has a synchronous form and an async `_later` form that enqueues a job):

```ruby
todo.broadcast_append_to  @list, target: "todos"
todo.broadcast_replace_to @list
todo.broadcast_update_to  @list
todo.broadcast_remove_to  @list
todo.broadcast_action_to  @list, action: :completed
todo.broadcast_refresh_to @list          # Turbo 8 page refresh instead of a stream fragment

todo.broadcast_append_later_to @list     # enqueues a Turbo::Streams::BroadcastJob (ActiveJob)
```

`suppressing_turbo_broadcasts { ... }` temporarily disables all broadcasts from a model inside the block
(handy in tests/seeds).

## Testing

```ruby
# test/channels/chat_channel_test.rb
class ChatChannelTest < ActionCable::Channel::TestCase
  def test_subscribes
    subscribe room: "1"
    assert subscription.confirmed?
    assert_has_stream "chat_1"
  end
end

# test/channels/application_cable/connection_test.rb
class ConnectionTest < ActionCable::Connection::TestCase
end
```

`assert_broadcasts(stream, count) { ... }` / `assert_broadcast_on(stream, data) { ... }` assert on
`ActionCable.server.broadcast` calls made inside the block.

**Key API — classes & methods**
- [`ActionCable::Channel::Base`](https://api.rubyonrails.org/classes/ActionCable/Channel/Base.html) — `subscribed`, `unsubscribed`, `stream_from`, `stream_for`, `transmit`, `reject`, `broadcast_to` (class), `broadcasting_for` (class).
- [`ActionCable::Channel::PeriodicTimers`](https://api.rubyonrails.org/classes/ActionCable/Channel/PeriodicTimers.html) — `periodically`.
- [`ActionCable::Connection::Base`](https://api.rubyonrails.org/classes/ActionCable/Connection/Base.html) — `connect`, `disconnect`, `identified_by` (class), `reject_unauthorized_connection`, `cookies`, `request`.
- [`ActionCable::Connection::Identification`](https://api.rubyonrails.org/classes/ActionCable/Connection/Identification/ClassMethods.html) — `identified_by`.
- [`ActionCable::Server::Broadcasting`](https://api.rubyonrails.org/classes/ActionCable/Server/Broadcasting.html) — `broadcast`, `broadcaster_for`.
- [`ActionCable::Server::Base`](https://api.rubyonrails.org/classes/ActionCable/Server/Base.html) — `ActionCable.server` singleton, `config`, `pubsub`.
- [`ActionCable::SubscriptionAdapter::Base`](https://api.rubyonrails.org/classes/ActionCable/SubscriptionAdapter/Base.html) — adapter interface implemented by `redis`, `postgresql`, `solid_cable`, `async`, `test`.
- [`ActionCable::Channel::TestCase`](https://api.rubyonrails.org/classes/ActionCable/Channel/TestCase.html) / [`ActionCable::Connection::TestCase`](https://api.rubyonrails.org/classes/ActionCable/Connection/TestCase.html).
- Turbo (`turbo-rails`): `turbo_stream_from`, `Turbo::Broadcastable` (`broadcasts`, `broadcasts_to`, `broadcast_*_to`, `broadcast_*_later_to`) — https://rubydoc.info/gems/turbo-rails.

**Gotchas & 8.1 changes**
> - **Solid Cable is the default adapter for new apps since Rails 8.0**, unchanged in 8.1: `bin/rails new` runs `solid_cable:install` automatically (skip with `--skip-solid` or `--skip-action-cable`), writing `adapter: solid_cable` for `production` in `cable.yml` and adding a `cable` database entry to `database.yml`. No Redis needed for single-box/Kamal deploys.
> - Solid Cable **polls** the database (`polling_interval: 0.1.seconds` by default) rather than pushing — fine for typical traffic, but higher-frequency needs may still prefer Redis pub/sub.
> - **8.1: `stream_for`/`broadcasting_for` accept a composite array** (e.g. `stream_for [group, group.owner]`), letting one broadcasting name depend on multiple objects.
> - **8.1: PostgreSQL adapter fix** — broadcasting names were previously truncated by *character* count near the 63-byte identifier limit; multibyte names are now measured in bytes, preventing silent truncation/collisions.
> - `async` adapter (dev/test default) only works within a single process — triggering broadcasts from `bin/rails console` won't reach a request served by `bin/rails server`; use the web console or switch to `solid_cable`/`redis` locally to test cross-process behavior.
> - `update_all`/`delete_all`-style bulk operations skip model callbacks, so `broadcasts`/`broadcasts_to` (which hook `after_create_commit` etc.) won't fire — broadcast manually if needed.
> - `reject_unauthorized_connection` closes the whole socket (all channels); `reject` inside a channel's `subscribed` only refuses that one subscription.
> - Channels are long-lived objects (can outlive many requests) — avoid stashing large or stale state in instance variables.

**See also**
- `20-active-job.md` — Turbo's async `broadcast_*_later_to` variants run through Active Job.
- `24-active-storage.md`
- `26-active-support.md`
