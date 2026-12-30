"""Ana sayfa SEO içeriği için landing page kontrol listesi.

Admin'de kaydettikten sonra uyarı olarak ve formun üstündeki \"SEO kontrol listesi\"nde gösterilir.
Hiçbir kural kaydı engellemez (engelleyenler yalnızca model doğrulamalarıdır: etiket, link, H1 vurgusu);
buradaki kurallar yol göstericidir. Seviye: ok / warn.
"""
import re

from .seo_html import plain_text, split_paragraphs, tr_lower, word_count

OK, WARN = "ok", "warn"

H1_MIN, H1_MAX = 20, 80
TITLE_MIN, TITLE_MAX = 30, 60
META_MIN, META_MAX = 120, 160
LEAD_MIN_WORDS = 40
SECTION_MIN_WORDS = 60
GROUP_MIN_WORDS = 15
SECTIONS_MIN, SECTIONS_MAX = 3, 6
PAGE_MIN_WORDS = 300
KEYWORD_MAX_DENSITY = 3.0   # % — üstü anahtar kelime doldurma sayılır


def _norm(s):
    return re.sub(r"\s+", " ", tr_lower(plain_text(s))).strip()


def resolve_group_url(group, categories):
    """(url, kategori_bulundu_mu). Önce elle girilen link, sonra anahtar kelimeyle kategori, sonra Tüm Ürünler."""
    from django.urls import reverse
    if group.link_url:
        return group.link_url, True
    kws = group.keyword_list
    for cat in categories:
        if any(kw in cat.name.lower() for kw in kws):
            return reverse("products:by_category", args=[cat.slug]), True
    from apps.products.flowers import classify
    kind = classify(group.title)
    if kind:
        return reverse("products:flower", args=[kind]), True
    return reverse("products:list"), False


def analyze(seo, categories=()):
    """Kaydedilmiş içeriği değerlendirir -> [(seviye, mesaj), ...]"""
    res = []
    add = lambda ok, good, bad: res.append((OK, good) if ok else (WARN, bad))

    sections = [s for s in seo.sections.all() if s.is_active]
    groups = [g for g in seo.groups.all() if g.is_active]
    kw = tr_lower(seo.primary_keyword).strip()

    # --- H1 ---
    n = len(seo.h1)
    add(H1_MIN <= n <= H1_MAX, f"H1 uzunluğu uygun ({n} karakter).",
        f"H1 {n} karakter; {H1_MIN}-{H1_MAX} arası olması önerilir.")
    if kw:
        add(kw in tr_lower(seo.h1), "H1 ana anahtar kelimeyi içeriyor.",
            f"H1’de ana anahtar kelime (“{seo.primary_keyword}”) geçmiyor.")

    # --- title / meta ---
    t = len(seo.seo_title)
    if not t:
        res.append((WARN, "Sayfa başlığı (title) boş; varsayılan başlık kullanılıyor."))
    else:
        add(TITLE_MIN <= t <= TITLE_MAX, f"Sayfa başlığı uzunluğu uygun ({t} karakter).",
            f"Sayfa başlığı {t} karakter; {TITLE_MIN}-{TITLE_MAX} arası önerilir (Google uzununu keser).")
        if kw:
            add(kw in tr_lower(seo.seo_title), "Sayfa başlığı ana anahtar kelimeyi içeriyor.",
                "Sayfa başlığında ana anahtar kelime geçmiyor.")
    m = len(seo.meta_description)
    if not m:
        res.append((WARN, "Meta açıklama boş; varsayılan açıklama kullanılıyor."))
    else:
        add(META_MIN <= m <= META_MAX, f"Meta açıklama uzunluğu uygun ({m} karakter).",
            f"Meta açıklama {m} karakter; {META_MIN}-{META_MAX} arası önerilir.")
        if kw:
            add(kw in tr_lower(seo.meta_description), "Meta açıklama ana anahtar kelimeyi içeriyor.",
                "Meta açıklamada ana anahtar kelime geçmiyor.")

    # --- giriş ---
    lw = word_count(seo.lead)
    add(lw >= LEAD_MIN_WORDS, f"Giriş metni yeterli ({lw} kelime).",
        f"Giriş metni {lw} kelime; en az {LEAD_MIN_WORDS} kelime önerilir.")
    if kw:
        first = " ".join(_norm(seo.lead).split()[:60])
        add(kw in first, "Giriş metninin ilk 60 kelimesinde ana anahtar kelime var.",
            "Ana anahtar kelime giriş metninin ilk 60 kelimesinde geçmiyor.")

    # --- H2 bölümleri ---
    c = len(sections)
    add(SECTIONS_MIN <= c <= SECTIONS_MAX, f"{c} adet H2 bölümü yayında.",
        f"{c} adet H2 bölümü yayında; {SECTIONS_MIN}-{SECTIONS_MAX} arası önerilir.")
    thin = [s.heading for s in sections if word_count(s.body) < SECTION_MIN_WORDS]
    add(not thin, f"Tüm H2 bölümleri en az {SECTION_MIN_WORDS} kelime.",
        "Kısa kalan H2 bölümleri (<%d kelime): %s" % (SECTION_MIN_WORDS, "; ".join(thin)))
    if kw and sections:
        has_kw = any(kw in tr_lower(s.heading) for s in sections)
        add(has_kw, "En az bir H2 başlığı ana anahtar kelimeyi içeriyor.",
            "Hiçbir H2 başlığında ana anahtar kelime geçmiyor.")

    # --- H3 grupları ---
    add(len(groups) >= 1, f"{len(groups)} adet H3 ürün grubu yayında.", "Yayında H3 ürün grubu yok.")
    short = [g.title for g in groups if word_count(g.description) < GROUP_MIN_WORDS]
    add(not short, f"Tüm ürün grubu açıklamaları en az {GROUP_MIN_WORDS} kelime.",
        "Kısa kalan ürün grubu açıklamaları (<%d kelime): %s" % (GROUP_MIN_WORDS, "; ".join(short)))
    categories = list(categories)
    if categories:
        unmatched = [g.title for g in groups if not resolve_group_url(g, categories)[1]]
        add(not unmatched, "Her ürün grubunun linki bir kategoriye gidiyor.",
            "Kategoriye bağlanamayan gruplar “Tüm Ürünler”e gidiyor (link veya eşleştirme kelimesi ekleyin): "
            + "; ".join(unmatched))

    # --- tekrar ---
    heads = [("H1", seo.h1)] + [("H2", s.heading) for s in sections] + [("H2", seo.groups_h2)] + [("H3", g.title) for g in groups]
    seen, dup = {}, []
    for lvl, h in heads:
        k = _norm(h)
        if k in seen:
            dup.append(h)
        seen[k] = lvl
    add(not dup, "Başlıkların hiçbiri tekrar etmiyor.", "Tekrar eden başlıklar: " + "; ".join(dup))

    paras = []
    for src in [seo.lead, seo.groups_intro] + [s.body for s in sections] + [g.description for g in groups]:
        paras.extend(_norm(p) for p in split_paragraphs(src) if len(_norm(p)) > 40)
    dup_p = sorted({p for p in paras if paras.count(p) > 1})
    sample = dup_p[0][:70] if dup_p else ""
    add(not dup_p, "Aynı paragraf sayfada ikinci kez geçmiyor (tekrar içerik yok).",
        f"{len(dup_p)} paragraf sayfada birden fazla kez geçiyor; tekrar içerik Google’da zayıf sayılır: “{sample}…”")

    # --- derinlik ve anahtar kelime yoğunluğu ---
    full = " ".join([seo.h1, seo.lead, seo.groups_h2, seo.groups_intro]
                    + [s.heading + " " + s.body for s in sections]
                    + [g.title + " " + g.description for g in groups])
    total = word_count(full)
    add(total >= PAGE_MIN_WORDS, f"Toplam metin yeterli ({total} kelime).",
        f"Toplam SEO metni {total} kelime; en az {PAGE_MIN_WORDS} kelime önerilir.")
    if kw and total:
        occ = _norm(full).count(kw)
        density = occ * len(kw.split()) / total * 100
        if occ < 3:
            res.append((WARN, f"Ana anahtar kelime sayfada yalnızca {occ} kez geçiyor; doğal biçimde birkaç kez daha kullanılabilir."))
        elif density > KEYWORD_MAX_DENSITY:
            res.append((WARN, f"Ana anahtar kelime yoğunluğu %{density:.1f}; %{KEYWORD_MAX_DENSITY:.0f}’i aşmak anahtar kelime doldurma sayılabilir."))
        else:
            res.append((OK, f"Ana anahtar kelime {occ} kez geçiyor (yoğunluk %{density:.1f})."))
    return res
