"""Ana sayfanın şu an yayında olan SEO metinlerini yeni tablolara aktarır (görünüm değişmez)."""
from django.db import migrations

from apps.core.seo_defaults import DEFAULT_CONTENT as D


def seed(apps, schema_editor):
    Content = apps.get_model("core", "HomeSeoContent")
    Section = apps.get_model("core", "HomeSeoSection")
    Group = apps.get_model("core", "HomeSeoGroup")
    keys = ("seo_title", "meta_description", "primary_keyword", "h1", "h1_accent", "lead",
            "groups_h2", "groups_h2_accent", "groups_intro")
    obj, created = Content.objects.get_or_create(pk=1, defaults={k: D[k] for k in keys})
    if not created:
        return
    for i, sec in enumerate(D["sections"]):
        Section.objects.create(seo=obj, order=i, **sec)
    for i, grp in enumerate(D["groups"]):
        Group.objects.create(seo=obj, order=i, **grp)


class Migration(migrations.Migration):
    dependencies = [("core", "0004_home_seo_content")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
