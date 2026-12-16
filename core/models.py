import re

import uuid
from urllib.parse import urlsplit

from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models
from django.urls import reverse
from django.utils.html import strip_tags
from django.utils.text import Truncator


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class SiteSettings(TimeStampedModel):
    site_name = models.CharField(max_length=120, default="Client Website")
    tagline = models.CharField(max_length=180, blank=True)
    contact_email = models.EmailField(blank=True)
    contact_phone = models.CharField(max_length=40, blank=True)
    address = models.TextField(blank=True)
    default_meta_description = models.CharField(max_length=300, blank=True)
    default_open_graph_title = models.CharField(max_length=70, blank=True)
    default_open_graph_description = models.CharField(max_length=200, blank=True)
    default_open_graph_image = models.FileField(
        upload_to="open-graph/%Y/%m/",
        blank=True,
    )
    footer_disclaimer = models.TextField(blank=True)
    analytics_measurement_id = models.CharField(
        max_length=50, blank=True,
        validators=[RegexValidator(r"^$|^G-[A-Za-z0-9]+$", "Enter a valid GA4 measurement ID.")],
    )
    search_console_verification_token = models.CharField(
        max_length=255, blank=True,
        validators=[RegexValidator(r"^$|^[A-Za-z0-9_-]+$", "Enter a valid Google Search Console verification token.")],
    )

    @property
    def valid_analytics_measurement_id(self):
        return bool(self.analytics_measurement_id and re.fullmatch(r"G-[A-Za-z0-9]+", self.analytics_measurement_id))

    class Meta:
        verbose_name_plural = "site settings"

    def clean(self):
        if self.pk is None and SiteSettings.objects.exists():
            raise ValidationError("Only one SiteSettings record is allowed.")

    def __str__(self):
        return self.site_name


class GoogleIntegration(TimeStampedModel):
    singleton_key = models.CharField(max_length=20, unique=True, default="default", editable=False)
    google_subject = models.CharField(max_length=255, blank=True)
    connected_email = models.EmailField(blank=True)
    email_verified = models.BooleanField(default=False)
    refresh_token_encrypted = models.TextField(blank=True)
    analytics_account_id = models.CharField(max_length=120, blank=True)
    analytics_property_id = models.CharField(max_length=120, blank=True)
    analytics_data_stream_id = models.CharField(max_length=120, blank=True)
    analytics_measurement_id = models.CharField(
        max_length=50, blank=True,
        validators=[RegexValidator(r"^$|^G-[A-Za-z0-9]+$", "Enter a valid GA4 measurement ID.")],
    )
    gsc_verification_token = models.CharField(max_length=255, blank=True)
    gsc_verified_at = models.DateTimeField(null=True, blank=True)
    gsc_property_added_at = models.DateTimeField(null=True, blank=True)
    gsc_sitemap_submitted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Google integration"
        verbose_name_plural = "Google integration"

    def clean(self):
        if self.pk is None and GoogleIntegration.objects.exists():
            raise ValidationError("Only one GoogleIntegration record is allowed.")

    def __str__(self):
        return self.connected_email or "Google integration"


def validate_anthem_webhook_url(value):
    parsed = urlsplit(value)
    if (
        parsed.scheme != "https"
        or parsed.hostname != "live.anthemcrm.com"
        or parsed.port not in (None, 443)
        or parsed.path
        != "/api/v1/organization/396/gravity-forms-webhook/"
        or parsed.query
        or parsed.fragment
        or parsed.username
        or parsed.password
    ):
        raise ValidationError(
            "Enter the HTTPS Anthem webhook for organization 396."
        )


class AnthemIntegration(TimeStampedModel):
    singleton_key = models.CharField(
        max_length=20,
        unique=True,
        default="default",
        editable=False,
    )
    webhook_url = models.URLField(
        max_length=500,
        validators=[validate_anthem_webhook_url],
        help_text=(
            "The organization 396 Gravity Forms webhook on live.anthemcrm.com."
        ),
    )
    is_enabled = models.BooleanField(
        default=False,
        help_text=(
            "Enable only after deployment configuration is ready and a controlled "
            "test submission has been approved."
        ),
    )

    class Meta:
        verbose_name = "Anthem CRM integration"
        verbose_name_plural = "Anthem CRM integration"

    def clean(self):
        if self.pk is None and AnthemIntegration.objects.exists():
            raise ValidationError("Only one Anthem CRM integration is allowed.")

    def __str__(self):
        return "Anthem CRM integration"


class EmmConnectorConfig(TimeStampedModel):
    site_id = models.CharField(max_length=120, unique=True)
    endpoint = models.URLField(max_length=500, blank=True)
    home_url = models.URLField(max_length=500, blank=True)
    pairing_code = models.TextField(blank=True)
    client_secret = models.CharField(max_length=500, blank=True)
    revision = models.CharField(max_length=120, default="0", blank=True)
    last_result = models.JSONField(null=True, blank=True)

    class Meta:
        ordering = ["-updated_at"]
        verbose_name = "Anthem EMM connector"
        verbose_name_plural = "Anthem EMM connectors"

    def __str__(self):
        return f"EMM connector ({self.site_id})"


class RecaptchaIntegration(TimeStampedModel):
    singleton_key = models.CharField(
        max_length=20,
        unique=True,
        default="default",
        editable=False,
    )
    site_key = models.CharField(
        max_length=255,
        help_text="The public Google reCAPTCHA v3 site key. This is safe to expose.",
    )
    minimum_score = models.DecimalField(
        max_digits=3,
        decimal_places=2,
        default=0.5,
        help_text="Reject scores below this value. Google recommends starting at 0.5.",
    )
    allowed_hostnames = models.TextField(
        default="vossomewindowcleaning.com\nwww.vossomewindowcleaning.com",
        help_text="One hostname per line, without https:// or a path.",
    )
    is_enabled = models.BooleanField(
        default=False,
        help_text=(
            "Enable invisible reCAPTCHA on the public contact form. The encrypted "
            "secret key must also be configured in the deployment."
        ),
    )

    class Meta:
        verbose_name = "reCAPTCHA integration"
        verbose_name_plural = "reCAPTCHA integration"

    @property
    def normalized_hostnames(self):
        return {
            hostname.strip().lower()
            for hostname in self.allowed_hostnames.replace(",", "\n").splitlines()
            if hostname.strip()
        }

    def clean(self):
        if self.pk is None and RecaptchaIntegration.objects.exists():
            raise ValidationError("Only one reCAPTCHA integration is allowed.")
        if not 0 <= self.minimum_score <= 1:
            raise ValidationError(
                {"minimum_score": "Enter a score between 0 and 1."}
            )
        invalid_hostnames = [
            hostname
            for hostname in self.normalized_hostnames
            if (
                not re.fullmatch(
                    r"(?=.{1,253}\Z)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)*"
                    r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?",
                    hostname,
                )
                or ":" in hostname
            )
        ]
        if invalid_hostnames:
            raise ValidationError(
                {"allowed_hostnames": "Enter hostnames only, one per line."}
            )
        if self.is_enabled and (not self.site_key or not self.normalized_hostnames):
            raise ValidationError(
                "Enabled reCAPTCHA requires a site key and at least one hostname."
            )

    def __str__(self):
        return "Google reCAPTCHA v3"


class PublishableModel(TimeStampedModel):
    title = models.CharField(max_length=180)
    slug = models.SlugField(unique=True)
    summary = models.CharField(max_length=300, blank=True)
    body = models.TextField(blank=True)
    meta_title = models.CharField(max_length=70, blank=True)
    meta_description = models.CharField(max_length=160, blank=True)
    open_graph_title = models.CharField(max_length=70, blank=True)
    open_graph_description = models.CharField(max_length=200, blank=True)
    open_graph_image = models.FileField(
        upload_to="open-graph/%Y/%m/",
        blank=True,
    )
    is_published = models.BooleanField(default=False, db_index=True)
    published_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        abstract = True

    @property
    def seo_title(self):
        return self.meta_title or self.title

    @property
    def seo_description(self):
        return self.meta_description or self.summary

    @property
    def resolved_open_graph_title(self):
        return self.open_graph_title or self.seo_title

    @property
    def resolved_open_graph_description(self):
        return self.open_graph_description or self.seo_description

    @property
    def word_count(self):
        return len(strip_tags(self.body).split())

    def _populate_metadata_defaults(self):
        plain_body = " ".join(strip_tags(self.body).split())
        description_source = self.summary or plain_body
        if not self.meta_title:
            self.meta_title = Truncator(self.title).chars(70)
        if not self.meta_description and description_source:
            self.meta_description = Truncator(description_source).chars(160)
        if not self.open_graph_title:
            self.open_graph_title = self.meta_title
        if not self.open_graph_description and description_source:
            self.open_graph_description = Truncator(description_source).chars(200)

    def clean(self):
        super().clean()
        self._populate_metadata_defaults()
        if self.is_published and not 650 <= self.word_count <= 900:
            raise ValidationError(
                {
                    "body": (
                        "Published content pages should be approximately 750 words. "
                        f"This page currently has {self.word_count} words; use 650–900."
                    )
                }
            )

    def save(self, *args, **kwargs):
        self._populate_metadata_defaults()
        return super().save(*args, **kwargs)

    def __str__(self):
        return self.title


class Page(PublishableModel):
    show_in_navigation = models.BooleanField(default=False)
    navigation_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["navigation_order", "title"]

    def get_absolute_url(self):
        return reverse("page-detail", kwargs={"slug": self.slug})


class Service(PublishableModel):
    call_to_action_label = models.CharField(max_length=80, blank=True)
    call_to_action_url = models.URLField(blank=True)
    display_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["display_order", "title"]

    def clean(self):
        # The client-approved Window Cleaning copy is intentionally concise.
        if self.slug == "window-cleaning" and self.is_published:
            self._populate_metadata_defaults()
            return
        super().clean()

    def get_absolute_url(self):
        return reverse("service-detail", kwargs={"slug": self.slug})


class BlogTopic(TimeStampedModel):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=100, unique=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class BlogPost(PublishableModel):
    HERO_IMAGE_MAP = {
        "professional-window-cleaning-cost-guide": (
            "images/service-window-cleaning.webp",
            "Clean exterior windows on a well-kept residential home",
        ),
        "how-to-remove-hard-water-stains-from-windows": (
            "images/water.jpg",
            "Close-up of water droplets and mineral moisture on exterior window glass",
        ),
        "pressure-washing-vs-soft-washing": (
            "images/service-pressure-washing.jpg",
            "Professional technician soft washing residential house siding",
        ),
        "how-much-does-it-cost-to-pressure-wash-a-house": (
            "images/service-pressure-washing.webp",
            "Professional pressure washing on a residential driveway and home exterior",
        ),
        "what-happens-if-you-dont-clean-gutters": (
            "images/service-gutter-cleaning.webp",
            "Autumn oak leaves clogging a residential roof gutter",
        ),
        "gutter-cleaning-cost-per-foot": (
            "images/service-gutter-cleaning.jpg",
            "Professional technician on a ladder cleaning residential roof gutters",
        ),
        "how-to-clean-concrete-patio-without-pressure-washer": (
            "images/service-concrete-patio-cleaning.webp",
            "Residential backyard patio being cleaned in warm evening light",
        ),
        "can-pressure-washing-damage-concrete": (
            "images/service-concrete-patio-cleaning.jpg",
            "Technician operating a commercial rotary surface cleaner on a stained concrete patio",
        ),
        "spring-exterior-home-maintenance-checklist": (
            "images/windows-exterior.jpg",
            "Bright two-story residential home surrounded by lush spring foliage and clean windows",
        ),
        "fall-gutter-and-roof-maintenance-checklist": (
            "images/blog-fall-exterior.webp",
            "Two-story Midwest home surrounded by golden and crimson autumn trees with clean gutters and windows",
        ),
    }

    title = models.CharField(max_length=240)
    slug = models.SlugField(max_length=240, unique=True)
    summary = models.CharField(max_length=500, blank=True)
    meta_description = models.CharField(max_length=300, blank=True)
    canonical_url = models.URLField(max_length=1000, blank=True)
    source_url = models.URLField(max_length=1000, blank=True)
    source_guid = models.CharField(max_length=1000, blank=True)
    author_name = models.CharField(max_length=255, blank=True)
    original_published_at = models.DateTimeField(null=True, blank=True)
    original_modified_at = models.DateTimeField(null=True, blank=True)
    featured_image = models.FileField(upload_to="blog-posts/%Y/%m/", blank=True)
    featured_image_hash = models.CharField(max_length=64, blank=True, editable=False)
    primary_keyword = models.CharField(max_length=120, blank=True)
    secondary_keywords = models.CharField(max_length=300, blank=True)
    topics = models.ManyToManyField(
        BlogTopic,
        blank=True,
        related_name="blog_posts",
        help_text="Topics used to organize and recommend related articles.",
    )

    class Meta:
        ordering = ["-published_at", "-original_published_at", "-created_at", "title"]
        verbose_name = "blog post"
        verbose_name_plural = "blog posts"
        constraints = [
            models.UniqueConstraint(
                fields=["source_url"],
                condition=~models.Q(source_url=""),
                name="blogpost_unique_source_url",
            ),
            models.UniqueConstraint(
                fields=["source_guid"],
                condition=~models.Q(source_guid=""),
                name="blogpost_unique_source_guid",
            ),
        ]

    @property
    def reading_time_minutes(self):
        return max(1, round(self.word_count / 200))

    def _resolve_hero_image(self):
        if self.slug in self.HERO_IMAGE_MAP:
            return self.HERO_IMAGE_MAP[self.slug]
        haystack = f"{self.slug} {self.primary_keyword} {self.title}".lower()
        if "gutter" in haystack:
            return (
                "images/service-gutter-cleaning.jpg",
                "Professional gutter cleaning on a residential home",
            )
        if "patio" in haystack or "concrete" in haystack:
            return (
                "images/service-concrete-patio-cleaning.webp",
                "Residential concrete patio cleaning",
            )
        if "pressure" in haystack or "soft wash" in haystack:
            return (
                "images/service-pressure-washing.webp",
                "Professional exterior house and driveway washing",
            )
        if "hard water" in haystack:
            return (
                "images/water.jpg",
                "Water droplets on exterior window glass",
            )
        if "fall" in haystack or "autumn" in haystack:
            return (
                "images/blog-fall-exterior.webp",
                "Midwest residential home in autumn with clean gutters and windows",
            )
        return (
            "images/service-window-cleaning.webp",
            "Clean residential exterior windows in the St. Charles area",
        )

    @property
    def hero_image_static(self):
        return self._resolve_hero_image()[0]

    @property
    def hero_image_alt(self):
        return self._resolve_hero_image()[1]

    @property
    def resolved_featured_image_url(self):
        from django.conf import settings as dj_settings

        if getattr(dj_settings, "USE_SPACES", False) and self.featured_image:
            try:
                return self.featured_image.url
            except Exception:
                pass
        if self.featured_image_hash:
            base = reverse("blog-featured-image", kwargs={"slug": self.slug})
            return f"{base}?v={self.featured_image_hash[:12]}"
        if self.featured_image:
            try:
                return self.featured_image.url
            except Exception:
                return ""
        return ""

    @property
    def publication_date(self):
        return self.published_at or self.original_published_at or self.created_at

    def clean(self):
        super(PublishableModel, self).clean()
        self._populate_metadata_defaults()

    def save(self, *args, **kwargs):
        if self.original_published_at and not self.published_at:
            self.published_at = self.original_published_at
        elif self.published_at and not self.original_published_at:
            self.original_published_at = self.published_at
        return super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("blog-detail", kwargs={"slug": self.slug})


class BlogPostImage(TimeStampedModel):
    post = models.OneToOneField(
        BlogPost,
        on_delete=models.CASCADE,
        related_name="stored_image",
    )
    data = models.BinaryField()
    content_type = models.CharField(max_length=80, default="image/png")
    filename = models.CharField(max_length=255, blank=True)
    sha256 = models.CharField(max_length=64, blank=True)

    class Meta:
        verbose_name = "blog post image"
        verbose_name_plural = "blog post images"

    def __str__(self):
        return f"Featured image for {self.post.slug}"


class FAQ(TimeStampedModel):
    question = models.CharField(max_length=240)
    answer = models.TextField()
    is_published = models.BooleanField(default=False, db_index=True)
    display_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["display_order", "question"]
        verbose_name = "FAQ"
        verbose_name_plural = "FAQs"

    def __str__(self):
        return self.question


class Lead(TimeStampedModel):
    class AnthemDeliveryStatus(models.TextChoices):
        PENDING = "pending", "Pending"
        ATTEMPTING = "attempting", "Attempting"
        CONFIRMED = "confirmed", "Confirmed"
        NEEDS_REVIEW = "needs_review", "Needs review"
        CONFIGURATION_ERROR = "configuration_error", "Configuration error"

    class ServiceInterest(models.TextChoices):
        WINDOW_CLEANING = "window-cleaning", "Window Cleaning"
        PRESSURE_WASHING = "pressure-washing", "Pressure Washing"
        GUTTER_CLEANING = "gutter-cleaning", "Gutter Cleaning"
        CONCRETE_PATIO_CLEANING = "concrete-patio-cleaning", "Concrete Patio Cleaning"

    class ReplyMethod(models.TextChoices):
        TEXT = "text", "Text"
        EMAIL = "email", "Email"
        CALL = "call", "Call"

    class Status(models.TextChoices):
        NEW = "new", "New"
        CONTACTED = "contacted", "Contacted"
        CLOSED = "closed", "Closed"

    first_name = models.CharField(max_length=60)
    last_name = models.CharField(max_length=60)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=40, blank=True)
    service_address = models.TextField(max_length=1000, default="")
    quote_details = models.JSONField(default=dict, blank=True)
    estimate_snapshot = models.JSONField(default=dict, blank=True)
    email_notification_status = models.CharField(max_length=12, default="pending", choices=[("pending", "Pending"), ("sent", "Sent"), ("failed", "Failed"), ("disabled", "Disabled")])
    service_interest = models.CharField(
        max_length=40,
        choices=ServiceInterest.choices,
        blank=True,
    )
    selected_services = models.JSONField(default=list, blank=True)
    deck_material = models.CharField(
        max_length=12,
        blank=True,
        choices=[("composite", "Composite"), ("wood", "Wood"), ("other", "Other"), ("unsure", "Not sure")],
    )
    preferred_reply_method = models.CharField(
        max_length=10, choices=ReplyMethod.choices, blank=True
    )
    message = models.TextField(blank=True)
    source = models.CharField(max_length=120, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.NEW)
    consent_to_contact = models.BooleanField(default=False)
    submission_token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    anthem_delivery_status = models.CharField(
        max_length=32,
        choices=AnthemDeliveryStatus.choices,
        default=AnthemDeliveryStatus.PENDING,
    )
    anthem_attempted_at = models.DateTimeField(blank=True, null=True)
    anthem_http_status = models.PositiveSmallIntegerField(blank=True, null=True)
    anthem_error_summary = models.CharField(max_length=240, blank=True)
    anthem_record_identifier = models.CharField(max_length=120, blank=True)

    class Meta:
        ordering = ["-created_at"]

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}".strip()

    @property
    def selected_service_labels(self):
        labels = dict(self.ServiceInterest.choices)
        labels.update({"deck-cleaning": "Deck cleaning", "other": "Other"})
        services = self.selected_services or ([self.service_interest] if self.service_interest else [])
        return [labels[value] for value in services if value in labels]

    def __str__(self):
        return f"{self.full_name} ({self.email})"


class ContactSubmissionThrottle(models.Model):
    fingerprint = models.CharField(max_length=64, primary_key=True)
    window_started_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)


def lead_photo_path(instance, filename):
    return f"{instance.lead.submission_token}/{uuid.uuid4().hex}.jpg"


from .lead_storage import private_lead_storage


class LeadPhoto(TimeStampedModel):
    lead = models.ForeignKey(Lead, related_name="photos", on_delete=models.CASCADE)
    image = models.FileField(upload_to=lead_photo_path, storage=private_lead_storage)

    def __str__(self):
        return f"Project photo for {self.lead.full_name}"


class DownloadableAsset(TimeStampedModel):
    title = models.CharField(max_length=180)
    slug = models.SlugField(unique=True)
    description = models.TextField(blank=True)
    file = models.FileField(upload_to="downloads/%Y/%m/")
    is_published = models.BooleanField(default=False)

    def __str__(self):
        return self.title
