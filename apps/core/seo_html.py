"""Ana sayfa SEO metinleri için güvenli HTML yardımcıları.

SEO uzmanı metni admin'de düz metin + birkaç etikette yazar:
    <strong> <b> <em> <i> <mark> <a href="..."> <br>
Başlıklar (H1/H2/H3) ayrı alanlardan girilir; metin içinde <h1>-<h6> kullanılamaz (sayfada tek H1 kuralı).
Boş satır = yeni paragraf. Her şey sunucuda temizlenir; izin verilmeyen etiket kaydedilmez.
"""
import html
import re
from html.parser import HTMLParser
from urllib.parse import urlsplit

from django.conf import settings
from django.core.exceptions import ValidationError
from django.utils.safestring import mark_safe

ALLOWED_TAGS = {"strong", "b", "em", "i", "mark", "a", "br"}
ALLOWED_LABEL = "<strong>, <em>, <mark>, <a href=\"...\">, <br>"
_SKIP_CONTENT = {"script", "style"}
_TAG_RE = re.compile(r"</?\s*([a-zA-Z][\w:-]*)")
_HREF_RE = re.compile(r"""href\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))""", re.I)


def _href_ok(href):
    href = (href or "").strip()
    if not href:
        return False
    if href.startswith("//"):
        return False
    return href.startswith(("/", "#", "https://", "http://", "tel:", "mailto:"))


def _is_external(href):
    if not href.startswith(("http://", "https://")):
        return False
    base = urlsplit(getattr(settings, "SITE_BASE_URL", "") or "").netloc.lower().removeprefix("www.")
    host = urlsplit(href).netloc.lower().removeprefix("www.")
    return bool(host) and host != base


class _Cleaner(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out = []
        self.stack = []      # (tag, emitted)
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag in _SKIP_CONTENT:
            self.skip += 1
            return
        if tag not in ALLOWED_TAGS:
            return
        if tag == "br":
            self.out.append("<br>")
            return
        if tag == "a":
            href = dict(attrs).get("href") or ""
            if not _href_ok(href):
                self.stack.append((tag, False))
                return
            rel = ' rel="noopener"' if _is_external(href) else ""
            title = dict(attrs).get("title")
            title_attr = f' title="{html.escape(title, quote=True)}"' if title else ""
            self.out.append(f'<a href="{html.escape(href.strip(), quote=True)}"{title_attr}{rel}>')
            self.stack.append((tag, True))
            return
        self.out.append(f"<{tag}>")
        self.stack.append((tag, True))

    def handle_startendtag(self, tag, attrs):
        if tag.lower() == "br":
            self.out.append("<br>")

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag in _SKIP_CONTENT:
            self.skip = max(0, self.skip - 1)
            return
        if tag not in ALLOWED_TAGS or tag == "br":
            return
        for idx in range(len(self.stack) - 1, -1, -1):
            if self.stack[idx][0] == tag:
                while len(self.stack) > idx:
                    t, emitted = self.stack.pop()
                    if emitted:
                        self.out.append(f"</{t}>")
                return

    def handle_data(self, data):
        if not self.skip:
            self.out.append(html.escape(data, quote=False))

    def close(self):
        super().close()
        while self.stack:
            t, emitted = self.stack.pop()
            if emitted:
                self.out.append(f"</{t}>")


def sanitize(text):
    parser = _Cleaner()
    parser.feed(text or "")
    parser.close()
    return "".join(parser.out)


def render_inline(text):
    """Tek paragraf: satır sonları boşluğa dönüşür, yalnızca izinli etiketler kalır."""
    return mark_safe(sanitize(re.sub(r"\s+", " ", (text or "").strip())))


def split_paragraphs(text):
    return [p.strip() for p in re.split(r"\n\s*\n", (text or "").replace("\r\n", "\n")) if p.strip()]


def render_paragraphs(text):
    """Boş satırla ayrılmış metni <p>...</p> bloklarına çevirir."""
    blocks = []
    for p in split_paragraphs(text):
        blocks.append("<p>" + sanitize(re.sub(r"\s+", " ", p)) + "</p>")
    return mark_safe("\n".join(blocks))


# ---------- doğrulayıcılar (admin formu) ----------

def validate_seo_text(value):
    names = {n.lower() for n in _TAG_RE.findall(value or "")}
    bad = sorted(n for n in names if n not in ALLOWED_TAGS)
    if bad:
        heading = [n for n in bad if re.fullmatch(r"h[1-6]", n)]
        hint = " Başlıklar (H1/H2/H3) ayrı alanlardan girilir; sayfada tek H1 olmalıdır." if heading else ""
        raise ValidationError(
            "Bu etiketler kullanılamaz: " + ", ".join(f"<{n}>" for n in bad)
            + f". Kullanılabilir olanlar: {ALLOWED_LABEL}.{hint}"
        )
    for m in _HREF_RE.finditer(value or ""):
        href = next(g for g in m.groups() if g is not None)
        if not _href_ok(href):
            raise ValidationError(f"Geçersiz link: “{href}”. Link / ile (site içi), https:// ile, # ile, tel: veya mailto: ile başlamalıdır.")


def validate_plain(value):
    if "<" in (value or "") or ">" in (value or ""):
        raise ValidationError("Bu alana etiket yazılamaz, yalnızca düz metin girin.")


def validate_link(value):
    if value and not (value.startswith("/") and not value.startswith("//")) and not value.startswith("https://"):
        raise ValidationError("Link “/” ile (site içi, ör. /products/category/gul/) veya https:// ile başlamalıdır.")


# ---------- metin analizi ----------

def tr_lower(s):
    return (s or "").replace("İ", "i").replace("I", "ı").lower()


def plain_text(text):
    """Etiketleri atıp düz metin döndürür (kelime sayımı / karşılaştırma için)."""
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", text or ""))).strip()


def word_count(text):
    return len(re.findall(r"\w+", plain_text(text), flags=re.UNICODE))
