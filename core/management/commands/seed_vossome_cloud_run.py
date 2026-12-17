"""Idempotently seed live Vossome site settings and published Anthem blog posts on Cloud Run."""

from __future__ import annotations

import html
import re
import urllib.request
from datetime import datetime, timezone as dt_timezone

from django.conf import settings
from django.core.management.base import BaseCommand

from anthem_seo.emm import persist_blog_post_image
from core.models import BlogPost, RecaptchaIntegration, SiteSettings

ANTHEM_BLOG_DATES = {
    "best-window-cleaning-near-me-st-charles-mo": datetime(2026, 12, 16, 15, 0, 0, tzinfo=dt_timezone.utc),
    "clean-patio-without-pressure-washer": datetime(2026, 12, 15, 15, 0, 0, tzinfo=dt_timezone.utc),
    "exterior-cleaning-services-st-charles-mo": datetime(2026, 12, 13, 15, 0, 0, tzinfo=dt_timezone.utc),
    "concrete-patio-cleaning-st-charles": datetime(2026, 12, 10, 15, 0, 0, tzinfo=dt_timezone.utc),
    "gutter-cleaning-st-charles-signs-what-to-expect": datetime(2026, 12, 7, 15, 0, 0, tzinfo=dt_timezone.utc),
    "fish-window-cleaning-near-me-st-charles-mo": datetime(2026, 12, 4, 15, 0, 0, tzinfo=dt_timezone.utc),
    "exterior-window-cleaning-prices-st-charles": datetime(2026, 11, 30, 15, 0, 0, tzinfo=dt_timezone.utc),
    "pressure-washing-concrete-safely": datetime(2026, 11, 26, 15, 0, 0, tzinfo=dt_timezone.utc),
    "average-window-cleaning-cost-st-charles": datetime(2026, 11, 22, 15, 0, 0, tzinfo=dt_timezone.utc),
    "pressure-washing-concrete-patio-damage": datetime(2026, 11, 17, 15, 0, 0, tzinfo=dt_timezone.utc),
    "church-window-cleaning-st-louis": datetime(2026, 11, 12, 15, 0, 0, tzinfo=dt_timezone.utc),
    "commercial-window-washing-st-charles-mo": datetime(2026, 11, 6, 15, 0, 0, tzinfo=dt_timezone.utc),
}


def _extract(pattern: str, text: str) -> str:
    match = re.search(pattern, text, re.S | re.I)
    return html.unescape(match.group(1)).strip() if match else ""


class Command(BaseCommand):
    help = "Seed SiteSettings, RecaptchaIntegration, and live Anthem blog posts into Cloud SQL."

    def add_arguments(self, parser):
        parser.add_argument(
            "--source-origin",
            type=str,
            default="https://vossomewindowcleaning.com",
            help="Origin URL to pull currently published Anthem blog posts from.",
        )

    def handle(self, *args, **options):
        site_settings = SiteSettings.objects.first()
        if site_settings is None:
            SiteSettings.objects.create(
                site_name="Vossome Window Cleaning",
                tagline="Clean windows. Big Voss energy.",
                contact_email="vossomewindowcleaning@gmail.com",
                contact_phone="(314) 775-1080",
                address="St. Charles and nearby St. Louis communities",
                default_meta_description=(
                    "Family-owned residential window cleaning, house soft washing, "
                    "gutter cleaning, and concrete washing in St. Charles and Greater St. Louis."
                ),
                analytics_measurement_id="G-NWMZKY7ZZ4",
                search_console_verification_token="X-8cBgCcbkS-PC-UZMA5YjgzovdNKtvkaZ_eS0LdTz4",
            )
            self.stdout.write(self.style.SUCCESS("Seeded SiteSettings."))
        else:
            changed = []
            if not site_settings.analytics_measurement_id:
                site_settings.analytics_measurement_id = "G-NWMZKY7ZZ4"
                changed.append("analytics_measurement_id")
            if not site_settings.search_console_verification_token:
                site_settings.search_console_verification_token = (
                    "X-8cBgCcbkS-PC-UZMA5YjgzovdNKtvkaZ_eS0LdTz4"
                )
                changed.append("search_console_verification_token")
            if changed:
                site_settings.save(update_fields=[*changed, "updated_at"])

        RecaptchaIntegration.objects.update_or_create(
            singleton_key="default",
            defaults={
                "site_key": "6LcuxrYtAAAAAO28w3cGKAgi0AiooZ5Y2ZYoQN7B",
                "allowed_hostnames": "vossomewindowcleaning.com\nwww.vossomewindowcleaning.com",
                "is_enabled": bool(settings.RECAPTCHA_SECRET_KEY),
            },
        )

        origin = (options["source_origin"] or "").rstrip("/")
        imported = 0
        for slug, pub_dt in ANTHEM_BLOG_DATES.items():
            if BlogPost.objects.filter(slug=slug, featured_image_hash__gt="").exists():
                continue
            page_url = f"{origin}/blog/{slug}/"
            try:
                req = urllib.request.Request(
                    page_url,
                    headers={"User-Agent": "VossomeCloudRunMigrator/1.0"},
                )
                with urllib.request.urlopen(req, timeout=20) as resp:
                    page_html = resp.read().decode("utf-8", errors="replace")
            except Exception as exc:  # noqa: BLE001
                self.stdout.write(self.style.WARNING(f"Skipping {slug}: {exc}"))
                continue

            title = _extract(r'<h1[^>]*itemprop="headline"[^>]*>(.*?)</h1>', page_html)
            if not title:
                continue
            meta_title = _extract(r"<title>(.*?)</title>", page_html)[:70]
            meta_desc = _extract(r'<meta\s+name="description"\s+content="(.*?)"', page_html)[:300]
            summary = _extract(r'<p[^>]*class="lead"[^>]*itemprop="description"[^>]*>(.*?)</p>', page_html)[:500]
            canonical = _extract(r'<link\s+rel="canonical"\s+href="(.*?)"', page_html)[:1000]
            primary_kw = _extract(r'<span\s+aria-current="page">(.*?)</span>', page_html)[:120]
            body_match = re.search(
                r'<article[^>]*class="blog-article"[^>]*>(.*?)</article>',
                page_html,
                re.S | re.I,
            )
            body_html = body_match.group(1).strip() if body_match else ""
            if not body_html:
                continue

            post, _ = BlogPost.objects.update_or_create(
                slug=slug,
                defaults={
                    "title": title[:240],
                    "summary": summary or meta_desc,
                    "body": body_html,
                    "meta_title": meta_title or title[:70],
                    "meta_description": meta_desc,
                    "canonical_url": canonical or f"https://vossomewindowcleaning.com/blog/{slug}/",
                    "primary_keyword": primary_kw.lower() if primary_kw.lower() != "homeowner guide" else "",
                    "source_guid": f"anthem:{slug}",
                    "is_published": True,
                    "published_at": pub_dt,
                    "original_published_at": pub_dt,
                    "original_modified_at": pub_dt,
                },
            )

            img_url = f"{origin}/blog/{slug}/featured-image/"
            try:
                img_req = urllib.request.Request(
                    img_url,
                    headers={"User-Agent": "VossomeCloudRunMigrator/1.0"},
                )
                with urllib.request.urlopen(img_req, timeout=20) as img_resp:
                    img_bytes = img_resp.read()
                if img_bytes:
                    persist_blog_post_image(post, img_bytes, f"{slug}-featured.webp")
            except Exception as exc:  # noqa: BLE001
                self.stdout.write(self.style.WARNING(f"No featured image imported for {slug}: {exc}"))

            imported += 1

        self.stdout.write(self.style.SUCCESS(f"Imported/verified {imported} Anthem blog post(s)."))
