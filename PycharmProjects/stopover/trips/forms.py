from django import forms

from pois.models import POI, Category

from .models import Leg, Mode
from .services.geo import haversine_km
from .services.geocoding import PlaceNotFound, geocode


class PlaceField(forms.CharField):
    """Text field that resolves to a `Place` (name + coordinates)."""

    def clean(self, value):
        value = super().clean(value)
        try:
            return geocode(value)
        except PlaceNotFound as exc:
            raise forms.ValidationError(str(exc))


class TripForm(forms.Form):
    title = forms.CharField(max_length=80, initial="Our roadtrip")
    organizer_name = forms.CharField(max_length=40, label="Your name")
    start_place = PlaceField(max_length=120, label="Start", help_text="Town name or coordinates, e.g. Willich")
    dest_place = PlaceField(max_length=120, label="Destination", help_text="Town name or coordinates, e.g. Trier")
    start_datetime = forms.DateTimeField(
        label="Start time",
        widget=forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
        input_formats=["%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M"],
    )
    days = forms.IntegerField(min_value=1, max_value=14, initial=3, label="Time window (days)")
    daily_hours = forms.IntegerField(min_value=4, max_value=14, initial=10, label="Active hours per day",
                                     help_text="Driving + visiting, without sleeping and long meals")

    def clean(self):
        data = super().clean()
        start, dest = data.get("start_place"), data.get("dest_place")
        if start and dest and haversine_km(start.latlon, dest.latlon) < 1:
            self.add_error("dest_place", "Start and destination are practically the same place.")
        return data


class CodeForm(forms.Form):
    code = forms.CharField(max_length=24, label="Invitation code")

    def clean_code(self):
        return self.cleaned_data["code"].strip()


class JoinForm(forms.Form):
    display_name = forms.CharField(max_length=40, label="Your name")


class InterestForm(forms.Form):
    interests = forms.ModelMultipleChoiceField(
        queryset=Category.objects.all(), required=False, widget=forms.CheckboxSelectMultiple, label=""
    )


class ModeForm(forms.Form):
    mode = forms.ChoiceField(choices=Mode.choices)


class SplitLegForm(forms.Form):
    leg = forms.ModelChoiceField(queryset=Leg.objects.none(), label="Split leg")
    place = PlaceField(max_length=120, label="New waypoint")

    def __init__(self, *args, trip=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["leg"].queryset = trip.legs.all()


class ManualStopForm(forms.Form):
    leg = forms.ModelChoiceField(queryset=Leg.objects.none())
    poi = forms.ModelChoiceField(queryset=POI.objects.filter(active=True), label="POI")

    def __init__(self, *args, trip=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["leg"].queryset = trip.legs.all()
