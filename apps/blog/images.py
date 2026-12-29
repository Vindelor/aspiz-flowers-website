"""Blog görselleri: yüklenirken WEBP'e çevrilir, küçültülür ve dosya adı alt metninden (SEO dostu) üretilir."""
import io

from django.core.files.base import ContentFile
from PIL import Image, ImageOps

from apps.products.models import turkish_slugify

COVER_MAX = (1600, 900)      # kapak: 16:9'a yakın, en geniş 1600px
CONTENT_MAX = (1400, 1400)   # yazı içi görseller


def compress(field_file, max_size, name_hint=""):
    """Yeni yüklenen görseli WEBP'e çevirir; dosya adı name_hint'ten (alt metin gibi) türetilir."""
    img = ImageOps.exif_transpose(Image.open(field_file))   # yan duran telefon fotoğraflarını düzelt
    has_alpha = img.mode in ("RGBA", "LA", "PA") or (img.mode == "P" and "transparency" in img.info)
    img = img.convert("RGBA" if has_alpha else "RGB")
    img.thumbnail(max_size, Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="WEBP", quality=82, method=4)
    base = turkish_slugify(name_hint)[:60].strip("-") or "gorsel"
    field_file.save(f"{base}.webp", ContentFile(buf.getvalue()), save=False)
