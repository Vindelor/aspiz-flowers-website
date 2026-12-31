import io
import os
from urllib.parse import quote

from django.conf import settings
from django.core.files.base import ContentFile
from django.db import models
from django.urls import reverse
from PIL import Image, ImageOps

from apps.products.models import validate_image_size

from .seo_html import validate_link, validate_plain, validate_seo_text

# Card photos are shown at ~140px wide (cards) / ~420px wide (card page), so
# phone-sized originals are shrunk once at upload time (same idea as
# ProductImage._compress) to keep the homepage fast.
CARD_MAX_SIZE = (1080, 1920)
AVATAR_MAX_SIZE = (240, 240)


class StoryCard(models.Model):
    """
    Small Instagram-story-style card shown in a horizontal row under the
    homepage banner. Image only (no name / price). Clicking a card opens
    WhatsApp with a ready message that includes the card's own page link.
    """

    image = models.ImageField(
        upload_to="stories/%Y/%m/",
        validators=[validate_image_size],
        help_text="Main card image. Best ratio is 9:16 (vertical), e.g. 1080x1920.",
    )
    avatar = models.ImageField(
        upload_to="stories/avatars/%Y/%m/",
        blank=True,
        null=True,
        validators=[validate_image_size],
        help_text="Optional. Small circle image at the bottom of the card. "
                  "If empty, the card image itself is used.",
    )
    category = models.ForeignKey(
        "products.Category",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="story_cards",
        help_text="Pick the category this card is about. Its icon becomes the small circle on the card and its name is shown under the card.",
    )
    admin_label = models.CharField(
        max_length=100,
        blank=True,
        help_text="Optional. Short name to recognise the card in the admin list. "
                  "Also used as the image alt text on the site.",
    )
    whatsapp_message = models.CharField(
        max_length=300,
        blank=True,
        help_text="Optional. Custom WhatsApp message. The card link is added automatically.",
    )
    order = models.PositiveIntegerField(
        default=0,
        help_text="Smaller number = shown first.",
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["order", "-created_at"]
        verbose_name = "story card"
        verbose_name_plural = "story cards"

    def __str__(self):
        return self.admin_label or f"Story card #{self.pk}"

    @staticmethod
    def _compress(field_file, max_size):
        """Re-encode a freshly uploaded image as WEBP, downsized to max_size."""
        img = ImageOps.exif_transpose(Image.open(field_file))  # fix sideways phone photos
        has_alpha = img.mode in ("RGBA", "LA", "PA") or (
            img.mode == "P" and "transparency" in img.info
        )
        img = img.convert("RGBA" if has_alpha else "RGB")
        img.thumbnail(max_size, Image.LANCZOS)
        buffer = io.BytesIO()
        img.save(buffer, format="WEBP", quality=82, method=4)
        base = os.path.basename(field_file.name).rsplit(".", 1)[0]
        field_file.save(f"{base}.webp", ContentFile(buffer.getvalue()), save=False)

    def save(self, *args, **kwargs):
        # Only compress files that were just uploaded (not yet stored); a plain
        # re-save of an existing card leaves its stored files alone.
        if self.image and not self.image._committed:
            self._compress(self.image, CARD_MAX_SIZE)
        if self.avatar and not self.avatar._committed:
            self._compress(self.avatar, AVATAR_MAX_SIZE)
        super().save(*args, **kwargs)

    @property
    def circle_image(self):
        return self.avatar or self.image

    DEFAULT_WHATSAPP_MESSAGE = "Merhaba, bu ürünü gördüm, bilgi almak istiyorum:"

    def get_absolute_url(self):
        return reverse("core:story_detail", args=[self.pk])

    @property
    def public_url(self):
        """Full link of this card's own page (goes inside the WhatsApp message)."""
        return settings.SITE_BASE_URL.rstrip("/") + self.get_absolute_url()

    @property
    def whatsapp_link(self):
        """wa.me link to the shop's WhatsApp with a ready message + this card's page link."""
        phone = "".join(ch for ch in (settings.WHATSAPP_ADMIN_PHONE or "") if ch.isdigit())
        text = f"{self.whatsapp_message.strip() or self.DEFAULT_WHATSAPP_MESSAGE}\n{self.public_url}"
        return f"https://wa.me/{phone}?text={quote(text)}"

    @property
    def public_image_url(self):
        """Absolute image URL for link previews (og:image)."""

        return settings.SITE_BASE_URL.rstrip("/") + self.image.url

class HeroBanner(models.Model):
    """
    Dekor fotoğrafı bannerı (ana sayfada kategorilerin altında). Fotoğraflar
    otomatik döner; yanındaki tek kartlı alanda, bu fotoğrafta kullanılan
    ürünler (kendi ürün kartlarımız) sırayla gösterilir.
    """

    image = models.ImageField(
        upload_to="hero/%Y/%m/",
        validators=[validate_image_size],
        help_text='Decor photo. Best ratio 16:9 (e.g. 1344x756).',
    )
    title = models.CharField(max_length=80, help_text='Short caption on the photo. Also used as its alt text.')
    subtitle = models.CharField(max_length=140, blank=True, help_text='Optional short description.')
    link_url = models.CharField(
        max_length=300, blank=True,
        help_text="If empty, links to the 'All products' page.",
    )
    products = models.ManyToManyField(
        "products.Product", blank=True, related_name="hero_banners",
        help_text='Products used in this photo. Shown one by one as a card beside it.',
    )
    order = models.PositiveIntegerField(default=0, help_text='Smaller numbers are shown first.')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    HERO_MAX_SIZE = (1600, 900)

    class Meta:
        ordering = ["order", "-created_at"]
        verbose_name = "hero banner"
        verbose_name_plural = "hero banners"

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if self.image and not self.image._committed:
            StoryCard._compress(self.image, self.HERO_MAX_SIZE)
        super().save(*args, **kwargs)

    @property
    def url(self):
        return self.link_url or reverse("products:list")


class HomeSeoContent(models.Model):
    """
    Ana sayfadaki SEO metinleri (tek kayıt): sayfa başlığı/açıklaması, H1 + giriş, "Ticari Kullanıma Göre
    Ürün Grupları" başlığı + girişi. H2 bölümleri ve H3 ürün grupları alt kayıtlardır (HomeSeoSection /
    HomeSeoGroup). SEO uzmanı bunları Admin -> "Ana sayfa SEO içeriği" ekranından düzenler.
    """

    seo_title = models.CharField(
        'Page title', max_length=120, blank=True, validators=[validate_plain],
        help_text='Title shown in Google results. Ideal: 30-60 characters with the main keyword. Default is used if empty.',
    )
    meta_description = models.CharField(
        'Meta description', max_length=320, blank=True, validators=[validate_plain],
        help_text='Description under the title in Google. Ideal: 120-160 characters. Default is used if empty.',
    )
    primary_keyword = models.CharField(
        'Main keyword', max_length=100, default="toptan yapay çiçek", validators=[validate_plain],
        help_text='Only for the SEO checklist, not shown on the page. Checks its use in H1, intro and headings.',
    )
    h1 = models.CharField(
        'H1 heading', max_length=200, validators=[validate_plain],
        help_text="The page's only H1. Ideal: 20-80 characters with the main keyword. No tags.",
    )
    h1_accent = models.CharField(
        'H1 highlighted part', max_length=100, blank=True, validators=[validate_plain],
        help_text='Part shown in gold italics inside the H1. Must appear in the H1 exactly. Optional.',
    )
    lead = models.TextField(
        'Intro text (below H1)', validators=[validate_seo_text],
        help_text='Always-visible paragraph below the H1. Ideal: 40+ words, main keyword in the first sentences.',
    )
    groups_h2 = models.CharField(
        'Product groups H2 heading', max_length=200, validators=[validate_plain],
        help_text='H2 heading above the product groups (H3).',
    )
    groups_h2_accent = models.CharField(
        'Product groups H2 highlighted part', max_length=100, blank=True, validators=[validate_plain],
        help_text='Part shown in gold italics inside the H2; must appear in the H2 exactly.',
    )
    groups_intro = models.TextField(
        'Product groups intro text', validators=[validate_seo_text],
        help_text='Short paragraph above the product groups. Same tags allowed.',
    )
    updated_at = models.DateTimeField('Last updated', auto_now=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, editable=False,
        on_delete=models.SET_NULL, related_name="+", verbose_name='Last updated by',
    )

    class Meta:
        verbose_name = 'Home page SEO content'
        verbose_name_plural = 'Home page SEO content'

    def __str__(self):
        return 'Home page SEO content'

    def save(self, *args, **kwargs):
        self.pk = 1  # tek kayıt
        super().save(*args, **kwargs)

    def clean(self):
        from django.core.exceptions import ValidationError
        errors = {}
        if self.h1_accent and self.h1_accent not in self.h1:
            errors["h1_accent"] = 'The highlighted part must appear in the H1 exactly.'
        if self.groups_h2_accent and self.groups_h2_accent not in self.groups_h2:
            errors["groups_h2_accent"] = 'The highlighted part must appear in the H2 exactly.'
        if errors:
            raise ValidationError(errors)

    @staticmethod
    def _split(text, accent):
        if accent and accent in text:
            before, _, after = text.partition(accent)
            return before, accent, after
        return text, "", ""

    @property
    def h1_parts(self):
        return self._split(self.h1, self.h1_accent)

    @property
    def groups_h2_parts(self):
        return self._split(self.groups_h2, self.groups_h2_accent)

    @classmethod
    def load(cls):
        """Tek kaydı döndürür; yoksa sitenin mevcut metinleriyle oluşturur."""
        obj, created = cls.objects.get_or_create(pk=1, defaults=cls._defaults())
        if created:
            from .seo_defaults import DEFAULT_CONTENT as D
            for i, sec in enumerate(D["sections"]):
                HomeSeoSection.objects.create(seo=obj, order=i, **sec)
            for i, grp in enumerate(D["groups"]):
                HomeSeoGroup.objects.create(seo=obj, order=i, **grp)
        return obj

    @staticmethod
    def _defaults():
        from .seo_defaults import DEFAULT_CONTENT as D
        keys = ("seo_title", "meta_description", "primary_keyword", "h1", "h1_accent", "lead",
                "groups_h2", "groups_h2_accent", "groups_intro")
        return {k: D[k] for k in keys}


class HomeSeoSection(models.Model):
    """H1’in altındaki H2 bölümlerinden biri (başlık + açılır metin). Metin HTML’de durur, display:none yoktur."""

    seo = models.ForeignKey(HomeSeoContent, on_delete=models.CASCADE, related_name="sections")
    heading = models.CharField(
        'H2 heading', max_length=200, validators=[validate_plain],
        help_text="This section's H2 heading. Each must be unique; no tags.",
    )
    body = models.TextField(
        'Text', validators=[validate_seo_text],
        help_text='Separate paragraphs with a blank line. Ideal: at least 60 words. &lt;strong&gt; &lt;em&gt; &lt;mark&gt; allowed.',
    )
    order = models.PositiveIntegerField('Order', default=0, help_text='Smaller numbers are shown first.')
    is_active = models.BooleanField('Published', default=True)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = 'H2 section'
        verbose_name_plural = 'H2 sections (below H1)'

    def __str__(self):
        return self.heading


class HomeSeoGroup(models.Model):
    """"Ticari Kullanıma Göre Ürün Grupları" altındaki H3 gruplarından biri."""

    seo = models.ForeignKey(HomeSeoContent, on_delete=models.CASCADE, related_name="groups")
    title = models.CharField(
        'H3 heading', max_length=120, validators=[validate_plain],
        help_text='Group name (H3). The heading links to the link below or the category.',
    )
    description = models.TextField(
        'Description', validators=[validate_seo_text],
        help_text='Short text that opens below the heading. Ideal: at least 15 words. &lt;strong&gt; &lt;em&gt; &lt;mark&gt; allowed.',
    )
    link_url = models.CharField(
        "Link (opsiyonel)", max_length=300, blank=True, validators=[validate_link],
        help_text='If empty, goes to the first category whose name contains one of the words below, otherwise "All products".',
    )
    keywords = models.CharField(
        'Category matching words', max_length=300, blank=True,
        help_text='Comma separated. Used to find the right category when the link is empty; not shown on the page.',
    )
    order = models.PositiveIntegerField('Order', default=0, help_text='Smaller numbers are shown first.')
    is_active = models.BooleanField('Published', default=True)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = 'H3 product group'
        verbose_name_plural = 'H3 product groups'

    def __str__(self):
        return self.title

    @property
    def keyword_list(self):
        return [k.strip().lower() for k in self.keywords.split(",") if k.strip()]



class Faq(models.Model):
    question = models.CharField('Question', max_length=200)
    answer = models.TextField('Answer')
    order = models.PositiveIntegerField('Order', default=0)
    is_active = models.BooleanField('Published', default=True)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = 'FAQ'
        verbose_name_plural = 'FAQs'

    def __str__(self):
        return self.question


class Review(models.Model):
    user = models.OneToOneField("accounts.User", on_delete=models.CASCADE, related_name="review", verbose_name='User')
    text = models.TextField("Yorum", max_length=500)
    rating = models.PositiveSmallIntegerField('Rating', choices=[(i, str(i)) for i in range(1, 6)], default=5)
    is_approved = models.BooleanField('Approved', default=False)
    updated_at = models.DateTimeField('Date', auto_now=True)

    class Meta:
        ordering = ["-updated_at"]
        verbose_name = 'Customer review'
        verbose_name_plural = 'Customer reviews'

    def __str__(self):
        return f"{self.user} ({self.rating}/5)"

    @property
    def display_name(self):
        # Kullanıcı adı telefon olabilir; sitede asla gösterilmez.
        first, last = self.user.first_name.strip(), self.user.last_name.strip()
        return f"{first} {last[:1] + '.' if last else ''}".strip() or "Müşterimiz"
