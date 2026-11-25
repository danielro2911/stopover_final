from django.urls import path

from . import views

app_name = "trips"

urlpatterns = [
    path("", views.home, name="home"),
    path("trips/new/", views.trip_create, name="create"),
    path("join/", views.join_code, name="join_code"),
    path("join/<str:code>/", views.join, name="join"),
    path("rejoin/<uuid:token>/", views.rejoin, name="rejoin"),
    path("p/<str:token>/", views.plan_public, name="plan_public"),

    path("t/<str:code>/", views.trip_detail, name="detail"),
    path("t/<str:code>/invite/toggle/", views.invite_toggle, name="invite_toggle"),
    path("t/<str:code>/delete/", views.trip_delete, name="delete"),
    path("t/<str:code>/interests/", views.interests, name="interests"),

    path("t/<str:code>/legs/", views.legs, name="legs"),
    path("t/<str:code>/legs/split/", views.leg_split, name="leg_split"),
    path("t/<str:code>/legs/<int:leg_id>/mode/", views.leg_mode, name="leg_mode"),
    path("t/<str:code>/legs/<int:leg_id>/merge/", views.leg_merge, name="leg_merge"),

    path("t/<str:code>/stops/", views.suggestions, name="suggestions"),
    path("t/<str:code>/stops/list/", views.stops_partial, name="stops_partial"),
    path("t/<str:code>/stops/generate/", views.generate, name="generate"),
    path("t/<str:code>/stops/add/", views.stop_add, name="stop_add"),
    path("t/<str:code>/stops/<int:stop_id>/vote/", views.vote, name="vote"),
    path("t/<str:code>/stops/<int:stop_id>/remove/", views.stop_remove, name="stop_remove"),

    path("t/<str:code>/budget/", views.budget, name="budget"),
    path("t/<str:code>/budget/partial/", views.budget_partial, name="budget_partial"),
    path("t/<str:code>/plan/", views.plan, name="plan"),
]
