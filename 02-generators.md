# Rails Generators
Rails 8.1
Scope: every built-in `bin/rails generate` generator, shared options, `destroy`, and custom templates.
Guide: https://guides.rubyonrails.org/command_line.html#bin-rails-generate

## Discovering generators
```bash
bin/rails generate           # list all available generators (grouped by namespace)
bin/rails generate model --help   # options + attribute syntax for any generator
bin/rails g scaffold --help       # `g` is the alias
```

## Built-in generators
```bash
# Model + migration + test + fixtures
bin/rails g model Post title:string body:text published:boolean author:references

# Full CRUD: model, migration, controller, views, routes, tests
bin/rails g scaffold Post title:string body:text

# Controller + actions + views + routes + helper + tests
bin/rails g controller Articles index show --skip-routes

# Model + migration + controller + resourceful route (no views)
bin/rails g resource Comment body:text post:references

# Standalone migration (name drives the change; add/remove/create inferred)
bin/rails g migration AddPublishedToPosts published:boolean:index
bin/rails g migration CreateJoinTablePostsTags posts tags

# Mailer + views + preview + test
bin/rails g mailer UserMailer welcome password_reset

# Active Job
bin/rails g job cleanup_expired --queue low_priority

# Action Cable channel + JS
bin/rails g channel Chat speak

# Built-in authentication (Rails 8+)
bin/rails g authentication

# Other useful ones
bin/rails g scaffold_controller Post   # controller+views for an existing model
bin/rails g helper Reports
bin/rails g integration_test UserFlows
bin/rails g system_test Users
bin/rails g task maintenance cleanup   # lib/tasks/maintenance.rake
bin/rails g benchmark my_benchmark
bin/rails g generator my_generator      # scaffold a custom generator
```

## Attribute / field syntax
```bash
name:string  age:integer  price:decimal{10,2}  active:boolean  bio:text
published_at:datetime  data:json  slug:string:uniq  email:string:index
author:references            # belongs_to + FK (author_id)
author:references{polymorphic}
supplier:references{polymorphic:index}
token:token                  # adds has_secure_token
password:digest              # adds has_secure_password (bcrypt)
```

## `bin/rails generate authentication`
Creates a complete session-based auth scaffold (adds `bcrypt` to the Gemfile):
| File | Role |
|---|---|
| `app/models/user.rb` | `has_secure_password`, email/password |
| `app/models/session.rb` | persisted sessions |
| `app/models/current.rb` | `Current.user` / `Current.session` (thread-local) |
| `app/controllers/concerns/authentication.rb` | `authenticated?`, `require_authentication`, helpers |
| `app/controllers/sessions_controller.rb` | login/logout |
| `app/controllers/passwords_controller.rb` | reset flow |
| `app/mailers/passwords_mailer.rb` | reset email |
| migrations for `users` + `sessions`, plus views |
```bash
bin/rails g authentication
bundle install        # picks up bcrypt
bin/rails db:migrate
```

## Shared generator options
| Option | Effect |
|---|---|
| `--pretend` / `-p` | dry run — show what would happen, write nothing |
| `--force` / `-f` | overwrite files without prompting |
| `--skip` / `-s` | skip files that already exist |
| `--quiet` / `-q` | suppress output |
| `--no-<component>` | e.g. `--no-test-framework`, `--no-helper`, `--no-timestamps` |
| `--skip-routes` | don't touch `config/routes.rb` (controller/scaffold) |
| `--database=NAME` | target a specific DB for the migration (multi-DB) |

## Destroying (reverse a generator)
```bash
bin/rails destroy model Post          # alias: d  — removes exactly what `generate` made
bin/rails destroy scaffold Post
bin/rails d controller Articles
```
`destroy` mirrors the same args you passed to `generate`.

## Customizing generators
- Configure defaults in `config/application.rb`:
```ruby
config.generators do |g|
  g.orm :active_record, primary_key_type: :uuid
  g.test_framework :minitest, fixtures: true
  g.template_engine :erb
  g.helper false
  g.system_tests nil
end
```
- Override generated templates by placing files under `lib/templates/<generator>/...` (e.g. `lib/templates/active_record/model/model.rb.tt`).
- Scaffold your own: `bin/rails g generator my_gen` → edit `lib/generators/my_gen/`.

## Key API — classes & methods
- **`Rails::Generators::Base`** — `.desc`, `.source_root`, `.hook_for`; base for custom generators. https://api.rubyonrails.org/classes/Rails/Generators/Base.html
- **`Rails::Generators::NamedBase`** — provides `file_name`, `class_name`, `table_name` for name-taking generators. https://api.rubyonrails.org/classes/Rails/Generators/NamedBase.html
- **`Rails::Generators::Actions`** — `gem`, `route`, `generate`, `rake`, `environment` (used in templates/generators). https://api.rubyonrails.org/classes/Rails/Generators/Actions.html
- **`Rails::Generators::Migration`** — migration-number helpers. https://api.rubyonrails.org/classes/Rails/Generators/Migration.html

## Gotchas & 8.1 changes
- Migration column output now **sorts columns alphabetically** in generated schema dumps (8.1) — expect diffs on first `db:schema:dump`.
- The **authentication generator** is the recommended starting point instead of adding Devise for simple apps.
- Use `--pretend` before `--force` on an existing app to preview clobbering.
- `resource` gives you routes + controller **without views**; `scaffold` includes views. `scaffold_controller` adds controller/views for a model you already have.
- Generator defaults follow `config.generators`; set `primary_key_type: :uuid` there once rather than per-migration.

## See also
01-cli-and-bin.md · 03-project-structure-and-config.md · 04-credentials-and-secrets.md
