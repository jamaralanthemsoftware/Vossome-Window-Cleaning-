from datetime import datetime, timezone as dt_timezone

from django.db import migrations


ANTHEM_BLOG_PUBLISHED_DATES = {
    "best-window-cleaning-near-me-st-charles-mo": datetime(
        2026, 12, 16, 15, 0, 0, tzinfo=dt_timezone.utc
    ),
    "clean-patio-without-pressure-washer": datetime(
        2026, 12, 15, 15, 0, 0, tzinfo=dt_timezone.utc
    ),
    "exterior-cleaning-services-st-charles-mo": datetime(
        2026, 12, 13, 15, 0, 0, tzinfo=dt_timezone.utc
    ),
    "concrete-patio-cleaning-st-charles": datetime(
        2026, 12, 10, 15, 0, 0, tzinfo=dt_timezone.utc
    ),
    "gutter-cleaning-st-charles-signs-what-to-expect": datetime(
        2026, 12, 7, 15, 0, 0, tzinfo=dt_timezone.utc
    ),
    "fish-window-cleaning-near-me-st-charles-mo": datetime(
        2026, 12, 4, 15, 0, 0, tzinfo=dt_timezone.utc
    ),
    "exterior-window-cleaning-prices-st-charles": datetime(
        2026, 11, 30, 15, 0, 0, tzinfo=dt_timezone.utc
    ),
    "pressure-washing-concrete-safely": datetime(
        2026, 11, 26, 15, 0, 0, tzinfo=dt_timezone.utc
    ),
    "average-window-cleaning-cost-st-charles": datetime(
        2026, 11, 22, 15, 0, 0, tzinfo=dt_timezone.utc
    ),
    "pressure-washing-concrete-patio-damage": datetime(
        2026, 11, 17, 15, 0, 0, tzinfo=dt_timezone.utc
    ),
    "church-window-cleaning-st-louis": datetime(
        2026, 11, 12, 15, 0, 0, tzinfo=dt_timezone.utc
    ),
    "commercial-window-washing-st-charles-mo": datetime(
        2026, 11, 6, 15, 0, 0, tzinfo=dt_timezone.utc
    ),
}


def space_anthem_blog_dates(apps, schema_editor):
    BlogPost = apps.get_model("core", "BlogPost")
    for slug, published_at in ANTHEM_BLOG_PUBLISHED_DATES.items():
        BlogPost.objects.filter(slug=slug).update(
            published_at=published_at,
            original_published_at=published_at,
        )


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0037_emmconnectorconfig_and_blogpostimage"),
    ]

    operations = [
        migrations.RunPython(space_anthem_blog_dates, migrations.RunPython.noop),
    ]
