from pathlib import Path

import pytest
from django.core.management import call_command

from kiezrausch.bvvs.models import BVV
from kiezrausch.config import ConfigError, Source, load_config

ROOT = Path(__file__).resolve().parent.parent
INSTANCE = (
    '[instance]\ncity = "X"\ntimezone = "UTC"\nuser_agent = "u"\n'
    '[topics]\nnames = ["Sonstiges"]\n'
)
TWICE = '[[sources]]\nname = "A"\nenabled = false\n'


def test_the_committed_configs_load(tmp_path):
    berlin = load_config(ROOT / "config.toml")  # Berlin, the worked example
    assert berlin.instance.city == "Berlin"
    assert berlin.enabled_names == ("Friedrichshain-Kreuzberg", "Pankow")
    # What a fork copies: it loads once the fork names itself in user_agent.
    example = (ROOT / "config.example.toml").read_text()
    with pytest.raises(ConfigError, match="user_agent is empty"):
        load_config(ROOT / "config.example.toml")
    filled = tmp_path / "config.toml"
    filled.write_text(example.replace('user_agent = ""', 'user_agent = "fork/1.0"'))
    assert load_config(filled).sources
    assert berlin.llm.provider == "anthropic" and berlin.llm.model


@pytest.mark.parametrize(
    "text, message",
    [
        (INSTANCE.replace("UTC", "Mars/Base"), "unknown time zone"),
        (
            INSTANCE + '[[sources]]\nname = "A"\napi_url = "http://a.example/"\n',
            "https",
        ),
        (INSTANCE + '[[sources]]\nname = "A"\nenabled = true\n', "https"),
        (INSTANCE + TWICE + TWICE, "twice"),
        (INSTANCE.replace("Sonstiges", "Verkehr"), "Sonstiges"),
        (INSTANCE.replace('["Sonstiges"]', '["Sonstiges", "Sonstiges"]'), "unique"),
        (INSTANCE + '[llm]\nprovider = "openai"\n', "unsupported provider 'openai'"),
    ],
)
def test_a_rule_we_set_in_the_config_fails_with_a_plain_message(
    tmp_path, text, message
):
    path = tmp_path / "config.toml"
    path.write_text(text)
    with pytest.raises(ConfigError, match=message):
        load_config(path)


def test_sync_sources_is_idempotent_and_never_deletes(db, settings):
    settings.SOURCES = [Source(name="Testburg", api_url="https://a.example/oparl")]
    before = BVV.objects.count()

    call_command("sync_sources")
    call_command("sync_sources")
    assert BVV.objects.count() == before + 1

    settings.SOURCES = [Source(name="Testburg", api_url="https://b.example/oparl")]
    call_command("sync_sources")
    assert BVV.objects.get(name="Testburg").api_url == "https://b.example/oparl"
    assert BVV.objects.count() == before + 1  # Berlin rows stay, nothing deleted
