"""Read and check config.toml, the choices that define one instance.

Secrets and server values stay in .env; framework internals stay in settings.py.
Unknown keys are errors, so a typo in config.toml is caught instead of ignored.
"""

from __future__ import annotations

import tomllib
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    field_validator,
    model_validator,
)


class ConfigError(RuntimeError):
    pass


class _Section(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Instance(_Section):
    city: str = Field(min_length=1)
    timezone: str = Field(min_length=1)
    user_agent: str

    @field_validator("user_agent")
    @classmethod
    def _user_agent_named(cls, value: str) -> str:
        if not value.strip():
            raise ValueError(
                "user_agent is empty; name your instance and give a contact, as "
                '"<name>/<version> (+<contact URL or address>)"'
            )
        return value

    @model_validator(mode="after")
    def _timezone_exists(self) -> Instance:
        try:
            ZoneInfo(self.timezone)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError(f"unknown time zone {self.timezone!r}") from exc
        return self


SUPPORTED_PROVIDERS = ("anthropic",)


class Llm(_Section):
    provider: str = "anthropic"
    # The model the extraction prompts were verified against. KIEZRAUSCH_EXTRACTION_MODEL
    # in .env overrides it for local experiments.
    model: str = Field(default="claude-haiku-4-5", min_length=1)
    # Estimated spend (USD) at which one run of that step stops. Always applies;
    # `pipeline --max-usd` sets another cap for one run.
    max_usd_findings: float = Field(default=7.5, gt=0)
    max_usd_topics: float = Field(default=0.5, gt=0)

    @model_validator(mode="after")
    def _supported(self) -> Llm:
        if self.provider not in SUPPORTED_PROVIDERS:
            raise ValueError(
                f"unsupported provider {self.provider!r}; "
                f"supported: {', '.join(SUPPORTED_PROVIDERS)}"
            )
        return self


class Source(_Section):
    name: str = Field(min_length=1)
    website_url: str = ""
    api_url: str = ""
    enabled: bool = True

    @model_validator(mode="after")
    def _https_endpoint(self) -> Source:
        # A council without an OParl endpoint may be listed, but not enabled.
        if (self.enabled or self.api_url) and not self.api_url.startswith("https://"):
            raise ValueError(f"source {self.name!r} needs an https api_url")
        return self


class Topics(_Section):
    names: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def _valid(self) -> Topics:
        if len(set(self.names)) != len(self.names):
            raise ValueError("topic names must be unique")
        # The topic prompt tells the model to fall back to "Sonstiges".
        if "Sonstiges" not in self.names:
            raise ValueError('topics must include the fallback topic "Sonstiges"')
        return self


class Config(_Section):
    instance: Instance
    llm: Llm = Llm()
    topics: Topics
    sources: list[Source] = []

    @model_validator(mode="after")
    def _unique_names(self) -> Config:
        names = [source.name for source in self.sources]
        duplicates = sorted({name for name in names if names.count(name) > 1})
        if duplicates:
            raise ValueError(f"source names appear twice: {', '.join(duplicates)}")
        return self

    @property
    def enabled_names(self) -> tuple[str, ...]:
        return tuple(source.name for source in self.sources if source.enabled)


def load_config(path: Path) -> Config:
    """Parse and check ``path``; raise ConfigError with a plain message if invalid."""
    with path.open("rb") as handle:
        raw = tomllib.load(handle)
    try:
        return Config.model_validate(raw)
    except ValidationError as exc:
        raise ConfigError(f"{path} is not valid:\n{exc}") from exc
