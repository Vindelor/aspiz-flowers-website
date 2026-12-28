import re

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse
from django.utils import timezone

from apps.core.seo_html import plain_text, validate_link, validate_plain, validate_seo_text
from apps.products.models import turkish_slugify, validate_image_size

from .images import CONTENT_MAX, COVER_MAX, compress


def _split_accent(text, accent):
    """('önce ', 'vurgu', ' sonra') — vurgu yoksa tüm metin 'önce' kısmında döner."""
    if accent and accent in text:
        before, _, after = text.partition(accent)
        return before, accent, after
    return text, "", ""


class BlogSettings(models.Model):
    """/blog/ liste sayfasının SEO alanları (tek kayıt): title, meta, H1, giriş metni."""

    seo_title = models.CharField(
        "Sayfa başlığı (title)", max_length=120, validators=[validate_plain],
        default="Toptan Yapay Çiçek Blog: Rehberler ve İpuçları | ASPIZ FLOWERS",
        help_text="Google sonuçlarında görünen başlık. İdeal: 30-60 karakter, ana anahtar kelimeyi içersin.",
    )
    meta_description = models.CharField(
        "Meta açıklama", max_length=320, validators=[validate_plain],
        default="Toptan yapay çiçek ve yapay bitki alımı, ürün seçimi, bakım ve dekorasyon üzerine ASPIZ FLOWERS rehberleri ve blog yazıları.",
        help_text="İdeal: 120-160 karakter.",
    )
    primary_keyword = models.CharField(
        "Ana anahtar kelime", max_length=100, default="toptan yapay çiçek", validators=[validate_plain],
        help_text="Sadece SEO kontrol listesi içindir, sayfada görünmez.",
    )
    eyebrow = models.CharField(
        "Üst etiket", max_length=40, blank=True, default="TOPTAN REHBER", validators=[validate_plain],
        help_text="H1’in üstündeki küçük, harf aralıklı yazı (ör. TOPTAN REHBER). Boş bırakılabilir; başlık sayılmaz.",
    )
    h1 = models.CharField(
        "H1 başlığı", max_length=200, validators=[validate_plain],
        default="Toptan Yapay Çiçek Rehberleri ve Blog",
        help_text="Blog liste sayfasındaki TEK H1. İdeal: 20-70 karakter.",
    )
    h1_accent = models.CharField(
        "H1 vurgulu kısım", max_length=100, blank=True, default="Yapay Çiçek", validators=[validate_plain],
        help_text="H1 içinde altın renkli italik görünecek kısım; H1’de aynen geçmelidir. Boş bırakılabilir.",
    )
    intro = models.TextField(
        "Giriş metni (H1 altı)", validators=[validate_seo_text],
        default=("ASPIZ FLOWERS blogunda toptan yapay çiçek ve yapay bitki alımı, ürün seçimi, bakım ve dekorasyon "
                 "konularında işletmelere yönelik rehberler yayınlıyoruz. Çiçekçiler, dekorasyon firmaları ve "
                 "mağazalar için hazırlanan bu yazılar, ürün gruplarını daha bilinçli değerlendirmenize yardımcı olur."),
        help_text="Liste sayfasının üstündeki kısa paragraf (40+ kelime önerilir). Etiketler: "
                  "&lt;strong&gt; &lt;em&gt; &lt;mark&gt; &lt;a href&gt; &lt;br&gt;.",
    )
    updated_at = models.DateTimeField("Son güncelleme", auto_now=True)

    class Meta:
        verbose_name = "Blog sayfası SEO ayarları"
        verbose_name_plural = "Blog sayfası SEO ayarları"

    def __str__(self):
        return "Blog sayfası SEO ayarları"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    def clean(self):
        if self.h1_accent and self.h1_accent not in self.h1:
            raise ValidationError({"h1_accent": "Vurgulu kısım H1 içinde aynen geçmelidir."})

    @property
    def h1_parts(self):
        return _split_accent(self.h1, self.h1_accent)

    @classmethod
    def load(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class BlogPostQuerySet(models.QuerySet):
    def live(self):
        return self.filter(status=BlogPost.PUBLISHED, published_at__lte=timezone.now())


class BlogPost(models.Model):
    DRAFT, PUBLISHED = "draft", "published"
    STATUS_CHOICES = [(DRAFT, "Taslak (sitede görünmez)"), (PUBLISHED, "Yayında")]

    title = models.CharField(
        "H1 başlığı", max_length=120, validators=[validate_plain],
        help_text="Yazının TEK H1 başlığı (sayfada başka H1 olmaz). İdeal: 30-70 karakter, ana anahtar kelime başa yakın olsun.",
    )
    title_accent = models.CharField(
        "H1 vurgulu kısım", max_length=100, blank=True, validators=[validate_plain],
        help_text="H1 içinde altın renkli italik görünecek kısım (ör. Yapay Gül); başlıkta aynen geçmelidir. Boş bırakılabilir.",
    )
    eyebrow = models.CharField(
        "Üst etiket", max_length=40, blank=True, default="TOPTAN REHBER", validators=[validate_plain],
        help_text="H1’in üstündeki küçük, harf aralıklı yazı (ör. TOPTAN REHBER). Boş bırakılabilir; başlık sayılmaz.",
    )
    slug = models.SlugField(
        "URL (slug)", max_length=80, unique=True, blank=True, allow_unicode=False,
        help_text="Adres: /blog/<slug>/. Boş bırakılırsa başlıktan üretilir. Kısa, küçük harf, tire ile, ana kelimeyi içersin. "
                  "Yayından sonra değiştirirseniz eski adres otomatik 301 ile yeniye yönlenir.",
    )
    primary_keyword = models.CharField(
        "Ana anahtar kelime", max_length=100, validators=[validate_plain],
        help_text="Bu yazının hedeflediği kelime (ör. toptan yapay gül). Sayfada görünmez; SEO kontrol listesi bununla çalışır.",
    )
    seo_title = models.CharField(
        "Sayfa başlığı (title)", max_length=120, blank=True, validators=[validate_plain],
        help_text="Google'da görünen başlık. İdeal: 30-60 karakter. Boşsa 'H1 | ASPIZ FLOWERS' kullanılır.",
    )
    meta_description = models.CharField(
        "Meta açıklama", max_length=320, blank=True, validators=[validate_plain],
        help_text="Google'da başlığın altında görünür. İdeal: 120-160 karakter, ana kelime geçsin. Boşsa özet kullanılır.",
    )
    excerpt = models.TextField(
        "Özet", max_length=400, validators=[validate_seo_text],
        help_text="Liste sayfasında ve yazının girişinde görünen 1-2 cümle (en fazla 400 karakter).",
    )
    cover_image = models.ImageField(
        "Kapak görseli", upload_to="blog/%Y/%m/", blank=True, validators=[validate_image_size],
        width_field="cover_width", height_field="cover_height",
        help_text="Önerilen oran 16:9 (ör. 1600x900). Otomatik WEBP'e çevrilir ve küçültülür; paylaşım (OG) görseli olarak da kullanılır.",
    )
    cover_width = models.PositiveIntegerField(null=True, blank=True, editable=False)
    cover_height = models.PositiveIntegerField(null=True, blank=True, editable=False)
    cover_alt = models.CharField(
        "Kapak alt metni", max_length=125, blank=True, validators=[validate_plain],
        help_text="Görseli anlatan kısa cümle (görme engelliler ve Google için). Kapak görseli varsa zorunlu. En fazla 125 karakter.",
    )
    author_name = models.CharField("Yazar", max_length=80, default="ASPIZ FLOWERS", validators=[validate_plain])
    status = models.CharField("Durum", max_length=10, choices=STATUS_CHOICES, default=DRAFT)
    published_at = models.DateTimeField(
        "Yayın tarihi", null=True, blank=True,
        help_text="Boşsa 'Yayında' yapıldığında şimdiki zaman yazılır. İleri bir tarih verirseniz o zamana kadar sitede görünmez (zamanlanmış yayın).",
    )
    noindex = models.BooleanField(
        "Google'da gösterme (noindex)", default=False,
        help_text="İşaretlenirse sayfa açılır ama arama sonuçlarına ve sitemap'e girmez.",
    )
    canonical_override = models.CharField(
        "Canonical adres (opsiyonel)", max_length=300, blank=True, validators=[validate_link],
        help_text="Normalde boş bırakın. Aynı içerik başka bir adreste asıl sürümse o adresi (https://... ) yazın.",
    )
    related_products = models.ManyToManyField(
        "products.Product", blank=True, related_name="blog_posts", verbose_name="İlgili ürünler",
        help_text="Yazının sonunda link kartı olarak gösterilir (site içi bağlantı = SEO için önemli).",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField("Son güncelleme", auto_now=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, editable=False,
        on_delete=models.SET_NULL, related_name="+",
    )

    objects = BlogPostQuerySet.as_manager()

    class Meta:
        ordering = ["-published_at", "-created_at"]
        verbose_name = "blog yazısı"
        verbose_name_plural = "blog yazıları"

    def __str__(self):
        return self.title

    # ---------- doğrulama / kayıt ----------
    def clean(self):
        errors = {}
        if self.cover_image and not self.cover_alt.strip():
            errors["cover_alt"] = "Kapak görseli için alt metni zorunludur."
        if self.cover_alt and not self.cover_image:
            errors["cover_alt"] = "Kapak görseli yokken alt metni girilmez."
        if self.title_accent and self.title_accent not in self.title:
            errors["title_accent"] = "Vurgulu kısım H1 içinde aynen geçmelidir."
        if errors:
            raise ValidationError(errors)

    def _unique_slug(self):
        base = (turkish_slugify(self.title)[:70].strip("-")) or "yazi"
        slug, n = base, 2
        while BlogPost.objects.filter(slug=slug).exclude(pk=self.pk).exists():
            slug, n = f"{base}-{n}", n + 1
        return slug

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = self._unique_slug()
        if self.status == self.PUBLISHED and not self.published_at:
            self.published_at = timezone.now()
        if self.cover_image and not self.cover_image._committed:
            compress(self.cover_image, COVER_MAX, self.cover_alt or self.title)
            self._meta.get_field("cover_image").update_dimension_fields(self, force=True)   # width/height yeni dosyaya göre
        super().save(*args, **kwargs)

    # ---------- özellikler ----------
    @property
    def is_live(self):
        return self.status == self.PUBLISHED and bool(self.published_at) and self.published_at <= timezone.now()

    def get_absolute_url(self):
        return reverse("blog:detail", args=[self.slug])

    @property
    def title_parts(self):
        return _split_accent(self.title, self.title_accent)

    @property
    def canonical_url(self):
        return self.canonical_override or (settings.SITE_BASE_URL.rstrip("/") + self.get_absolute_url())

    @property
    def effective_seo_title(self):
        return self.seo_title or f"{self.title} | ASPIZ FLOWERS"

    @property
    def effective_description(self):
        return self.meta_description or plain_text(self.excerpt)[:160]

    def blocks_for_render(self):
        """Şablon için bloklar: başlıklara benzersiz id (içindekiler tablosu / bağlantılar) eklenir."""
        used, out = set(), []
        for b in self.blocks.all():
            item = {"kind": b.kind, "text": b.text, "items": b.items, "alt": b.alt, "caption": b.caption,
                    "image": b.image, "width": b.image_width, "height": b.image_height, "id": ""}
            if b.kind in (BlogBlock.H2, BlogBlock.H3):
                base = turkish_slugify(b.text)[:60].strip("-") or "bolum"
                slug, n = base, 2
                while slug in used:
                    slug, n = f"{base}-{n}", n + 1
                used.add(slug)
                item["id"] = slug
            out.append(item)
        return out

    @property
    def toc(self):
        return [{"id": b["id"], "text": b["text"]} for b in self.blocks_for_render() if b["kind"] == BlogBlock.H2]

    @property
    def full_text(self):
        parts = [self.title, self.excerpt]
        for b in self.blocks.all():
            parts.append(b.text)
        return " ".join(parts)

    @property
    def word_count(self):
        return len(re.findall(r"\w+", plain_text(" ".join(b.text for b in self.blocks.all())), flags=re.UNICODE))

    @property
    def reading_minutes(self):
        return max(1, round(self.word_count / 200))


class BlogBlock(models.Model):
    """
    Yazının gövdesi, sıralı bloklardan oluşur. Başlık hiyerarşisi (H1 -> H2 -> H3) bu yapıyla zorunlu kalır:
    H1 yazının başlığıdır; gövdede yalnızca H2/H3 eklenebilir, H3 bir H2'den sonra gelmelidir.
    """

    H2, H3, P, UL, OL, IMG, QUOTE = "h2", "h3", "p", "ul", "ol", "img", "quote"
    KIND_CHOICES = [
        (H2, "H2 başlık (ana bölüm)"),
        (H3, "H3 başlık (alt bölüm)"),
        (P, "Paragraf"),
        (UL, "Madde listesi"),
        (OL, "Numaralı liste"),
        (IMG, "Görsel"),
        (QUOTE, "Alıntı / vurgu kutusu"),
    ]

    post = models.ForeignKey(BlogPost, on_delete=models.CASCADE, related_name="blocks")
    kind = models.CharField("Tür", max_length=5, choices=KIND_CHOICES, default=P)
    text = models.TextField(
        "Metin", blank=True,
        help_text="Başlıklarda düz metin. Paragraf/alıntıda boş satırla paragraf ayırın; &lt;strong&gt; &lt;em&gt; &lt;mark&gt; "
                  "&lt;a href=&quot;/...&quot;&gt; &lt;br&gt; kullanılabilir. Listelerde HER SATIR bir madde olur.",
    )
    image = models.ImageField(
        "Görsel", upload_to="blog/%Y/%m/", blank=True, validators=[validate_image_size],
        width_field="image_width", height_field="image_height",
        help_text="Sadece 'Görsel' türünde. Otomatik WEBP'e çevrilir; dosya adı alt metninden üretilir.",
    )
    image_width = models.PositiveIntegerField(null=True, blank=True, editable=False)
    image_height = models.PositiveIntegerField(null=True, blank=True, editable=False)
    alt = models.CharField(
        "Alt metni", max_length=125, blank=True, validators=[validate_plain],
        help_text="'Görsel' türünde zorunlu. Görselde ne olduğunu anlatan kısa cümle (en fazla 125 karakter).",
    )
    caption = models.CharField("Görsel yazısı (opsiyonel)", max_length=200, blank=True, validators=[validate_plain])
    order = models.PositiveIntegerField("Sıra", default=0, help_text="Küçük sayı önce gelir (10, 20, 30… yazarsanız araya yenisini eklemek kolay olur).")

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "içerik bloğu"
        verbose_name_plural = "Yazı içeriği (bloklar)"

    def __str__(self):
        return f"{self.get_kind_display()}: {plain_text(self.text)[:40]}"

    @property
    def items(self):
        if self.kind not in (self.UL, self.OL):
            return []
        return [ln.strip() for ln in self.text.replace("\r\n", "\n").split("\n") if ln.strip()]

    def clean(self):
        text = (self.text or "").strip()
        k = self.kind
        if k in (self.H2, self.H3):
            if not text:
                raise ValidationError({"text": "Başlık metni boş olamaz."})
            if len(text) > 120:
                raise ValidationError({"text": "Başlık en fazla 120 karakter olabilir."})
            try:
                validate_plain(text)
            except ValidationError as e:
                raise ValidationError({"text": e.messages})
        elif k in (self.P, self.QUOTE, self.UL, self.OL):
            if not text:
                raise ValidationError({"text": "Metin boş olamaz."})
            try:
                validate_seo_text(text)
            except ValidationError as e:
                raise ValidationError({"text": e.messages})
        elif k == self.IMG:
            if not self.image:
                raise ValidationError({"image": "Görsel türünde bir görsel yüklemelisiniz."})
            if not (self.alt or "").strip():
                raise ValidationError({"alt": "Görsel için alt metni zorunludur."})

    def save(self, *args, **kwargs):
        if self.kind != self.IMG:
            self.image = None
            self.alt = self.caption = ""
        if self.image and not self.image._committed:
            compress(self.image, CONTENT_MAX, self.alt or "gorsel")
            self._meta.get_field("image").update_dimension_fields(self, force=True)         # width/height yeni dosyaya göre
        super().save(*args, **kwargs)


class BlogOldSlug(models.Model):
    """Slug değiştirildiğinde eski adres kaydedilir ve 301 ile yeni adrese yönlendirilir (SEO: bağlantı değeri kaybolmaz)."""

    post = models.ForeignKey(BlogPost, on_delete=models.CASCADE, related_name="old_slugs")
    slug = models.SlugField(max_length=80, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "eski adres (yönlendirme)"
        verbose_name_plural = "eski adresler (yönlendirme)"

    def __str__(self):
        return self.slug
