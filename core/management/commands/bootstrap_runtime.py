"""Non-blocking container startup bootstrap for superuser and EMM connector pairing."""

from __future__ import annotations

import logging
import os

from django.conf import settings
from django.core.management.base import BaseCommand

from anthem_seo.emm import poll_once, resolve_emm_config
from core.management.commands.provision_admin import upsert_superuser

logger = logging.getLogger("anthem_seo")


class Command(BaseCommand):
    help = "Idempotently apply runtime superuser and Anthem EMM pairing environment configuration."

    def handle(self, *args, **options):
        username = (os.getenv("DJANGO_SUPERUSER_USERNAME") or "").strip()
        email = (os.getenv("DJANGO_SUPERUSER_EMAIL") or "").strip()
        password = os.getenv("DJANGO_SUPERUSER_PASSWORD") or ""
        if username and email and password:
            try:
                _, outcome = upsert_superuser(
                    username,
                    email,
                    password,
                    update_existing=True,
                )
                logger.info("Runtime superuser bootstrap (%s): %s", outcome, username)
            except Exception as exc:  # noqa: BLE001
                logger.warning("Runtime superuser bootstrap skipped: %s", exc)

        if not getattr(settings, "EMM_AUTO_REGISTER", True):
            return

        pairing_code = (
            os.environ.get("EMM_PAIRING_CODE")
            or getattr(settings, "EMM_PAIRING_CODE", "")
            or ""
        ).strip()
        if not pairing_code:
            return

        try:
            cfg = resolve_emm_config(auto_register=True)
            if cfg.get("just_registered") and cfg["site_id"] and cfg["secret"]:
                poll_res = poll_once(
                    site_id=cfg["site_id"],
                    endpoint=cfg["endpoint"],
                    secret=cfg["secret"],
                    site_url=cfg["home_url"],
                )
                if int(poll_res.get("commands_processed") or 0) > 0:
                    poll_once(
                        site_id=cfg["site_id"],
                        endpoint=cfg["endpoint"],
                        secret=cfg["secret"],
                        site_url=cfg["home_url"],
                    )
                logger.info(
                    "Runtime EMM connector paired and polled for site_id=%s",
                    cfg["site_id"],
                )
        except Exception as exc:  # noqa: BLE001
            logger.warning("Runtime EMM connector bootstrap skipped: %s", exc)
