# Weblog Phase 0 — Baseline & Architecture Audit

**Audit date:** 2026-12-14
**Repository:** `Arsalan-Jafarnezhad/AxiomLite`
**Base branch / commit:** `main` / `4f108f85826c304f5d4696e45d5a156a734f0c22` (`Version: 0.8.9: Fix`)
**Application scope:** `src/weblog/**`
**Audit status:** Source inspection completed; executable test baseline blocked by repository-level CI configuration.

## 1. Scope and constraints

This audit establishes a baseline for upgrading the Weblog application without changing other Django applications or project-wide configuration.

Permitted implementation scope for subsequent Weblog phases:

- `src/weblog/**` only.
- New Weblog-owned tests, templates, static assets, services, selectors, and migrations may be added inside that boundary.
- Existing interfaces consumed by other applications must remain compatible unless a required cross-app change is explicitly raised as a separate project-level task.

Out of scope unless separately approved:

- `src/accounts/**`, `src/core/**`, `src/catalog/**`, `src/questions/**`, `src/configuration/**`
- `requirements/**`, `Dockerfile`, Docker Compose files, and `.github/workflows/**`
- Shared templates and global frontend assets.

No application logic, models, migrations, settings, dependencies, or workflow files were changed during this audit.

## 2. Repository and application inventory

The recursive Git tree for `src/weblog` contains **195 entries**: 153 files and 42 directories. The 153 files break down as follows:

| File type | Count |
|---|---:|
| Python | 104 |
| HTML templates | 30 |
| CSS | 10 |
| JavaScript | 9 |
| **Total** | **153** |

The app has 10 primary domain models exported from `weblog.models`: `Article`, `Category`, `Tag`, `Comment`, `Reaction`, `Bookmark`, `ArticleView`, `Series`, `Media`, and `ArticleSEO`.

It currently has:

- 3 application migrations (`0001_initial`, `0002_comment_moderated_at_comment_moderation_analysis_and_more`, `0003_alter_series_options_article_word_count_and_more`)
- 17 `test_*.py` modules plus a shared factory module
- Separate `admin`, `api`, `forms`, `managers`, `models`, `selectors`, `services`, `tasks`, `urls`, `utils`, `views`, and `widgets` packages
- Weblog-owned templates, JavaScript, and CSS

### Current request flow

```text
/weblog/ (root URL mount)
  └── weblog.urls
      ├── public views
      ├── search views
      ├── comment views
      ├── interaction views
      ├── RSS feeds
      ├── sitemap
      ├── API + Markdown preview
      └── dashboard namespace

Article authoring
  └── ArticleForm / MarkdownWidget
      └── Markdown editor JavaScript
          └── authenticated Markdown preview endpoint
              └── weblog.utils.markdown.render_markdown

Article persistence
  └── Article model / Article services
      ├── reading-time and offline-score calculations
      ├── author profile points
      └── Celery article-analysis task

Comment submission
  └── comment view/service
      └── AI moderation service
          └── shared core AI service
```

The existing modular structure is worth preserving. The initial recommendation is to improve contracts and implementation inside the existing modules, not replace the app with a new architecture.

## 3. Cross-application dependency map

The Weblog app is not fully isolated at the Python import level. These dependencies are intentional integration boundaries and must not be modified as part of a Weblog-only phase:

| External application / project layer | Weblog dependency | Boundary rule |
|---|---|---|
| `accounts` | `Article` inherits `accounts.models.soft_delete.SoftDeleteModel` | Do not edit account model or manager files from a Weblog task. |
| `accounts` | Article author points are changed through `author.profile.add_points()` | Preserve the Profile API; test Weblog behavior around it. |
| `core` | `CommentModerationService` inherits `core.services.ai.base.AIService` | Keep the integration call inside Weblog; do not refactor the shared AI client here. |
| `configuration` | Mounts `weblog.urls` at `/weblog/`; owns global settings, Celery and template configuration | Treat as a read-only integration boundary. |
| `accounts` templates | Account overview references `weblog_count` | The current `AccountView` does not add this variable and the configured custom context processor only supplies `website_title`; the template therefore appears to fall back to `0`. Correcting the account page requires an out-of-scope change and is not included here. |

### Important inherited-manager interaction

`Article` inherits `SoftDeleteModel`, whose default `objects` manager filters to alive rows. However, `Article` declares its own `objects = ArticleManager()`. `ArticleManager` is a regular manager created from `ArticleQuerySet` and does not apply the inherited `alive()` filter. Consequently, `Article.objects` does not automatically exclude `is_deleted=True` rows. This needs a dedicated regression test and a Weblog-local manager fix in a later phase; do not edit the `accounts` manager.

## 4. Baseline findings

Evidence labels:

- **VERIFIED:** directly observed in the current repository source or CI log.
- **INFERRED:** follows from the observed code path but still requires a runtime regression test.
- **UNCERTAIN:** cannot be established from source inspection alone.

### 4.1 Critical — authorization and content visibility

| ID | Evidence | Location | Finding and impact |
|---|---|---|---|
| WBL-SEC-001 | VERIFIED | `views/dashboard.py` | Dashboard and article-list querysets are not scoped to `request.user`. The previous `.by_author(...)` restrictions are commented out. A logged-in user can receive other authors' article records in dashboard views. The dashboard also assigns the same `articles.all().count()` value to published, draft, review, and archived counters. |
| WBL-SEC-002 | VERIFIED | `selectors/article.py`, `services/search.py`, `services/rss.py`, `services/sitemap.py`, `api/views.py`, `views/public.py` | Visibility enforcement is inconsistent. `article_list()` includes `.public()`, but direct article detail only filters `.published()`. Featured, pinned, popular, latest, related, search, RSS, sitemap, and API queries also include published records without consistently requiring public visibility. Private published articles can therefore cross public-facing boundaries; unlisted articles can appear in discovery surfaces where they should not. |
| WBL-SEC-003 | VERIFIED | `api/views.py`, `api/permissions.py`, `api/serializers.py` | `CommentViewSet` is a writable `ModelViewSet`, its queryset includes all approved comments, and its permission is only `IsAuthenticatedOrReadOnly`. `IsAuthenticatedOrReadOnly` checks authentication for writes, not ownership. The viewset has no object-level owner permission, so an authenticated user can attempt to edit or delete another author's approved comment. The create path also saves through the serializer instead of the `create_comment()` service, bypassing its moderation workflow. |
| WBL-SEC-004 | VERIFIED | `models/article.py`, `managers/article.py`, `accounts/models/soft_delete.py` | `ArticleManager` overrides the soft-delete default manager but does not apply `alive()`. Deleted articles can remain in ordinary `Article.objects` querysets and may be included in discovery queries. |

**Required security policy for Phase 1:**

- Public: published, public visibility, discoverable in public lists/search/feeds/sitemap/API.
- Unlisted: published and accessible by a direct URL, but excluded from discovery lists/search/feeds/sitemap.
- Private: visible only to the author and explicitly authorized staff/administrators.
- Dashboard article access: scoped to the current author, with a consistent staff override policy.
- Comment mutation: author/owner authorization must be checked per object on every update/delete/moderation endpoint.
- All comment-creation surfaces must use one moderation and validation policy.

### 4.2 High — article lifecycle, persistence, and background tasks

| ID | Evidence | Location | Finding and impact |
|---|---|---|---|
| WBL-DATA-001 | VERIFIED | `views/dashboard.py`, `services/article.py` | `ArticleUpdateView.form_valid()` calls `update_article()`, which saves the object, and then calls `super().form_valid(form)`, whose normal ModelForm flow saves again. This duplicates persistence and can repeat model-side calculations/side effects. |
| WBL-DATA-002 | VERIFIED | `models/article.py` | `Article.save()` recalculates reading time, word count, and offline score on every save, even when content did not change. When `update_fields` is supplied, those derived values may not be included in the actual database update. The save path also owns several unrelated responsibilities, making it hard to test in isolation. |
| WBL-ASYNC-001 | INFERRED | `models/article.py`, `services/article.py`, `tasks/ai_score.py` | The AI task is dispatched with `.delay()` from `Article.save()` without `transaction.on_commit()`. Saves performed inside `transaction.atomic()` can enqueue work before the surrounding transaction commits. A worker may race the commit or observe a stale/nonexistent revision. |
| WBL-ASYNC-002 | VERIFIED | `services/comments.py`, `services/comment_moderation.py` | Comment creation invokes the AI moderation request synchronously while inside `transaction.atomic()`. A slow/unavailable AI backend can extend the request and hold a database transaction open. |
| WBL-ASYNC-003 | VERIFIED | `tasks/ai_score.py` | The task configures `retry_backoff`, `retry_backoff_max`, and `max_retries`, but `autoretry_for` is commented out and the task does not call `self.retry()`. Raising an exception alone does not activate the configured retry policy; effective retries need to be implemented and tested explicitly. |
| WBL-MOD-001 | VERIFIED | `services/comment_moderation.py` | `CONFIDENCE_THRESHOLD` and `_get_confidence()` exist but are not used in the active moderation decision path. Successful Boolean classification returns `confidence=None` and is treated as confident. The actual moderation contract therefore differs from the declared confidence-based policy. |
| WBL-PERM-001 | VERIFIED | `permissions.py`, `views/comment.py` | Article and comment ownership rules are inconsistent: one helper allows staff, another only superusers, and comment update ownership checks differ from the manual author/staff checks in comment moderation views. A single Weblog-local policy should become the source of truth. |

### 4.3 High — Markdown and LaTeX renderer

| ID | Evidence | Location | Finding and impact |
|---|---|---|---|
| WBL-MD-001 | VERIFIED | `utils/markdown.py`, `utils/article/markdown.py`, `utils/article/offline_score.py` | There is no single parsing contract across every Markdown consumer. The display renderer uses a shared `markdown-it-py` parser with GFM-like mode and several plugins. `MarkdownAnalysis` creates another parser from the shared factory. `ArticleOfflineAnalyzer` creates a separate CommonMark parser with raw HTML enabled and without the same extensions. Rendered content, image analysis, and quality analysis can interpret the same source differently. |
| WBL-MD-002 | VERIFIED | `utils/markdown.py`, `tests/test_markdown_renderer.py` | Initial LaTeX support already exists: `$...$`, `$$...$$`, AMSMath plugin handling, and conversion through `latex2mathml`. Existing tests cover inline math, display math, and `gather*`, but not a representative mathematical corpus. |
| WBL-MD-003 | VERIFIED | `static/styles/weblog/markdown.css` | No dedicated MathML/MathJax/KaTeX selectors were found in the article Markdown stylesheet. Formula layout and responsive behavior have not been verified visually. |
| WBL-MD-004 | VERIFIED | `templates/partials/markdown_editor.html`, `static/scripts/weblog/markdown-editor.js` | The editor has general Markdown controls and server-side preview, but no dedicated LaTeX insertion tools, formula snippets, or math-specific preview controls. |
| WBL-MD-005 | VERIFIED | `views/api.py`, `static/scripts/weblog/markdown-editor.js`, `utils/markdown.py` | Preview inserts server-rendered HTML into `innerHTML`. Raw HTML is disabled in the Markdown parser, which is a useful safeguard, but a renderer output-sanitization and URL-scheme test suite is not present. Editor status/error messages also use `innerHTML`; these should use text-only DOM APIs. This is a validation gap, not a confirmed exploitable XSS finding. |

**Math support evaluation required in later phases:**

- Inline and display math, delimiter edge cases, code-fence isolation
- `equation`, `align`, `align*`, `gather`, `cases`, matrices, determinants, multiline expressions
- `\text`, `\operatorname`, common symbols, fractions, roots, limits, integrals, sums, products
- labels/references and custom macros, with unsupported syntax documented
- invalid TeX recovery without failing the whole article
- MathML output validation and browser checks
- RTL article text with LTR formulas, responsive overflow, and accessibility

Do not select MathJax solely by preference. First compare the currently installed `latex2mathml` path against the corpus above. If it does not meet the required syntax/rendering coverage, evaluate a locally hosted MathJax distribution scoped to Weblog templates and static assets. No CDN or global `base.html` dependency is required by the proposed design.

### 4.4 Medium — query shape and performance

| ID | Evidence | Location | Finding and impact |
|---|---|---|---|
| WBL-PERF-001 | VERIFIED | `models/article.py`, `selectors/article.py`, templates | Properties such as `comments_count`, `views_count`, `bookmarks_count`, and `reactions_count` execute related-manager queries. Repeated use in article lists can cause N+1 query patterns. `article_detail()` annotates `approved_comments_count`, but the `comments_count` property does not consume that annotation. |
| WBL-PERF-002 | VERIFIED | `views/public.py` | Several `get_context_data()` methods call `self.get_queryset().count()` after the list view has already obtained a queryset for pagination. This issues additional count queries. |
| WBL-PERF-003 | VERIFIED | `managers/article.py` | `most_read()` orders by `views_count`, but `views_count` is a Python property rather than a database field or annotation. The method is not a valid ORM ordering expression and should be covered by a test before use. |
| WBL-PERF-004 | VERIFIED | `models/category.py` | Recursive category descendant traversal calls `children.all()` repeatedly and can generate one query per level/node when the hierarchy is not prefetched. |
| WBL-PERF-005 | UNCERTAIN | Runtime | No controlled Weblog request timing, p50/p95/p99, query-count baseline, or load-test result was available in this repository audit. Performance improvements must not be claimed until measured. |

### 4.5 Medium — SEO, upload validation, and maintenance

| ID | Evidence | Location | Finding and impact |
|---|---|---|---|
| WBL-SEO-001 | VERIFIED | `services/seo.py` | Meta description generation uses `strip_tags()` on Markdown source instead of extracting readable text from the same parsed Markdown representation. Formatting markers and TeX commands can remain in descriptions. |
| WBL-UPLOAD-001 | VERIFIED | `views/api.py`, `services/image_upload.py` | The regular image upload view relies on the request's declared `content_type` beginning with `image/`; it does not explicitly verify the actual image content before storing it. The DRF serializer path uses `ImageField`, so the two upload routes do not have the same validation contract. |
| WBL-TEMPLATE-001 | UNCERTAIN | `templates/dashboard/**`, `templates/weblog/dashboard/**` | Two dashboard template directory layouts exist. Active class-based views reference `weblog/dashboard/...`; the older top-level `dashboard/...` templates may be unused. Confirm references before deleting or consolidating anything. |

## 5. Test and CI baseline

### Existing test inventory

There are 17 test modules:

- `test_admin.py`
- `test_api.py`
- `test_forms.py`
- `test_markdown_renderer.py`
- `test_models.py`
- `test_models_extended.py`
- `test_permissions.py`
- `test_permissions_extended.py`
- `test_selectors.py`
- `test_serializers.py`
- `test_services.py`
- `test_services_utils.py`
- `test_tasks.py`
- `test_templatetags.py`
- `test_utils.py`
- `test_views.py`
- `test_views_extended.py`

### Observed latest CI state

For base commit `4f108f85826c304f5d4696e45d5a156a734f0c22`:

| Workflow/job | Result | Observed reason |
|---|---|---|
| CodeQL | Passed | GitHub Actions reported success. |
| Frontend build | Passed | `npm ci` and CSS build completed. |
| Version validation | Passed | The file passes SemVer syntax validation. |
| Django system checks | Failed | `whitenoise.storage.CompressedManifestStaticFilesStorage` cannot be imported because `whitenoise` is not installed by `requirements/development.txt`. |
| Pytest suite | Skipped | The CI step is skipped after Django system checks fail. No current pytest pass/fail count is available. |
| Docker build | Failed | `Dockerfile` copies only `requirements/production.txt` before installing it; that file includes `-r base.txt`, but `/app/requirements/base.txt` has not yet been copied. |

The CI failures are project-level configuration issues. They must be reported separately and must not be fixed by changing `requirements`, Dockerfile, or workflow files inside a Weblog-only phase.

### Static test/code contract mismatches to resolve

These are source-level contradictions and are expected to fail if the relevant test paths execute; they have not been run locally in this audit:

1. `tests/test_models.py` expects `str(comment) == comment.body`, while `Comment.__str__()` currently returns the author and article label.
2. `tests/test_api.py` reverses `weblog-api:article-list`, but the current root Weblog URLconf includes `weblog.urls.api` in the `weblog` namespace, and the project-wide `configuration.api_urls` does not mount a `weblog-api` namespace.
3. `tests/test_api.py` expects create/update/delete operations for articles, while `ArticleViewSet` inherits from `ReadOnlyModelViewSet`.

Before resolving these mismatches, decide the intended API contract rather than changing implementation to satisfy stale tests blindly.

## 6. Version and repository state

- Latest inspected commit title: `Version: 0.8.9: Fix`.
- Root `VERSION` file content: `0.4.1`.
- `configuration.version.get_version()` reads the root `VERSION` file, so runtime-reported version and the latest commit title are inconsistent.
- At the time of inspection, `main` was the only branch and was not protected.
- Attempting to create `feat/weblog-hardening` through the connected GitHub integration was rejected with HTTP 403 (`Resource not accessible by integration`). No remote branch or source file was created or modified by this audit.

The proposed development branch remains `feat/weblog-hardening`. It should be created by a repository collaborator with branch-write permission before Phase 1 code changes.

## 7. Project-level actions outside Weblog scope

These are not Weblog fixes and must be handled separately:

| ID | File | Required action |
|---|---|---|
| EXT-001 | `requirements/development.txt` or `requirements/base.txt` | Ensure the development/test environment installs WhiteNoise, or configure a test-safe staticfiles backend without changing production behavior. |
| EXT-002 | `Dockerfile` | Copy the base requirements file before installing `production.txt`, or copy the whole requirements directory before the install step. |
| EXT-003 | `VERSION` | Establish one authoritative version and align it with the release/commit process. |
| EXT-004 | Accounts account dashboard | Populate `weblog_count` only through a separately approved Accounts/context integration change; do not modify Accounts from Weblog work. |

## 8. Phase 0 acceptance checklist

| Item | Status |
|---|---|
| Repository head and branch state recorded | Complete |
| Weblog file inventory recorded | Complete |
| Current architecture and request flow mapped | Complete |
| Cross-app dependencies identified | Complete |
| Security and data-integrity findings classified | Complete |
| Markdown/LaTeX baseline documented | Complete |
| Test inventory and current CI blockers documented | Complete |
| Runtime tests and local query/performance baseline | Blocked / not executed |
| New feature branch created remotely | Blocked by GitHub integration permissions |
| No out-of-scope application/configuration files changed | Complete |

## 9. Recommended Phase 1 entry order

1. Add Weblog-local regression tests for article ownership, private visibility, soft-deleted articles, comment object permissions, and comment moderation parity across web/API paths.
2. Fix dashboard queryset ownership and status-specific counters.
3. Introduce a consistent Weblog-local visibility/query policy and apply it to detail, homepage selectors, related content, search, feeds, sitemap, and API.
4. Correct the Article manager's soft-delete behavior without changing `accounts`.
5. Enforce object-level permissions for comment update/delete and route API creation through the same moderation service/policy.
6. Run targeted Weblog tests once the project-level CI environment can execute Django checks and pytest.

### Phase 0 conclusion

The Weblog application has a useful modular foundation and an existing Markdown/LaTeX implementation worth improving rather than replacing blindly. The highest-risk baseline problems are broken ownership/visibility boundaries, comment API object authorization, and Article soft-delete filtering. Phase 1 should address those before performance refactoring or renderer expansion. The current CI environment prevents a truthful passing-test baseline, so test execution remains an explicit gate rather than an assumed success.
