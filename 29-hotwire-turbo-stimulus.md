# Hotwire: Turbo & Stimulus

**Rails 8.1** — the default front-end: Turbo (Drive/Frames/Streams + morphing) and Stimulus.
Guides: <https://guides.rubyonrails.org/working_with_javascript_in_rails.html> · Turbo: <https://turbo.hotwired.dev> · Stimulus: <https://stimulus.hotwired.dev>

Hotwire = **Turbo** (HTML-over-the-wire, zero/low custom JS) + **Stimulus** (sprinkle behavior onto HTML). Both ship by default via `turbo-rails` + `stimulus-rails`, pinned in `config/importmap.rb` (see card 28).

---

## Turbo Drive

Intercepts all `<a>` clicks and `<form>` submits, fetches over `fetch`, and swaps `<body>` without a full reload. On by default.

| Attribute | Purpose |
|---|---|
| `data-turbo="false"` | Disable Turbo on a link/form (or subtree) |
| `data-turbo-track="reload"` | On `<link>`/`<script>` in `<head>`: full reload if asset digest changed |
| `data-turbo-permanent` | Persist an element (with `id`) across navigations |
| `data-turbo-action="replace"` | Replace history entry instead of `advance` (push) |
| `data-turbo-preload` | Eagerly prefetch the linked page |
| `data-turbo-method="delete"` | Issue non-GET from a link |
| `data-turbo-confirm="Sure?"` | Confirm before visiting/submitting |

```erb
<%= stylesheet_link_tag "application", "data-turbo-track": "reload" %>
<%= javascript_importmap_tags %>
```

---

## Turbo Frames

Scope navigation to a fragment. A response is matched by frame `id`; only the matching `<turbo-frame>` is swapped.

```erb
<%= turbo_frame_tag "messages" do %>
  <%= render @messages %>
<% end %>

<%# lazy load: fetches src when frame scrolls into/onto page %>
<%= turbo_frame_tag "cart", src: cart_path, loading: :lazy do %>
  <p>Loading…</p>
<% end %>

<%= turbo_frame_tag dom_id(@message) %>   <%# id="message_1" %>
```

- `turbo_frame_tag(id, src:, loading:, target:, **attrs)` — id may be a record (uses `dom_id`).
- `data-turbo-frame="_top"` on a link/form navigates the **whole page**, breaking out of the frame.
- `data-turbo-frame="other_id"` drives a *different* frame than the one containing the link.
- `target="_top"` on the frame itself makes all its links navigate the page.

---

## Turbo Streams

Deliver targeted DOM changes. **Seven actions:** `append`, `prepend`, `replace`, `update`, `remove`, `before`, `after`. Delivered as HTTP responses (`text/vnd.turbo-stream.html`) or broadcast over WebSocket/SSE.

### Controller responses

```ruby
def create
  @message = Message.create!(message_params)
  respond_to do |format|
    format.turbo_stream # renders create.turbo_stream.erb
    format.html { redirect_to @message }
  end
end

# Inline, without a template:
render turbo_stream: turbo_stream.append("messages", partial: "messages/message",
                                           locals: { message: @message })
render turbo_stream: [
  turbo_stream.replace(@message),                 # target from dom_id(@message)
  turbo_stream.update("counter", @count.to_s),
  turbo_stream.remove(@old)
]
```

### Template — `create.turbo_stream.erb`

```erb
<%= turbo_stream.append "messages" do %>
  <%= render @message %>
<% end %>
<%= turbo_stream.prepend "notifications", partial: "flash" %>
```

### Broadcasting (Action Cable)

```erb
<%# subscribe a page to a stream %>
<%= turbo_stream_from @room %>   <%# or: turbo_stream_from "room", @room.id %>
```

```ruby
class Message < ApplicationRecord
  belongs_to :room
  # auto-broadcast create/update/destroy to the room's stream
  broadcasts_to ->(message) { message.room }
  # or: broadcasts   # streams to model name

  # manual, e.g. from a callback / job:
  # broadcast_append_to room, target: "messages", partial: "messages/message"
end
```

Broadcast methods: `broadcast_append_to`, `broadcast_prepend_to`, `broadcast_replace_to`, `broadcast_update_to`, `broadcast_remove_to`, `broadcast_before_to`, `broadcast_after_to` (plus `_later_to` async variants).

### form_with + Turbo

`form_with` produces Turbo-driven forms by default. On validation failure, render the form partial with **422 Unprocessable Entity** so Turbo replaces the frame/page correctly:

```ruby
def create
  @post = Post.new(post_params)
  if @post.save
    redirect_to @post
  else
    render :new, status: :unprocessable_entity   # required for Turbo to show errors
  end
end
```

---

## Morphing & page refreshes

Smooth in-place DOM diffing instead of full body swap; preserves focus/scroll.

```erb
<%# in <head> — opt the whole app into morphing page refreshes %>
<meta name="turbo-refresh-method" content="morph">
<meta name="turbo-refresh-scroll" content="preserve">
```

```ruby
# app-wide config, turbo-rails:
Turbo.config.drive.turbo_refresh_method = :morph   # or :replace
Turbo.config.drive.turbo_refresh_scroll = :preserve
```

- A **page refresh** (a Turbo visit to the current URL) uses morph when configured, so a `broadcast_refresh_to` / `redirect_to same_url` diffs the DOM.
- `broadcasts_refreshes` on a model broadcasts a refresh stream on change:
  ```ruby
  class Board < ApplicationRecord
    broadcasts_refreshes            # sends <turbo-stream action="refresh">
  end
  ```
- Mark elements `data-turbo-permanent` (with `id`) to keep them untouched across morphs.

---

## Stimulus controllers

File `app/javascript/controllers/hello_controller.js` → `data-controller="hello"`. Nested `users/list_item_controller.js` → `data-controller="users--list-item"`.

```js
import { Controller } from "@hotwired/stimulus"

export default class extends Controller {
  static targets = ["source", "output"]
  static values  = { name: String, count: { type: Number, default: 0 } }
  static classes = ["active"]
  static outlets = ["modal"]

  initialize() {}          // once, when instantiated
  connect()    {}          // element enters DOM
  disconnect() {}          // element leaves DOM

  greet(event) {
    this.outputTarget.textContent = `Hello ${this.nameValue}`
    this.element.classList.add(this.activeClass)
    this.dispatch("greeted", { detail: { name: this.nameValue } })
  }

  nameValueChanged(current, previous) { /* reactive callback */ }
}
```

### Data-attribute wiring (identifier = `hello`)

```html
<div data-controller="hello"
     data-hello-name-value="World"
     data-hello-count-value="42"
     data-hello-active-class="is-active"
     data-hello-modal-outlet="#dialog">
  <input data-hello-target="source">
  <span  data-hello-target="output"></span>
  <button data-action="click->hello#greet">Greet</button>
</div>
```

| Concept | `static` decl | HTML | JS accessors |
|---|---|---|---|
| Target | `targets = ["source"]` | `data-hello-target="source"` | `this.sourceTarget`, `this.sourceTargets`, `this.hasSourceTarget` |
| Value | `values = { name: String }` | `data-hello-name-value="x"` | `this.nameValue` (get/set), `nameValueChanged()` |
| Class | `classes = ["active"]` | `data-hello-active-class="is-active"` | `this.activeClass`, `this.activeClasses` |
| Outlet | `outlets = ["modal"]` | `data-hello-modal-outlet="#sel"` | `this.modalOutlet`, `this.modalOutlets`, `this.hasModalOutlet` |
| Action | — | `data-action="click->hello#greet"` | method `greet(event)` |

- **Actions:** `event->identifier#method`. Default events are inferred (`click` for buttons/links, `submit` for forms, `change`/`input` for inputs, `keydown`, etc.) so `data-action="hello#greet"` on a button = click.
- Multiple actions space-separated; `->window`/`->document` and global targets supported (e.g. `keydown.esc->modal#close`).
- Value types: `String`, `Number`, `Boolean`, `Array`, `Object`; support `{ type:, default: }`.
- Cross-controller: prefer events (`this.dispatch(...)` + `data-action="hello:greeted->other#onGreet"`) over `this.application.getControllerForElementAndIdentifier(el, "id")`.

Controllers auto-register through `pin_all_from "app/javascript/controllers"` and `eagerLoadControllersFrom`/`stimulus-loading` in `controllers/index.js`.

---

## Gotchas & 8.1 changes

- Hotwire (Turbo + Stimulus) is the **default** front end; both loaded via import maps.
- **Return `status: :unprocessable_entity` (422)** on failed `form_with` submits or Turbo silently keeps the old form.
- Turbo intercepts non-GET links only with `data-turbo-method`; plain `link_to ..., method: :delete` relies on this (rails-ujs is gone).
- Morphing requires the `<meta name="turbo-refresh-method" content="morph">` (or `Turbo.config`) — it is **not** on by default; without it refreshes do a full body replace.
- `data-turbo-permanent` elements must have a stable `id`.
- Frame responses must contain a `<turbo-frame>` with the matching `id`, or Turbo shows a "content missing" error.
- Broadcasts require Action Cable configured (`turbo_stream_from` subscribes); use `_later_to` variants to broadcast from background jobs.

## Key API — classes & methods

- `Turbo::FramesHelper#turbo_frame_tag`, `Turbo::StreamsHelper#turbo_stream_from` — turbo-rails, <https://github.com/hotwired/turbo-rails>
- `Turbo::Streams::TagBuilder` (`turbo_stream.append/replace/update/remove/...`)
- `Turbo::Broadcastable` — `broadcasts_to`, `broadcasts`, `broadcasts_refreshes`, `broadcast_append_to`, `broadcast_replace_to`, ...
- Stimulus `Controller` — targets/values/classes/outlets/actions API, <https://stimulus.hotwired.dev/reference/controllers>

## See also

- `28-importmaps-and-js.md` — how Turbo/Stimulus are pinned & loaded.
- `27-propshaft-and-assets.md` — asset digests & `data-turbo-track: reload`.
