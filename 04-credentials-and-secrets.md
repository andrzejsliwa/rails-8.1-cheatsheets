# Credentials & Secrets
Rails 8.1
Scope: encrypted credentials, `master.key`, environment credentials, `credentials:fetch` (8.1), and reading values at runtime.
Guide: https://guides.rubyonrails.org/security.html#custom-credentials · https://guides.rubyonrails.org/configuring.html

## The model
- `config/credentials.yml.enc` — encrypted YAML committed to git.
- `config/master.key` — the decryption key, **git-ignored**. Same value can be supplied via `ENV["RAILS_MASTER_KEY"]`.
- Encryption: AES-256-GCM via `ActiveSupport::EncryptedConfiguration` / `MessageEncryptor`.

## Editing & viewing
```bash
bin/rails credentials:edit          # decrypt, open $EDITOR, re-encrypt on save
bin/rails credentials:show          # print decrypted YAML to stdout
EDITOR="code --wait" bin/rails credentials:edit   # set an editor if none configured
```
On first `credentials:edit` in a fresh checkout without a key, Rails generates a new `master.key` + `credentials.yml.enc`.

## Example credentials file
```yaml
secret_key_base: 3b7cd72...        # used by the app key generator
aws:
  access_key_id: AKIA...
  secret_access_key: xxxx
stripe:
  api_key: sk_live_...
kamal:
  registry_password: xxxx
```

## Reading at runtime
```ruby
Rails.application.credentials.secret_key_base
Rails.application.credentials.aws.access_key_id      # nested via method access
Rails.application.credentials.dig(:aws, :secret_access_key)
Rails.application.credentials.stripe[:api_key]
Rails.application.credentials.fetch(:missing)        # raises KeyError if absent
Rails.application.credentials.aws!.access_key_id     # bang -> raise if the key is nil
```

## Environment-specific credentials
Each environment can have its own encrypted file + key:
```bash
bin/rails credentials:edit --environment production   # -e production
```
Creates:
- `config/credentials/production.yml.enc`
- `config/credentials/production.key`  (git-ignored; or supply via `RAILS_MASTER_KEY`)

At runtime, `Rails.application.credentials` automatically resolves to `config/credentials/#{Rails.env}.yml.enc` when it exists, otherwise falls back to `config/credentials.yml.enc`.

## `rails credentials:fetch` (new in 8.1)
Prints a single credential value to stdout — scriptable, no editor. Ideal for Kamal/CI secret injection:
```bash
bin/rails credentials:fetch secret_key_base
bin/rails credentials:fetch kamal.registry_password    # dotted path into nested keys

# Kamal usage
KAMAL_REGISTRY_PASSWORD=$(rails credentials:fetch kamal.registry_password) bin/kamal deploy
```

## Providing the key in production
```bash
# Option A: env var (Kamal reads this; put RAILS_MASTER_KEY under env.secret in deploy.yml)
export RAILS_MASTER_KEY=$(cat config/master.key)

# Option B: keep config/master.key (or config/credentials/production.key) on the host
```
```ruby
# config/environments/production.rb
config.require_master_key = true   # boot fails loudly if the key is missing
```

## Arbitrary encrypted files (beyond credentials)
```ruby
config = Rails.application.encrypted(
  "config/secret_tokens.yml.enc",
  key_path: "config/secret_tokens.key"   # or env_key: "SECRET_TOKENS_KEY"
)
config.some_token
```

## Generating raw secrets
```bash
bin/rails secret        # cryptographically secure random hex, e.g. for secret_key_base
```

## Common commands / methods
| Command / call | Purpose |
|---|---|
| `rails credentials:edit` | edit encrypted credentials |
| `rails credentials:show` | dump decrypted YAML |
| `rails credentials:edit -e production` | per-environment credentials |
| `rails credentials:fetch KEY` | print one value (8.1) |
| `rails secret` | generate a random secret |
| `Rails.application.credentials.dig(:a, :b)` | safe nested read |
| `Rails.application.credentials.fetch(:k)` | read or raise |
| `Rails.application.encrypted(path, key_path:)` | custom encrypted file |

## Key API — classes & methods
- **`Rails::Application#credentials`** → `ActiveSupport::EncryptedConfiguration`; resolves env file then falls back. https://api.rubyonrails.org/classes/Rails/Application.html
- **`Rails::Application#encrypted(path, key_path: "config/master.key", env_key: "RAILS_MASTER_KEY")`** — decrypt any file. Same page as above.
- **`Rails::Application#secret_key_base`** — from `ENV["SECRET_KEY_BASE"]` → `credentials.secret_key_base` (random in dev/test). Same page.
- **`ActiveSupport::EncryptedConfiguration`** — `#read`, `#write`, `#config`, `#dig`, `#fetch`, `#[]`. https://api.rubyonrails.org/classes/ActiveSupport/EncryptedConfiguration.html
- **`ActiveSupport::EncryptedFile`** — low-level read/write/encrypt of a single file. https://api.rubyonrails.org/classes/ActiveSupport/EncryptedFile.html

## Gotchas & 8.1 changes
- **`rails credentials:fetch KEY` is new in 8.1** — use it instead of parsing `credentials:show` output in scripts/Kamal.
- Never commit `config/master.key` or `config/credentials/*.key` — they are git-ignored by default; leaking one exposes every secret.
- `Rails.application.credentials.foo` returns `nil` for missing keys (no error) — use `fetch`/bang (`foo!`) when a value is mandatory.
- Editing credentials from a machine without the key silently creates a **new** key/file — make sure you have the real `master.key` first.
- In dev/test, `secret_key_base` is derived automatically; production must have it in credentials or `ENV["SECRET_KEY_BASE"]`, and `config.require_master_key = true` makes a missing key fail fast.
- Structured Event Reporting and other 8.1 subscribers may log payloads — avoid putting decrypted secrets into event payloads.

## See also
01-cli-and-bin.md · 03-project-structure-and-config.md · 02-generators.md
