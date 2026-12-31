from django import forms
from django.contrib import admin, messages
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.html import format_html, format_html_join
from django.utils.safestring import mark_safe


from apps.products.models import Category

from .models import Faq, Review, HeroBanner, HomeSeoContent, HomeSeoGroup, HomeSeoSection, StoryCard
from .seo_report import (
    H1_MAX, H1_MIN, META_MAX, META_MIN, OK, SECTION_MIN_WORDS, GROUP_MIN_WORDS, LEAD_MIN_WORDS,
    TITLE_MAX, TITLE_MIN, analyze,
)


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

    @admin.display(description='Product count')
    def product_count(self, obj):
        return obj.products.count()



# ---------------------------------------------------------------------------
# Ana sayfa SEO içeriği (SEO uzmanı için): H1, giriş, H2 bölümleri, H3 ürün grupları, title/meta
# ---------------------------------------------------------------------------

def _counter(lo, hi):
    return {"data-seo-counter": f"{lo}-{hi}"}


class HomeSeoContentForm(forms.ModelForm):
    class Meta:
        model = HomeSeoContent
        fields = "__all__"
        widgets = {
            "seo_title": forms.TextInput(attrs={"size": 80, **_counter(TITLE_MIN, TITLE_MAX)}),
            "meta_description": forms.Textarea(attrs={"rows": 3, "cols": 80, **_counter(META_MIN, META_MAX)}),
            "h1": forms.TextInput(attrs={"size": 80, **_counter(H1_MIN, H1_MAX)}),
            "h1_accent": forms.TextInput(attrs={"size": 40}),
            "lead": forms.Textarea(attrs={"rows": 8, "cols": 100, "data-seo-words": LEAD_MIN_WORDS}),
            "groups_h2": forms.TextInput(attrs={"size": 80}),
            "groups_h2_accent": forms.TextInput(attrs={"size": 40}),
            "groups_intro": forms.Textarea(attrs={"rows": 4, "cols": 100}),
        }


class HomeSeoSectionInline(admin.StackedInline):
    model = HomeSeoSection
    extra = 0
    fields = ("heading", "body", "order", "is_active")
    def formfield_for_dbfield(self, db_field, request, **kwargs):
        field = super().formfield_for_dbfield(db_field, request, **kwargs)
        if db_field.name == "body":
            field.widget = forms.Textarea(attrs={"rows": 12, "cols": 100, "data-seo-words": SECTION_MIN_WORDS})
        elif db_field.name == "heading":
            field.widget = forms.TextInput(attrs={"size": 80})
        return field


class HomeSeoGroupInline(admin.StackedInline):
    model = HomeSeoGroup
    extra = 0
    fields = ("title", "description", "link_url", "keywords", "order", "is_active")

    def formfield_for_dbfield(self, db_field, request, **kwargs):
        field = super().formfield_for_dbfield(db_field, request, **kwargs)
        if db_field.name == "description":
            field.widget = forms.Textarea(attrs={"rows": 4, "cols": 100, "data-seo-words": GROUP_MIN_WORDS})
        elif db_field.name in ("title", "link_url", "keywords"):
            field.widget = forms.TextInput(attrs={"size": 80})
        return field


@admin.register(HomeSeoContent)
class HomeSeoContentAdmin(admin.ModelAdmin):
    """Tek kayıt: liste yok, doğrudan düzenleme formu açılır; silinemez, ikinci kayıt eklenemez."""

    form = HomeSeoContentForm
    inlines = [HomeSeoSectionInline, HomeSeoGroupInline]
    readonly_fields = ("seo_checklist", "page_link", "updated_at", "updated_by")
    fieldsets = (
        ("SEO kontrol listesi", {
            "fields": ("seo_checklist", "page_link"),
            "description": 'Calculated from the last saved content. Warnings are guidance and do not block saving.',
        }),
        ('Google results (title / meta)', {"fields": ("seo_title", "meta_description", "primary_keyword")}),
        ('H1 and intro', {"fields": ("h1", "h1_accent", "lead")}),
        ('Product groups heading (H2)', {"fields": ("groups_h2", "groups_h2_accent", "groups_intro")}),
        ('Record info', {"fields": ("updated_at", "updated_by")}),
    )

    class Media:
        js = ("vendor/js/admin-seo-counter.js",)

    # --- tek kayıt davranışı ---
    def has_add_permission(self, request):
        return not HomeSeoContent.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False

    def changelist_view(self, request, extra_context=None):
        obj = HomeSeoContent.load()
        return redirect(reverse("admin:core_homeseocontent_change", args=[obj.pk]))

    # --- kayıt ---
    def save_model(self, request, obj, form, change):
        obj.updated_by = request.user
        super().save_model(request, obj, form, change)

    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)
        warns = [msg for level, msg in analyze(form.instance, Category.objects.all()) if level != OK]
        for msg in warns:
            messages.warning(request, f"SEO uyarısı: {msg}")
        if not warns:
            messages.success(request, 'All SEO checklist rules are met.')

    # --- salt okunur alanlar ---
    @admin.display(description="Kontroller")
    def seo_checklist(self, obj):
        if not obj or not obj.pk:
            return "-"
        rows = analyze(obj, Category.objects.all())
        icon = {"ok": ("#1a7f4b", "&#10003;"), "warn": ("#b45309", "&#9888;")}
        return format_html(
            '<ul style="list-style:none;margin:0;padding:0;">{}</ul>',
            format_html_join(
                "",
                '<li style="margin:3px 0;color:{};"><b>{}</b> {}</li>',
                ((icon[lvl][0], mark_safe(icon[lvl][1]), msg) for lvl, msg in rows),
            ),
        )

    @admin.display(description="Sayfa")
    def page_link(self, obj):

        return format_html('<a href="{}" target="_blank" rel="noopener">Open home page in a new tab</a>', reverse("core:home"))


@admin.register(Faq)
class FaqAdmin(admin.ModelAdmin):
    list_display = ("question", "order", "is_active")
    list_editable = ("order", "is_active")


# Yorumlar şimdilik kapalı; açmak için: @admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ("user", "rating", "text", "is_approved", "updated_at")
    list_editable = ("is_approved",)
    list_filter = ("is_approved", "rating")
    search_fields = ("text", "user__username", "user__first_name", "user__last_name")
