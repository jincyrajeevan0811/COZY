from django.core.management.base import BaseCommand

from apps.orders.services import release_unpaid_orders


class Command(BaseCommand):
    help = "Cancel online-payment orders that were never paid and release their reserved stock. Run every 10-15 minutes (cron)."

    def handle(self, *args, **options):
        released, errors = release_unpaid_orders()
        for err in errors:
            self.stderr.write(err)
        self.stdout.write(self.style.SUCCESS(f"Released {released} unpaid order(s)."))
