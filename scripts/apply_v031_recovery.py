"""Apply the AxiomLite 0.3.1 recovery changes to the current checkout.

Run from the repository root after applying the accompanying recovery patch:
    python scripts/apply_v031_recovery.py

The script plans and validates all edits before writing any file. It is
idempotent: running it again should leave already-updated files unchanged.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path.cwd()


def require_file(relative_path: str) -> Path:
    path = ROOT / relative_path
    if not path.is_file():
        raise RuntimeError(f"Required file is missing: {relative_path}")
    return path


def add_admin_guards_and_fix_static_html(text: str) -> str:
    # Django 6.0+ requires format_html() to receive interpolation arguments.
    # These are fixed, source-controlled labels, so use constant placeholders.
    pattern = re.compile(
        r"return\s+format_html\(\s*(['\"])(<span style=\"color:)(#[0-9a-fA-F]+)(;\">)([^<]+)(</span>)\1\s*\)"
    )

    def replace_static_badge(match: re.Match[str]) -> str:
        color = match.group(3)
        label = match.group(5)
        return (
            "return format_html(\n"
            '                \'<span style="color:{};">{}</span>\',\n'
            f'                "{color}",\n'
            f"                _({label!r}),\n"
            "            )"
        )

    text = pattern.sub(replace_static_badge, text)

    validity_pattern = re.compile(
        r"(?P<header>@admin\.display\(description=_\(\"Validity\"\)\)\s+"
        r"def validity_display\(self, obj\):[ \t]*\r?\n)"
    )
    validity_start = text.find("def validity_display(self, obj):")
    validity_end = text.find("\n    #", validity_start) if validity_start >= 0 else -1
    validity_body = text[validity_start:validity_end if validity_end >= 0 else len(text)]
    if validity_pattern.search(text) and "if not obj.pk:" not in validity_body:
        text = validity_pattern.sub(
            lambda match: match.group("header")
            + '        if not obj.pk:\n'
            + '            return format_html(\n'
            + '                \'<span style="color:{};">{}</span>\',\n'
            + '                "#64748b",\n'
            + '                _("Save to evaluate"),\n'
            + '            )\n\n',
            text,
            count=1,
        )

    total_pattern = re.compile(
        r"(?P<header>def total_discount_given_display\(self, obj\):\r?\n(?:[ \t]*\r?\n)*)"
        r"(?P<indent>[ \t]+)return obj\.total_discount_given"
    )
    text = total_pattern.sub(
        lambda match: match.group("header")
        + match.group("indent")
        + 'return "—" if not obj.pk else obj.total_discount_given',
        text,
        count=1,
    )

    return text


def update_discount_admin(text: str) -> str:
    updated = add_admin_guards_and_fix_static_html(text)
    if "def validity_display(self, obj):" not in updated:
        raise RuntimeError("Could not locate OffCodeAdmin.validity_display().")
    if "def status_badge(self, obj):" not in updated:
        raise RuntimeError("Could not locate OffCodeAdmin.status_badge().")
    if "format_html('<span style=\"color:#22c55e;\">Valid</span>')" in updated:
        raise RuntimeError("A static format_html() call remains in discount.py.")
    return updated


def update_product_admin(text: str) -> str:
    updated = add_admin_guards_and_fix_static_html(text)
    if "def available_column(self, obj):" not in updated:
        raise RuntimeError("Could not locate ProductAdmin.available_column().")
    if re.search(r"return\s+format_html\(\s*(['\"])[^\n]*<span[^\n]*\1\s*\)", updated):
        raise RuntimeError("A static format_html() call remains in product.py.")
    return updated


def update_urls(text: str) -> str:
    if 'name="storefront"' not in text or 'name="storefront-product-detail"' not in text:
        raise RuntimeError("Could not find the existing storefront URL names in catalog/urls.py.")

    # Imports are inserted adjacent to Django's URL imports, regardless of
    # nearby whitespace or import ordering.
    if "from django.contrib.admin.views.decorators import staff_member_required" not in text:
        text = re.sub(
            r"^(from django\.urls import path\s*)$",
            r"\1\nfrom django.contrib.admin.views.decorators import staff_member_required",
            text,
            count=1,
            flags=re.MULTILINE,
        )
    if "from django.views.generic.base import RedirectView" not in text:
        text = re.sub(
            r"^(from django\.urls import path\s*)$",
            r"\1\nfrom django.views.generic.base import RedirectView",
            text,
            count=1,
            flags=re.MULTILINE,
        )
    if "from django.contrib.admin.views.decorators import staff_member_required" not in text:
        raise RuntimeError("Could not safely add staff_member_required import.")
    if "from django.views.generic.base import RedirectView" not in text:
        raise RuntimeError("Could not safely add RedirectView import.")

    # Normalize the storefront view import.
    storefront_import = "from catalog.views.storefront import StorefrontIndexView, StorefrontProductDetailView"
    if re.search(r"^from catalog\.views\.storefront import .*Storefront", text, re.MULTILINE):
        text = re.sub(
            r"^from catalog\.views\.storefront import .*Storefront.*$",
            storefront_import,
            text,
            count=1,
            flags=re.MULTILINE,
        )
    else:
        text = text.replace("from catalog.views import views", "from catalog.views import views\n" + storefront_import, 1)

    # Convert current customer routes to the canonical /products/ URLs.
    text = re.sub(
        r'path\("store/",\s*StorefrontIndexView\.as_view\(\),\s*name="storefront"\)',
        'path("products/", StorefrontIndexView.as_view(), name="storefront")',
        text,
        count=1,
    )
    text = re.sub(
        r'path\("store/products/<slug:slug>/",\s*StorefrontProductDetailView\.as_view\(\),\s*name="storefront-product-detail"\)',
        'path("products/<slug:slug>/", StorefrontProductDetailView.as_view(), name="storefront-product-detail")',
        text,
        count=1,
    )

    management_routes = {
        "product-list": ("manage/products/", "ProductListView"),
        "product-create": ("manage/products/add/", "ProductCreateView"),
        "product-detail": ("manage/products/<slug:slug>/", "ProductDetailView"),
        "product-detail-panel": ("manage/products/<slug:slug>/panel/", "ProductDetailView"),
        "product-update": ("manage/products/<slug:slug>/edit/", "ProductUpdateView"),
        "product-delete": ("manage/products/<slug:slug>/delete/", "ProductDeleteView"),
    }
    for route_name, (new_path, view_name) in management_routes.items():
        route_regex = re.compile(
            r'path\(\s*"[^"]+"\s*,\s*'
            + r'(?:staff_member_required\()?views\.'
            + re.escape(view_name)
            + r'\.as_view\(\)\)?\s*,\s*name="'
            + re.escape(route_name)
            + r'"\s*\)',
            re.MULTILINE,
        )
        replacement = (
            f'path("{new_path}", '
            f'staff_member_required(views.{view_name}.as_view()), '
            f'name="{route_name}")'
        )
        text, count = route_regex.subn(replacement, text, count=1)
        if count != 1:
            # The route may already have been moved by a previous run.
            if f'path("{new_path}", staff_member_required(views.{view_name}.as_view()), name="{route_name}")' not in text:
                raise RuntimeError(f"Could not safely relocate catalog route {route_name!r}.")

    # Legacy addresses redirect to their corresponding new locations.
    legacy_lines = [
        '    path("products/add/", RedirectView.as_view(pattern_name="catalog:product-create", permanent=True), name="product-create-legacy"),',
        '    path("products/<slug:slug>/panel/", RedirectView.as_view(pattern_name="catalog:product-detail-panel", permanent=True), name="product-detail-panel-legacy"),',
        '    path("products/<slug:slug>/edit/", RedirectView.as_view(pattern_name="catalog:product-update", permanent=True), name="product-update-legacy"),',
        '    path("products/<slug:slug>/delete/", RedirectView.as_view(pattern_name="catalog:product-delete", permanent=True), name="product-delete-legacy"),',
        '    path("store/", RedirectView.as_view(pattern_name="catalog:storefront", permanent=True, query_string=True), name="storefront-legacy"),',
        '    path("store/products/<slug:slug>/", RedirectView.as_view(pattern_name="catalog:storefront-product-detail", permanent=True), name="storefront-product-detail-legacy"),',
    ]
    for line in legacy_lines:
        route_name = re.search(r'name="([^"]+)"', line).group(1)
        if f'name="{route_name}"' not in text:
            # Place the aliases immediately after urlpatterns starts. Django
            # resolves routes in order, so the literal add route precedes slug.
            marker = "urlpatterns = ["
            if marker not in text:
                raise RuntimeError("Could not find urlpatterns in catalog/urls.py.")
            text = text.replace(marker, marker + "\n" + line, 1)

    # The old management list/detail routes must not be exposed anonymously.
    for route_name, (route_path, view_name) in management_routes.items():
        expected = f'path("{route_path}", staff_member_required(views.{view_name}.as_view()), name="{route_name}")'
        if expected not in text:
            raise RuntimeError(f"The staff-only route {route_name!r} was not created correctly.")

    if 'path("products/", StorefrontIndexView.as_view(), name="storefront")' not in text:
        raise RuntimeError("Could not establish /products/ as the storefront route.")
    return text


def update_readme(text: str) -> str:
    text = re.sub(
        r'<img src="https://img\.shields\.io/badge/Python-[^"]*" alt="[^"]*">',
        '<img src="https://img.shields.io/badge/Python-3.15.2-3776AB?logo=python&logoColor=white" alt="Python 3.15.2">',
        text,
        count=1,
    )
    text = re.sub(
        r'<img src="https://img\.shields\.io/badge/Django(?:%20)?-[^"]*" alt="[^"]*">',
        '<img src="https://img.shields.io/badge/Django-6.1.3%2B-092E20?logo=django&logoColor=white" alt="Django 6.1.3+">',
        text,
        count=1,
    )
    if "Version-0.3.1" not in text:
        anchor = re.search(
            r'<a href="https://github\.com/Arsalan-Jafarnezhad/AxiomLite">.*?</a>',
            text,
            flags=re.DOTALL,
        )
        if anchor:
            version_badge = '\n  <img src="https://img.shields.io/badge/Version-0.3.1-2563EB" alt="Version 0.3.1">'
            text = text[:anchor.end()] + version_badge + text[anchor.end():]

    products_section = re.compile(
        r"#### Products\s*\n.*?\n(?=#### Product Comments)",
        re.DOTALL,
    )
    replacement = '''#### Customer-facing product catalog

`/catalog/products/` is the public shopping page. Available product cards include an **Add to cart** action, and product details support quantity selection.

```text
/catalog/products/
/catalog/products/<slug>/
/catalog/cart/
/catalog/cart/add/<product_id>/
/catalog/checkout/
```

The previous `/catalog/store/` and `/catalog/store/products/<slug>/` addresses redirect to the canonical product URLs.

#### Staff product management

Product creation, editing, deletion, and catalog administration live under staff-protected routes:

```text
/catalog/manage/products/
/catalog/manage/products/add/
/catalog/manage/products/<slug>/
/catalog/manage/products/<slug>/panel/
/catalog/manage/products/<slug>/edit/
/catalog/manage/products/<slug>/delete/
```

'''
    if products_section.search(text):
        text = products_section.sub(replacement, text, count=1)
    elif "#### Customer-facing product catalog" not in text:
        text += "\n\n## Catalog storefront (0.3.1)\n\n" + replacement

    install_heading = "## 2. Create a virtual environment"
    note = (
        "\n\nThe current development target is **Python 3.15.2** with "
        "**Django 6.1.3 or newer in the 6.1 series**. Django 6.0.x does not "
        "officially support Python 3.15.\n"
    )
    if install_heading in text and "Django 6.1.3 or newer" not in text:
        text = text.replace(install_heading, install_heading + note, 1)

    old_version_sentence = (
        "The current development version is recorded in the root [`VERSION`](VERSION) file. "
        "Release tags use the `v` prefix (for example `v0.1.0`). See [CHANGELOG.md](CHANGELOG.md) "
        "for release history and [docs/development/releasing.md](docs/development/releasing.md) "
        "for the release workflow."
    )
    new_version_sentence = (
        "The current release is **0.3.1**, recorded in the root [`VERSION`](VERSION) file. "
        "Release tags use the `v` prefix (for example `v0.3.1`). See [CHANGELOG.md](CHANGELOG.md) "
        "and [docs/development/releasing.md](docs/development/releasing.md) for release history "
        "and the release workflow."
    )
    text = text.replace(old_version_sentence, new_version_sentence)
    if "The current release is **0.3.1**" not in text:
        text += "\n\nCurrent release: **0.3.1** (Python 3.15.2; Django 6.1.3+).\n"
    return text


def update_changelog(text: str) -> str:
    if "## [0.3.1]" in text:
        return text
    release = '''## [0.3.1] - 2026-12-01

### Added
- Make `/catalog/products/` the canonical customer-facing product catalog with add-to-cart actions.
- Move product CRUD routes under staff-protected `/catalog/manage/products/` URLs.
- Redirect legacy `/catalog/store/` and former product-management routes to their replacement URLs.
- Add regression tests for storefront routing, cart submissions, and catalog admin rendering.

### Changed
- Update Python documentation, CI, release workflow, and Docker images for Python 3.15.2.
- Require Django 6.1.3 or newer in the 6.1 series for official Python 3.15 support.

### Fixed
- Pass interpolation arguments to static `format_html()` calls in product and discount admin displays.
- Make OffCode readonly admin values safe while creating a new discount code.

---

'''
    marker = "## [Unreleased]"
    if marker in text:
        text = text.replace(marker, release + marker, 1)
    else:
        insertion = text.find("\n## ")
        if insertion == -1:
            text = text.rstrip() + "\n\n" + release
        else:
            text = text[:insertion + 1] + release + text[insertion + 1:]
    return text


def update_python_versions(text: str) -> str:
    return text.replace('python-version: "3.13"', 'python-version: "3.15.2"')


def update_dockerfile(text: str) -> str:
    return text.replace("FROM python:3.13-slim", "FROM python:3.15.2-slim")


def update_requirements(text: str) -> str:
    return re.sub(r"^Django\s*$", "Django>=6.1.3,<6.2", text, count=1, flags=re.MULTILINE)


def update_version(text: str) -> str:
    return "0.3.1\n"


def ensure_python_version(text: str) -> str:
    return "3.15.2\n"


def update_navigation(text: str) -> str:
    return text.replace("{% url 'catalog:index' %}", "{% url 'catalog:storefront' %}")


def make_admin_test() -> str:
    return '''"""Regression tests for catalog admin display methods."""

from django.contrib.admin.sites import AdminSite
from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from model_bakery import baker

from catalog.admin.discount import OffCodeAdmin
from catalog.admin.product import ProductAdmin
from catalog.models import OffCode, Product


class DiscountAdminDisplayTests(SimpleTestCase):
    def setUp(self):
        self.model_admin = OffCodeAdmin(OffCode, AdminSite())

    def test_unsaved_discount_validity_is_safe(self):
        result = self.model_admin.validity_display(OffCode())
        self.assertIn("Save to evaluate", str(result))

    def test_unsaved_discount_total_is_safe(self):
        self.assertEqual(self.model_admin.total_discount_given_display(OffCode()), "—")

    def test_status_badge_renders(self):
        result = self.model_admin.status_badge(OffCode(is_active=True))
        self.assertIn("Active", str(result))


class ProductAdminDisplayTests(SimpleTestCase):
    def setUp(self):
        self.model_admin = ProductAdmin(Product, AdminSite())

    def test_availability_badge_renders(self):
        product = Product(status=Product.Status.ENABLED, stock=1)
        result = self.model_admin.available_column(product)
        self.assertIn("Available", str(result))


class OffCodeAdminAddPageTests(TestCase):
    def test_add_page_renders_for_staff(self):
        admin_user = baker.make(
            get_user_model(), is_staff=True, is_superuser=True, is_active=True
        )
        self.client.force_login(admin_user)
        response = self.client.get(reverse("admin:catalog_offcode_add"))
        self.assertEqual(response.status_code, 200)
'''


def make_storefront_test() -> str:
    return '''"""Tests for the canonical customer storefront and staff catalog routes."""

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from djmoney.money import Money
from model_bakery import baker

from catalog.models import Product


class StorefrontRoutingTests(TestCase):
    def setUp(self):
        seller = baker.make(get_user_model())
        self.product = baker.make(
            Product,
            user=seller,
            name="Storefront test product",
            description="A product available for cart tests.",
            price=Money("125000", "IRR"),
            status=Product.Status.ENABLED,
            stock=5,
        )

    def test_products_is_the_customer_storefront(self):
        response = self.client.get(reverse("catalog:storefront"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "catalog/storefront/index.html")
        self.assertContains(response, "Storefront test product")
        self.assertContains(response, "Add to cart")

    def test_product_detail_contains_cart_action(self):
        response = self.client.get(
            reverse("catalog:storefront-product-detail", kwargs={"slug": self.product.slug})
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Add to cart")

    def test_legacy_store_url_redirects(self):
        response = self.client.get("/catalog/store/?q=keyboard")
        self.assertEqual(response.status_code, 301)
        self.assertEqual(response["Location"], "/catalog/products/?q=keyboard")

    def test_add_to_cart_endpoint_accepts_listing_submission(self):
        response = self.client.post(
            reverse("catalog:cart-add", kwargs={"product_id": self.product.pk}),
            {"quantity": "1"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.session["cart"], {str(self.product.pk): 1})

    def test_product_management_requires_staff(self):
        response = self.client.get(reverse("catalog:product-list"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/admin/login/", response.url)

    def test_staff_can_open_product_management(self):
        staff_user = baker.make(get_user_model(), is_staff=True, is_active=True)
        self.client.force_login(staff_user)
        response = self.client.get(reverse("catalog:product-list"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "catalog/generic_list.html")
'''


def main() -> int:
    if not (ROOT / "configuration" / "manage.py").is_file() or not (ROOT / "VERSION").is_file():
        print("Run this script from the AxiomLite repository root.", file=sys.stderr)
        return 2

    planned: dict[Path, str] = {}
    transforms = {
        "configuration/catalog/admin/discount.py": update_discount_admin,
        "configuration/catalog/admin/product.py": update_product_admin,
        "configuration/catalog/urls.py": update_urls,
        "README.md": update_readme,
        "CHANGELOG.md": update_changelog,
        ".github/workflows/ci.yml": update_python_versions,
        ".github/workflows/release.yml": update_python_versions,
        "Dockerfile": update_dockerfile,
        "configuration/laya/Dockerfile": update_dockerfile,
        "docs/architecture/infrastructure.md": lambda value: value.replace(
            "python:3.13-slim", "python:3.15.2-slim"
        ),
        "requirements/base.txt": update_requirements,
        "VERSION": update_version,
        ".python-version": ensure_python_version,
        "configuration/catalog/models/catalog.py": lambda value: value.replace(
            'reverse("catalog:product-detail", kwargs={"slug": self.slug})',
            'reverse("catalog:storefront-product-detail", kwargs={"slug": self.slug})',
        ),
        "configuration/templates/includes/header.html": update_navigation,
        "configuration/templates/includes/sidebar.html": update_navigation,
    }

    for relative_path, transform in transforms.items():
        path = ROOT / relative_path
        if not path.is_file() and relative_path != ".python-version":
            raise RuntimeError(f"Required file is missing: {relative_path}")
        original = path.read_text(encoding="utf-8") if path.is_file() else ""
        updated = transform(original)
        if updated != original:
            planned[path] = updated

    # Add regression tests if they do not already exist.
    test_files = {
        "configuration/catalog/tests/test_admin_display.py": make_admin_test(),
        "configuration/catalog/tests/test_storefront_routing.py": make_storefront_test(),
    }
    for relative_path, content in test_files.items():
        path = ROOT / relative_path
        if path.exists():
            continue
        planned[path] = content

    # Confirm the crucial routing replacements before writing any file.
    url_content = planned.get(ROOT / "configuration/catalog/urls.py")
    if url_content is None:
        url_content = require_file("configuration/catalog/urls.py").read_text(encoding="utf-8")
    required_routes = (
        'path("products/", StorefrontIndexView.as_view(), name="storefront")',
        'name="product-list"',
        'name="storefront-legacy"',
        'staff_member_required(views.ProductListView.as_view())',
    )
    for marker in required_routes:
        if marker not in url_content:
            raise RuntimeError(f"Final URL configuration is missing required marker: {marker}")

    # All transformations succeeded. Write each staged file atomically.
    for path, content in planned.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(path.suffix + ".v031.tmp")
        temporary.write_text(content, encoding="utf-8", newline="")
        temporary.replace(path)

    print(f"Applied AxiomLite 0.3.1 recovery updates to {len(planned)} file(s).")
    print("Next: python configuration/manage.py check")
    print("Then run the catalog tests and review git diff before committing.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(f"Recovery stopped without writing changes: {error}", file=sys.stderr)
        raise SystemExit(1)
