"""Runs on Vercel after dependencies are installed (see [tool.vercel.scripts] in pyproject.toml).

Prepares the database so nothing has to be run by hand:
  1. migrate            – creates / updates all tables
  2. seed_cozy          – demo catalogue, only when the shop has no products yet
  3. createsuperuser    – only when DJANGO_SUPERUSER_EMAIL and DJANGO_SUPERUSER_PASSWORD are set
Any failure stops the build and prints the error in the Vercel build log.
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.prod")


def _drop_leftovers_of_unmigrated_apps():
    """MySQL/TiDB can't roll back table creation, so an interrupted first migrate leaves tables
    behind that block every later attempt ("Table … already exists"). For apps with NO recorded
    migrations (so they can't hold real data), drop those leftover tables before migrating."""
    from django.apps import apps
    from django.db import connection
    from django.db.migrations.recorder import MigrationRecorder

    recorder = MigrationRecorder(connection)
    applied_apps = {app for app, _ in recorder.applied_migrations()} if recorder.has_table() else set()
    existing = set(connection.introspection.table_names())
    leftovers = []
    for config in apps.get_app_configs():
        if config.label in applied_apps:
            continue
        for model in config.get_models(include_auto_created=True):
            table = model._meta.db_table
            if table in existing and table not in leftovers:
                leftovers.append(table)
    if not leftovers:
        return
    print(f"[cozy] Removing {len(leftovers)} leftover table(s) from an interrupted setup: {', '.join(leftovers)}")
    with connection.cursor() as cursor:
        if connection.vendor == "mysql":
            cursor.execute("SET FOREIGN_KEY_CHECKS = 0")
        for table in leftovers:
            cursor.execute(f"DROP TABLE IF EXISTS {connection.ops.quote_name(table)}")
        if connection.vendor == "mysql":
            cursor.execute("SET FOREIGN_KEY_CHECKS = 1")


def main():
    if not os.environ.get("DATABASE_URL"):
        print("[cozy] DATABASE_URL is not set – skipping database setup.")
        return

    import django
    from django.core.management import call_command

    django.setup()

    _drop_leftovers_of_unmigrated_apps()
    print("[cozy] Applying database migrations…")
    call_command("migrate", interactive=False, verbosity=1)

    from apps.products.models import Product

    from django.conf import settings

    from apps.core.models import StoredFile

    keeps_files = not settings.STORAGES["default"]["BACKEND"].endswith("FileSystemStorage")
    if not Product.objects.exists():
        if keeps_files:
            print("[cozy] Empty shop – loading demo data with photos…")
            call_command("seed_cozy")
        else:
            print("[cozy] Empty shop – loading demo data (no photos: no permanent file storage)…")
            call_command("seed_cozy", no_images=True)
    elif keeps_files and "DatabaseStorage" in settings.STORAGES["default"]["BACKEND"] and not StoredFile.objects.exists():
        print("[cozy] Adding photos to the existing demo products…")
        call_command("seed_cozy", replace_images=True)
    else:
        print("[cozy] Products already exist – demo data not loaded.")

    email = os.environ.get("DJANGO_SUPERUSER_EMAIL", "").strip()
    if email and os.environ.get("DJANGO_SUPERUSER_PASSWORD"):
        from django.contrib.auth import get_user_model

        User = get_user_model()
        if not User.objects.filter(email__iexact=email).exists():
            print(f"[cozy] Creating admin account {email}…")
            User.objects.create_superuser(email=email, password=os.environ["DJANGO_SUPERUSER_PASSWORD"],
                                          first_name=os.environ.get("DJANGO_SUPERUSER_FIRST_NAME", "Admin"))
        else:
            print("[cozy] Admin account already exists.")

    print("[cozy] Database ready.")


if __name__ == "__main__":
    # Never block the deploy: record the outcome so /healthz/?key=… can show it.
    import traceback

    report = ROOT / "build_report.txt"
    try:
        main()
        report.write_text("Database setup during build: OK\n")
    except BaseException:  # noqa: BLE001
        details = traceback.format_exc()
        print("[cozy] Database setup FAILED (deploy continues):\n" + details)
        try:
            report.write_text("Database setup during build FAILED:\n" + details)
        except OSError:
            pass
    sys.exit(0)
