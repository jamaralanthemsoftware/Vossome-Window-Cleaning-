from django import forms
from django.conf import settings
from django.contrib import admin, messages
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.html import format_html_join

from anthem_seo.emm import (
    decode_pairing_code,
    persist_blog_post_image,
    poll_once,
    register_connector,
)
from .models import (
    AnthemIntegration,
    BlogPost,
    BlogTopic,
    DownloadableAsset,
    EmmConnectorConfig,
    FAQ,
    GoogleIntegration,
    Lead,
    LeadPhoto,
    Page,
    RecaptchaIntegration,
    Service,
    SiteSettings,
)


@admin.register(GoogleIntegration)
class GoogleIntegrationAdmin(admin.ModelAdmin):
    list_display = ["connected_email", "analytics_property_id", "gsc_verified_at", "updated_at"]
    readonly_fields = [field.name for field in GoogleIntegration._meta.fields if field.name != "refresh_token_encrypted"]
    exclude = ["refresh_token_encrypted"]

    def has_add_permission(self, request):
        return False

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_module_permission(self, request):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return False

    def changelist_view(self, request, extra_context=None):
        return redirect("google-integration-dashboard")


@admin.register(AnthemIntegration)
class AnthemIntegrationAdmin(admin.ModelAdmin):
    list_display = ["webhook_url", "is_enabled", "updated_at"]
    fields = ["webhook_url", "is_enabled", "updated_at"]
    readonly_fields = ["updated_at"]

    def has_add_permission(self, request):
        return request.user.is_superuser and not AnthemIntegration.objects.exists()

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_module_permission(self, request):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return False


class EmmConnectorConfigAdminForm(forms.ModelForm):
    new_pairing_code = forms.CharField(
        required=False,
        label="Anthem CRM EVC1 connection code",
        widget=forms.Textarea(attrs={"rows": 3, "cols": 80}),
        help_text=(
            "Paste an EVC1.<base64> connection code from Anthem CRM to pair and "
            "persist the connector secret in PostgreSQL. Stored secrets are never displayed."
        ),
    )

    class Meta:
        model = EmmConnectorConfig
        fields = ["site_id", "endpoint", "home_url"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["site_id"].required = False

    def clean(self):
        cleaned = super().clean()
        raw_code = (cleaned.get("new_pairing_code") or "").strip()
        if raw_code:
            try:
                decoded = decode_pairing_code(raw_code)
            except Exception as exc:
                raise forms.ValidationError({"new_pairing_code": str(exc)}) from exc
            cleaned["site_id"] = decoded["site_id"] or cleaned.get("site_id")
            cleaned["endpoint"] = decoded["endpoint"] or cleaned.get("endpoint")
            cleaned["home_url"] = decoded["home_url"] or cleaned.get("home_url")
            cleaned["_decoded_pairing"] = decoded
        if not (cleaned.get("site_id") or "").strip():
            raise forms.ValidationError(
                {"site_id": "Provide a site_id or paste an EVC1 connection code."}
            )
        return cleaned


@admin.register(EmmConnectorConfig)
class EmmConnectorConfigAdmin(admin.ModelAdmin):
    form = EmmConnectorConfigAdminForm
    list_display = [
        "site_id",
        "home_url",
        "secret_configured",
        "revision",
        "updated_at",
    ]
    fields = [
        "new_pairing_code",
        "site_id",
        "endpoint",
        "home_url",
        "secret_configured",
        "revision",
        "updated_at",
    ]
    readonly_fields = ["secret_configured", "revision", "updated_at"]

    @admin.display(boolean=True, description="Client secret stored")
    def secret_configured(self, obj=None):
        return bool(
            (obj and obj.client_secret)
            or settings.EMM_CLIENT_SECRET
        )

    def save_model(self, request, obj, form, change):
        raw_code = (form.cleaned_data.get("new_pairing_code") or "").strip()
        decoded = form.cleaned_data.get("_decoded_pairing") or {}
        if raw_code:
            obj.pairing_code = raw_code
        super().save_model(request, obj, form, change)
        if raw_code and decoded.get("token"):
            try:
                reg = register_connector(
                    site_id=obj.site_id,
                    poll_endpoint=obj.endpoint,
                    pairing_token=decoded["token"],
                    home_url=obj.home_url or settings.SITE_URL,
                    pairing_code=raw_code,
                )
                secret = str(reg.get("client_secret") or decoded["token"])
                poll_res = poll_once(
                    site_id=obj.site_id,
                    endpoint=obj.endpoint,
                    secret=secret,
                    site_url=obj.home_url or settings.SITE_URL,
                )
                if int(poll_res.get("commands_processed") or 0) > 0:
                    poll_once(
                        site_id=obj.site_id,
                        endpoint=obj.endpoint,
                        secret=secret,
                        site_url=obj.home_url or settings.SITE_URL,
                    )
                messages.success(
                    request,
                    f"Paired and polled Anthem CRM for {obj.site_id}.",
                )
            except Exception as exc:  # noqa: BLE001
                messages.warning(
                    request,
                    f"Saved pairing code for {obj.site_id}, but live registration/poll failed: {exc}",
                )

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_module_permission(self, request):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser


@admin.register(RecaptchaIntegration)
class RecaptchaIntegrationAdmin(admin.ModelAdmin):
    list_display = [
        "site_key",
        "minimum_score",
        "is_enabled",
        "secret_configured",
        "updated_at",
    ]
    fields = [
        "site_key",
        "minimum_score",
        "allowed_hostnames",
        "is_enabled",
        "secret_configured",
        "updated_at",
    ]
    readonly_fields = ["secret_configured", "updated_at"]

    @admin.display(boolean=True, description="Encrypted secret configured")
    def secret_configured(self, obj=None):
        return bool(settings.RECAPTCHA_SECRET_KEY)

    def has_add_permission(self, request):
        return (
            request.user.is_superuser
            and not RecaptchaIntegration.objects.exists()
        )

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_module_permission(self, request):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(SiteSettings)
class SiteSettingsAdmin(admin.ModelAdmin):
    fieldsets = [
        ("Identity", {"fields": ["site_name", "tagline"]}),
        ("Contact", {"fields": ["contact_email", "contact_phone", "address"]}),
        (
            "Search and analytics",
            {
                "fields": [
                    "default_meta_description",
                    "default_open_graph_title",
                    "default_open_graph_description",
                    "default_open_graph_image",
                    "analytics_measurement_id",
                    "search_console_verification_token",
                ]
            },
        ),
        ("Legal", {"fields": ["footer_disclaimer"]}),
    ]

    def has_add_permission(self, request):
        return not SiteSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Page)
class PageAdmin(admin.ModelAdmin):
    list_display = ["title", "slug", "is_published", "show_in_navigation", "updated_at"]
    list_filter = ["is_published", "show_in_navigation"]
    search_fields = ["title", "summary", "body"]
    prepopulated_fields = {"slug": ("title",)}
    readonly_fields = ["word_count"]
    fieldsets = [
        ("Content", {"fields": ["title", "slug", "summary", "body", "word_count"]}),
        (
            "Search and social sharing",
            {
                "fields": [
                    "meta_title",
                    "meta_description",
                    "open_graph_title",
                    "open_graph_description",
                    "open_graph_image",
                ]
            },
        ),
        (
            "Publishing",
            {"fields": ["is_published", "published_at", "show_in_navigation", "navigation_order"]},
        ),
    ]


class ServiceAdminForm(forms.ModelForm):
    class Meta:
        model = Service
        fields = "__all__"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.slug == "window-cleaning":
            self.fields["body"].help_text = (
                'Window Cleaning sections: edit the words inside each heading, but keep its '
                'marker, e.g. <h2 data-window-chapter="intro">New heading</h2>. '
                'To reorder, move the whole heading and its content up to the next heading. '
                'Keep the entire <section class="window-pricing">...</section> together for '
                'pricing. New headings without a marker use neutral styling; available markers '
                'are intro, adventure, transparent, way, and ready. Copy and prices remain editable.'
            )


@admin.register(Service)
class ServiceAdmin(admin.ModelAdmin):
    form = ServiceAdminForm
    list_display = ["title", "slug", "is_published", "display_order", "updated_at"]
    list_filter = ["is_published"]
    search_fields = ["title", "summary", "body"]
    prepopulated_fields = {"slug": ("title",)}
    readonly_fields = ["word_count"]
    fieldsets = [
        ("Content", {"fields": ["title", "slug", "summary", "body", "word_count"]}),
        (
            "Search and social sharing",
            {
                "fields": [
                    "meta_title",
                    "meta_description",
                    "open_graph_title",
                    "open_graph_description",
                    "open_graph_image",
                ]
            },
        ),
        (
            "Call to action",
            {"fields": ["call_to_action_label", "call_to_action_url"]},
        ),
        (
            "Publishing",
            {"fields": ["is_published", "published_at", "display_order"]},
        ),
    ]


@admin.register(BlogTopic)
class BlogTopicAdmin(admin.ModelAdmin):
    list_display = ["name", "slug", "updated_at"]
    search_fields = ["name", "slug"]
    prepopulated_fields = {"slug": ("name",)}


@admin.register(BlogPost)
class BlogPostAdmin(admin.ModelAdmin):
    list_display = ["title", "slug", "primary_keyword", "word_count", "is_published", "published_at", "updated_at"]
    list_filter = ["is_published", "topics", "published_at"]
    search_fields = ["title", "summary", "body", "primary_keyword", "secondary_keywords", "source_guid"]
    prepopulated_fields = {"slug": ("title",)}
    filter_horizontal = ["topics"]
    readonly_fields = ["word_count"]
    fieldsets = [
        ("Content", {"fields": ["title", "slug", "summary", "body", "word_count", "topics", "featured_image"]}),
        (
            "Search and social sharing",
            {
                "fields": [
                    "primary_keyword",
                    "secondary_keywords",
                    "meta_title",
                    "meta_description",
                    "canonical_url",
                    "open_graph_title",
                    "open_graph_description",
                    "open_graph_image",
                ]
            },
        ),
        (
            "Publishing & Connector Source",
            {
                "fields": [
                    "is_published",
                    "published_at",
                    "author_name",
                    "source_guid",
                    "source_url",
                    "original_published_at",
                    "original_modified_at",
                ]
            },
        ),
    ]

    def save_model(self, request, obj, form, change):
        uploaded = form.cleaned_data.get("featured_image")
        raw_bytes = None
        upload_name = ""
        if uploaded and hasattr(uploaded, "read") and "featured_image" in form.changed_data:
            uploaded.seek(0)
            raw_bytes = uploaded.read()
            uploaded.seek(0)
            upload_name = getattr(uploaded, "name", "") or f"{obj.slug}-featured.png"
        super().save_model(request, obj, form, change)
        if raw_bytes:
            persist_blog_post_image(
                obj,
                raw_bytes,
                upload_name,
                save_file_field=False,
            )


@admin.register(FAQ)
class FAQAdmin(admin.ModelAdmin):
    list_display = ["question", "is_published", "display_order", "updated_at"]
    list_filter = ["is_published"]
    list_editable = ["is_published", "display_order"]
    search_fields = ["question", "answer"]


class LeadPhotoInline(admin.TabularInline):
    model = LeadPhoto
    extra = 0
    fields = ["private_download"]
    readonly_fields = ["private_download"]
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False

    @admin.display(description="Private project photo")
    def private_download(self, obj):
        return format_html_join("", '<a href="{}">Download photo (authorized staff only)</a>', [(reverse("lead-photo", kwargs={"pk": obj.pk}),)])


@admin.register(Lead)
class LeadAdmin(admin.ModelAdmin):
    inlines = [LeadPhotoInline]

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        # Older saved leads predate address collection; keep their status editable.
        if obj and not obj.service_address and "service_address" in form.base_fields:
            form.base_fields["service_address"].required = False
        return form
    list_display = [
        "full_name",
        "services_requested",
        "preferred_reply_method",
        "deck_material",
        "anthem_delivery_status",
        "email",
        "email_notification_status",
        "status",
        "source",
        "created_at",
    ]
    list_filter = [
        "anthem_delivery_status",
        "service_interest",
        "status",
        "consent_to_contact",
        "created_at",
    ]
    search_fields = ["first_name", "last_name", "email", "phone", "message", "service_address"]
    readonly_fields = [
        "submission_token",
        "quote_details",
        "estimate_snapshot",
        "email_notification_status",
        "anthem_delivery_status",
        "anthem_attempted_at",
        "anthem_http_status",
        "anthem_error_summary",
        "anthem_record_identifier",
        "created_at",
        "updated_at",
    ]

    @admin.display(description="Name", ordering="last_name")
    def full_name(self, obj):
        return obj.full_name

    @admin.display(description="Services")
    def services_requested(self, obj):
        return ", ".join(obj.selected_service_labels) or "Not specified"


@admin.register(DownloadableAsset)
class DownloadableAssetAdmin(admin.ModelAdmin):
    list_display = ["title", "slug", "is_published", "updated_at"]
    list_filter = ["is_published"]
    prepopulated_fields = {"slug": ("title",)}
