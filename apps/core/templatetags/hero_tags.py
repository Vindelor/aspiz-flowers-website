from django.db.models import Prefetch
from django import template

from apps.products.models import Product

from ..models import HeroBanner

register = template.Library()


@register.inclusion_tag("components/hero_showcase.html")
def hero_showcase():
    """Dekor bannerı + yanındaki tek kartlı ürün alanı. Veriyi kendisi okur (view'e bağlı değil)."""
    products = (
        Product.objects.filter(is_active=True)
        .select_related("category")
        .prefetch_related("images", "price_tiers")
    )
    banners = list(
        HeroBanner.objects.filter(is_active=True)
        .exclude(image="")
        .prefetch_related(Prefetch("products", queryset=products, to_attr="hero_products"))
    )
    # Ürün kartı olan banner'ların kart sırası için tek bir düz liste de hazırla
    has_products = any(b.hero_products for b in banners)
    return {"banners": banners, "has_products": has_products}
