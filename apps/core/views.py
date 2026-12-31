from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect
from django.views.decorators.http import require_POST

from .models import Faq, Review
from django.db.models import F, Q
from django.shortcuts import get_object_or_404, render
from django.urls import reverse

from apps.products.models import Category, Product

from .models import HomeSeoContent, StoryCard
from .seo_report import resolve_group_url

# "Yeni Ürünler" (by created_at) and "Popüler Ürünler" (badge=POPULAR) each
# already get their own hand-built section below. Every other badge in the
# admin's dropdown (Editörün Seçimi, Yeni Sezon, Özel Seri, Tükenmek Üzere)
# had NO matching homepage section at all — this list is what makes each of
# those show up too, in this display order, whenever a product carries it.
EXTRA_BADGE_SECTION_TITLES = {
    Product.Badge.EDITOR_CHOICE: "Editörün Seçimi",
    Product.Badge.NEW_SEASON: "Yeni Sezon",
    Product.Badge.SPECIAL_SERIES: "Özel Seri",
    Product.Badge.LOW_STOCK: "Tükenmek Üzere",
}


# Manually pinned products (popular_order / new_order / deal_order /
# badge_order = 1, 2, 3 ...) come first in their section; the rest keep the
# section's normal order after them.
def pinned_first(field):
    return F(field).asc(nulls_last=True)


def build_product_groups(seo, categories):
    """H3 ürün grupları: içerik Admin -> Ana sayfa SEO içeriği'nden gelir."""
    categories = list(categories)
    groups = []
    for g in seo.groups.all():
        if not g.is_active:
            continue
        url, _ = resolve_group_url(g, categories)
        groups.append({"title": g.title, "desc": g.description, "products": [], "url": url})
    return groups


class ReviewForm(forms.ModelForm):
    class Meta:
        model = Review
        fields = ["rating", "text"]


def home(request):
    categories = Category.objects.all()
    active_products = Product.objects.filter(is_active=True).select_related("category").prefetch_related("images", "price_tiers")

    # Ordered list of the home page sections that actually have products, so
    # the template can drop the promo banner between the 3rd and 4th section
    # no matter which optional sections (popular / deals / badges) exist.
    popular_products = active_products.filter(badge=Product.Badge.POPULAR).order_by(pinned_first("popular_order"), "-created_at")[:12]
    deal_products = active_products.filter(discount_percent__gt=0).order_by(pinned_first("deal_order"), "-created_at")[:12]

    sections = []
    if popular_products:
        sections.append({"title": "Popüler Ürünler", "products": popular_products,
                         "see_all_url": f"{reverse('products:list')}?filter=popular",
                         "promo": True, "bg": ""})
    if deal_products:
        sections.append({"title": "Fırsat Ürünleri", "products": deal_products,
                         "see_all_url": f"{reverse('products:list')}?filter=deal",
                         "promo": False, "bg": "bg-orange-50"})

    seo = HomeSeoContent.load()
    context = {
        "seo": seo,
        "faqs": Faq.objects.filter(is_active=True),
        "reviews": Review.objects.filter(is_approved=True).select_related("user")[:20],
        "my_review": Review.objects.filter(user=request.user).first() if request.user.is_authenticated else None,
        "seo_sections": [sec for sec in seo.sections.all() if sec.is_active],

        "story_cards": StoryCard.objects.filter(is_active=True).select_related("category")[:20],

        "sections": sections,
        "product_groups": build_product_groups(seo, categories),
        "categories": categories,
        "deal_products": deal_products,
        "popular_products": popular_products,

        "new_url": f"{reverse('products:list')}?filter=new",
        "deal_url": f"{reverse('products:list')}?filter=deal",
        "popular_url": f"{reverse('products:list')}?filter=popular",
    }
    return render(request, "core/home.html", context)


def story_detail(request, pk):
    """Page of a single story card; its link is what goes into the WhatsApp message."""
    card = get_object_or_404(StoryCard, pk=pk, is_active=True)
    return render(request, "core/story_detail.html", {"card": card})


@require_POST
@login_required
def submit_review(request):
    form = ReviewForm(request.POST, instance=Review.objects.filter(user=request.user).first())
    if form.is_valid():
        review = form.save(commit=False)
        review.user = request.user
        review.is_approved = False  # her değişiklik yeniden onaya düşer
        review.save()
        messages.success(request, "Teşekkürler! Yorumunuz onaylandıktan sonra yayınlanacak.")
    else:
        messages.error(request, "Yorum kaydedilemedi. En fazla 500 karakter yazın ve puan seçin.")
    return redirect(reverse("core:home") + "#yorumlar")
