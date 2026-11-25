from django.contrib import admin

from .models import Leg, Member, Stop, Trip, Vote


class MemberInline(admin.TabularInline):
    model = Member
    extra = 0
    fields = ("display_name", "is_organizer", "token")
    readonly_fields = ("token",)


class LegInline(admin.TabularInline):
    model = Leg
    extra = 0


@admin.register(Trip)
class TripAdmin(admin.ModelAdmin):
    list_display = ("title", "start_name", "dest_name", "days", "created_at", "expires_at")
    search_fields = ("title", "code")
    inlines = [MemberInline, LegInline]


admin.site.register(Stop)
admin.site.register(Vote)
