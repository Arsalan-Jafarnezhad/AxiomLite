# Releasing AxiomLite

This document describes the release workflow for AxiomLite. The project follows
[Semantic Versioning](https://semver.org/).

## Version source of truth

The single authoritative version source is the root [`VERSION`](../../VERSION) file. It
contains only the version string (for example `0.1.0`). Release tags use the `v` prefix
(for example `v0.1.0`).

Do not maintain a second version value in `package.json`, Django settings, a
`__version__` constant, or a second version file. `package.json` describes the frontend
build tooling only and is intentionally independent of the application version.

## Version increment rules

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
compatibility.

## Release workflow

1. **Review changes since the previous release.**

2. **Determine the release type:** PATCH, MINOR, or MAJOR.

3. **Update `VERSION`** with the new version string only.

4. **Update `CHANGELOG.md`:** move relevant entries from `[Unreleased]` into a new
   release heading (for example `## [0.1.1]`) and add the actual release date. Keep
   `## [Unreleased]` at the top.

5. **Validate:**
   - `VERSION` contains a valid SemVer value with no prefix or whitespace.
   - The release heading exists in `CHANGELOG.md`.
   - No duplicate version source has been introduced.

6. **Commit the release preparation:**
   ```bash
   git add VERSION CHANGELOG.md
   git commit -m "chore(release): prepare v0.1.1"
   ```

7. **Create an annotated Git tag:**
   ```bash
   git tag -a v0.1.1 -m "Release v0.1.1"
   ```

8. **Push the tag:**
   ```bash
   git push origin v0.1.1
   ```

9. **Publish the GitHub Release** using the changelog section as release notes.

Do not create or push tags during ordinary development. The initial release tag `v0.1.0`
must be created explicitly by a maintainer; it is not created automatically.

## Release checklist

- [ ] Test suite passed (`pytest`).
- [ ] Django system checks passed (`python configuration/manage.py check`).
- [ ] Migrations checked (`makemigrations --check --dry-run`).
- [ ] Static frontend build validated (`npm run build:css`).
- [ ] Production configuration reviewed (`docker-compose.prod.yml`).
- [ ] Dependency changes reviewed.
- [ ] Security checks performed (see `SECURITY.md`).
- [ ] `CHANGELOG.md` updated with release heading and date.
- [ ] `VERSION` updated to the release version.
- [ ] Git tag verified (`VERSION` matches tag without the `v` prefix).
- [ ] GitHub Release published.

## Version utility

`configuration/configuration/version.py` exposes `get_version()`, which reads the root
`VERSION` file at runtime. Use it for administrative diagnostics and internal application
information. It is not exposed publicly by default. The `VERSION` file is included in the
Docker build context, so the utility works in both development and production.

See [`CONTRIBUTING.md`](../../CONTRIBUTING.md) for the contributor-facing summary of the
versioning and release process.
