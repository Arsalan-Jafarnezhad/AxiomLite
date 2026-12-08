"""Tests for the public authentication URL contract."""

from django.test import SimpleTestCase
from django.urls import reverse


class AuthenticationURLTests(SimpleTestCase):
    """Ensure account and allauth routes use the canonical URL slugs."""

    def test_allauth_route_names_use_canonical_paths(self) -> None:
        self.assertEqual(reverse("account_login"), "/accounts/sign-in/")
        self.assertEqual(reverse("account_signup"), "/accounts/sign-up/")
        self.assertEqual(reverse("account_logout"), "/accounts/sign-out/")

    def test_custom_account_route_names_remain_available(self) -> None:
        self.assertEqual(reverse("accounts:sign-in"), "/accounts/sign-in/")
        self.assertEqual(reverse("accounts:sign-up"), "/accounts/sign-up/")
        self.assertEqual(reverse("accounts:sign-out"), "/accounts/sign-out/")

    def test_social_account_route_names_use_custom_paths(self) -> None:
        self.assertEqual(
            reverse("socialaccount_login_cancelled"),
            "/accounts/sign-in/cancelled/",
        )
        self.assertEqual(
            reverse("socialaccount_login_error"),
            "/accounts/sign-in/error/",
        )
        self.assertEqual(
            reverse("socialaccount_signup"),
            "/accounts/sign-up/social/",
        )
        self.assertEqual(
            reverse("socialaccount_connections"),
            "/accounts/sign-in/connections/",
        )

    def test_legacy_allauth_login_and_logout_redirect(self) -> None:
        login_response = self.client.get("/accounts/login/?next=/catalog/")
        logout_response = self.client.get("/accounts/logout/?next=/catalog/")

        self.assertRedirects(
            login_response,
            "/accounts/sign-in/?next=/catalog/",
            fetch_redirect_response=False,
        )
        self.assertRedirects(
            logout_response,
            "/accounts/sign-out/?next=/catalog/",
            fetch_redirect_response=False,
        )

    def test_legacy_authentication_slugs_return_404(self) -> None:
        paths = (
            "/signin/",
            "/signout/",
            "/signup/",
            "/accounts/signin/",
            "/accounts/signout/",
            "/accounts/signup/",
            "/accounts/signup/passkey/",
        )

        for path in paths:
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 404)
