from django import forms
from django.contrib import admin, messages
from django.core.exceptions import ValidationError
from django.forms.models import BaseInlineFormSet
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.html import format_html, format_html_join
from django.utils.safestring import mark_safe

from apps.core.seo_report import OK as _OK

from .models import BlogBlock, BlogOldSlug, BlogPost, BlogSettings
from .seo import META_MAX, META_MIN, SEO_TITLE_MAX, SEO_TITLE_MIN, TITLE_MAX, TITLE_MIN, analyze_post

_ICON = {"ok": ("#1a7f4b", "&#10003;"), "warn": ("#b45309", "&#9888;")}


def _counter(lo, hi):
    return {"data-seo-counter": f"{lo}-{hi}"}


def _checklist_html(rows):
    return format_html(
        '<ul style="list-style:none;margin:0;padding:0;">{}</ul>',
        format_html_join("", '<li style="margin:3px 0;color:{};"><b>{}</b> {}</li>',
                         ((_ICON[l][0], mark_safe(_ICON[l][1]), m) for l, m in rows)),
    )


# ---------------------------------------------------------------------------
# /blog/ liste sayfası SEO ayarları (tek kayıt)
# ---------------------------------------------------------------------------
class BlogSettingsForm(forms.ModelForm):
    class Meta:
        model = BlogSettings
        fields = "__all__"
        widgets = {
            "seo_title": forms.TextInput(attrs={"size": 80, **_counter(SEO_TITLE_MIN, SEO_TITLE_MAX)}),
            "meta_description": forms.Textarea(attrs={"rows": 3, "cols": 80, **_counter(META_MIN, META_MAX)}),
            "h1": forms.TextInput(attrs={"size": 80, **_counter(TITLE_MIN - 10, TITLE_MAX)}),
            "h1_accent": forms.TextInput(attrs={"size": 40}),
            "eyebrow": forms.TextInput(attrs={"size": 40}),
            "intro": forms.Textarea(attrs={"rows": 5, "cols": 100, "data-seo-words": 40}),
        }


@admin.register(BlogSettings)
class BlogSettingsAdmin(admin.ModelAdmin):
    form = BlogSettingsForm
    readonly_fields = ("updated_at",)

    def has_add_permission(self, request):
        return not BlogSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False

    def changelist_view(self, request, extra_context=None):
        return redirect(reverse("admin:blog_blogsettings_change", args=[BlogSettings.load().pk]))

    class Media:
        js = ("vendor/js/admin-seo-counter.js",)


# ---------------------------------------------------------------------------
# Yazılar
# ---------------------------------------------------------------------------
class BlogPostForm(forms.ModelForm):
    class Meta:
        model = BlogPost
        fields = "__all__"
        widgets = {
            "title": forms.TextInput(attrs={"size": 90, **_counter(TITLE_MIN, TITLE_MAX)}),
            "title_accent": forms.TextInput(attrs={"size": 40}),
            "eyebrow": forms.TextInput(attrs={"size": 40}),
            "slug": forms.TextInput(attrs={"size": 70}),
            "primary_keyword": forms.TextInput(attrs={"size": 50}),
            "seo_title": forms.TextInput(attrs={"size": 90, **_counter(SEO_TITLE_MIN, SEO_TITLE_MAX)}),
            "meta_description": forms.Textarea(attrs={"rows": 3, "cols": 90, **_counter(META_MIN, META_MAX)}),
            "excerpt": forms.Textarea(attrs={"rows": 3, "cols": 90, **_counter(60, 400)}),
            "cover_alt": forms.TextInput(attrs={"size": 90, **_counter(20, 125)}),
        }

    def clean_slug(self):
        slug = self.cleaned_data.get("slug", "")
        if slug and BlogOldSlug.objects.filter(slug=slug).exclude(post=self.instance).exists():
            raise ValidationError("Bu adres başka bir yazının eski adresi olarak yönlendirme için ayrılmış. Başka bir adres seçin.")
        return slug


class BlogBlockFormSet(BaseInlineFormSet):
    """Başlık hiyerarşisi: H3, kendisinden önce bir H2 olmadan kullanılamaz. Sırası 0 olan yeni bloklar sona eklenir."""

    def _order_key(self, idx, form):
        order = form.cleaned_data.get("order") or 0
        if not order and form.instance.pk is None:
            return (10**9, idx)          # yeni ve sırasız -> sona
        return (order, idx)

    def clean(self):
        super().clean()
        rows = []
        for idx, form in enumerate(self.forms):
            cd = getattr(form, "cleaned_data", None)
            if not cd or cd.get("DELETE") or not cd.get("kind"):
                continue
            rows.append((self._order_key(idx, form), cd["kind"], cd.get("text", "")))
        rows.sort(key=lambda r: r[0])
        seen_h2 = False
        for _, kind, text in rows:
            if kind == BlogBlock.H2:
                seen_h2 = True
            elif kind == BlogBlock.H3 and not seen_h2:
                raise ValidationError(
                    f"“{(text or '')[:50]}” H3 başlığından önce bir H2 başlığı olmalı (başlık hiyerarşisi: H1 → H2 → H3). "
                    "Blokların sırasını (Sıra alanı) kontrol edin."
                )

    def save_new(self, form, commit=True):
        obj = super().save_new(form, commit=False)
        if not obj.order:
            last = self.instance.blocks.order_by("-order").values_list("order", flat=True).first() or 0
            self._next = max(getattr(self, "_next", 0), last) + 10
            obj.order = self._next
        if commit:
            obj.save()
        return obj


class BlogBlockInline(admin.StackedInline):
    model = BlogBlock
    formset = BlogBlockFormSet
    extra = 1
    fields = ("kind", "text", "image", "alt", "caption", "order")
    classes = ()

    def formfield_for_dbfield(self, db_field, request, **kwargs):
        field = super().formfield_for_dbfield(db_field, request, **kwargs)
        if db_field.name == "text":
            field.widget = forms.Textarea(attrs={"rows": 7, "cols": 100})
        elif db_field.name in ("alt", "caption"):
            field.widget = forms.TextInput(attrs={"size": 90})
        return field


class OldSlugInline(admin.TabularInline):
    model = BlogOldSlug
    extra = 0
    can_delete = True
    fields = ("slug", "created_at")
    readonly_fields = ("slug", "created_at")
    verbose_name_plural = "Eski adresler (bu adreslere gelenler otomatik 301 ile yeni adrese yönlenir)"

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(BlogPost)
class BlogPostAdmin(admin.ModelAdmin):
    form = BlogPostForm
    inlines = [BlogBlockInline, OldSlugInline]
    list_display = ("title", "status_label", "published_at", "seo_warnings", "updated_at", "open_page")
    list_filter = ("status", "noindex")
    search_fields = ("title", "primary_keyword", "slug")
    date_hierarchy = "published_at"
    filter_horizontal = ("related_products",)
    readonly_fields = ("seo_checklist", "page_link", "updated_at", "updated_by")
    fieldsets = (
        ("SEO kontrol listesi", {
            "fields": ("seo_checklist", "page_link"),
            "description": "Son kaydedilen içeriğe göre hesaplanır. Uyarılar kaydı engellemez; engelleyen kurallar "
                           "(etiket, alt metni, başlık sırası) formda hata olarak görünür. Sayfada her zaman TEK H1 vardır: yazının başlığı.",
        }),
        ("Başlık (H1) ve adres", {"fields": ("eyebrow", "title", "title_accent", "slug", "primary_keyword")}),
        ("Google sonuçları", {"fields": ("seo_title", "meta_description")}),
        ("Özet ve kapak", {"fields": ("excerpt", "cover_image", "cover_alt")}),
        ("Yayın", {"fields": ("status", "published_at", "author_name", "noindex", "canonical_override")}),
        ("İlgili ürünler (iç bağlantı)", {"fields": ("related_products",)}),
        ("Kayıt bilgisi", {"fields": ("updated_at", "updated_by")}),
    )

    class Media:
        js = ("vendor/js/admin-seo-counter.js",)

    # --- liste ---
    @admin.display(description="Durum", ordering="status")
    def status_label(self, obj):
        if obj.status == BlogPost.PUBLISHED and not obj.is_live:
            return "Zamanlanmış"
        return obj.get_status_display().split(" (")[0]

    @admin.display(description="SEO uyarı")
    def seo_warnings(self, obj):
        n = sum(1 for lvl, _ in analyze_post(obj) if lvl != _OK)
        color = "#1a7f4b" if n == 0 else "#b45309"
        return format_html('<b style="color:{}">{}</b>', color, "✓" if n == 0 else n)

    @admin.display(description="Sayfa")
    def open_page(self, obj):
        return format_html('<a href="{}" target="_blank" rel="noopener">Aç</a>', obj.get_absolute_url())

    # --- form alanları ---
    @admin.display(description="Kontroller")
    def seo_checklist(self, obj):
        if not obj or not obj.pk:
            return "Yazıyı ilk kez kaydettikten sonra kontrol listesi burada görünür."
        return _checklist_html(analyze_post(obj))

    @admin.display(description="Sayfa")
    def page_link(self, obj):
        if not obj or not obj.pk:
            return "-"
        label = "Yazıyı yeni sekmede aç" if obj.is_live else "Taslak önizlemesini aç (sadece siz görürsünüz)"
        return format_html('<a href="{}" target="_blank" rel="noopener">{}</a>', obj.get_absolute_url(), label)

    # --- kayıt ---
    def save_model(self, request, obj, form, change):
        obj.updated_by = request.user
        old_slug = form.initial.get("slug") if change else None
        super().save_model(request, obj, form, change)
        if change and old_slug and "slug" in form.changed_data and old_slug != obj.slug:
            BlogOldSlug.objects.filter(slug=obj.slug, post=obj).delete()   # eski adrese geri dönüldüyse yönlendirmeyi kaldır
            BlogOldSlug.objects.get_or_create(slug=old_slug, defaults={"post": obj})

    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)
        warns = [m for lvl, m in analyze_post(form.instance) if lvl != _OK]
        for m in warns:
            messages.warning(request, f"SEO uyarısı: {m}")
        if not warns:
            messages.success(request, "SEO kontrol listesindeki tüm kurallar sağlandı.")
