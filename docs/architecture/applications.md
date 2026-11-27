# Application responsibilities

This document describes what each Django application owns and how applications interact.

## accounts

Responsibility: authentication, authorization, and user profiles.

- Custom user model (`accounts.User`) with `public_id` as the user identifier for JWT.
- Authentication via Django Allauth (email login).
- `Role` and `Rank` models for role-based authorization.
- `RolePermissionsBackend` grants `Role.permissions` through `user.has_perm()`.
- Role assignment is administrative; users cannot set their own role through self-service forms or the API.
- Web views, API serializers and endpoints, admin integration, forms, signals, and templates.
- Default roles: Owner, Admin, Moderator, Member (Member is the default).

## core

Responsibility: homepage and shared template context.

- `core.context_processors.website_information` provides site title and related metadata to templates.
- Homepage view and template.

## catalog

Responsibility: commerce domain — products, orders, and related entities.

- Categories and products (CRUD).
- Product comments.
- Orders, order items, and order status transitions.
- Discount codes (offcodes).
- Payments (records intended to be created by checkout flow).
- Product specifications.
- Admin actions, generic list/detail/form templates, templatetags.

## weblog

Responsibility: structured publishing.

- Articles, categories, tags, series.
- Comments, reactions, bookmarks.
- SEO metadata, RSS feeds, sitemaps.
- Moderation workflow for comments.
- Dashboard views for article and comment management.
- Public article views and API endpoints.

## questions

Responsibility: online judge / programming-question system.

- Questions, programming languages, tags, difficulty levels, test cases.
- Submissions and automatic evaluation.
- Docker-based sandboxed code execution (`questions.execution`) with resource and filesystem restrictions.
- REST API for questions and submissions.
- Public question views and submission handling.

## pricing

Responsibility: pricing plans and features.

- Plans, features, plan attributes, FAQs.

## Application interactions

- All applications use the custom `accounts.User` model (`AUTH_USER_MODEL = "accounts.User"`).
- `accounts` provides role and permission data consumed by other applications through `user.has_perm()` and `RolePermissionsBackend`.
- `core` provides shared template context used across applications.
- `questions` is isolated from the execution layer so the sandbox can be maintained independently.
- The REST API (`configuration/api_urls.py`) mounts versioned application APIs under `/api/v1/`.
