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

        'Page title', max_length=120, validators=[validate_plain],
        default="Toptan Yapay Çiçek Blog: Rehberler ve İpuçları | ASPIZ FLOWERS",
        help_text='Title shown in Google results. Ideal: 30-60 characters, including the main keyword.',
    )
    meta_description = models.CharField(
        'Meta description', max_length=320, validators=[validate_plain],
        default="Toptan yapay çiçek ve yapay bitki alımı, ürün seçimi, bakım ve dekorasyon üzerine ASPIZ FLOWERS rehberleri ve blog yazıları.",
        help_text='Ideal: 120-160 characters.',
    )
    primary_keyword = models.CharField(
        'Main keyword', max_length=100, default="toptan yapay çiçek", validators=[validate_plain],
        help_text='Only for the SEO checklist, not shown on the page.',
    )
    eyebrow = models.CharField(
        'Eyebrow label', max_length=40, blank=True, default="TOPTAN REHBER", validators=[validate_plain],
        help_text='Small spaced text above the H1. Optional; not counted as a heading.',
    )
    h1 = models.CharField(
        'H1 heading', max_length=200, validators=[validate_plain],
        default="Toptan Yapay Çiçek Rehberleri ve Blog",
        help_text='The only H1 on the blog list page. Ideal: 20-70 characters.',
    )
    h1_accent = models.CharField(
        'H1 highlighted part', max_length=100, blank=True, default="Yapay Çiçek", validators=[validate_plain],
        help_text='Part shown in gold italics inside the H1; must appear in the H1 exactly. Optional.',
    )
    intro = models.TextField(
        'Intro text (below H1)', validators=[validate_seo_text],
        default=("ASPIZ FLOWERS blogunda toptan yapay çiçek ve yapay bitki alımı, ürün seçimi, bakım ve dekorasyon "
                 "konularında işletmelere yönelik rehberler yayınlıyoruz. Çiçekçiler, dekorasyon firmaları ve "
                 "mağazalar için hazırlanan bu yazılar, ürün gruplarını daha bilinçli değerlendirmenize yardımcı olur."),
        help_text='Short paragraph at the top of the list page (40+ words recommended). Tags: &lt;strong&gt; &lt;em&gt; &lt;mark&gt;',
    )
    updated_at = models.DateTimeField('Last updated', auto_now=True)

    class Meta:
        verbose_name = 'Blog page SEO settings'
        verbose_name_plural = 'Blog page SEO settings'

    def __str__(self):
        return 'Blog page SEO settings'


    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    def clean(self):
        if self.h1_accent and self.h1_accent not in self.h1:

            raise ValidationError({"h1_accent": 'The highlighted part must appear in the H1 exactly.'})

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

    STATUS_CHOICES = [(DRAFT, 'Draft (not visible on site)'), (PUBLISHED, 'Published')]

    title = models.CharField(
        'H1 heading', max_length=120, validators=[validate_plain],
        help_text="The post's only H1. Ideal: 30-70 characters, main keyword near the start.",
    )
    title_accent = models.CharField(
        'H1 highlighted part', max_length=100, blank=True, validators=[validate_plain],
        help_text='Part shown in gold italics inside the H1; must appear in the title exactly. Optional.',
    )
    eyebrow = models.CharField(
        'Eyebrow label', max_length=40, blank=True, default="TOPTAN REHBER", validators=[validate_plain],
        help_text='Small spaced text above the H1. Optional; not counted as a heading.',
    )
    slug = models.SlugField(
        "URL (slug)", max_length=80, unique=True, blank=True, allow_unicode=False,
        help_text='URL: /blog/<slug>/. Generated from the title if empty. Keep it short, lowercase, hyphenated, with the main keyword.',
    )
    primary_keyword = models.CharField(
        'Main keyword', max_length=100, validators=[validate_plain],
        help_text='Keyword this post targets. Not shown on the page; used by the SEO checklist.',
    )
    seo_title = models.CharField(
        'Page title', max_length=120, blank=True, validators=[validate_plain],
        help_text="Title shown in Google. Ideal: 30-60 characters. If empty, 'H1 | ASPIZ FLOWERS' is used.",
    )
    meta_description = models.CharField(
        'Meta description', max_length=320, blank=True, validators=[validate_plain],
        help_text='Shown under the title in Google. Ideal: 120-160 characters with the main keyword. Summary is used if empty.',
    )
    excerpt = models.TextField(
        'Summary', max_length=400, validators=[validate_seo_text],
        help_text='1-2 sentences shown on the list page and post intro (max 400 characters).',
    )
    cover_image = models.ImageField(
        'Cover image', upload_to="blog/%Y/%m/", blank=True, validators=[validate_image_size],
        width_field="cover_width", height_field="cover_height",
        help_text='Recommended ratio 16:9 (e.g. 1600x900). Converted to WEBP and resized; also used as the share (OG) image.',

    )
    cover_width = models.PositiveIntegerField(null=True, blank=True, editable=False)
    cover_height = models.PositiveIntegerField(null=True, blank=True, editable=False)
    cover_alt = models.CharField(
        "Kapak alt metni", max_length=125, blank=True, validators=[validate_plain],

        help_text='Short description of the image (for screen readers and Google). Required with a cover image. Max 125 characters.',

    )
    author_name = models.CharField("Yazar", max_length=80, default="ASPIZ FLOWERS", validators=[validate_plain])
    status = models.CharField("Durum", max_length=10, choices=STATUS_CHOICES, default=DRAFT)
    published_at = models.DateTimeField(

        'Publish date', null=True, blank=True,
        help_text='If empty, the current time is set when published. A future date keeps the post hidden until then.',
    )
    noindex = models.BooleanField(
        'Hide from Google (noindex)', default=False,
        help_text='If checked, the page opens but is excluded from search results and the sitemap.',
    )
    canonical_override = models.CharField(
        "Canonical adres (opsiyonel)", max_length=300, blank=True, validators=[validate_link],
        help_text='Usually leave empty. If the original is at another URL, enter it (https://...).',
    )
    related_products = models.ManyToManyField(
        "products.Product", blank=True, related_name="blog_posts", verbose_name='Related products',
        help_text='Shown as link cards at the end of the post (internal links help SEO).',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField('Last updated', auto_now=True)

    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, editable=False,
        on_delete=models.SET_NULL, related_name="+",
    )

    objects = BlogPostQuerySet.as_manager()

    class Meta:
        ordering = ["-published_at", "-created_at"]

        verbose_name = 'blog post'
        verbose_name_plural = 'blog posts'


    def __str__(self):
        return self.title

    # ---------- doğrulama / kayıt ----------
    def clean(self):
        errors = {}
        if self.cover_image and not self.cover_alt.strip():

            errors["cover_alt"] = 'Alt text is required for the cover image.'
        if self.cover_alt and not self.cover_image:
            errors["cover_alt"] = 'Do not enter alt text without a cover image.'
        if self.title_accent and self.title_accent not in self.title:
            errors["title_accent"] = 'The highlighted part must appear in the H1 exactly.'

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

        (H2, 'H2 heading (main section)'),
        (H3, 'H3 heading (subsection)'),
        (P, "Paragraf"),
        (UL, "Madde listesi"),
        (OL, 'Numbered list'),
        (IMG, 'Image'),
        (QUOTE, 'Quote / highlight box'),
    ]

    post = models.ForeignKey(BlogPost, on_delete=models.CASCADE, related_name="blocks")
    kind = models.CharField('Type', max_length=5, choices=KIND_CHOICES, default=P)
    text = models.TextField(
        'Text', blank=True,
        help_text='Plain text in headings. Separate paragraphs with a blank line; &lt;strong&gt; &lt;em&gt; &lt;mark&gt; allowed.',
    )
    image = models.ImageField(
        'Image', upload_to="blog/%Y/%m/", blank=True, validators=[validate_image_size],
        width_field="image_width", height_field="image_height",
        help_text="Only for the 'Image' type. Converted to WEBP; file name is made from the alt text.",

    )
    image_width = models.PositiveIntegerField(null=True, blank=True, editable=False)
    image_height = models.PositiveIntegerField(null=True, blank=True, editable=False)
    alt = models.CharField(

        'Alt text', max_length=125, blank=True, validators=[validate_plain],
        help_text="Required for the 'Image' type. Short description of the image (max 125 characters).",
    )
    caption = models.CharField('Image caption (optional)', max_length=200, blank=True, validators=[validate_plain])
    order = models.PositiveIntegerField('Order', default=0, help_text='Smaller numbers come first (using 10, 20, 30 makes inserting easier).')

    class Meta:
        ordering = ["order", "id"]
        verbose_name = 'content block'
        verbose_name_plural = 'Post content (blocks)'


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

                raise ValidationError({"text": 'Heading text cannot be empty.'})
            if len(text) > 120:
                raise ValidationError({"text": 'Heading can be at most 120 characters.'})

            try:
                validate_plain(text)
            except ValidationError as e:
                raise ValidationError({"text": e.messages})
        elif k in (self.P, self.QUOTE, self.UL, self.OL):
            if not text:

                raise ValidationError({"text": 'Text cannot be empty.'})

            try:
                validate_seo_text(text)
            except ValidationError as e:
                raise ValidationError({"text": e.messages})
        elif k == self.IMG:
            if not self.image:

                raise ValidationError({"image": 'The image type requires an image.'})
            if not (self.alt or "").strip():
                raise ValidationError({"alt": 'Alt text is required for the image.'})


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

        verbose_name = 'old URL (redirect)'
        verbose_name_plural = 'old URLs (redirects)'


    def __str__(self):
        return self.slug
