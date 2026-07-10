# Active Storage

**Rails 8.1**
Attach cloud/local files to Active Record models — uploads, variants, previews, direct uploads, and delivery.
Guide: <https://guides.rubyonrails.org/active_storage_overview.html>

## Setup

```bash
bin/rails active_storage:install   # copies migrations (blobs, attachments, variant_records)
bin/rails db:migrate
```

```ruby
# Gemfile — required for variants/previews (image_processing wraps vips/mini_magick)
gem "image_processing", ">= 1.2"
```

## Declaring attachments

```ruby
class User < ApplicationRecord
  has_one_attached :avatar
end

class Message < ApplicationRecord
  has_many_attached :images
end

class Gallery < ApplicationRecord
  has_one_attached :cover, service: :s3           # override service (symbol)
  has_one_attached :cover, service: ->(cover) { cover.record.premium? ? :s3 : :local } # or proc
  has_many_attached :photos, dependent: false      # skip auto-purge on destroy
  has_one_attached :avatar, strict_loading: true   # forbid lazy loading of the attachment
end
```

`has_one_attached`/`has_many_attached` generate, for name `avatar`:

| Generated | Purpose |
|---|---|
| `avatar`, `avatar=` | Reader / writer (`Attached::One` or `Attached::Many` proxy) |
| `avatar_attachment` / `avatar_attachments` | Underlying `ActiveStorage::Attachment` record(s) |
| `avatar_blob` / `avatar_blobs` | Underlying `ActiveStorage::Blob` record(s) |
| `avatar.attach(...)` | Attach a file |
| `avatar.attached?` | Boolean presence check |
| `avatar.purge` / `avatar.purge_later` | Delete now / enqueue delete |
| `Model.with_attached_avatar` | Scope to preload attachment + blob (avoid N+1) |

Both macros default to `dependent: :purge_later` (background purge when record is destroyed; falls back to synchronous `:purge` if no queuing backend is configured) and `strict_loading: false`.

```ruby
# Attaching
user.avatar.attach(params[:avatar])                 # uploaded file / IO / signed_id / Hash
user.avatar = params[:avatar]
message.images.attach(params[:images])              # appends for has_many_attached

# Attach with an IO object directly
user.avatar.attach(io: File.open("avatar.png"), filename: "avatar.png", content_type: "image/png")

# Presence / removal
user.avatar.attached?
user.avatar.purge          # deletes blob + service file synchronously, in-request
user.avatar.purge_later    # enqueues ActiveStorage::PurgeJob
```

Avoid N+1s when rendering attachments in a collection:

```ruby
User.with_attached_avatar.each { |u| u.avatar.url }
message.images.with_all_variant_records.each { |img| ... }
```

## Services & `config/storage.yml`

`config.active_storage.service` (per environment, in `config/environments/*.rb` or `config/application.rb`) selects the default named service from `config/storage.yml`.

```ruby
# config/environments/production.rb
config.active_storage.service = :amazon
```

```yaml
# config/storage.yml
local:
  service: Disk
  root: <%= Rails.root.join("storage") %>

amazon:
  service: S3
  access_key_id: <%= Rails.application.credentials.dig(:aws, :access_key_id) %>
  secret_access_key: <%= Rails.application.credentials.dig(:aws, :secret_access_key) %>
  region: "us-east-1"
  bucket: your_own_bucket-<%= Rails.env %>

# S3-compatible (DigitalOcean Spaces, MinIO, Cloudflare R2, ...): add `endpoint:`
digitalocean:
  service: S3
  endpoint: "https://nyc3.digitaloceanspaces.com"
  access_key_id: <%= Rails.application.credentials.dig(:digitalocean, :access_key_id) %>
  secret_access_key: <%= Rails.application.credentials.dig(:digitalocean, :secret_access_key) %>
  region: nyc3
  bucket: your_own_bucket

google:
  service: GCS
  credentials: <%= Rails.root.join("path/to/keyfile.json") %>
  project: ""
  bucket: your_own_bucket-<%= Rails.env %>

mirror:                       # fan-out uploads to multiple services during migration
  service: Mirror
  primary: amazon
  mirrors: [ local, google ]
```

| Service | `service:` value | Gem required | Notes |
|---|---|---|---|
| Disk (local) | `Disk` | — (built-in) | Good for dev/test; `root:` path |
| Amazon S3 | `S3` | `aws-sdk-s3` | Also used for S3-compatible APIs via `endpoint:` |
| Google Cloud Storage | `GCS` | `google-cloud-storage` | `credentials:` keyfile or `nil` + ambient auth |
| Microsoft Azure Storage | — | — | **Removed in Rails 8.1** — the built-in `:azure` service was deleted; use a third-party/community gem, or a custom `ActiveStorage::Service` subclass |
| Mirror | `Mirror` | — | Uploads to a `primary` plus one or more `mirrors`, reads from `primary` |

## Variants, previews, representations

```ruby
class User < ApplicationRecord
  has_one_attached :avatar do |attachable|
    attachable.variant :thumb, resize_to_limit: [100, 100]   # named, reusable variant
  end
end
```

```erb
<%# On-the-fly variant (image blobs) %>
<%= image_tag user.avatar.variant(resize_to_limit: [100, 100]) %>
<%= image_tag user.avatar.variant(:thumb) %>

<%# Preview for non-image files (video, PDF) — renders a poster-frame image %>
<%= image_tag message.video.preview(resize_to_limit: [100, 100]) %>

<%# representation: variant for images, preview for previewable non-images — pick either automatically %>
<%= image_tag file.representation(resize_to_limit: [100, 100]) %>

<%# Force immediate processing instead of the default lazy URL %>
<%= image_tag file.representation(resize_to_limit: [100, 100]).processed.url %>
```

* `variant(transformations)` returns an `ActiveStorage::Variant` / `ActiveStorage::VariantWithRecord` (lazy — not processed until `.processed` or rendered as a URL, which auto-processes).
* `preview(transformations)` returns an `ActiveStorage::Preview` for previewable, non-image content (video via ffmpeg, PDF via poppler/mupdf).
* `representation(transformations)` picks `variant` or `preview` automatically depending on whether the blob is `image?` or `previewable?`.
* Transformation options are passed straight through to the `image_processing` gem (vips or MiniMagick macros), e.g. `resize_to_limit`, `resize_to_fill`, `rotate`, `colourspace`, `format`.

```ruby
avatar.variant(resize_to_limit: [800, 800], colourspace: "b-w", rotate: -90, format: :webp)
```

```ruby
# config/application.rb (or an initializer)
config.active_storage.variant_processor = :vips         # default since Rails 7.0 defaults
config.active_storage.variant_processor = :mini_magick   # switch to ImageMagick
config.active_storage.variant_processor = :disabled      # Rails 8.1: silence startup warning when no processor gem present
```

Variant keys are content-addressed: `variants/#{blob.key}/#{SHA256(variation_key)}`, so identical transformations reuse the same processed file. With `config.active_storage.track_variants = true` (default), processed variants are recorded in the `active_storage_variant_records` table to avoid reprocessing and support cache invalidation.

## Direct uploads

```erb
<%= form.file_field :avatar, direct_upload: true %>
<%= form.file_field :images, multiple: true, direct_upload: true %>
```

```bash
yarn add @rails/activestorage    # or import via importmap/jsbundling
```

```js
// app/javascript/application.js
import * as ActiveStorage from "@rails/activestorage"
ActiveStorage.start()
```

The `direct_upload: true` field uploads the file straight to the storage service from the browser (bypassing your app server for the bytes) before the form submits, then submits only the resulting **signed blob ID**. Sequence: request a pre-signed URL from `ActiveStorage::DirectUploadsController` → PUT the file to the service → submit the form with the blob's `signed_id`.

Dispatched DOM events (bubble to `document`, useful for progress bars):

| Event | Target | Detail |
|---|---|---|
| `direct-uploads:start` | form | — |
| `direct-upload:initialize` | input | `{id, file}` |
| `direct-upload:start` | input | `{id, file}` |
| `direct-upload:before-blob-request` | input | `{id, file, xhr}` |
| `direct-upload:before-storage-request` | input | `{id, file, xhr}` |
| `direct-upload:progress` | input | `{id, file, progress}` |
| `direct-upload:error` | input | `{id, file, error}` (call `event.preventDefault()` to suppress default `alert`) |
| `direct-upload:end` | input | `{id, file}` |
| `direct-uploads:end` | form | — |

```js
// Custom, non-form-driven uploader
import { DirectUpload } from "@rails/activestorage"

const upload = new DirectUpload(file, "/rails/active_storage/direct_uploads")
upload.create((error, blob) => {
  if (error) {
    // handle error
  } else {
    const hiddenField = document.createElement("input")
    hiddenField.type = "hidden"
    hiddenField.name = "avatar"
    hiddenField.value = blob.signed_id
    form.appendChild(hiddenField)
  }
})
```

## Delivery modes

Rails serves blobs via signed URLs; the URL *shape* depends on the delivery strategy chosen when generating it.

| Mode | Helper / config | Behavior |
|---|---|---|
| Redirect (default) | `url_for(attachment)`, `rails_blob_path`/`rails_blob_url` | Server issues a 302 redirecting the browser straight to the storage service (S3/GCS/etc.); avoids proxying bytes through the Rails app |
| Proxy | `rails_storage_proxy_path`/`_url`, or globally `config.active_storage.resolve_model_to_route = :rails_storage_proxy` | Rails app streams the file bytes itself; hides the storage backend URL, useful behind a CDN or when the storage service isn't publicly reachable |
| Public | `config.active_storage.service` entry with `public: true` in `storage.yml` (S3/GCS) | Skips URL signing entirely; blob URLs are stable/permanent — only use for genuinely public buckets |

```ruby
url_for(user.avatar)
# redirect mode => https://example.com/rails/active_storage/blobs/redirect/:signed_id/avatar.png

rails_blob_path(user.avatar, disposition: "attachment")     # force download
rails_storage_proxy_path(user.avatar)                       # proxy through the app
```

```ruby
# config/initializers/active_storage.rb — switch every model/view helper to proxy by default
Rails.application.config.active_storage.resolve_model_to_route = :rails_storage_proxy
```

```erb
<%= image_tag user.avatar %>                          <%# uses default resolve mode %>
<%= image_tag rails_storage_proxy_path(user.avatar) %> <%# explicit proxy, regardless of default %>
```

## Analyzing metadata

After upload, Active Storage enqueues an analysis job (`ActiveStorage::AnalyzeJob`, via `ActiveJob`) that extracts metadata into `blob.metadata`:

```ruby
user.avatar.blob.analyzed?          # true once analysis has run
user.avatar.metadata                # => { "identified" => true, "width" => 800, "height" => 600, ... }
user.avatar.blob.analyze            # force synchronous re-analysis
```

* Images: `width`, `height`.
* Video: `width`, `height`, `duration`, `angle`, `display_aspect_ratio`, `video` / `audio` booleans.

```ruby
# config/application.rb
config.active_storage.analyzers = [ActiveStorage::Analyzer::ImageAnalyzer::Vips,
                                    ActiveStorage::Analyzer::VideoAnalyzer]
config.active_storage.analyzers = []   # disable analysis entirely
```

## Key API — classes & methods

* `ActiveStorage::Attached::Model#has_one_attached(name, dependent: :purge_later, service: nil, strict_loading: false)` / `#has_many_attached(...)` — [docs](https://api.rubyonrails.org/classes/ActiveStorage/Attached/Model.html)
* `ActiveStorage::Attached::One#attach`, `#attached?`, `#purge`, `#purge_later`, `#variant`, `#preview` — [docs](https://api.rubyonrails.org/classes/ActiveStorage/Attached/One.html)
* `ActiveStorage::Attached::Many#attach`, `#attached?`, `#purge`, `#purge_later` — [docs](https://api.rubyonrails.org/classes/ActiveStorage/Attached/Many.html)
* `ActiveStorage::Blob.create_and_upload!(io:, filename:, content_type:, ...)`, `.create_before_direct_upload!`, `.find_signed(id, record:, purpose:)` — [docs](https://api.rubyonrails.org/classes/ActiveStorage/Blob.html)
* `ActiveStorage::Blob#attach`, `#download`, `#open`, `#url`, `#purge`, `#purge_later`, `#analyze`, `#analyzed?`, `#key`, `#signed_id` — [docs](https://api.rubyonrails.org/classes/ActiveStorage/Blob.html)
* `ActiveStorage::Variant#processed`, `#url`, `.wrap(variation_or_key)`, `#key` (`variants/#{blob.key}/#{sha256}`) — [docs](https://api.rubyonrails.org/classes/ActiveStorage/Variant.html)
* `ActiveStorage::VariantWithRecord` — DB-tracked variant used when `track_variants` is enabled — [docs](https://api.rubyonrails.org/classes/ActiveStorage/VariantWithRecord.html)
* `ActiveStorage::Preview#processed`, `#url` — [docs](https://api.rubyonrails.org/classes/ActiveStorage/Preview.html)
* `ActiveStorage::Attachment#purge`, `#purge_later`, `#variant`, `#preview` — [docs](https://api.rubyonrails.org/classes/ActiveStorage/Attachment.html)
* `ActiveStorage::Service` (abstract base for Disk/S3/GCS/Mirror services) — [docs](https://api.rubyonrails.org/classes/ActiveStorage/Service.html)
* Route/view helpers: `rails_blob_path`/`_url`, `rails_representation_path`/`_url`, `rails_storage_proxy_path`/`_url`, `url_for(attachable)` — [docs](https://api.rubyonrails.org/classes/ActionView/Helpers/AssetTagHelper.html)

## Gotchas & 8.1 changes

* **Azure service removed.** Rails 8.1 deletes the built-in `:azure` storage service (it was deprecated in 8.0). Migrate to a community gem or a custom `ActiveStorage::Service` subclass before upgrading if you rely on it.
* **`variant_processor = :disabled`** is new in 8.1 — set it to silence the boot-time warning when neither `vips` nor `mini_magick` is installed and you don't need variants.
* **Analyzers are now list-configurable** via `config.active_storage.analyzers` (defaults to the built-in image/video analyzers) — set `[]` to disable analysis or inject a custom analyzer class.
* **Blob autosave was removed** — parent records with pending attachments now correctly run `after_commit` callbacks; don't rely on the blob having been implicitly saved as a side effect of assignment.
* **`DiskService` path-traversal hardening** — invalid/crafted keys now raise `ActiveStorage::InvalidKeyError` instead of silently resolving outside the storage root.
* **Streaming responses are capped** at 100MB chunks by default and only single-range HTTP Range requests are honored, closing a DoS vector in blob/proxy controllers.
* Default `variant_processor` is `:vips` for apps generated with (or defaulting to) `load_defaults 7.0` or later; older upgraded apps may still default to `:mini_magick` unless the load-defaults target was bumped.
* `purge` is synchronous and blocks the request/job; prefer `purge_later` in web requests. `dependent: :purge_later` on the association is the default, but if no Active Job queue adapter is configured Rails falls back to synchronous `:purge`.
* Redirect mode (the default) requires the storage service to be able to generate a publicly reachable, signed URL directly to the client — doesn't work well if the bucket isn't internet-routable; use proxy mode in that case.
* `image_processing` (and a vips or ImageMagick binary) must be installed for `variant`/`preview`/`representation` to work — Active Storage itself doesn't ship an image library.
* Variant/analysis work runs through Active Job (`ActiveStorage::AnalyzeJob`, `ActiveStorage::TransformJob`, `ActiveStorage::PurgeJob`) — see `20-active-job.md` for queue/adapter configuration.

## See also

* `20-active-job.md` — variant transformation, analysis, and `purge_later` all run as Active Jobs.
* `21-action-mailer.md` — attaching Active Storage blobs to outgoing emails.
* `23-action-text.md` — Action Text embeds images/attachments via Active Storage under the hood.
