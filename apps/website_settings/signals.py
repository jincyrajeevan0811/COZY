import logging
import sys

from django.conf import settings
from django.db.models.signals import post_migrate
from django.dispatch import receiver

logger = logging.getLogger(__name__)


@receiver(post_migrate)
def auto_seed_demo_data(sender, **kwargs):
    """Load the demo catalogue after the first `migrate` in development, so the store is never empty.

    Controlled by DEMO_AUTO_SEED (on by default in config.settings.dev, off in production).
    """
    if getattr(sender, "label", "") != "website_settings" or not getattr(settings, "DEMO_AUTO_SEED", False):
        return
    if "test" in sys.argv:  # never seed the test database
        return
    from apps.products.models import Product

    if Product.objects.exists():
        return
    from django.core.management import call_command

    print("No products yet — loading COZY demo data (set DEMO_AUTO_SEED=False to skip)…")
    try:
        call_command("seed_cozy")
    except Exception:  # never break migrate because of demo data
        logger.exception("Demo data could not be loaded; run `python manage.py seed_cozy` manually.")
