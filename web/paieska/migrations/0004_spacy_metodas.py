from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('paieska', '0003_rinkiniai'),
    ]

    operations = [
        migrations.AlterField(
            model_name='tyrimas',
            name='metodas',
            field=models.CharField(choices=[('bge', 'Tik BGE-M3'), ('raktas_bge', 'Raktas (taisyklės) + BGE-M3'), ('spacy_bge', 'Raktas (spaCy NER) + BGE-M3')], max_length=20),
        ),
    ]
