from types import SimpleNamespace
from urllib.parse import urlsplit

from django.conf import settings
from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from apps.products.flowers import FLOWERS, flower_ids
from apps.products.models import Category, Product


class CanonicalSitemap(Sitemap):
    """
    django.contrib.sites kurulu olmadığı için Django sitemap'teki domain'i
    isteğin Host başlığından alıyordu: aspizflowers.com'dan açılınca URL'ler
    www'suz çıkıyordu. Domain ve protokolü her zaman SITE_BASE_URL'den alıyoruz.
    """

    def get_urls(self, page=1, site=None, protocol=None):
        base = urlsplit(settings.SITE_BASE_URL)
        return super().get_urls(
            page=page,
            site=SimpleNamespace(domain=base.netloc),
            protocol=base.scheme or "https",
        )


class StaticViewSitemap(CanonicalSitemap):
    """Ana sayfa, tüm ürünler, blog."""
    changefreq = "weekly"

    _PRIORITY = {"core:home": 1.0, "products:list": 0.9, "products:new_season": 0.8, "blog:index": 0.6}


    def items(self):
        return list(self._PRIORITY)

    def location(self, name):
        return reverse(name)

    def priority(self, name):
        return self._PRIORITY[name]

    def lastmod(self, name):
        """Ana sayfa: SEO metni en son ne zaman güncellendiyse o tarih (Google yeniden taramaya değer görsün)."""
        if name == "core:home":
            from apps.core.models import HomeSeoContent
            return HomeSeoContent.objects.values_list("updated_at", flat=True).first()
        if name == "blog:index":
            from apps.blog.models import BlogPost
            return BlogPost.objects.live().filter(noindex=False).values_list("updated_at", flat=True).order_by("-updated_at").first()

        return None


class CategorySitemap(CanonicalSitemap):
    changefreq = "weekly"
    priority = 0.8

    def items(self):
        return Category.objects.all()

    def location(self, category):
        return reverse("products:by_category", args=[category.slug])


class FlowerSitemap(CanonicalSitemap):
    changefreq = "weekly"
    priority = 0.8

    def items(self):
        return [kind for kind in FLOWERS if flower_ids(kind)]

    def location(self, kind):
        return reverse("products:flower", args=[kind])


class ProductSitemap(CanonicalSitemap):
    """Sadece aktif ürünler (pasif/gizli ürünler sitemap'e girmez)."""
    changefreq = "weekly"
    priority = 0.7
    limit = 5000

    def items(self):
        return Product.objects.filter(is_active=True).order_by("-updated_at")

    def lastmod(self, product):
        return product.updated_at

    def location(self, product):
        return product.get_absolute_url()


class BlogPostSitemap(CanonicalSitemap):
    """Yayında olan ve noindex olmayan blog yazıları."""
    changefreq = "monthly"
    priority = 0.6

    def items(self):
        from apps.blog.models import BlogPost
        return BlogPost.objects.live().filter(noindex=False, canonical_override="")

    def lastmod(self, post):
        return post.updated_at

    def location(self, post):
        return post.get_absolute_url()


SITEMAPS = {
    "static": StaticViewSitemap,
    "categories": CategorySitemap,
    "flowers": FlowerSitemap,
    "products": ProductSitemap,
    "blog": BlogPostSitemap,
}
