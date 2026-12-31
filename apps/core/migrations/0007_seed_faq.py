from django.db import migrations

FAQS = [
    ("Nasıl sipariş verebilirim?", "Sipariş talebiniz WhatsApp üzerinden alınır. Stok durumu ve sipariş toplamı teyit edildikten sonra ödemeye geçilir."),
    ("Hangi ödeme yöntemleri geçerli?", "Banka havalesi veya EFT ile ödeyebilirsiniz. İSTOÇ mağazamızda nakit ya da banka/kredi kartı da geçerlidir."),
    ("Siparişim ne zaman kargoya verilir?", "İş günlerinde saat 11.00’e kadar ödemesi onaylanan siparişler aynı gün, sonrasında onaylananlar en geç bir sonraki iş günü kargoya teslim edilir."),
    ("Şehir dışına gönderim yapıyor musunuz?", "Evet. Türkiye geneline kargo ve ambar ile gönderim yapıyoruz."),
]


def seed(apps, schema_editor):
    Faq = apps.get_model("core", "Faq")
    if not Faq.objects.exists():
        Faq.objects.bulk_create([Faq(question=q, answer=a, order=i) for i, (q, a) in enumerate(FAQS)])


class Migration(migrations.Migration):
    dependencies = [("core", "0006_faq_review")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
