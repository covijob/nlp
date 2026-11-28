from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('paieska', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='tyrimas',
            name='be_triuksmo',
            field=models.BooleanField(default=False),
        ),
    ]
