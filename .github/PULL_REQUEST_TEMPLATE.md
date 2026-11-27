# Pull Request Template

## Summary

Briefly describe what this pull request does.

## Motivation

Explain why this change is needed. Link to any related issue.

## Changes made

List the changes made, including files or areas affected.

## Testing performed

Describe how you tested the change:

- `python configuration/manage.py check`
- `pytest` (or `python configuration/manage.py test`)
- Manual steps, if applicable

## Relevant documentation

List any documentation updated or created (`docs/`, `AGENTS.md`, `CHANGELOG.md`).

## Migration considerations

Indicate whether this change introduces or modifies Django migrations. If so, describe the migration and any data-migration considerations.

## Security considerations

Note any security impact. If this is a vulnerability, follow `SECURITY.md` instead of opening a public pull request.

## Checklist

- [ ] `python configuration/manage.py check` passes
- [ ] `pytest` passes
- [ ] Tests added or updated for new functionality
- [ ] Documentation updated, if applicable
- [ ] Migration considerations addressed, if applicable
- [ ] Commit messages follow Conventional Commits (e.g. `feat(accounts): ...`)
- [ ] No secrets, tokens, credentials, or `.env` contents are committed
