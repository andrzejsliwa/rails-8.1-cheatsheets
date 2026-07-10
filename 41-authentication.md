# Built-in Authentication

**Rails 8.1** · The `bin/rails generate authentication` scaffold — session-cookie auth with `has_secure_password`, plus alternatives.
Docs: <https://guides.rubyonrails.org/security.html> · `has_secure_password` <https://api.rubyonrails.org/classes/ActiveModel/SecurePassword/ClassMethods.html>

Introduced in Rails 8, the generator produces a complete, dependency-light login/logout + password-reset flow you own and edit. It does **not** include a sign-up flow (add your own registrations controller).

```bash
bin/rails generate authentication
bin/rails db:migrate           # adds users + sessions tables
# Add bcrypt (uncomment in Gemfile) if not already present, then bundle
```

## What it generates

| File | Role |
|---|---|
| `app/models/user.rb` | `has_secure_password`, `has_many :sessions`, normalizes `email_address` |
| `app/models/session.rb` | belongs_to user; stores `ip_address`, `user_agent` |
| `app/models/current.rb` | `Current.session` / `Current.user` request context |
| `app/controllers/concerns/authentication.rb` | The auth logic (below), included in `ApplicationController` |
| `app/controllers/sessions_controller.rb` | login / logout, rate-limited |
| `app/controllers/passwords_controller.rb` | request + perform password reset |
| `app/mailers/passwords_mailer.rb` | reset email with a signed, 15-min token |
| views + migration | login/reset forms; `users` & `sessions` tables |

## The `Authentication` concern (API)

```ruby
class ApplicationController < ActionController::Base
  include Authentication   # before_action :require_authentication for all controllers
end

# Opt a controller/action out of auth:
class SessionsController < ApplicationController
  allow_unauthenticated_access only: %i[ new create ]
end
```

Methods provided:

| Method | Purpose |
|---|---|
| `require_authentication` | before_action; redirects to login unless a session resumes |
| `resume_session` | loads `Current.session` from the signed `session_id` cookie |
| `authenticated?` | helper (view + controller): is there a live session? |
| `start_new_session_for(user)` | creates a `Session`, sets `Current.session` + permanent signed httponly cookie |
| `terminate_session` | destroys `Current.session` and deletes the cookie (logout) |
| `allow_unauthenticated_access(**opts)` | class method → `skip_before_action :require_authentication` |
| `after_authentication_url` | where to go post-login (stored return-to or root) |

## Models

```ruby
class User < ApplicationRecord
  has_secure_password
  has_many :sessions, dependent: :destroy
  normalizes :email_address, with: ->(e) { e.strip.downcase }
end

class Current < ActiveSupport::CurrentAttributes
  attribute :session
  delegate :user, to: :session, allow_nil: true   # → Current.user
end
```

## Login / logout (SessionsController)

```ruby
class SessionsController < ApplicationController
  allow_unauthenticated_access only: %i[ new create ]
  rate_limit to: 10, within: 3.minutes, only: :create,
             with: -> { redirect_to new_session_url, alert: "Try again later." }

  def create
    if user = User.authenticate_by(params.permit(:email_address, :password))
      start_new_session_for user
      redirect_to after_authentication_url
    else
      redirect_to new_session_path, alert: "Try another email address or password."
    end
  end

  def destroy
    terminate_session
    redirect_to new_session_path
  end
end
```

- **`User.authenticate_by(email_address:, password:)`** — finds by the given attrs and verifies the digest in constant time (mitigates user-enumeration timing attacks). Prefer over `find_by` + `authenticate`.
- **`has_secure_password`** — adds `password`/`password_confirmation`, validates presence + max **72 bytes** (bcrypt limit), and `authenticate(pw)`. Uses the **bcrypt** gem.
- Reset tokens: `password_reset_token` via `generates_token_for :password_reset, expires_in: 15.minutes` — the link expires after 15 minutes.

Access the current user anywhere: `Current.user`.

## Alternatives (brief)

- **Devise** — full-featured (registrations, confirmable, lockable, OmniAuth integration, Warden-based). Reach for it when you want batteries-included modules rather than owning the code.
- **OmniAuth** — third-party / OAuth login (Google, GitHub, SAML…); pair with the built-in scaffold or Devise. Always validate the CSRF state and the provider callback.
- **Rodauth / authentication-zero** — other Ruby options; authentication-zero generates a superset of the built-in scaffold (2FA, OAuth, verification).

> **Gotchas & 8.1 changes**
> - The scaffold intentionally omits **sign-up** — add a `RegistrationsController` (`User.create!` + `start_new_session_for`).
> - The email column is **`email_address`**, not `email` — match your forms and `authenticate_by` params.
> - Requires the **bcrypt** gem (commented in the default Gemfile); uncomment and `bundle`.
> - `Current` is reset per request (`ActiveSupport::CurrentAttributes`) — never persist state on it across requests.
> - Password reset needs a working mailer (SMTP/`config.action_mailer`) in production.
> - You own the generated code: audit rate limits, cookie flags (`httponly`, `same_site: :lax`), and reset-token expiry for your threat model.

**Key API — classes & methods**
- [`ActiveModel::SecurePassword::ClassMethods`](https://api.rubyonrails.org/classes/ActiveModel/SecurePassword/ClassMethods.html) — `has_secure_password` (adds `password`/`password_confirmation` + `#authenticate`).
- [`ActiveRecord::SecurePassword::ClassMethods`](https://api.rubyonrails.org/classes/ActiveRecord/SecurePassword/ClassMethods.html) — `authenticate_by` (constant-time find + verify; mitigates timing enumeration).
- [`ActiveRecord::TokenFor::ClassMethods`](https://api.rubyonrails.org/classes/ActiveRecord/TokenFor/ClassMethods.html) — `generates_token_for :password_reset, expires_in:` (signed, expiring reset token).
- [`ActiveSupport::CurrentAttributes`](https://api.rubyonrails.org/classes/ActiveSupport/CurrentAttributes.html) — superclass of `Current`; per-request `Current.session` / `Current.user`, reset each request.
- `require_authentication` / `resume_session` / `start_new_session_for` / `terminate_session` / `allow_unauthenticated_access` — methods in the generated `Authentication` concern (your app code, not a Rails API class).

**See also:** `37-deployment-kamal.md`, `40-performance.md`
