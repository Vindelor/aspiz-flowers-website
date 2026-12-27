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
        help_text="Dekor fotoğrafı. En iyi oran 16:9 (ör. 1344x756).",
    )
    title = models.CharField(max_length=80, help_text="Fotoğraf üstündeki kısa başlık. Aynı zamanda görselin alt metnidir.")
    subtitle = models.CharField(max_length=140, blank=True, help_text="Opsiyonel kısa açıklama.")
    link_url = models.CharField(
        max_length=300, blank=True,
        help_text="Boş bırakılırsa 'Tüm Ürünler' sayfasına gider.",
    )
    products = models.ManyToManyField(
        "products.Product", blank=True, related_name="hero_banners",
        help_text="Bu fotoğrafta kullanılan ürünler. Yanda tek kart olarak sırayla gösterilir.",
    )
    order = models.PositiveIntegerField(default=0, help_text="Küçük sayı önce gösterilir.")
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
        "Sayfa başlığı (title)", max_length=120, blank=True, validators=[validate_plain],
        help_text="Google sonuçlarında görünen başlık. İdeal: 30-60 karakter, ana anahtar kelimeyi içersin. Boşsa varsayılan kullanılır.",
    )
    meta_description = models.CharField(
        "Meta açıklama", max_length=320, blank=True, validators=[validate_plain],
        help_text="Google sonuçlarında başlığın altında görünen açıklama. İdeal: 120-160 karakter. Boşsa varsayılan kullanılır.",
    )
    primary_keyword = models.CharField(
        "Ana anahtar kelime", max_length=100, default="toptan yapay çiçek", validators=[validate_plain],
        help_text="Sadece SEO kontrol listesi içindir, sayfada görünmez. H1, giriş ve başlıklarda geçip geçmediğini denetler.",
    )
    h1 = models.CharField(
        "H1 başlığı", max_length=200, validators=[validate_plain],
        help_text="Sayfadaki TEK H1. İdeal: 20-80 karakter, ana anahtar kelimeyi içersin. Etiket yazmayın.",
    )
    h1_accent = models.CharField(
        "H1 vurgulu kısım", max_length=100, blank=True, validators=[validate_plain],
        help_text="H1 içinde altın renkli italik görünecek kısım. H1’de aynen geçmelidir (ör. Yapay Çiçek). Boş bırakılabilir.",
    )
    lead = models.TextField(
        "Giriş metni (H1 altı)", validators=[validate_seo_text],
        help_text="H1’in altındaki, her zaman görünen paragraf. İdeal: 40+ kelime, ana anahtar kelime ilk cümlelerde geçsin. "
                  "Kullanılabilir etiketler: &lt;strong&gt; &lt;em&gt; &lt;mark&gt; &lt;a href=&quot;/...&quot;&gt; &lt;br&gt;.",
    )
    groups_h2 = models.CharField(
        "Ürün grupları H2 başlığı", max_length=200, validators=[validate_plain],
        help_text="Ürün gruplarının (H3) üstündeki H2 başlığı.",
    )
    groups_h2_accent = models.CharField(
        "Ürün grupları H2 vurgulu kısım", max_length=100, blank=True, validators=[validate_plain],
        help_text="H2 içinde altın renkli italik görünecek kısım; H2’de aynen geçmelidir.",
    )
    groups_intro = models.TextField(
        "Ürün grupları giriş metni", validators=[validate_seo_text],
        help_text="Ürün gruplarının üstündeki kısa paragraf. Aynı etiketler kullanılabilir.",
    )
    updated_at = models.DateTimeField("Son güncelleme", auto_now=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, editable=False,
        on_delete=models.SET_NULL, related_name="+", verbose_name="Son güncelleyen",
    )

    class Meta:
        verbose_name = "Ana sayfa SEO içeriği"
        verbose_name_plural = "Ana sayfa SEO içeriği"

    def __str__(self):
        return "Ana sayfa SEO içeriği"

    def save(self, *args, **kwargs):
        self.pk = 1  # tek kayıt
        super().save(*args, **kwargs)

    def clean(self):
        from django.core.exceptions import ValidationError
        errors = {}
        if self.h1_accent and self.h1_accent not in self.h1:
            errors["h1_accent"] = "Vurgulu kısım H1 içinde aynen geçmelidir."
        if self.groups_h2_accent and self.groups_h2_accent not in self.groups_h2:
            errors["groups_h2_accent"] = "Vurgulu kısım H2 içinde aynen geçmelidir."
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
        "H2 başlığı", max_length=200, validators=[validate_plain],
        help_text="Bu bölümün H2 başlığı. Her başlık benzersiz olmalı; etiket yazmayın.",
    )
    body = models.TextField(
        "Metin", validators=[validate_seo_text],
        help_text="Paragrafları boş satırla ayırın. İdeal: en az 60 kelime. Kullanılabilir etiketler: "
                  "&lt;strong&gt; &lt;em&gt; &lt;mark&gt; &lt;a href=&quot;/...&quot;&gt; &lt;br&gt;. Aynı paragrafı başka yerde tekrar etmeyin.",
    )
    order = models.PositiveIntegerField("Sıra", default=0, help_text="Küçük sayı önce gösterilir.")
    is_active = models.BooleanField("Yayında", default=True)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "H2 bölümü"
        verbose_name_plural = "H2 bölümleri (H1 altı)"

    def __str__(self):
        return self.heading


class HomeSeoGroup(models.Model):
    """"Ticari Kullanıma Göre Ürün Grupları" altındaki H3 gruplarından biri."""

    seo = models.ForeignKey(HomeSeoContent, on_delete=models.CASCADE, related_name="groups")
    title = models.CharField(
        "H3 başlığı", max_length=120, validators=[validate_plain],
        help_text="Grup adı (H3). Başlığa tıklayınca gidilen sayfa aşağıdaki linkten veya kategoriden gelir.",
    )
    description = models.TextField(
        "Açıklama", validators=[validate_seo_text],
        help_text="Başlığın altında açılan kısa metin. İdeal: en az 15 kelime. Kullanılabilir etiketler: &lt;strong&gt; &lt;em&gt; &lt;mark&gt; &lt;a href&gt; &lt;br&gt;.",
    )
    link_url = models.CharField(
        "Link (opsiyonel)", max_length=300, blank=True, validators=[validate_link],
        help_text="Boşsa, aşağıdaki kelimelerden biri kategori adında geçen ilk kategoriye gider; bulunamazsa “Tüm Ürünler”e. "
                  "Elle girerseniz / ile başlayan site içi bir adres olsun (ör. /products/category/gul/).",
    )
    keywords = models.CharField(
        "Kategori eşleştirme kelimeleri", max_length=300, blank=True,
        help_text="Virgülle ayırın (ör. gül, gul). Link boşken doğru kategoriyi bulmak için kullanılır; sayfada görünmez.",
    )
    order = models.PositiveIntegerField("Sıra", default=0, help_text="Küçük sayı önce gösterilir.")
    is_active = models.BooleanField("Yayında", default=True)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "H3 ürün grubu"
        verbose_name_plural = "H3 ürün grupları"

    def __str__(self):
        return self.title

    @property
    def keyword_list(self):
        return [k.strip().lower() for k in self.keywords.split(",") if k.strip()]

