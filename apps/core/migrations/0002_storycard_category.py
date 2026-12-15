import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0001_initial'),
        ('products', '0008_product_seo_fields'),
    ]

    operations = [
        migrations.AddField(
            model_name='storycard',
            name='category',
            field=models.ForeignKey(blank=True, help_text="Pick the category this card is about. Its icon becomes the small circle on the card and its name is shown under the card.", null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='story_cards', to='products.category'),
        ),
    ]
