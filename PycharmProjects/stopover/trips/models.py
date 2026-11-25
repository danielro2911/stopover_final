import secrets
import uuid
from datetime import timedelta

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from pois.models import POI, Category


def make_code():
    """Random, URL-safe code with 72 bits of entropy (requirement NFR-04: at least 64 bit)."""
    return secrets.token_urlsafe(9)


class Mode(models.TextChoices):
    CAR = "car", "Car"
    BIKE = "bike", "Bike"
    HIKE = "hike", "Hiking"


class Trip(models.Model):
    code = models.CharField(max_length=24, unique=True, default=make_code, help_text="Invitation code")
    plan_token = models.CharField(max_length=24, unique=True, default=make_code, help_text="Read-only share link")
    title = models.CharField(max_length=80)

    start_name = models.CharField(max_length=120)
    start_lat = models.FloatField()
    start_lon = models.FloatField()
    dest_name = models.CharField(max_length=120)
    dest_lat = models.FloatField()
    dest_lon = models.FloatField()

    start_datetime = models.DateTimeField()
    days = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(14)])
    daily_hours = models.PositiveSmallIntegerField(
        default=10, validators=[MinValueValidator(4), MaxValueValidator(14)],
        help_text="Active hours per day (driving + visiting)",
    )

    invite_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if not self.expires_at:
            self.expires_at = timezone.now() + timedelta(days=settings.STOPOVER["TRIP_TTL_DAYS"])
        super().save(*args, **kwargs)

    @property
    def daily_minutes(self):
        return self.daily_hours * 60

    @property
    def is_expired(self):
        return self.expires_at <= timezone.now()

    @property
    def organizer(self):
        return self.members.filter(is_organizer=True).first()


class Member(models.Model):
    trip = models.ForeignKey(Trip, on_delete=models.CASCADE, related_name="members")
    display_name = models.CharField(max_length=40)
    token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False, help_text="Personal re-entry link")
    is_organizer = models.BooleanField(default=False)
    interests = models.ManyToManyField(Category, blank=True, related_name="members")
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["joined_at", "id"]

    def __str__(self):
        return self.display_name


class Leg(models.Model):
    trip = models.ForeignKey(Trip, on_delete=models.CASCADE, related_name="legs")
    order = models.PositiveSmallIntegerField()
    from_name = models.CharField(max_length=120)
    from_lat = models.FloatField()
    from_lon = models.FloatField()
    to_name = models.CharField(max_length=120)
    to_lat = models.FloatField()
    to_lon = models.FloatField()
    mode = models.CharField(max_length=8, choices=Mode.choices, default=Mode.CAR)

    class Meta:
        ordering = ["trip", "order"]
        unique_together = [("trip", "order")]

    def __str__(self):
        return f"{self.from_name} → {self.to_name} ({self.get_mode_display()})"

    @property
    def start(self):
        return (self.from_lat, self.from_lon)

    @property
    def end(self):
        return (self.to_lat, self.to_lon)


class Stop(models.Model):
    """A suggested (or manually added) stop on a leg that the group votes on."""

    leg = models.ForeignKey(Leg, on_delete=models.CASCADE, related_name="stops")
    poi = models.ForeignKey(POI, on_delete=models.CASCADE, related_name="stops")
    position = models.FloatField(default=0.5, help_text="Relative position along the leg (0 = start, 1 = end)")
    offset_km = models.FloatField(default=0, help_text="Distance of the POI from the direct route")
    detour_min = models.PositiveSmallIntegerField(default=0)
    match_score = models.FloatField(default=0, help_text="Share of members whose interests match (0..1)")
    manual = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["leg__order", "position"]
        unique_together = [("leg", "poi")]

    def __str__(self):
        return self.poi.name

    @property
    def net_votes(self):
        return sum(v.value for v in self.votes.all())


class Vote(models.Model):
    stop = models.ForeignKey(Stop, on_delete=models.CASCADE, related_name="votes")
    member = models.ForeignKey(Member, on_delete=models.CASCADE, related_name="votes")
    value = models.SmallIntegerField(choices=[(1, "up"), (-1, "down")])

    class Meta:
        unique_together = [("stop", "member")]  # one vote per person and stop (FR-08)
