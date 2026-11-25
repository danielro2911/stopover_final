from django.contrib import admin

from .models import POI, Category


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "icon", "sort_order")
    list_editable = ("icon", "sort_order")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(POI)
class POIAdmin(admin.ModelAdmin):
    list_display = ("name", "category_list", "dwell_minutes", "latitude", "longitude", "active")
    list_editable = ("dwell_minutes", "active")
    list_filter = ("active", "categories")
    search_fields = ("name", "slug", "description")
    filter_horizontal = ("categories",)
    prepopulated_fields = {"slug": ("name",)}
    actions = ["activate", "deactivate"]

    @admin.display(description="Categories")
    def category_list(self, obj):
        return ", ".join(c.name for c in obj.categories.all())

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related("categories")

    @admin.action(description="Activate selected POIs")
    def activate(self, request, queryset):
        queryset.update(active=True)

    @admin.action(description="Deactivate selected POIs")
    def deactivate(self, request, queryset):
        queryset.update(active=False)
