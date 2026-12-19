"""Ana sayfadaki dekor bannerlarını (media/hero/seed/dekor-1..5.webp) ilk kez oluşturur.

    python manage.py seed_hero_banners          # yoksa oluşturur, varsa dokunmaz
    python manage.py seed_hero_banners --reset  # hepsini silip yeniden oluşturur

Ürünler, kendi ürün adı/kategori adındaki anahtar kelimelere göre otomatik eşlenir; sonradan
Admin -> Hero banners'tan istediğiniz ürünleri ekleyip çıkarabilirsiniz.
"""
from pathlib import Path

from django.conf import settings
from django.core.files import File
from django.core.management.base import BaseCommand
from django.db.models import Q

from apps.core.models import HeroBanner
from apps.products.models import Product

BANNERS = [  # sıra = dekor-1..5.webp dosyalarının sırası
    ("Otel & Ofis Lobisi", "Geniş mekânlar için büyük boy dekor", ["gül", "ağaç", "agac", "yeşillik", "aranjman"]),
    ("Düğün & Organizasyon", "Çiçek kemer, vazo ve tavan süslemeleri", ["gül", "kasımpatı", "aranjman", "sarkıt", "sarkit"]),
    ("Kış Bahçesi & Teras", "Renkli mevsim çiçekleri ve yeşillikler", ["papatya", "ağaç", "agac", "sarmaşık", "sarkıt"]),
    ("Lüks Bar & Restoran", "Mor salkım ve gül aranjmanları", ["sarkıt", "sarkit", "gül", "yeşillik", "karanfil"]),
    ("Restoran & Kafe Dekoru", "Tavan sarkıtları ve vazo buketleri", ["sarkıt", "sarkit", "gül", "ağaç", "agac"]),
]


class Command(BaseCommand):
    help = "Dekor banner'larını örnek fotoğraflarla oluşturur."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true")

    def handle(self, *args, **opts):
        if opts["reset"]:
            HeroBanner.objects.all().delete()
        if HeroBanner.objects.exists():
            self.stdout.write("Banner zaten var; --reset ile yeniden oluşturabilirsiniz.")
            return
        seed_dir = Path(settings.MEDIA_ROOT) / "hero" / "seed"
        active = Product.objects.filter(is_active=True)
        for i, (title, sub, words) in enumerate(BANNERS, start=1):
            f = seed_dir / f"dekor-{i}.webp"
            if not f.exists():
                self.stderr.write(f"Eksik dosya: {f}")
                continue
            b = HeroBanner(title=title, subtitle=sub, order=i)
            with f.open("rb") as fh:
                b.image.save(f"dekor-{i}.webp", File(fh), save=False)
            b.save()
            q = Q()
            for w in words:
                q |= Q(name__icontains=w) | Q(category__name__icontains=w)
            b.products.set(active.filter(q).distinct()[:3])
            self.stdout.write(f"{title}: {b.products.count()} ürün")
