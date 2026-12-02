from django.apps import AppConfig


class WebsiteSettingsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.website_settings"
    label = "website_settings"
    verbose_name = "Website Settings"

    def ready(self):
        from . import signals  # noqa: F401
