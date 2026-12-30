import io
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.db import models, transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver
from django.urls import reverse
from django.utils.text import slugify
from PIL import Image, ImageOps

MAX_UPLOAD_MB = 8
MAX_DIMENSION = 1600  # px, longest side after resize

# Django's slugify() drops the Turkish dotless "ı" entirely (it has no
# Unicode decomposition to "i", unlike ç/ü/ö/ş/ğ which transliterate fine),
# e.g. "Sarmaşık" -> "sarmask" or "Saksı" -> "saks" instead of "saksi".
# Mapping the Turkish-specific letters explicitly first avoids that.
_TURKISH_CHAR_MAP = str.maketrans({
    "ı": "i", "İ": "I", "ğ": "g", "Ğ": "G",
    "ü": "u", "Ü": "U", "ş": "s", "Ş": "S",
    "ö": "o", "Ö": "O", "ç": "c", "Ç": "C",
})


def turkish_slugify(value):
    return slugify(value.translate(_TURKISH_CHAR_MAP))


def validate_image_size(file):
    limit_bytes = MAX_UPLOAD_MB * 1024 * 1024
    if file.size > limit_bytes:
        raise ValidationError(f"Görsel boyutu {MAX_UPLOAD_MB} MB'den fazla olamaz.")


class Category(models.Model):
    name = models.CharField(max_length=100)
    slug = models.SlugField(unique=True, blank=True)
    icon = models.ImageField(upload_to="categories/", blank=True, null=True)
    order = models.PositiveIntegerField(default=0)
    seo_title = models.CharField(
        "Sayfa başlığı (title)", max_length=70, blank=True,
        help_text="Boşsa: Kategori adı | ASPIZ FLOWERS. İdeal 30-60 karakter.")
    meta_description = models.CharField(
        "Meta açıklama", max_length=160, blank=True,
        help_text="Google'da başlığın altında görünür. İdeal 120-160 karakter.")
    description = models.TextField(
        "Kategori açıklaması", blank=True,
        help_text="Kategori sayfasında ürünlerin altında görünür. Düz metin.")

    class Meta:
        ordering = ["order", "name"]
        verbose_name_plural = "Categories"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = turkish_slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Product(models.Model):
    class Badge(models.TextChoices):
        NONE = "none", "Rozet yok"
        EDITOR_CHOICE = "editor", "Editörün Seçimi"
        NEW_SEASON = "new", "Yeni Sezon"
        DEAL = "deal", "Fırsat"
        POPULAR = "popular", "Popüler"
        SPECIAL_SERIES = "special", "Özel Seri"
        LOW_STOCK = "low_stock", "Tükenmek Üzere"
        # SOLD_OUT is derived automatically from stock_quantity == 0,
        # not chosen manually — see is_sold_out property below.

    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="products")
    name = models.CharField(max_length=200)
    slug = models.SlugField(unique=True, blank=True)
    sku = models.CharField("SKU", max_length=30, unique=True)
    description = models.TextField(
        blank=True,
        help_text=(
            "Ürün açıklaması. Boş satırla paragraf ayırın. '## Başlık' ile alt başlık (H2), "
            "[bağlantı metni](/products/category/yesillikler/) ile iç link ekleyebilirsiniz."
        ),
    )

    # --- SEO (all optional: blank = automatic fallback in the template) ---
    seo_title = models.CharField(
        "SEO title", max_length=70, blank=True,

        help_text="Sayfa başlığı (title etiketi). Boşsa: 'ürün adı | ASPIZ FLOWERS'. İdeal: 50-60 karakter.")

    meta_description = models.CharField(
        max_length=200, blank=True,
        help_text="Google sonuçlarında görünen açıklama. İdeal: 120-160 karakter.")
    seo_h1 = models.CharField(
        "H1 (sayfa başlığı)", max_length=200, blank=True,
        help_text="Ürün sayfasındaki ana başlık. Boşsa ürün adı kullanılır.")

    badge = models.CharField(max_length=20, choices=Badge.choices, default=Badge.NONE)
    discount_percent = models.PositiveIntegerField(default=0)  # e.g. 15 -> "-%15" ribbon

    # Stock: this is the ONLY field that should ever be touched automatically
    # by order logic (see OrderItem.save in apps/orders/models.py). Admin
    # can still override it manually from the Django Admin if needed, but
    # normal order flow keeps it in sync without any manual step.
    stock_quantity = models.PositiveIntegerField(default=0)
    low_stock_threshold = models.PositiveIntegerField(default=10)

    # Manual display position per homepage section (1 = first, 2 = second ...).
    # Leave blank for the automatic order (newest first). Each section has its
    # own number, so a product can be 1st in "Popular" and 3rd in "New".
    popular_order = models.PositiveIntegerField(
        null=True, blank=True, help_text="Position in the Popular section (1 = first). Blank = automatic.")
    new_order = models.PositiveIntegerField(
        null=True, blank=True, help_text="Position in the New Products section (1 = first). Blank = automatic.")
    deal_order = models.PositiveIntegerField(
        null=True, blank=True, help_text="Position in the Deals section (1 = first). Blank = automatic.")
    badge_order = models.PositiveIntegerField(
        null=True, blank=True,
        help_text="Position in its badge section: Editor's Choice / New Season / Special Series / Low Stock (1 = first). Blank = automatic.")

    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = turkish_slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.name} ({self.sku})"

    def get_absolute_url(self):
        return reverse("products:detail", kwargs={"slug": self.slug})

    @property
    def is_sold_out(self):
        return self.stock_quantity <= 0

    @property
    def is_low_stock(self):
        return 0 < self.stock_quantity <= self.low_stock_threshold

    @property
    def display_badge(self):
        """Stock state always overrides a manually chosen badge."""
        if self.is_sold_out:
            return "Tükendi"
        if self.is_low_stock:
            return self.get_badge_display() if self.badge != self.Badge.NONE else "Tükenmek Üzere"
        return self.get_badge_display() if self.badge != self.Badge.NONE else None

    BADGE_COLOR_MAP = {
        Badge.EDITOR_CHOICE: "from-teal-500 to-emerald-600",
        Badge.NEW_SEASON: "from-sky-500 to-blue-600",
        Badge.DEAL: "from-emerald-500 to-green-600",
        Badge.POPULAR: "from-pink-500 to-rose-600",
        Badge.SPECIAL_SERIES: "from-purple-500 to-violet-600",
        Badge.LOW_STOCK: "from-orange-500 to-red-500",
    }

    @property
    def badge_gradient_classes(self):
        if self.is_sold_out:
            return "from-wine-700 to-wine-900"
        return self.BADGE_COLOR_MAP.get(self.badge, "from-wine-700 to-wine-900")

    @property
    def primary_image(self):
        # NOTE: uses .all() (not .filter()) on purpose — when the view calls
        # prefetch_related("images"), .all() reuses the already-fetched list
        # from memory. .filter()/.order_by() would silently ignore that
        # prefetch and run one extra query PER PRODUCT (N+1), which is fine
        # at 10 products but turns a 24-product page into 25+ queries.
        images = list(self.images.all())
        for image in images:
            if image.is_primary:
                return image
        return images[0] if images else None

    def _sorted_tiers(self):
        # .all() reuses prefetch_related("price_tiers"); .filter()/.order_by() would query again
        return sorted(self.price_tiers.all(), key=lambda t: t.min_quantity)

    @property
    def price_range(self):
        """
        Only tiers with a real price count toward the shown range — a
        contact-only tier (PriceTier.price left blank, e.g. '≥400 adet: DM')
        has no numeric value to range against. See has_contact_tier /
        contact_tier for surfacing that tier separately in templates.
        """
        tiers = [t for t in self._sorted_tiers() if t.price is not None]
        if not tiers:
            return None
        return {"min": tiers[-1].price, "max": tiers[0].price}

    @property
    def contact_tier(self):
        """The single 'DM for price' tier, if this product has one (see
        PriceTier.clean: at most one such tier is allowed, and it must be
        the highest-quantity tier)."""
        return next((t for t in self._sorted_tiers() if t.price is None), None)

    @property
    def has_contact_tier(self):
        return self.contact_tier is not None

    @property
    def highest_priced_tier(self):
        """The highest-quantity tier that still has a real price — used as
        the default quantity-box highlight/selection, since the contact-only
        ('DM') tier (if any) isn't something the qty input can default to."""
        tiers = [t for t in self._sorted_tiers() if t.price is not None]
        return tiers[-1] if tiers else None

    @property
    def original_price_range(self):
        """
        Reference (pre-discount) price range, shown struck-through next to
        price_range on cards/detail when discount_percent is set. PriceTier
        rows always store the CURRENT (already discounted) price, so this
        reverse-computes what it would be without the discount.
        """
        if not self.discount_percent:
            return None
        pr = self.price_range
        if not pr:
            return None
        factor = Decimal(100 - self.discount_percent) / Decimal(100)
        if factor <= 0:
            return None
        return {
            "min": (pr["min"] / factor).quantize(Decimal("0.01")),
            "max": (pr["max"] / factor).quantize(Decimal("0.01")),
        }


class ProductImage(models.Model):
    """
    Admin swaps these manually from Django Admin whenever the daily photos
    change — no automation needed here by design.
    """
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="images")
    image = models.ImageField(upload_to="products/%Y/%m/", validators=[validate_image_size])
    alt_text = models.CharField(
        "ALT metni", max_length=200, blank=True,
        help_text="Görselin kısa açıklaması (SEO + erişilebilirlik). Boşsa ürün adı kullanılır.")
    is_primary = models.BooleanField(default=False)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order"]

    def _compress(self):
        """
        Phone-camera photos are routinely 4000px wide and 5-10MB. At
        200-300 products that's 1-3GB of storage and, worse, every one of
        those full-size files gets served straight to visitors' phones on
        the product grid. This downsizes to MAX_DIMENSION on the longest
        side and re-encodes as WEBP at quality 82, which in practice takes
        a ~6MB photo down to ~200-400KB with no visible quality loss on
        screen. Runs once, at upload time, so it costs nothing later.
        """
        img = Image.open(self.image)
        img = ImageOps.exif_transpose(img)  # fix sideways phone photos
        # Keep transparency (cut-out PNGs): WEBP supports an alpha channel, and
        # flattening to RGB turned every transparent area solid black.
        has_alpha = img.mode in ("RGBA", "LA", "PA") or (
            img.mode == "P" and "transparency" in img.info
        )
        if has_alpha:
            img = img.convert("RGBA")
        elif img.mode != "RGB":
            img = img.convert("RGB")

        img.thumbnail((MAX_DIMENSION, MAX_DIMENSION), Image.LANCZOS)

        buffer = io.BytesIO()
        img.save(buffer, format="WEBP", quality=82, method=4)
        buffer.seek(0)

        original_name = self.image.name.rsplit(".", 1)[0]
        self.image = ContentFile(buffer.read(), name=f"{original_name}.webp")

    def save(self, *args, **kwargs):
        # The image was just uploaded (new row) or swapped for another file
        # (existing row): in both cases the file arrives un-saved
        # (_committed is False) and has to be compressed. A plain re-save, or a
        # rename done by the admin form, keeps an already-stored file and is
        # left alone.
        old_name = None
        if self.pk and not self._state.adding:
            old_name = (
                ProductImage.objects.filter(pk=self.pk)
                .values_list("image", flat=True).first()
            )
        if self.image and (self._state.adding or not self.image._committed):
            self._compress()
        super().save(*args, **kwargs)

        # Replaced photo: remove the previous file so the disk doesn't fill up
        # with old copies - unless another row still points at it. Done after
        # the save, so a failed save never loses the old photo.
        if old_name and old_name != self.image.name:
            still_used = ProductImage.objects.filter(image=old_name).exclude(pk=self.pk).exists()
            if not still_used:
                self.image.storage.delete(old_name)
        if self.is_primary:
            # keep exactly one primary image per product
            ProductImage.objects.filter(product=self.product).exclude(pk=self.pk).update(is_primary=False)


@receiver(post_delete, sender=ProductImage)
def delete_image_file(sender, instance, **kwargs):
    """
    Remove the photo's file from disk when its row is deleted - whether it was
    removed on its own (Delete tick in the admin) or together with its
    product (cascade). Without this every deleted photo stays on disk forever.

    The file is only removed once the surrounding transaction has committed
    (so a rolled-back delete never loses a photo), and only if no other row
    still points at the same file.
    """
    name = instance.image.name if instance.image else ""
    if not name:
        return
    storage = instance.image.storage

    def _remove():
        if not ProductImage.objects.filter(image=name).exists():
            storage.delete(name)

    transaction.on_commit(_remove)


class PriceTier(models.Model):
    """
    Wholesale tiered pricing, e.g. 40₺ for 400+, 38₺ for 800+, 36₺ for 1200+
    (matches the reference product page: Min. 400 ad / 800-1.199 / ≥1.200).
    """
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="price_tiers")
    min_quantity = models.PositiveIntegerField()
    price = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True,
        help_text=(
            "Boş bırakılırsa bu kademe 'DM' (mesajla fiyat) olarak gösterilir — "
            "örn. 400 adet ve üzeri için sabit fiyat yerine WhatsApp'tan fiyat alınır. "
            "Sadece en yüksek adetli kademe boş bırakılabilir."
        ),
    )

    class Meta:
        ordering = ["min_quantity"]
        unique_together = ("product", "min_quantity")

    def __str__(self):
        price_label = f"{self.price}" if self.price is not None else "DM"
        return f"{self.product.name}: {self.min_quantity}+ -> {price_label}"

    @property
    def is_contact_price(self):
        return self.price is None

    @staticmethod
    def validate_tier_set(rows):
        """
        Validate a product's WHOLE price table at once.

        rows: iterable of (min_quantity, price) pairs, price=None meaning "DM".
        Rules:
          * only the highest-quantity tier may be DM (blank price);
          * among tiers that have a price, more units must cost strictly less.

        Takes plain values (not DB rows) so the admin can validate exactly what
        was submitted in the form. Comparing each row against what is currently
        saved gives wrong answers whenever several rows change in one save.
        """
        rows = sorted(rows, key=lambda r: r[0])
        if not rows:
            return

        top_qty = rows[-1][0]
        for qty, price in rows:
            if price is None and qty != top_qty:
                raise ValidationError(
                    f"Only the highest tier can be left as DM: the {qty}+ tier has no price, "
                    f"but a higher tier ({top_qty}+) exists."
                )

        priced = [(qty, price) for qty, price in rows if price is not None]
        for (low_qty, low_price), (high_qty, high_price) in zip(priced, priced[1:]):
            if high_price >= low_price:
                raise ValidationError(
                    f"More units must cost less: the {high_qty}+ tier ({high_price:.2f}) "
                    f"must be lower than the {low_qty}+ tier ({low_price:.2f})."
                )

    def clean(self):
        # Inside the admin inline the whole table is validated by the formset
        # (see PriceTierInlineFormSet), using the submitted values; running this
        # per row against the database would compare against stale data.
        if getattr(self, "_validated_by_formset", False):
            return
        if self.product_id is None or self.min_quantity is None:
            return
        others = (
            PriceTier.objects.filter(product=self.product)
            .exclude(pk=self.pk)
            .values_list("min_quantity", "price")
        )
        self.validate_tier_set([*others, (self.min_quantity, self.price)])
