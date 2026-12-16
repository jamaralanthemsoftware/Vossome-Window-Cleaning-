from django.conf import settings
from django.http import HttpResponsePermanentRedirect, JsonResponse


class HealthCheckMiddleware:
    """Answer platform health probes before Django validates their internal host."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path == "/healthz/" and request.method in {"GET", "HEAD"}:
            return JsonResponse({"status": "ok"})
        return self.get_response(request)


class CanonicalDomainRedirectMiddleware:
    """Redirect www.vossomewindowcleaning.com to the canonical apex domain."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = getattr(request, "path", "/") or "/"
        if path.startswith(("/emm/", "/api/seo/")):
            return self.get_response(request)
        host = (
            (getattr(request, "META", {}) or {}).get("HTTP_HOST", "")
            .split(":", 1)[0]
            .strip()
            .lower()
        )
        if host == "www.vossomewindowcleaning.com":
            full_path = (
                request.get_full_path()
                if hasattr(request, "get_full_path")
                else path
            )
            response = HttpResponsePermanentRedirect(
                f"https://vossomewindowcleaning.com{full_path}"
            )
            if getattr(request, "method", "GET") not in {"GET", "HEAD"}:
                response.status_code = 308
            return response
        return self.get_response(request)


class ContentSecurityPolicyMiddleware:
    """Apply the configured enforce-mode browser content restrictions."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        policy = getattr(settings, "CONTENT_SECURITY_POLICY", "")
        if policy and "Content-Security-Policy" not in response:
            response["Content-Security-Policy"] = policy
        return response