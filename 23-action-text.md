# Action Text

**Rails 8.1** · Rich text content, the Trix editor, `has_rich_text`, embedded Active Storage attachments, and rendering sanitized HTML.
Guide: https://guides.rubyonrails.org/action_text_overview.html

Action Text brings rich text content and editing to Rails. It includes the [Trix](https://trix-editor.org) editor for formatted text and embedded images/attachments, and an `ActionText::RichText` model (backed by Active Record) that stores the content and manages embeds via Active Storage. Content is HTML, canonicalized and sanitized on save/render.

## Installation

```bash
bin/rails action_text:install
bin/rails db:migrate
```

The installer:

- Adds `trix` and `@rails/actiontext` JS packages (importmap/jsbundling entry, depending on setup)
- Adds Active Storage if not already installed (`image_processing` gem, commented in Gemfile — uncomment it for image variants)
- Copies migrations for `action_text_rich_texts` (plus Active Storage's `active_storage_blobs`, `active_storage_attachments`, `active_storage_variant_records` if missing)
- Adds `app/assets/stylesheets/actiontext.css`
- Adds view partials: `app/views/layouts/action_text/contents/_content.html.erb` and `app/views/active_storage/blobs/_blob.html.erb`

```ruby
# db/migrate/*_create_action_text_tables.action_text.rb (generated)
create_table :action_text_rich_texts do |t|
  t.string     :name, null: false
  t.text       :body, size: :long
  t.references :record, null: false, polymorphic: true, index: false

  t.timestamps

  t.index [:record_type, :record_id, :name], name: "index_action_text_rich_texts_uniqueness", unique: true
end
```

`record_type`/`record_id` is a **polymorphic** association back to the owning model, scoped by `name` (the rich-text attribute name) so one model can have several rich-text attributes. If you use UUID primary keys, edit the generated migration to pass `type: :uuid` to `t.references`.

If you rename a model that uses `has_rich_text`, you must update the corresponding `action_text_rich_texts.record_type` rows to match.

## Model — `has_rich_text`

```ruby
# app/models/message.rb
class Message < ApplicationRecord
  has_rich_text :content
end
```

```ruby
has_rich_text(name, encrypted: false, strict_loading: strict_loading_by_default, store_if_blank: true)
```

- `name` — the attribute name (e.g. `:content`); generates a `has_one :rich_text_content` association (named `rich_text_#{name}`), plus `content`, `content=`, and `content?` methods on `Message`.
- `encrypted:` — pass `true` to store the underlying `body` with Active Record encryption (non-deterministic).
- `strict_loading:` — enforce strict loading on the `rich_text_#{name}` association; defaults to the class's `strict_loading_by_default`.
- `store_if_blank:` — when `true` (default), an empty `RichText` record is still created/persisted even for blank content.

```ruby
message = Message.create!(content: "<h1>Funny times!</h1>")
message.content          # => #<ActionText::RichText id: ..., body: ...>
message.content.to_s     # => "<h1>Funny times!</h1>" (sanitized, html_safe)
message.content.to_plain_text # => "Funny times!"
message.content?         # => true
```

Multiple rich text attributes are fine on one model:

```ruby
class Article < ApplicationRecord
  has_rich_text :summary
  has_rich_text :content
end
```

### Avoiding N+1s

```ruby
Message.all.with_rich_text_content                # preload body only
Message.all.with_rich_text_content_and_embeds      # preload body + attached embeds (Active Storage)
```

These scopes are auto-generated per attribute as `with_rich_text_#{name}` / `with_rich_text_#{name}_and_embeds`.

## Form helper

```erb
<%# app/views/messages/_form.html.erb %>
<%= form_with model: @message do |form| %>
  <%= form.label :content %>
  <%= form.rich_textarea :content %>
  <%= form.submit %>
<% end %>
```

- `form.rich_textarea(method, options = {}, &block)` — renders a `<trix-editor>` custom element that boots the Trix JS editor, plus a hidden field Trix writes serialized HTML into on every change, so content posts back like a normal field.
- `form.rich_text_area` is an **alias** for `rich_textarea` (both names work; Rails 7.1+ prefers the no-underscore form).
- A tag-level equivalent also exists outside form builders: `rich_textarea_tag(name, value = nil, options = {}, &block)` (alias: `rich_text_area_tag`).

```ruby
form.rich_textarea :content
form.rich_textarea :content, value: "<h1>Default message</h1>"
form.rich_textarea :content do
  "<h1>Default message</h1>"
end
```

Useful `options`:

| Option | Default | Purpose |
|---|---|---|
| `:class` | `"trix-content"` | CSS class on the editor element; override to opt out of default styling |
| `data: { direct_upload_url: }` | `rails_direct_uploads_url` | Where Trix uploads dropped/pasted files (Active Storage direct upload) |
| `data: { blob_url_template: }` | `rails_service_blob_url(":signed_id", ":filename")` | Template Trix expands to build attachment URLs |

Controller side — just permit the attribute like any other:

```ruby
def message_params
  params.expect(message: [:title, :content])
end
```

## Rendering rich text

```erb
<%= @message.content %>
```

Rendering a `RichText` (or calling `#to_s`) yields sanitized, `html_safe` HTML — safe to interpolate directly; Action Text strips dangerous nodes (`<script>`, `on*` handlers, etc.) via its sanitizer before this point, so you do **not** need `sanitize` yourself, but you may still call it if you want a tighter allowlist.

```ruby
message.content.to_s            # sanitized HTML string (html_safe)
message.content.to_plain_text   # tags stripped, HTML entities decoded; NOT html_safe
message.content.to_trix_html    # HTML re-rendered for editing in Trix (attachments as previews)
message.content.body            # the underlying ActionText::Content object
message.content.embeds           # ActiveStorage::Attachment records embedded in the body
```

`ActionText::RichText#body` is serialized through `ActionText::Content` as coder — so `body` gives you the richer `Content` API directly:

```ruby
content = message.content.body
content.to_s                 # sanitized HTML (same as RichText#to_s)
content.to_plain_text
content.links                 # => ["https://example.com", ...] href values
content.attachments           # => [ActionText::Attachment, ...]
content.attachables           # => underlying attachable records/blobs
content.attachment_galleries  # gallery-wrapped groups of attachments
content.gallery_attachments   # flattened attachments across galleries
content.append_attachables(other_record)
content.render_attachments { |attachment| ... }        # custom per-attachment rendering
content.render_attachment_galleries { |gallery| ... }  # custom gallery rendering
```

`ActionText::Content.new(html, canonicalize: true)` — construction normalizes attachment/gallery markup by default; pass `canonicalize: false` to skip.

## Embedded attachments

Trix supports two kinds of "attachment" content: files (backed by Active Storage) and arbitrary application records (backed by Global ID).

### File attachments (images, documents)

Dropping/pasting a file into Trix uploads it via Active Storage direct upload and embeds an `<action-text-attachment>` referencing the resulting blob's signed ID. Rendering delegates to the partial at `app/views/active_storage/blobs/_blob.html.erb` (customize this to change how images/files render inside rich text).

Image previews require the `image_processing` gem (uncommented by the installer) and, for many formats, `libvips` (or ImageMagick) available on the system for variant generation.

### Attaching other application records

Any model can be made embeddable by including `ActionText::Attachable`:

```ruby
class Person < ApplicationRecord
  include ActionText::Attachable
end

person = Person.create!(name: "Javan")
html = %(<action-text-attachment sgid="#{person.attachable_sgid}"></action-text-attachment>)
message.content = html
```

`ActionText::Attachable` provides:

| Method | Purpose |
|---|---|
| `attachable_sgid` | Signed GlobalID for the record, scoped with purpose `"attachable"` (`LOCATOR_NAME = "attachable"`), non-expiring |
| `attachable_content_type` | MIME type for the attachment; falls back to `"application/octet-stream"` if the record doesn't respond to `content_type` |
| `to_attachable_partial_path` | Partial used to render the record wherever it's *displayed* (e.g. in the final rendered rich text); defaults to `to_partial_path` |
| `to_trix_content_attachment_partial_path` | Partial used to render the record's **preview inside the Trix editor** while composing; defaults to `to_partial_path` |
| `previewable_attachable?` | Whether the attachable supports an image-style preview; `false` by default |
| `to_rich_text_attributes` | Hash of sgid/content-type/filename/filesize/dimensions embedded on the `<action-text-attachment>` tag |
| `self.from_attachable_sgid(sgid, options)` | Reconstructs the record from its signed GlobalID via `GlobalID::Locator` |
| `self.from_node(node)` | Resolves the attachable for an HTML attachment node (falls back to a `MissingAttachable` placeholder) |

```ruby
class Person < ApplicationRecord
  include ActionText::Attachable

  def to_attachable_partial_path
    "people/attachable"
  end
end
```

```erb
<%# app/views/people/_attachable.html.erb %>
<span><%= attachable.name %></span>
```

Rendering an unresolvable/deleted attachable falls back to a "missing attachment" partial — override `self.to_missing_attachable_partial_path` on the class to customize it.

## Styling & customizing Trix

| What | Where |
|---|---|
| Trix/attachment CSS | `app/assets/stylesheets/actiontext.css` |
| Overall rich-text render wrapper | `app/views/layouts/action_text/contents/_content.html.erb` |
| Active Storage blob (file) rendering | `app/views/active_storage/blobs/_blob.html.erb` |
| Per-model attachable rendering | `<model>.to_attachable_partial_path` / `to_trix_content_attachment_partial_path` partials |

Trix toolbar/behavior can be extended in JS by listening for the `trix-initialize`/`trix-file-accept`/`trix-attachment-add` events on the `trix-editor` element (standard Trix JS API, loaded via `@rails/actiontext`).

## Storage integration

- `ActionText::RichText belongs_to :record, polymorphic: true` — the owning model instance.
- `ActionText::RichText has_many_attached :embeds` — the Active Storage attachments embedded in the body (images/files dropped into Trix).
- Blobs/variants use the app's configured Active Storage service (`config.active_storage.service` in `config/storage.yml`) exactly like any other `has_one_attached`/`has_many_attached` usage — no separate configuration is needed for Action Text specifically.
- `:azure` was removed as a built-in Active Storage service in Rails 8.1 — if Action Text embeds were relying on it, switch to the Azure gem-based third-party service or another supported service.

## i18n

Action Text ships minimal locale strings (e.g. for missing-attachment fallback text); override/add keys under the `action_text` namespace in your locale files as needed, following the standard Rails i18n lookup (`config/locales/*.yml`).

## Key API — classes & methods

- `ActionText::Attribute#has_rich_text(name, encrypted: false, strict_loading:, store_if_blank: true)` — https://api.rubyonrails.org/classes/ActionText/Attribute.html
- `ActionText::RichText` (`belongs_to :record`, `has_many_attached :embeds`, `#to_s`, `#to_plain_text`, `#to_trix_html`, `#body`) — https://api.rubyonrails.org/classes/ActionText/RichText.html
- `ActionText::Content.new(content = nil, canonicalize: true)`, `#to_s`, `#to_html`, `#to_plain_text`, `#links`, `#attachments`, `#attachables`, `#attachment_galleries`, `#gallery_attachments`, `#append_attachables`, `#render_attachments`, `#render_attachment_galleries` — https://api.rubyonrails.org/classes/ActionText/Content.html
- `ActionText::Attachable` (`#attachable_sgid`, `#attachable_content_type`, `#to_attachable_partial_path`, `#to_trix_content_attachment_partial_path`, `#previewable_attachable?`, `.from_attachable_sgid`, `.from_node`, `LOCATOR_NAME`) — https://api.rubyonrails.org/classes/ActionText/Attachable.html
- `ActionText::Attachment` — wraps an `<action-text-attachment>` node + its resolved attachable — https://api.rubyonrails.org/classes/ActionText/Attachment.html
- `ActionView::Helpers::FormHelper#rich_textarea` (alias `rich_text_area`) — https://api.rubyonrails.org/classes/ActionView/Helpers/FormHelper.html
- `ActionText::TagHelper#rich_textarea_tag` (alias `rich_text_area_tag`) — https://api.rubyonrails.org/classes/ActionText/TagHelper.html

## Gotchas & 8.1 changes

- No Action Text-specific breaking changes were called out in the Rails 8.1 release notes; the component is stable this cycle. The main adjacent change is Active Storage dropping the built-in `:azure` service — relevant only if your embeds/blobs use it.
- `has_rich_text` creates a **separate row per attribute per record** in `action_text_rich_texts` (scoped by `name`), not a column on your model's own table — don't expect `content` to show up via `attribute_names` on the owning model.
- Renaming a model class that uses `has_rich_text` orphans existing rows unless you backfill `action_text_rich_texts.record_type`.
- `#to_s` / rendering in views is sanitized and `html_safe`; `#to_plain_text` is **not** `html_safe` — never render it with `raw` or `<%== %>` without escaping.
- Trix editor content is stored as HTML in `body`; always go through `ActionText::Content`'s canonicalization (the default) rather than writing raw attachment tags by hand unless you know the exact `<action-text-attachment>` attribute contract.
- Preview/variant generation for embedded images needs `image_processing` (uncomment in Gemfile) and a working `libvips`/ImageMagick — missing this is the most common cause of broken image thumbnails in Trix output.
- UUID-keyed apps must hand-edit the generated Action Text migration to add `type: :uuid` on the polymorphic `t.references :record`.
- `rich_textarea` / `rich_text_area` and `rich_textarea_tag` / `rich_text_area_tag` are true aliases — pick one convention and use it consistently in a codebase.

## See also

- `24-active-storage.md` — blobs, variants, direct uploads that back Trix file attachments and `embeds`
- `21-action-mailer.md` — mailers rendering rich text bodies (remember to call `.to_s` / sanitize appropriately in mail templates)
- `26-active-support.md` — Global ID / Signed Global ID underpinning `attachable_sgid`
