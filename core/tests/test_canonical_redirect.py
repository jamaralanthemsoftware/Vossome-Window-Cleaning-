from django.test import TestCase, override_settings


class CanonicalDomainRedirectTests(TestCase):
    @override_settings(
        ALLOWED_HOSTS=[
            "localhost",
            "127.0.0.1",
            "vossomewindowcleaning.com",
            "www.vossomewindowcleaning.com",
        ]
    )
    def test_www_redirects_permanently_to_apex_preserving_path_and_query(self):
        response = self.client.get(
            "/services/window-cleaning/?utm_source=google&ref=1",
            HTTP_HOST="www.vossomewindowcleaning.com",
        )
        self.assertEqual(response.status_code, 301)
        self.assertEqual(
            response["Location"],
            "https://vossomewindowcleaning.com/services/window-cleaning/?utm_source=google&ref=1",
        )

    @override_settings(
        ALLOWED_HOSTS=[
            "localhost",
            "127.0.0.1",
            "vossomewindowcleaning.com",
            "www.vossomewindowcleaning.com",
        ]
    )
    def test_www_with_port_and_uppercase_redirects_to_apex(self):
        response = self.client.get(
            "/contact/",
            HTTP_HOST="WWW.VossomeWindowCleaning.com:443",
        )
        self.assertEqual(response.status_code, 301)
        self.assertEqual(
            response["Location"],
            "https://vossomewindowcleaning.com/contact/",
        )

    @override_settings(
        ALLOWED_HOSTS=[
            "localhost",
            "127.0.0.1",
            "vossomewindowcleaning.com",
            "www.vossomewindowcleaning.com",
        ]
    )
    def test_apex_domain_does_not_redirect(self):
        response = self.client.get(
            "/",
            HTTP_HOST="vossomewindowcleaning.com",
        )
        self.assertEqual(response.status_code, 200)

    def test_healthz_still_responds_200_even_with_www_host(self):
        response = self.client.get(
            "/healthz/",
            HTTP_HOST="www.vossomewindowcleaning.com",
        )
        self.assertEqual(response.status_code, 200)
