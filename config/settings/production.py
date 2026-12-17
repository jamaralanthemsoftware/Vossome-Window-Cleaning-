import os

from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F403
from config.csp import CONTENT_SECURITY_POLICY

DEBUG = False
ENABLE_RECAPTCHA = env_bool(  # noqa: F405
    "ENABLE_RECAPTCHA",
    bool(RECAPTCHA_SECRET_KEY),  # noqa: F405
)
REQUIRE_EMAIL_DELIVERY = env_bool("REQUIRE_EMAIL_DELIVERY", False)  # noqa: F405
TRUST_PROXY_CLIENT_IP_HEADER = env_bool(  # noqa: F405
    "TRUST_PROXY_CLIENT_IP_HEADER",
    True,
)

if SECRET_KEY in {"", "development-only-key"}:  # noqa: F405
    raise ImproperlyConfigured("Production requires a strong SECRET_KEY.")

if os.getenv("REQUIRE_POSTGRES", "true").lower() in {"1", "true", "yes", "on"}:
    if not os.getenv("DATABASE_URL"):
        raise ImproperlyConfigured("Production requires DATABASE_URL for PostgreSQL.")

if ALLOWED_HOSTS == ["*"] or not ALLOWED_HOSTS:  # noqa: F405
    raise ImproperlyConfigured("Set explicit production ALLOWED_HOSTS.")

for _host in ("vossomewindowcleaning.com", "www.vossomewindowcleaning.com"):
    if _host not in ALLOWED_HOSTS:  # noqa: F405
        ALLOWED_HOSTS.append(_host)  # noqa: F405

for _origin in ("https://vossomewindowcleaning.com", "https://www.vossomewindowcleaning.com"):
    if _origin not in CSRF_TRUSTED_ORIGINS:  # noqa: F405
        CSRF_TRUSTED_ORIGINS.append(_origin)  # noqa: F405

if ADMIN_LOCAL_LOGIN_URL == "emergency-admin-login/":  # noqa: F405
    raise ImproperlyConfigured("Set a unique ADMIN_LOCAL_LOGIN_URL for production.")

if ENABLE_GOOGLE_ADMIN_SSO:  # noqa: F405
    if not os.getenv("GOOGLE_OAUTH_CLIENT_ID") or not os.getenv("GOOGLE_OAUTH_CLIENT_SECRET"):
        raise ImproperlyConfigured(
            "Google admin SSO requires GOOGLE_OAUTH_CLIENT_ID and GOOGLE_OAUTH_CLIENT_SECRET."
        )
    if not ADMIN_GOOGLE_ALLOWED_EMAILS:  # noqa: F405
        raise ImproperlyConfigured(
            "Google admin SSO requires at least one ADMIN_GOOGLE_ALLOWED_EMAILS value."
        )

if ENABLE_GOOGLE_SERVICES_INTEGRATION:  # noqa: F405
    if not SITE_URL.startswith("https://"):  # noqa: F405
        raise ImproperlyConfigured("Google services integration requires an HTTPS SITE_URL.")
    required = (
        GOOGLE_INTEGRATIONS_CLIENT_ID, GOOGLE_INTEGRATIONS_CLIENT_SECRET,
        GOOGLE_INTEGRATION_ENCRYPTION_KEY,
    )
    if any(not value for value in required):
        raise ImproperlyConfigured(
            "Google services integration requires its client ID, client secret, and Fernet key."
        )
    if not GOOGLE_INTEGRATION_ALLOWED_EMAILS:  # noqa: F405
        raise ImproperlyConfigured(
            "Google services integration requires GOOGLE_INTEGRATION_ALLOWED_EMAILS."
        )

if REQUIRE_EMAIL_DELIVERY and LEAD_NOTIFICATION_EMAIL and not POSTMARK_SERVER_TOKEN:  # noqa: F405
    raise ImproperlyConfigured(
        "Lead email notifications require POSTMARK_SERVER_TOKEN."
    )

if ENABLE_RECAPTCHA:  # noqa: F405
    if not RECAPTCHA_SECRET_KEY:  # noqa: F405
        raise ImproperlyConfigured(
            "reCAPTCHA requires RECAPTCHA_SECRET_KEY."
        )

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = int(os.getenv("SECURE_HSTS_SECONDS", "3600"))
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = False
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"

# Keep executable third-party access path-scoped so unrelated resources on the
# same providers are not implicitly trusted. The imported policy is enforced
# by ContentSecurityPolicyMiddleware on every production response.
