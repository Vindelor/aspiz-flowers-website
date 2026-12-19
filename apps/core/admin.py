from django.contrib import admin
from django.utils.html import format_html

from .models import HeroBanner, StoryCard


@admin.register(StoryCard)
class StoryCardAdmin(admin.ModelAdmin):
    list_display = ("preview", "admin_label", "category", "order", "is_active", "created_at")
    list_display_links = ("preview", "admin_label")
    list_editable = ("order", "is_active")
    list_filter = ("is_active", "category")
    list_select_related = ("category",)
    search_fields = ("admin_label",)
    readonly_fields = ("created_at",)
    fields = ("image", "avatar", "category", "admin_label", "whatsapp_message", "order", "is_active", "created_at")
  

    @admin.display(description="Preview")
    def preview(self, obj):
        if not obj.image:
            return "-"
        return format_html(
            '<img src="{}" style="height:72px;width:44px;object-fit:cover;border-radius:8px;">',
            obj.image.url,
        )


@admin.register(HeroBanner)
class HeroBannerAdmin(admin.ModelAdmin):
    list_display = ("preview", "title", "product_count", "order", "is_active")
    list_display_links = ("preview", "title")
    list_editable = ("order", "is_active")
    list_filter = ("is_active",)
    search_fields = ("title",)
    autocomplete_fields = ("products",)
    readonly_fields = ("created_at",)
    fields = ("image", "title", "subtitle", "link_url", "products", "order", "is_active", "created_at")

    @admin.display(description="Preview")
    def preview(self, obj):
        if not obj.image:
            return "-"
        return format_html('<img src="{}" style="height:56px;width:100px;object-fit:cover;border-radius:6px;">', obj.image.url)

    @admin.display(description="Ürün sayısı")
    def product_count(self, obj):
        return obj.products.count()
