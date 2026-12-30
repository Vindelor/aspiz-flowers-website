"""Çiçek türü sayfaları (gül, karanfil ...). Tür, ürün adından belirlenir."""
import re

from django.conf import settings
from django.core.paginator import Paginator
from django.http import Http404
from django.shortcuts import render
from django.urls import reverse

from apps.core.seo_html import tr_lower

from .models import Category, Product

FLOWERS = {
    "gul": ("Gül", r"gül(?:ü|ler|leri)?"),
    "karanfil": ("Karanfil", r"karanfil\w*"),
    "kasimpati": ("Kasımpatı", r"(?:kasımpatı|krizantem)\w*"),
    "papatya": ("Papatya", r"(?:papatya|gerbera)\w*"),
}
# Kendi sayfası yok ama adında "Papatya" da geçebilen türler
OTHERS = {"aycicegi": r"ayçiçe\w*"}


def classify(name):
    """Addaki İLK tür kazanır: "Karanfil Demeti _ Kasımpatı Buketi" -> karanfil."""
    text = tr_lower(name).replace("_", " ")
    patterns = {**{k: v[1] for k, v in FLOWERS.items()}, **OTHERS}
    found = []
    for key, pattern in patterns.items():
        m = re.search(r"\b" + pattern + r"\b", text)
        if m:
            found.append((m.start(), key))
    key = min(found)[1] if found else None
    return key if key in FLOWERS else None


def flower_ids(kind):
    rows = Product.objects.filter(is_active=True).values_list("id", "name")
    return [pk for pk, name in rows if classify(name) == kind]


def flower_detail(request, kind):
    ids = flower_ids(kind) if kind in FLOWERS else []
    if not ids:
        raise Http404
    label = FLOWERS[kind][0]
    products = (Product.objects.filter(id__in=ids).select_related("category")
                .prefetch_related("images", "price_tiers")
                .order_by("-created_at", "-id"))
    page_obj = Paginator(products, 24).get_page(request.GET.get("page"))
    canonical = settings.SITE_BASE_URL.rstrip("/") + reverse("products:flower", args=[kind])
    if page_obj.number > 1:
        canonical += f"?page={page_obj.number}"
    lower = tr_lower(label)
    return render(request, "products/list.html", {
        "page_obj": page_obj,
        "products": page_obj.object_list,
        "categories": Category.objects.all(),
        "page_heading": f"Toptan Yapay {label}",
        "page_description": (
            f"ASPIZ FLOWERS toptan yapay {lower} çeşitleri. İstanbul İSTOÇ'tan 81 ile kargo. "
            f"Yapay {lower} modellerini inceleyin, toplu alım için teklif alın."),
        "canonical_url": canonical,
    })
