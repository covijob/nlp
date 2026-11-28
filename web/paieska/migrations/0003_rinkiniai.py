from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('paieska', '0002_be_triuksmo'),
    ]

    operations = [
        migrations.CreateModel(
            name='Rinkinys',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('pavadinimas', models.CharField(max_length=200, unique=True)),
                ('sukurta', models.DateTimeField(auto_now_add=True)),
                ('frazes', models.ManyToManyField(blank=True, related_name='rinkiniai', to='paieska.fraze')),
            ],
            options={
                'ordering': ['pavadinimas'],
            },
        ),
    ]
