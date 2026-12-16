from urllib.parse import urlencode

from django.conf import settings
from django.contrib import admin
from django.shortcuts import redirect
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters


@never_cache
def admin_sso_login(request):
    if not settings.ENABLE_GOOGLE_ADMIN_SSO:
        return admin.site.login(request)

    next_url = request.GET.get("next") or reverse("admin:index")
    query = urlencode({"process": "login", "next": next_url})
    return redirect(f"{reverse('google_login')}?{query}")


@sensitive_post_parameters()
@never_cache
def emergency_admin_login(request):
    """Local-password entry point reserved for the break-glass superuser."""
    admin_index = reverse("admin:index")
    extra_context = {
        "google_admin_sso_enabled": bool(settings.ENABLE_GOOGLE_ADMIN_SSO),
    }
    if "next" not in request.GET and "next" not in request.POST:
        extra_context["next"] = admin_index
    response = admin.site.login(request, extra_context=extra_context)
    if (
        request.method == "POST"
        and "next" not in request.GET
        and "next" not in request.POST
        and request.user.is_authenticated
        and request.user.is_staff
        and getattr(response, "status_code", None) in {301, 302}
    ):
        response["Location"] = admin_index
    return response


@never_cache
def legacy_admin_root_redirect(request):
    """Route /admin/ to the active admin index or /admin/jamarallogin/ when ADMIN_URL differs."""
    if request.user.is_authenticated and request.user.is_staff:
        return redirect(reverse("admin:index"))
    if settings.ENABLE_GOOGLE_ADMIN_SSO:
        return redirect("admin-sso-login")
    return redirect("jamaral-admin-login")
