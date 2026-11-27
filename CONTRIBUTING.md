# Contributing to AxiomLite

Thank you for contributing. This guide describes how to set up, develop, test, and propose changes to the repository.

## 1. Contribution requirements

- Inspect existing code before changing it.
- Follow existing project conventions; prefer minimal, focused changes.
- Reuse existing abstractions; avoid unnecessary abstractions and dependencies.
- Treat user-controlled input and submitted code as untrusted.
- Never commit secrets, tokens, credentials, or `.env` contents.
- Add tests for new functionality and validate changes before proposing them.
- Preserve migration integrity; do not alter existing application logic unless strictly necessary.

## 2. Development environment setup

### Python

The project targets Python 3.13+ (Django 6.x). Create and activate a virtual environment:

```bash
# Windows
python -m venv .venv
.venv\Scripts\activate

# Linux / macOS
python3 -m venv .venv
source .venv/bin/activate
```

### Node.js

Node.js is required for the Tailwind CSS frontend build. The package manager is `npm`.

## 3. Dependency installation

Python dependencies are separated by environment under `requirements/`:

```text
requirements/
├── base.txt
├── development.txt
└── production.txt
```

For development:

```bash
pip install -r requirements/development.txt
```

For production:

```bash
pip install -r requirements/production.txt
```

Frontend dependencies (repository root):

```bash
npm install
```

## 4. Environment configuration

Copy the sample environment file and adjust it for your environment:

```bash
# From the repository root
cp configuration/.env.sample configuration/.env
```

Never commit `configuration/.env` or any production credentials. The file is gitignored.

## 5. Database setup

By default the project uses SQLite (`db.sqlite3`) for local development. PostgreSQL and MySQL are also supported through `DATABASE_URL`.

Apply migrations:

```bash
python configuration/manage.py migrate
```

Create an administrator:

```bash
python configuration/manage.py createsuperuser
```

## 6. Django development commands

Run from the directory containing `manage.py` (i.e. `configuration/`):

```bash
# Start the development server
python manage.py runserver

# Run Django system checks
python manage.py check

# Create migrations
python manage.py makemigrations

# Check migrations for consistency without applying
python manage.py makemigrations --check --dry-run

# Collect static files
python manage.py collectstatic --noinput
```

Celery worker and beat (requires Redis):

```bash
celery -A configuration worker -l INFO
celery -A configuration beat -l INFO
```

## 7. Testing

The project uses pytest with pytest-django. Run from the repository root:

```bash
pytest
```

Or with Django's test runner:

```bash
python configuration/manage.py test
```

Run a single application:

```bash
pytest configuration/accounts
```

## 8. Code quality and formatting

Development tooling includes `pylint`, `pylint-django`, `isort`, and `djlint`:

```bash
pylint configuration/
isort configuration/
djlint configuration/ --check
```

These are recommendations, not enforced gates, unless the repository adds tooling that runs them in CI.

## 9. Migration guidelines

- Create migrations with `makemigrations` and review them before committing.
- Keep migrations backward-compatible where possible.
- Run `makemigrations --check --dry-run` in CI to detect missing migrations.
- Do not edit or squash existing migrations without a justified reason.

## 10. Frontend conventions

- Styles use Tailwind CSS and DaisyUI.
- Frontend dependencies are managed with `npm` at the repository root (`package.json`).
- Build CSS:

```bash
npm run build:css
```

- Watch CSS during development:

```bash
npm run dev:css
```

- Copy Material Symbols icons:

```bash
npm run icons:copy
```

## 11. API development conventions

- The REST API uses Django REST Framework and drf-spectacular (OpenAPI).
- API URLs are versioned (`/api/v1/...`) under `configuration/api_urls.py`.
- Use `drf-spectacular` for schema generation; do not hand-edit generated OpenAPI output.
- Default authentication classes: Token, JWT, and Session.
- Default permission: `IsAuthenticated`.

## 12. Security requirements

- Do not commit `.env`, `db.sqlite3`, credentials, or tokens.
- Use strong secrets in production; never hardcode `SECRET_KEY`.
- Keep `DEBUG=False` in production and configure `ALLOWED_HOSTS`.
- Report vulnerabilities through the process in `SECURITY.md`; do not publish exploit details before remediation.

## 13. Documentation requirements

- User-facing application documentation belongs in `docs/`.
- AI engineering instructions belong in `AGENTS.md` and `.agents/skills/backend/`.
- Do not duplicate existing documentation; link to it instead.
- Keep documentation consistent with the implementation.

## 14. AI agent and skill requirements

- `AGENTS.md` is the canonical repository-wide AI instruction file.
- The backend skill lives at `.agents/skills/backend/SKILL.md`.
- For backend tasks, agents must read `SKILL.md` and the relevant domain `ROOT.md` references before implementing.
- Agents must not claim to have read a document they did not inspect.

## 15. Commit message conventions

Use [Conventional Commits](https://www.conventionalcommits.org/):

```
<type>[optional scope]: <description>
```

Types:

- `feat:` — a new feature
- `fix:` — a bug fix
- `docs:` — documentation only
- `test:` — adding or correcting tests
- `refactor:` — code change that neither fixes a bug nor adds a feature
- `perf:` — performance improvement
- `build:` — changes to the build system or dependencies
- `ci:` — CI/CD configuration changes
- `chore:` — other changes that do not modify source or tests

Optional scopes target application areas, for example:

- `feat(accounts): add role-based rank display`
- `fix(weblog): resolve comment moderation race`
- `refactor(ai): simplify LLM client initialization`
- `chore(infra): update Docker Compose healthchecks`

## 16. Pull request requirements

- Include a clear summary and motivation.
- Link to any related issue.
- Describe the changes made and any migration considerations.
- State the testing performed.
- Note security considerations, if any.
- Run `python manage.py check` and `pytest` before requesting review.
- Update `docs/` and `AGENTS.md` when the change affects architecture or AI instructions.
- Ensure the changelog entry under `[Unreleased]` is updated for user-facing changes.

## 17. Versioning and release management

This project follows [Semantic Versioning](https://semver.org/). The single authoritative
version source is the root [`VERSION`](VERSION) file, which contains only the version string
(for example `0.1.0`). Release tags use the `v` prefix (for example `v0.1.0`).

### Version increment rules

During pre-1.0 development:

- `0.1.0`: initial meaningful versioned baseline.
- `0.1.1`: first backward-compatible bug-fix release.
- `0.2.0`: next meaningful feature release.
- `0.2.1`: bug-fix release for 0.2.0.

Breaking changes are permitted during pre-1.0 development, but they must be clearly
documented in the changelog. Reserve `1.0.0` for the first explicitly stable release.
After 1.0.0:

- MAJOR: backward-incompatible changes.
- MINOR: backward-compatible features.
- PATCH: backward-compatible bug fixes.

Conventional Commit types may inform release decisions but do not replace human review of
compatibility. Do not automatically increment versions based exclusively on commit prefixes.

### Changelog requirements

- Update `[Unreleased]` in [`CHANGELOG.md`](CHANGELOG.md) for meaningful user-visible
  changes (features, fixes, behavior changes).
- Changelog entries are not required for purely internal or insignificant changes.
- When preparing a release, move relevant `[Unreleased]` entries into a new release
  heading (for example `## [0.1.1]`), add the actual release date, and keep the
  `## [Unreleased]` section at the top.

### Release preparation workflow

1. Review changes since the previous release.
2. Determine whether the next release is PATCH, MINOR, or MAJOR.
3. Update `VERSION` with the new version string only.
4. Move relevant entries from `[Unreleased]` to the new release heading in `CHANGELOG.md`.
5. Add the actual release date to the release heading.
6. Validate: `VERSION` is valid SemVer and matches the intended tag (without the `v`
   prefix), and the changelog release heading exists.
7. Commit the release preparation.
8. Create an annotated Git tag: `git tag -a v0.1.1 -m "Release v0.1.1"`.
9. Push the tag: `git push origin v0.1.1`.
10. Publish the GitHub Release using the changelog section as release notes.

Do not create or push tags during ordinary development. The initial release tag `v0.1.0`
must be created explicitly by a maintainer; it is not created automatically.

See [docs/development/releasing.md](docs/development/releasing.md) for the complete
release workflow and release checklist.
