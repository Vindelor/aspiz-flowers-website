import io
import os
from urllib.parse import quote

from django.conf import settings
from django.core.files.base import ContentFile
from django.db import models
from django.urls import reverse
from PIL import Image, ImageOps

from apps.products.models import validate_image_size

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

