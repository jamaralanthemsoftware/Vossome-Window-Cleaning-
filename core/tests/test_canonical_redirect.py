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

    @override_settings(
        ALLOWED_HOSTS=[
            "localhost",
            "127.0.0.1",
            "vossomewindowcleaning.com",
            "www.vossomewindowcleaning.com",
        ],
        EMM_PAIRING_CODE="",
        EMM_CLIENT_SECRET="",
        ANTHEM_SEO_DISCOVERY_TOKEN="",
    )
    def test_emm_and_seo_api_endpoints_are_not_301_redirected_on_www_host(self):
        wake_resp = self.client.get(
            "/emm/wake/",
            HTTP_HOST="www.vossomewindowcleaning.com",
        )
        self.assertEqual(wake_resp.status_code, 200)

        pub_resp = self.client.post(
            "/emm/api/v1/publish/",
            data=b"{}",
            content_type="application/json",
            HTTP_HOST="www.vossomewindowcleaning.com",
        )
        self.assertEqual(pub_resp.status_code, 401)

    @override_settings(
        ALLOWED_HOSTS=[
            "localhost",
            "127.0.0.1",
            "vossomewindowcleaning.com",
            "www.vossomewindowcleaning.com",
        ]
    )
    def test_non_get_on_www_uses_308_preserving_method(self):
        response = self.client.post(
            "/contact/",
            HTTP_HOST="www.vossomewindowcleaning.com",
        )
        self.assertEqual(response.status_code, 308)
        self.assertEqual(
            response["Location"],
            "https://vossomewindowcleaning.com/contact/",
        )
