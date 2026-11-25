from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class Category(models.Model):
    """Interest category (nature, food, ...). Maintained in data/categories.csv or the admin."""

    slug = models.SlugField(unique=True)
    name = models.CharField(max_length=60)
    icon = models.CharField(max_length=8, blank=True, help_text="Optional emoji")
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "name"]
        verbose_name_plural = "categories"

    def __str__(self):
        return f"{self.icon} {self.name}".strip()


class POI(models.Model):
    """A curated point of interest that can be suggested as a stop."""

    slug = models.SlugField(max_length=80, unique=True, help_text="Stable id used by the CSV import")
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    latitude = models.FloatField(validators=[MinValueValidator(-90), MaxValueValidator(90)])
    longitude = models.FloatField(validators=[MinValueValidator(-180), MaxValueValidator(180)])
    dwell_minutes = models.PositiveSmallIntegerField(
        default=45, validators=[MinValueValidator(5), MaxValueValidator(600)],
        help_text="Typical visit duration in minutes",
    )
    categories = models.ManyToManyField(Category, related_name="pois")
    active = models.BooleanField(default=True, help_text="Inactive POIs are never suggested")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "POI"
        verbose_name_plural = "POIs"

    def __str__(self):
        return self.name

    @property
    def latlon(self):
        return (self.latitude, self.longitude)

    @property
    def maps_url(self):
        return f"https://www.openstreetmap.org/?mlat={self.latitude}&mlon={self.longitude}#map=14/{self.latitude}/{self.longitude}"
