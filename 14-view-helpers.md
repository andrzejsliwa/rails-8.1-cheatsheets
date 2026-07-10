# View Helpers

**Rails 8.1** · Scope: Action View helper methods — tags, assets, URLs, numbers, dates, text, sanitization, i18n (`t`/`l`), and custom helpers.
Guide: <https://guides.rubyonrails.org/action_view_helpers.html>

---

## Tag & content helpers

```erb
<%= tag.div "Hi", class: "card", data: { user_id: 123 } %>  <!-- <div class="card" data-user-id="123">Hi</div> -->
<%= tag.br %>                                    <!-- <br /> void tag -->
<%= tag.section class: %w[a b] %>
<%= content_tag(:span, "x", class: "y") %>       <!-- older API, still valid -->
<%= tag.input type: "text", name: "q" %>
<%= token_list("a", "b", hidden: false) %>       <!-- "a b"; alias class_names -->
<%= safe_join([tag.b("x"), " ", link_to("y", "#")]) %>
<%= capture do %>reusable markup<% end %>        <!-- returns string -->
```

`tag.NAME` builds any element; attribute values are HTML-escaped, hashes expand to `data-*`/`aria-*`, arrays join with spaces, `true` → boolean attr.

---

## Asset helpers (Propshaft + import maps in 8.1)

```erb
<%= image_tag "logo.png", size: "50x20", alt: "Home", loading: "lazy" %>
<%= picture_tag "hero.avif", "hero.webp", "hero.jpg" %>
<%= stylesheet_link_tag "application", media: "all", "data-turbo-track": "reload" %>
<%= javascript_include_tag "application", type: "module" %>  <!-- with import maps -->
<%= javascript_importmap_tags %>                 <!-- renders importmap + module preloads -->
<%= favicon_link_tag %>
<%= preload_link_tag asset_path("application.css") %>
<%= video_tag "clip.mp4", controls: true, poster: "cover.png" %>
<%= audio_tag "sound.mp3", controls: true %>
<%= auto_discovery_link_tag(:rss, feed_url(format: :rss), title: "RSS") %>
```

Path/URL forms (no tag): `asset_path`, `asset_url`, `image_path`, `image_url`, `stylesheet_path`, `javascript_path`. Configure CDN via `config.asset_host`.

---

## URL / navigation helpers

```erb
<%= link_to "Profile", @profile %>                <!-- URL from model -->
<%= link_to "Edit", edit_article_path(@a), class: "btn", data: { turbo_frame: "modal" } %>
<%= link_to @article do %><strong><%= @article.title %></strong><% end %>
<%= link_to "Delete", @article, data: { turbo_method: :delete, turbo_confirm: "Sure?" } %>
<%= button_to "Sign in", sign_in_path %>          <!-- real POST form, CSRF-safe -->
<%= button_to "Delete", @article, method: :delete %>
<%= mail_to "a@b.com", "Email", cc: "c@d.com", subject: "Hi" %>
<%= url_for [@hotel, @booking] %>                 <!-- /hotels/1/bookings/1 -->
<% if current_page?(root_path) %>…<% end %>
```

> **Turbo (8.1 default):** `link_to … data: { turbo_method: :delete }` replaces the old `method:` on `link_to` (removed with `rails-ujs`). `button_to` is preferred for non-GET actions since it emits a genuine form.

---

## Number helpers

```erb
<%= number_to_currency(1234567.5) %>            <!-- $1,234,567.50 -->
<%= number_to_currency(9.9, unit: "€", format: "%n %u") %>
<%= number_with_delimiter(12345678) %>          <!-- 12,345,678 -->
<%= number_with_precision(111.2345, precision: 2) %>   <!-- 111.23 -->
<%= number_to_percentage(66.666, precision: 1) %>       <!-- 66.7% -->
<%= number_to_human(1_234_567) %>               <!-- 1.23 Million -->
<%= number_to_human_size(1_234_567) %>          <!-- 1.18 MB -->
<%= number_to_phone(1235551234, area_code: true) %>     <!-- (123) 555-1234 -->
```

---

## Date / time helpers

```erb
<%= time_ago_in_words(3.minutes.ago) %>                 <!-- 3 minutes -->
<%= distance_of_time_in_words(a, b, include_seconds: true) %>
<%= l(Time.current, format: :short) %>                  <!-- i18n localize -->
<time datetime="<%= post.created_at.iso8601 %>"><%= l post.created_at.to_date %></time>
```

Prefer `Time.current`/`Date.current` (app timezone) over `Time.now`.

---

## Text helpers

```erb
<%= truncate("Once upon a time…", length: 17, separator: " ", omission: "…") %>
<%= pluralize(count, "person") %>                <!-- 2 people / 3 users w/ plural: -->
<%= highlight(body, "rails", highlighter: '<mark>\1</mark>') %>
<%= excerpt(body, "beautiful", radius: 10, omission: "…") %>
<%= simple_format(text) %>                       <!-- wraps in <p>, \n → <br> (sanitized) -->
<%= word_wrap(text, line_width: 80) %>
<%= cycle("odd", "even") %>                      <!-- alternate per iteration; reset_cycle -->
<%= to_sentence(["a", "b", "c"]) %>              <!-- a, b, and c -->
```

---

## Sanitization (Rails HTML Sanitizer)

```erb
<%= sanitize @comment.body %>                    <!-- default safe tags/attrs -->
<%= sanitize html, tags: %w[strong em a], attributes: %w[href] %>
<%= strip_tags("Strip <i>these</i>") %>          <!-- Strip these -->
<%= strip_links("<a href='#'>x</a> y") %>        <!-- x y -->
<%= sanitize_css("color:red;position:fixed") %>
<%== raw(trusted_html) %>                         <!-- raw / html_safe: bypasses escaping — trusted only -->
```

Global allowlists: `config.action_view.sanitized_allowed_tags`, `…sanitized_allowed_attributes`. ERB auto-escapes `<%= %>` output; call `.html_safe`/`raw` only on trusted strings.

---

## i18n helpers

```erb
<%= t("messages.hello", name: @user.name, default: "Hi") %>
<%= t(".title") %>                               <!-- "lazy" lookup scoped to the view path -->
<%= t("errors", count: 3) %>                     <!-- pluralized via one/other keys -->
<%= l(Time.current, format: :long) %>
<%= l(Date.today) %>
```

```yaml
# config/locales/en.yml
en:
  articles:
    index:
      title: "All articles"     # matched by t(".title") in articles/index
```

Set locale via `I18n.locale` / `around_action`. Missing keys render a `translation missing` span (raise in test with `config.i18n.raise_on_missing_translations`).

---

## Custom helpers

Modules in `app/helpers/*_helper.rb` are auto-included in all views (unless `config.action_controller.include_all_helpers = false`).

```ruby
# app/helpers/application_helper.rb
module ApplicationHelper
  def avatar_for(user, size: 40)
    image_tag user.avatar_url, width: size, height: size, class: "avatar",
              alt: user.name
  end

  def badge(text, kind: :info)
    tag.span text, class: "badge badge--#{kind}"
  end
end
```

Call helpers outside views via `helpers.badge("Hi")` (controllers) or `ActionController::Base.helpers`.

---

## Key API — classes & methods

- `ActionView::Helpers::TagHelper` (`tag`, `content_tag`, `token_list`) — <https://api.rubyonrails.org/classes/ActionView/Helpers/TagHelper.html>
- `ActionView::Helpers::AssetTagHelper` — <https://api.rubyonrails.org/classes/ActionView/Helpers/AssetTagHelper.html>
- `ActionView::Helpers::UrlHelper` (`link_to`, `button_to`, `mail_to`) — <https://api.rubyonrails.org/classes/ActionView/Helpers/UrlHelper.html>
- `ActionView::Helpers::NumberHelper` — <https://api.rubyonrails.org/classes/ActionView/Helpers/NumberHelper.html>
- `ActionView::Helpers::DateHelper` — <https://api.rubyonrails.org/classes/ActionView/Helpers/DateHelper.html>
- `ActionView::Helpers::TextHelper` — <https://api.rubyonrails.org/classes/ActionView/Helpers/TextHelper.html>
- `ActionView::Helpers::SanitizeHelper` — <https://api.rubyonrails.org/classes/ActionView/Helpers/SanitizeHelper.html>
- `ActionView::Helpers::TranslationHelper` (`t`, `l`) — <https://api.rubyonrails.org/classes/ActionView/Helpers/TranslationHelper.html>

---

## Gotchas & 8.1 changes

- **Turbo default:** use `data: { turbo_method:, turbo_confirm: }` — the old `link_to "…", method: :delete, data: { confirm: }` relied on `rails-ujs`, which is gone. `button_to` is the safe way to POST/DELETE from a link-like control.
- Propshaft (default 8.1) fingerprints assets; `image_tag`/`stylesheet_link_tag` resolve digested paths. Sprockets/Webpacker are legacy add-ons.
- `sanitize` uses the maintained `rails-html-sanitizer`; prefer it over hand-rolled `raw`. Never `raw`/`html_safe` user input.
- Lazy `t(".key")` resolves against the current template's path — keeps locale files mirroring the view tree.
- `number_to_*` accept `locale:`, `precision:`, `delimiter:`, `separator:` and read i18n defaults.

## See also

- `13-action-view-and-rendering.md` — render, layouts, partials, `content_for`
- `15-form-helpers.md` — form builder field/label helpers
