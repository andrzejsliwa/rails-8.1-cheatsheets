# Form Helpers

**Rails 8.1** · Scope: `form_with`, model/scope binding, field & label helpers, `fields_for`, nested attributes, collection selects, file uploads, CSRF, and Turbo integration.
Guide: <https://guides.rubyonrails.org/form_helpers.html>

---

## `form_with`

Unified form helper (replaces the removed/deprecated `form_for` & `form_tag`).

```erb
<%= form_with model: @article do |f| %>            <!-- infers URL + POST/PATCH -->
  <%= f.text_field :title %>
<% end %>

<%= form_with url: search_path, method: :get do |f| %>   <!-- non-model form -->
  <%= f.search_field :q %>
<% end %>

<%= form_with model: [@blog, @post] do |f| %>       <!-- nested route -->
<%= form_with model: @post, scope: :article, url: posts_path, id: "new_post", class: "form" %>
<%= form_with model: @post, local: true %>          <!-- opt OUT of Turbo (full page submit) -->
```

| Option | Effect |
|---|---|
| `model:` | binds fields, infers `url` + method (POST new / PATCH persisted), scopes names |
| `scope:` | field-name prefix without a model (`scope: :user` → `user[...]`) |
| `url:` | explicit action path |
| `method:` | `:get`/`:post`/`:patch`/`:put`/`:delete` (non GET/POST via hidden `_method`) |
| `local:` | `false` (default) submits via **Turbo**; `true` = classic full-page submit |
| `id:`, `class:` | HTML attributes on `<form>` |
| `builder:` | custom `FormBuilder` subclass |

New record → `POST /articles`; persisted → `PATCH /articles/1`, auto-detected via `record.persisted?`. Composite PKs produce underscore-joined URLs (`/books/2_25`).

---

## Field & label helpers (on the builder `f`)

```erb
<%= f.label :title, "Headline" %>
<%= f.text_field :title, maxlength: 80, placeholder: "…" %>
<%= f.text_area :body, size: "60x10" %>
<%= f.password_field :password %>
<%= f.hidden_field :token %>
<%= f.email_field :email %>      <%= f.telephone_field :phone %>  <%= f.url_field :site %>
<%= f.number_field :qty, in: 1..20, step: 1 %>   <%= f.range_field :score, in: 0..100 %>
<%= f.date_field :born_on %>     <%= f.time_field :at %>   <%= f.datetime_local_field :at %>
<%= f.color_field :hue %>        <%= f.search_field :q %>  <%= f.month_field :m %>  <%= f.week_field :w %>
<%= f.checkbox :admin %>         <!-- emits hidden "0" + checkbox "1"; include_hidden: false to drop -->
<%= f.radio_button :size, "small" %><%= f.radio_button :size, "large" %>
<%= f.rich_text_area :content %> <!-- Action Text / Trix -->
<%= f.submit "Save" %>           <%= f.button "Save", data: { turbo_submits_with: "Saving…" } %>
```

Names/IDs derive from model+scope: `article[title]` / id `article_title`. Outside a builder use the `*_tag` variants: `text_field_tag`, `checkbox_tag`, `select_tag`, `label_tag`, `hidden_field_tag`, etc.

> **8.1 note:** the builder method is `f.checkbox` (the older `f.check_box` alias is deprecated). Standalone `checkbox_tag`/`radio_button_tag` remain.

---

## `fields_for` & nested attributes

```ruby
# model
class Person < ApplicationRecord
  has_many :addresses, inverse_of: :person
  accepts_nested_attributes_for :addresses, allow_destroy: true,
    reject_if: :all_blank    # or ->(a) { a[:kind].blank? }
end
```

```erb
<%= form_with model: @person do |f| %>
  <%= f.text_field :name %>
  <%= f.fields_for :addresses do |addr| %>       <!-- iterates each address -->
    <%= addr.text_field :street %>
    <%= addr.checkbox :_destroy %> Remove         <!-- allow_destroy -->
  <% end %>
<% end %>
```

`fields_for` renders associated fields with no extra `<form>`. Params arrive as `addresses_attributes: { "0" => {...}, "1" => {...} }`. Existing records carry `:id`; `_destroy: "1"` deletes.

Strong params (**8.1 `params.expect`**):

```ruby
def person_params
  params.expect(person: [:name,
    addresses_attributes: [[:id, :street, :kind, :_destroy]]])
end
```

`index:` option controls the key: `f.fields_for address, index: address.id` → `person[address][23][...]`.

---

## Selects & collection helpers

```erb
<%= f.select :city, [["Berlin","BE"],["Chicago","CHI"]], { include_blank: true }, class: "sel" %>
<%= f.select :region, { "EU" => [["Berlin","BE"]], "US" => [["Chicago","CHI"]] } %>  <!-- optgroups -->

<%= f.collection_select :city_id, City.order(:name), :id, :name, prompt: "Pick one" %>
<%= f.collection_radio_buttons :city_id, City.all, :id, :name %>
<%= f.collection_checkboxes :interest_ids, Interest.all, :id, :name %>  <!-- HABTM / has_many -->
<%= f.time_zone_select :time_zone %>
```

Bare option builders (pass to `select_tag`/`f.select`):

```erb
options_for_select([["A","a"],["B","b"]], "b")             # selected "b"
options_from_collection_for_select(City.all, :id, :name, @person.city_id)
grouped_options_for_select({ "EU" => [["Berlin","BE"]] }, "BE")
```

Date/time multi-selects: `f.date_select :born_on`, `f.time_select :at`, `f.datetime_select :at` (params split as `born_on(1i)`/`(2i)`/`(3i)`, reassembled by Active Model). Standalone: `select_year`, `select_month`, `select_day`, `select_hour`, `select_minute`.

---

## File uploads

```erb
<%= form_with model: @user do |f| %>          <!-- multipart auto-enabled by file_field -->
  <%= f.file_field :avatar %>
  <%= f.file_field :photos, multiple: true %>
  <%= f.file_field :doc, direct_upload: true %>   <!-- Active Storage → cloud, bypass app server -->
<% end %>
```

Force manually: `form_with url: "/import", multipart: true`. In the controller a plain upload is an `ActionDispatch::Http::UploadedFile` (`#read`, `#original_filename`, `#content_type`). Active Storage: `has_one_attached :avatar` + permit `:avatar`.

---

## CSRF

`form_with` auto-injects a hidden `authenticity_token` on every non-GET form (paired with `protect_from_forgery`, on by default). `button_to` does too.

```erb
<%= form_with url: "https://external.example/api", authenticity_token: false %>   <!-- external: disable -->
<%= form_with url: cb_url, authenticity_token: "custom" %>
<%= hidden_field_tag :authenticity_token, form_authenticity_token %>   <!-- manual, hand-rolled forms -->
```

Layout needs `<%= csrf_meta_tags %>` in `<head>` so Turbo/fetch can read the token.

---

## Turbo integration (8.1 default)

- `form_with` submits over **Turbo** unless `local: true`. Non-2xx responses must re-render with a failure status so Turbo swaps the form: `render :new, status: :unprocessable_entity`.
- Successful create/update usually `redirect_to` (Turbo follows it).
- Respond with Turbo Streams: `format.turbo_stream { render turbo_stream: turbo_stream.replace(@item, partial: "item", locals: { item: @item }) }`, or a `create.turbo_stream.erb` template.
- Confirmations / methods on buttons: `f.button "Delete", data: { turbo_method: :delete, turbo_confirm: "Sure?" }`. `button_to` emits a full form and is safest for destructive actions.
- Disable Turbo per form: `data: { turbo: false }`.

---

## Custom form builder

```ruby
class LabeledBuilder < ActionView::Helpers::FormBuilder
  def text_field(attr, opts = {}) = label(attr) + super
end
```
```erb
<%= form_with model: @person, builder: LabeledBuilder do |f| %>…<% end %>
<%= render partial: f %>   <!-- renders _labeled_form.html.erb for the builder -->
```

---

## Key API — classes & methods

- `ActionView::Helpers::FormHelper#form_with` — <https://api.rubyonrails.org/classes/ActionView/Helpers/FormHelper.html#method-i-form_with>
- `ActionView::Helpers::FormBuilder` (all `f.*` field helpers, `fields_for`, `submit`, `button`) — <https://api.rubyonrails.org/classes/ActionView/Helpers/FormBuilder.html>
- `ActionView::Helpers::FormOptionsHelper` (`select`, `collection_select`, `options_for_select`, `grouped_options_for_select`) — <https://api.rubyonrails.org/classes/ActionView/Helpers/FormOptionsHelper.html>
- `ActionView::Helpers::FormTagHelper` (`*_tag` helpers) — <https://api.rubyonrails.org/classes/ActionView/Helpers/FormTagHelper.html>
- `ActionView::Helpers::DateHelper` (`date_select`, `time_zone_select`) — <https://api.rubyonrails.org/classes/ActionView/Helpers/DateHelper.html>
- `ActiveRecord::NestedAttributes` (`accepts_nested_attributes_for`) — <https://api.rubyonrails.org/classes/ActiveRecord/NestedAttributes/ClassMethods.html>
- `ActionController::Parameters#expect` — <https://api.rubyonrails.org/classes/ActionController/Parameters.html#method-i-expect>

---

## Gotchas & 8.1 changes

- **`params.expect`** is the 8.1-preferred strong-params API (returns 400 on malformed shapes) over `params.require(...).permit(...)`. Nested attrs: `addresses_attributes: [[:id, :street, :_destroy]]` (double array).
- `f.checkbox` is the current name; `f.check_box` is deprecated. Checkbox emits a hidden `0` so unchecked boxes still submit — use `include_hidden: false` inside a multi-select group to avoid a stray `""`.
- **Turbo default:** don't set `local: true` reflexively; keep failure re-renders at `:unprocessable_entity` (422) or the form won't update.
- `form_for`/`form_tag` are legacy; always use `form_with`.
- `collection_checkboxes`/`collection_radio_buttons` (no underscore) are the current spellings.
- File forms need multipart; `file_field` sets it automatically. `direct_upload: true` requires Active Storage JS.

## See also

- `13-action-view-and-rendering.md` — rendering forms, `render :new, status:`, partials
- `14-view-helpers.md` — `label`, `button_to`, `csrf_meta_tags`, tag helpers
