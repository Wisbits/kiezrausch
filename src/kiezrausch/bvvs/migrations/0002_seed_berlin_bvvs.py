from django.db import migrations


BERLIN_BVVS = [
    (
        "Charlottenburg-Wilmersdorf",
        "https://www.berlin.de/ba-charlottenburg-wilmersdorf/politik/bezirksverordnetenversammlung/",
        "https://www.sitzungsdienst-charlottenburg-wilmersdorf.de/oi/oparl/1.0/system.asp",
    ),
    (
        "Friedrichshain-Kreuzberg",
        "https://www.berlin.de/ba-friedrichshain-kreuzberg/politik-und-verwaltung/bezirksverordnetenversammlung/",
        "https://www.sitzungsdienst-friedrichshain-kreuzberg.de/oi/oparl/1.0/system.asp",
    ),
    (
        "Lichtenberg",
        "https://www.berlin.de/ba-lichtenberg/politik-und-verwaltung/bezirksverordnetenversammlung/",
        "https://www.sitzungsdienst-lichtenberg.de/oi/oparl/1.0/system.asp",
    ),
    (
        "Marzahn-Hellersdorf",
        "https://www.berlin.de/ba-marzahn-hellersdorf/politik-und-verwaltung/bezirksverordnetenversammlung/",
        "https://www.sitzungsdienst-marzahn-hellersdorf.de/oi/oparl/1.1/system.asp",
    ),
    (
        "Mitte",
        "https://www.berlin.de/ba-mitte/politik-und-verwaltung/bezirksverordnetenversammlung/",
        "https://www.sitzungsdienst-mitte.de/oi/oparl/1.0/system.asp",
    ),
    (
        "Neukölln",
        "https://www.berlin.de/ba-neukoelln/politik-und-verwaltung/bezirksverordnetenversammlung/",
        "https://www.sitzungsdienst-neukoelln.de/oi/oparl/1.0/system.asp",
    ),
    (
        "Pankow",
        "https://www.berlin.de/ba-pankow/politik-und-verwaltung/bezirksverordnetenversammlung/",
        "https://www.sitzungsdienst-pankow.de/oi/oparl/1.0/system.asp",
    ),
    (
        "Reinickendorf",
        "https://www.berlin.de/ba-reinickendorf/politik-und-verwaltung/bezirksverordnetenversammlung/",
        "https://www.sitzungsdienst-reinickendorf.de/oi/oparl/1.0/system.asp",
    ),
    (
        "Spandau",
        "https://www.berlin.de/ba-spandau/politik-und-verwaltung/bezirksverordnetenversammlung/",
        "",
    ),
    (
        "Steglitz-Zehlendorf",
        "https://www.berlin.de/ba-steglitz-zehlendorf/politik-und-verwaltung/bezirksverordnetenversammlung/",
        "https://www.sitzungsdienst-steglitz-zehlendorf.de/oi/oparl/1.0/system.asp",
    ),
    (
        "Tempelhof-Schöneberg",
        "https://www.berlin.de/ba-tempelhof-schoeneberg/politik-und-verwaltung/bezirksverordnetenversammlung/",
        "https://www.sitzungsdienst-tempelhof-schoeneberg.de/oi/oparl/1.0/system.asp",
    ),
    (
        "Treptow-Köpenick",
        "https://www.berlin.de/ba-treptow-koepenick/politik-und-verwaltung/bezirksverordnetenversammlung/",
        "https://www.sitzungsdienst-treptow-koepenick.de/oi/oparl/1.0/system.asp",
    ),
]


def seed_berlin_bvvs(apps, schema_editor) -> None:
    BVV = apps.get_model("bvvs", "BVV")
    BVV.objects.bulk_create(
        [
            BVV(name=name, website_url=website_url, api_url=api_url)
            for name, website_url, api_url in BERLIN_BVVS
        ]
    )


class Migration(migrations.Migration):
    dependencies = [("bvvs", "0001_initial")]

    operations = [migrations.RunPython(seed_berlin_bvvs, migrations.RunPython.noop)]
