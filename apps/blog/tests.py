import io
import re
import shutil
import tempfile
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone
from PIL import Image

from .models import BlogBlock, BlogOldSlug, BlogPost, BlogSettings
from .seo import analyze_post

H = {"HTTP_HOST": "localhost"}


def make_post(title="Toptan Yapay Gül Rehberi", slug="", status=BlogPost.PUBLISHED, **kw):
    kw.setdefault("primary_keyword", "toptan yapay gül")
    kw.setdefault("excerpt", "Toptan yapay gül alırken dikkat edilecek noktalar.")
    kw.setdefault("published_at", timezone.now() - timedelta(days=1))
    return BlogPost.objects.create(title=title, slug=slug, status=status, **kw)


def img_file(name="x.png", size=(800, 450), color="pink"):
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, "PNG")
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/png")


class BlogPublicTests(TestCase):
    def setUp(self):
        self.post = make_post()
        BlogBlock.objects.create(post=self.post, kind="h2", text="Neden toptan yapay gül?", order=10)
        BlogBlock.objects.create(post=self.post, kind="p", text="<strong>Toptan yapay gül</strong> alımı <a href='/products/'>ürünler</a>.\n\nİkinci paragraf.", order=20)
        BlogBlock.objects.create(post=self.post, kind="h3", text="Alt başlık", order=30)
        BlogBlock.objects.create(post=self.post, kind="ul", text="Bir\nİki\nÜç", order=40)

    def test_slug_is_turkish_safe_and_unique(self):
        self.assertEqual(self.post.slug, "toptan-yapay-gul-rehberi")
        p2 = make_post(title="Toptan Yapay Gül Rehberi")
        self.assertEqual(p2.slug, "toptan-yapay-gul-rehberi-2")

    def test_detail_has_exactly_one_h1_and_correct_hierarchy(self):
        r = self.client.get(self.post.get_absolute_url(), **H)
        self.assertEqual(r.status_code, 200)
        html = r.content.decode()
        self.assertEqual(len(re.findall(r"<h1[\s>]", html)), 1)
        self.assertIn('id="neden-toptan-yapay-gul"', html)
        self.assertIn("<h3 id=", html)
        self.assertIn('rel="canonical"', html)
        self.assertIn("application/ld+json", html)
        self.assertNotIn("noindex", html)

    def test_index_has_exactly_one_h1(self):
        html = self.client.get("/blog/", **H).content.decode()
        self.assertEqual(len(re.findall(r"<h1[\s>]", html)), 1)
        self.assertIn(self.post.title, html)

    def test_draft_and_scheduled_are_404_for_public_but_preview_for_staff(self):
        draft = make_post(title="Taslak yazı", status=BlogPost.DRAFT, published_at=None)
        future = make_post(title="Gelecek yazı", published_at=timezone.now() + timedelta(days=3))
        for p in (draft, future):
            self.assertEqual(self.client.get(p.get_absolute_url(), **H).status_code, 404)
        staff = get_user_model().objects.create(username="st", is_staff=True, is_superuser=True)
        self.client.force_login(staff)
        r = self.client.get(draft.get_absolute_url(), **H)
        self.assertEqual(r.status_code, 200)
        self.assertIn('content="noindex, follow"', r.content.decode())
        self.assertNotIn("Taslak yazı", self.client.get("/blog/", **H).content.decode())

    def test_old_slug_redirects_301(self):
        BlogOldSlug.objects.create(post=self.post, slug="eski-adres")
        r = self.client.get("/blog/eski-adres/", **H)
        self.assertEqual(r.status_code, 301)
        self.assertEqual(r["Location"], self.post.get_absolute_url())

    def test_noindex_post_is_open_but_not_listed_or_in_sitemap(self):
        hidden = make_post(title="Gizli yazı", noindex=True)
        self.assertIn('content="noindex, follow"', self.client.get(hidden.get_absolute_url(), **H).content.decode())
        self.assertNotIn("Gizli yazı", self.client.get("/blog/", **H).content.decode())
        sm = self.client.get("/sitemap.xml", **H).content.decode()
        self.assertIn(self.post.slug, sm)
        self.assertNotIn(hidden.slug, sm)

    def test_script_in_text_never_reaches_page(self):
        BlogBlock.objects.create(post=self.post, kind="p", text="ok <script>alert(1)</script> <a href=\"javascript:1\">x</a>", order=50)
        html = self.client.get(self.post.get_absolute_url(), **H).content.decode()
        self.assertNotIn("<script>alert", html)
        self.assertNotIn("javascript:1", html)

    def test_json_ld_is_valid_blogposting(self):
        import json
        html = self.client.get(self.post.get_absolute_url(), **H).content.decode()
        data = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.S).group(1))
        types = [n["@type"] for n in data["@graph"]]
        self.assertIn("BlogPosting", types)
        self.assertIn("BreadcrumbList", types)


_TMP_MEDIA = tempfile.mkdtemp(prefix="blog-test-media-")


@override_settings(MEDIA_ROOT=_TMP_MEDIA)
class BlogBlockValidationTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(_TMP_MEDIA, ignore_errors=True)

    def setUp(self):
        self.post = make_post()

    def _clean(self, **kw):
        b = BlogBlock(post=self.post, **kw)
        b.full_clean(exclude=["post"])
        return b

    def test_heading_tags_not_allowed_in_paragraph(self):
        from django.core.exceptions import ValidationError
        with self.assertRaises(ValidationError):
            self._clean(kind="p", text="<h1>Ikinci h1</h1>")
        with self.assertRaises(ValidationError):
            self._clean(kind="h2", text="<b>etiketli</b> başlık")

    def test_image_requires_file_and_alt(self):
        from django.core.exceptions import ValidationError
        with self.assertRaises(ValidationError):
            self._clean(kind="img", alt="alt var ama dosya yok")
        b = BlogBlock(post=self.post, kind="img", image=img_file(), alt="")
        with self.assertRaises(ValidationError):
            b.full_clean(exclude=["post"])

    def test_image_is_converted_to_webp_with_seo_filename(self):
        b = BlogBlock(post=self.post, kind="img", image=img_file(size=(3000, 2000)), alt="Pembe yapay gül demeti")
        b.full_clean(exclude=["post"])
        b.save()
        self.assertTrue(b.image.name.endswith("pembe-yapay-gul-demeti.webp"), b.image.name)
        self.assertLessEqual(max(b.image_width, b.image_height), 1400)


class BlogAdminTests(TestCase):
    def setUp(self):
        self.su = get_user_model().objects.create(username="adm", is_staff=True, is_superuser=True)
        self.client.force_login(self.su)

    def _post_data(self, blocks, **over):
        d = {"title": "Toptan Yapay Gül Rehberi", "slug": "", "primary_keyword": "toptan yapay gül", "seo_title": "", "meta_description": "",
             "excerpt": "Kısa özet.", "cover_alt": "", "author_name": "ASPIZ FLOWERS", "status": "published",
             "blocks-TOTAL_FORMS": len(blocks), "blocks-INITIAL_FORMS": 0, "blocks-MIN_NUM_FORMS": 0, "blocks-MAX_NUM_FORMS": 1000,
             "old_slugs-TOTAL_FORMS": 0, "old_slugs-INITIAL_FORMS": 0, "old_slugs-MIN_NUM_FORMS": 0, "old_slugs-MAX_NUM_FORMS": 1000}
        for i, (kind, text) in enumerate(blocks):
            d.update({f"blocks-{i}-kind": kind, f"blocks-{i}-text": text, f"blocks-{i}-order": 0, f"blocks-{i}-alt": "", f"blocks-{i}-caption": ""})
        d.update(over)
        return d

    def test_changelist_pages_open(self):
        for u in ("/admin/blog/blogpost/", "/admin/blog/blogpost/add/", "/admin/blog/blogsettings/"):
            r = self.client.get(u, follow=True, **H)
            self.assertEqual(r.status_code, 200, u)

    def test_h3_before_h2_is_rejected(self):
        r = self.client.post("/admin/blog/blogpost/add/", self._post_data([("h3", "Önce H3"), ("h2", "Sonra H2")]), **H)
        self.assertEqual(r.status_code, 200)
        self.assertIn("H2 başlığı olmalı", r.content.decode())
        self.assertEqual(BlogPost.objects.count(), 0)

    def test_valid_post_is_created_and_new_blocks_keep_typing_order(self):
        data = self._post_data([("h2", "Birinci"), ("p", "Metin"), ("h3", "Alt"), ("p", "Daha")])
        r = self.client.post("/admin/blog/blogpost/add/", data, **H)
        self.assertEqual(r.status_code, 302, getattr(r, "context", None) and r.context["adminform"].form.errors)
        post = BlogPost.objects.get()
        self.assertEqual([b.text for b in post.blocks.all()], ["Birinci", "Metin", "Alt", "Daha"])
        self.assertIsNotNone(post.published_at)

    def test_slug_change_creates_redirect(self):
        post = make_post()
        data = self._post_data([], slug="yeni-adres", status="published")
        data.update({"published_at_0": "2026-01-01", "published_at_1": "10:00:00"})
        r = self.client.post(f"/admin/blog/blogpost/{post.pk}/change/", data, **H)
        self.assertEqual(r.status_code, 302, getattr(r, "context", None) and r.context["adminform"].form.errors)
        self.assertTrue(BlogOldSlug.objects.filter(slug="toptan-yapay-gul-rehberi", post=post).exists())
        self.assertEqual(self.client.get("/blog/toptan-yapay-gul-rehberi/", **H).status_code, 301)


class BlogSeoReportTests(TestCase):
    def test_report_flags_thin_content_and_missing_cover(self):
        post = make_post()
        msgs = [m for lvl, m in analyze_post(post) if lvl == "warn"]
        self.assertTrue(any("çok kısa" in m for m in msgs))
        self.assertTrue(any("Kapak görseli yok" in m for m in msgs))

    def test_settings_singleton(self):
        a = BlogSettings.load(); b = BlogSettings.load()
        self.assertEqual(a.pk, b.pk)
        self.assertEqual(BlogSettings.objects.count(), 1)
