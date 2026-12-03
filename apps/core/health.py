"""Protected diagnostics page: /healthz/?key=<CRON_SECRET>

Shows database connectivity, pending migrations, row counts and – if the home page fails –
the error and traceback, so deployment problems can be fixed without reading server logs.
"""
import hmac
import traceback

from django.conf import settings
from django.http import HttpResponseForbidden, JsonResponse


def healthz(request):
    secret = getattr(settings, "CRON_SECRET", "")
    if not secret or not hmac.compare_digest(request.GET.get("key", ""), secret):
        return HttpResponseForbidden("forbidden")

    report = {"settings": settings.SETTINGS_MODULE, "database_engine": settings.DATABASES["default"]["ENGINE"],
              "database_host": settings.DATABASES["default"].get("HOST", ""),
              "media_storage": settings.STORAGES["default"]["BACKEND"]}
    build_report = settings.BASE_DIR / "build_report.txt"
    report["build_database_setup"] = (build_report.read_text().splitlines()[-30:] if build_report.exists()
                                      else "no report (build script did not run)")
    try:
        from django.db import connection
        from django.db.migrations.executor import MigrationExecutor

        connection.ensure_connection()
        report["database_connection"] = "ok"
        executor = MigrationExecutor(connection)
        pending = executor.migration_plan(executor.loader.graph.leaf_nodes())
        report["pending_migrations"] = [f"{m.app_label}.{m.name}" for m, _ in pending]
    except Exception as exc:  # noqa: BLE001
        report["database_connection"] = f"FAILED: {type(exc).__name__}: {exc}"
        return JsonResponse(report, status=500, json_dumps_params={"indent": 2})

    try:
        from django.contrib.auth import get_user_model

        from apps.products.models import Product

        report["products"] = Product.objects.count()
        report["admin_accounts"] = get_user_model().objects.filter(is_superuser=True).count()
    except Exception as exc:  # noqa: BLE001
        report["counts"] = f"FAILED: {type(exc).__name__}: {exc}"

    try:
        from django.test import RequestFactory

        from apps.website_settings.views import home

        fake = RequestFactory().get("/", HTTP_HOST=request.get_host(), secure=True)
        from django.contrib.auth.models import AnonymousUser
        from django.contrib.messages.storage.fallback import FallbackStorage
        from django.contrib.sessions.backends.db import SessionStore

        fake.user = AnonymousUser()
        fake.session = SessionStore()
        fake._messages = FallbackStorage(fake)
        response = home(fake)
        if hasattr(response, "render"):
            response.render()
        report["home_page"] = f"ok ({response.status_code})"
    except Exception as exc:  # noqa: BLE001
        report["home_page"] = f"FAILED: {type(exc).__name__}: {exc}"
        report["traceback"] = traceback.format_exc().splitlines()[-25:]
    return JsonResponse(report, json_dumps_params={"indent": 2})
