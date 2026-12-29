import json

from django.conf import settings
from django.core.paginator import Paginator
from django.http import Http404
from django.shortcuts import redirect, render
from django.templatetags.static import static
from django.urls import reverse
from django.views.decorators.http import require_safe

from apps.core.seo_html import plain_text

from .models import BlogOldSlug, BlogPost, BlogSettings

PAGE_SIZE = 9


def _base():
    return settings.SITE_BASE_URL.rstrip("/")


def _json(data):
    # "</" asla satır içi <script> içinde geçmemeli
    return json.dumps(data, ensure_ascii=False).replace("</", "<\\/")


def _publisher(base):
    return {
        "@type": "Organization", "@id": base + "/#organization", "name": "ASPIZ FLOWERS", "url": base + "/",
        "logo": {"@type": "ImageObject", "url": base + static("src/img/logo.svg")},
    }


def _breadcrumbs(base, items):
    return {
        "@type": "BreadcrumbList",
        "itemListElement": [{"@type": "ListItem", "position": i, "name": n, "item": u} for i, (n, u) in enumerate(items, 1)],
    }


@require_safe
def index(request):
    cfg = BlogSettings.load()
    base = _base()
    qs = BlogPost.objects.live().filter(noindex=False)
    page = Paginator(qs, PAGE_SIZE).get_page(request.GET.get("page"))
    url = base + reverse("blog:index")
    canonical = url + (f"?page={page.number}" if page.number > 1 else "")
    graph = [
        {"@type": "Blog", "@id": url + "#blog", "url": url, "name": cfg.h1, "description": cfg.meta_description,
         "inLanguage": "tr-TR", "publisher": {"@id": base + "/#organization"}},
        _publisher(base),
        _breadcrumbs(base, [("Anasayfa", base + reverse("core:home")), ("Blog", url)]),
    ]
    return render(request, "blog/index.html", {
        "cfg": cfg, "page": page, "posts": page.object_list, "canonical_url": canonical,
        "json_ld": _json({"@context": "https://schema.org", "@graph": graph}),
    })


@require_safe
def detail(request, slug):
    post = (BlogPost.objects.filter(slug=slug)
            .prefetch_related("blocks", "related_products__images", "related_products__category").first())
    if post is None:
        old = BlogOldSlug.objects.select_related("post").filter(slug=slug).first()
        if old:                                   # slug değişmişse kalıcı (301) yönlendirme
            return redirect(old.post.get_absolute_url(), permanent=True)
        raise Http404
    preview = not post.is_live
    if preview and not request.user.is_staff:     # taslak / zamanlanmış: yalnızca yönetici önizleyebilir
        raise Http404

    base = _base()
    url = base + post.get_absolute_url()
    blocks = post.blocks_for_render()
    toc = [{"id": b["id"], "text": b["text"]} for b in blocks if b["kind"] == "h2"]
    products = [p for p in post.related_products.all() if p.is_active]
    more = BlogPost.objects.live().filter(noindex=False).exclude(pk=post.pk)[:3]
    robots_noindex = preview or post.noindex
    cover_url = base + post.cover_image.url if post.cover_image else ""

    article = {
        "@type": "BlogPosting", "@id": url + "#article", "mainEntityOfPage": {"@type": "WebPage", "@id": post.canonical_url},
        "headline": post.title[:110], "description": post.effective_description, "inLanguage": "tr-TR",
        "datePublished": (post.published_at or post.created_at).isoformat(), "dateModified": post.updated_at.isoformat(),
        "wordCount": post.word_count, "keywords": post.primary_keyword,
        "author": ({"@type": "Organization", "name": post.author_name} if post.author_name.upper() == "ASPIZ FLOWERS"
                   else {"@type": "Person", "name": post.author_name}),
        "publisher": {"@id": base + "/#organization"},
    }
    if cover_url:
        article["image"] = [cover_url]
    graph = [article, _publisher(base), _breadcrumbs(base, [
        ("Anasayfa", base + reverse("core:home")), ("Blog", base + reverse("blog:index")), (post.title, url)])]

    return render(request, "blog/detail.html", {
        "post": post, "blocks": blocks, "toc": toc if len(toc) >= 3 else [], "products": products, "more": more,
        "preview": preview, "robots_noindex": robots_noindex, "cover_url": cover_url,
        "canonical_url": post.canonical_url, "plain_excerpt": plain_text(post.excerpt),
        "json_ld": _json({"@context": "https://schema.org", "@graph": graph}),
    })
