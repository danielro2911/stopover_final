from django.core.management.base import BaseCommand
from django.utils import timezone

from trips.models import Trip


class Command(BaseCommand):
    help = "Delete trips whose expiry date has passed (data minimisation). Run it daily, e.g. via cron."

    def handle(self, *args, **opts):
        deleted, _ = Trip.objects.filter(expires_at__lte=timezone.now()).delete()
        self.stdout.write(f"Deleted {deleted} object(s) belonging to expired trips.")
