import apps.products.models
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0002_storycard_category'),
        ('products', '0008_product_seo_fields'),
    ]

    operations = [
        migrations.CreateModel(
            name='HeroBanner',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('image', models.ImageField(help_text='Dekor fotoğrafı. En iyi oran 16:9 (ör. 1344x756).', upload_to='hero/%Y/%m/', validators=[apps.products.models.validate_image_size])),
                ('title', models.CharField(help_text='Fotoğraf üstündeki kısa başlık. Aynı zamanda görselin alt metnidir.', max_length=80)),
                ('subtitle', models.CharField(blank=True, help_text='Opsiyonel kısa açıklama.', max_length=140)),
                ('link_url', models.CharField(blank=True, help_text="Boş bırakılırsa 'Tüm Ürünler' sayfasına gider.", max_length=300)),
                ('order', models.PositiveIntegerField(default=0, help_text='Küçük sayı önce gösterilir.')),
                ('is_active', models.BooleanField(default=True)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('products', models.ManyToManyField(blank=True, help_text='Bu fotoğrafta kullanılan ürünler. Yanda tek kart olarak sırayla gösterilir.', related_name='hero_banners', to='products.product')),
            ],
            options={
                'verbose_name': 'hero banner',
                'verbose_name_plural': 'hero banners',
                'ordering': ['order', '-created_at'],
            },
        ),
    ]
