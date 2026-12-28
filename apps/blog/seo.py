"""Blog yazısı SEO kontrol listesi. Admin'de kayıttan sonra uyarı olarak ve formun üstünde ✓/⚠ listesi olarak gösterilir.

Engelleyen kurallar modelde/formda zaten var (etiket, alt metni, H3 sırası, tek H1). Buradakiler yol göstericidir.
"""
import re

from apps.core.seo_html import plain_text, split_paragraphs, tr_lower, word_count
from apps.products.models import turkish_slugify

OK, WARN = "ok", "warn"

TITLE_MIN, TITLE_MAX = 30, 70          # H1
SEO_TITLE_MIN, SEO_TITLE_MAX = 30, 60  # <title>
META_MIN, META_MAX = 120, 160
SLUG_MAX = 60
WORDS_MIN, WORDS_GOOD = 300, 800
H2_MIN = 2
PARA_MAX_WORDS = 150
DENSITY_MAX = 3.0
INTERNAL_LINKS_MIN = 2


def _norm(s):
    return re.sub(r"\s+", " ", tr_lower(plain_text(s))).strip()


def analyze_post(post):
    """Kaydedilmiş yazıyı değerlendirir -> [(seviye, mesaj), ...]"""
    res = []
    add = lambda ok, good, bad: res.append((OK, good) if ok else (WARN, bad))

    blocks = list(post.blocks.all())
    kw = tr_lower(post.primary_keyword).strip()
    h2s = [b.text for b in blocks if b.kind == "h2"]
    paras = [b for b in blocks if b.kind in ("p", "quote")]

    # --- başlık / title / meta ---
    n = len(post.title)
    add(TITLE_MIN <= n <= TITLE_MAX, f"H1 uzunluğu uygun ({n} karakter).",
        f"H1 {n} karakter; {TITLE_MIN}-{TITLE_MAX} arası önerilir.")
    if kw:
        add(kw in tr_lower(post.title), "H1 ana anahtar kelimeyi içeriyor.",
            f"H1’de ana anahtar kelime (“{post.primary_keyword}”) geçmiyor.")
        pos = tr_lower(post.title).find(kw)
        if pos > 30:
            res.append((WARN, "Ana anahtar kelime H1’in sonlarında; mümkünse başa yaklaştırın."))
    t = post.effective_seo_title
    add(SEO_TITLE_MIN <= len(t) <= SEO_TITLE_MAX,
        f"Sayfa başlığı (title) uzunluğu uygun ({len(t)} karakter" + ("" if post.seo_title else ", otomatik üretildi") + ").",
        f"Sayfa başlığı (title) {len(t)} karakter; {SEO_TITLE_MIN}-{SEO_TITLE_MAX} arası önerilir"
        + ("." if post.seo_title else " (otomatik üretilen başlık uzun; ‘Sayfa başlığı’ alanını doldurun)."))
    if kw:
        add(kw in tr_lower(t), "Sayfa başlığı ana anahtar kelimeyi içeriyor.", "Sayfa başlığında ana anahtar kelime geçmiyor.")
    m = post.effective_description
    if not post.meta_description:
        res.append((WARN, "Meta açıklama boş; özet kullanılıyor. Kendi 120-160 karakterlik açıklamanızı yazın."))
    else:
        add(META_MIN <= len(m) <= META_MAX, f"Meta açıklama uzunluğu uygun ({len(m)} karakter).",
            f"Meta açıklama {len(m)} karakter; {META_MIN}-{META_MAX} arası önerilir.")
        if kw:
            add(kw in tr_lower(m), "Meta açıklama ana anahtar kelimeyi içeriyor.", "Meta açıklamada ana anahtar kelime geçmiyor.")

    # --- URL ---
    add(len(post.slug) <= SLUG_MAX, f"URL kısa ({len(post.slug)} karakter).",
        f"URL {len(post.slug)} karakter; {SLUG_MAX} altı önerilir.")
    if kw:
        kw_slug = turkish_slugify(kw)
        add(kw_slug in post.slug, "URL ana anahtar kelimeyi içeriyor.", f"URL’de ana anahtar kelime (“{kw_slug}”) geçmiyor.")

    # --- görseller ---
    imgs = [b for b in blocks if b.kind == "img"]
    add(bool(post.cover_image), "Kapak görseli var (sosyal paylaşım görseli olarak da kullanılır).",
        "Kapak görseli yok; paylaşımlarda ve arama sonuçlarında görsel çıkmaz.")
    add(bool(post.cover_image) or bool(imgs), f"Yazıda {len(imgs) + (1 if post.cover_image else 0)} görsel var.",
        "Yazıda hiç görsel yok.")
    if post.cover_image and kw:
        add(kw in tr_lower(post.cover_alt), "Kapak alt metni ana anahtar kelimeyi içeriyor.",
            "Kapak alt metninde ana anahtar kelime geçmiyor (görseli doğru anlatıyorsa ekleyin).")

    # --- içerik ---
    words = word_count(" ".join(b.text for b in blocks))
    if words < WORDS_MIN:
        res.append((WARN, f"İçerik çok kısa ({words} kelime); en az {WORDS_MIN}, ideal {WORDS_GOOD}+ kelime önerilir."))
    elif words < WORDS_GOOD:
        res.append((WARN, f"İçerik {words} kelime; rekabetli kelimeler için {WORDS_GOOD}+ kelime önerilir."))
    else:
        res.append((OK, f"İçerik yeterince kapsamlı ({words} kelime)."))
    add(bool(post.excerpt.strip()), "Özet dolu.", "Özet boş.")
    add(len(h2s) >= H2_MIN, f"{len(h2s)} adet H2 bölümü var.", f"Yalnızca {len(h2s)} H2 var; en az {H2_MIN} bölüme ayırın.")
    if kw and h2s:
        add(any(kw in tr_lower(h) for h in h2s), "En az bir H2 ana anahtar kelimeyi içeriyor.", "Hiçbir H2’de ana anahtar kelime geçmiyor.")
    if kw and paras:
        first = " ".join(_norm(paras[0].text).split()[:100])
        add(kw in first, "Ana anahtar kelime ilk paragrafın ilk 100 kelimesinde geçiyor.",
            "Ana anahtar kelime ilk paragrafın ilk 100 kelimesinde geçmiyor.")
    first_block = blocks[0] if blocks else None
    if first_block is not None:
        add(first_block.kind != "h3", "Gövde H3 ile başlamıyor.", "Gövde bir H3 ile başlıyor; önce bir H2 gelmeli.")

    # --- başlık tekrarı & tekrar içerik ---
    heads = [post.title] + [b.text for b in blocks if b.kind in ("h2", "h3")]
    seen, dup = set(), []
    for h in heads:
        k = _norm(h)
        if k in seen:
            dup.append(h)
        seen.add(k)
    add(not dup, "Başlıkların hiçbiri tekrar etmiyor.", "Tekrar eden başlıklar: " + "; ".join(dup))
    pn = [_norm(p) for b in paras for p in split_paragraphs(b.text) if len(_norm(p)) > 40]
    dup_p = sorted({p for p in pn if pn.count(p) > 1})
    sample = dup_p[0][:70] if dup_p else ""
    add(not dup_p, "Aynı paragraf ikinci kez geçmiyor.", f"{len(dup_p)} paragraf tekrar ediyor: “{sample}…”")
    long_p = [b for b in paras for p in split_paragraphs(b.text) if word_count(p) > PARA_MAX_WORDS]
    add(not long_p, "Paragraflar okunabilir uzunlukta.", f"{len(long_p)} paragraf {PARA_MAX_WORDS} kelimeden uzun; bölmeniz okunabilirliği artırır.")

    # --- anahtar kelime yoğunluğu ---
    if kw and words:
        body = _norm(post.full_text)
        occ = body.count(kw)
        dens = occ * len(kw.split()) / max(1, word_count(post.full_text)) * 100
        if occ < 3:
            res.append((WARN, f"Ana anahtar kelime yazıda yalnızca {occ} kez geçiyor; doğal biçimde birkaç kez daha kullanılabilir."))
        elif dens > DENSITY_MAX:
            res.append((WARN, f"Ana anahtar kelime yoğunluğu %{dens:.1f}; %{DENSITY_MAX:.0f}’i aşmak anahtar kelime doldurma sayılabilir."))
        else:
            res.append((OK, f"Ana anahtar kelime {occ} kez geçiyor (yoğunluk %{dens:.1f})."))

    # --- iç bağlantı ---
    internal = 0
    for b in blocks:
        internal += len(re.findall(r'href\s*=\s*["\'](/(?!/)|https?://(?:www\.)?aspizflowers\.com)', b.text or "", flags=re.I))
    try:
        rel = post.related_products.count()
    except ValueError:
        rel = 0
    total_links = internal + rel
    add(total_links >= INTERNAL_LINKS_MIN,
        f"İç bağlantı yeterli ({internal} metin içi + {rel} ilgili ürün).",
        f"İç bağlantı az ({internal} metin içi + {rel} ilgili ürün); ürün/kategori sayfalarına en az {INTERNAL_LINKS_MIN} bağlantı ekleyin.")

    # --- yayın ---
    if post.status == "published":
        add(not post.noindex, "Yazı Google’da dizinlenebilir.", "Yazı ‘noindex’ işaretli; Google’da çıkmaz ve sitemap’e girmez.")
    return res
