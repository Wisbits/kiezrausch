# Generated manually for the first kiezrausch Django model.

from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="BVV",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("name", models.CharField(max_length=255, unique=True)),
                ("website_url", models.URLField()),
                ("api_url", models.URLField(blank=True)),
            ],
            options={
                "verbose_name": "BVV",
                "verbose_name_plural": "BVVs",
            },
        ),
    ]
