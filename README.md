# kiezrausch

kiezrausch turns council papers into structured data with sources. It reads a
council's papers through its OParl interface, downloads their PDFs, extracts
the text and has a language model draft findings from each paper. Every
finding carries the quoted passage, the page and a link to the source PDF.
Further steps sort papers into the topics configured for the instance and
resolve the places they mention.

One config file sets up one instance for one city. The Berlin district
assemblies (BVV) are the worked example.

It is built first for data journalists: a shared schema of sourced records
instead of a one-off script for every story. Civil-society groups,
researchers and other cities can run their own instance.

## Where it's going

The next step is Kiez-Objekte: concrete things that exist in any city, such
as a cycle lane, a building project or a parking zone, tracked with their
status across several papers. Each would link to the findings it was built
from. This is a plan; none of it is in the code yet. Which objects come first
depends on research with the people who would use them.

## Principles

The code follows these rules, and a change that breaks one isn't merged.

- Every finding links to its source PDF, the page and the quoted passage.
- What a paper says is kept apart from what a model or another step derived
  from it, where a reader could mistake one for the other.
- Reruns never overwrite earlier results, and every attempt is recorded.
- Human reviews are stored apart from the output they judge. The pipeline
  never marks its own output as accepted.
- Downloads use https only, come only from the council's OParl host, and
  have size limits.
- Every AI run stops at a spending cap.

## Set up an instance

You need [uv](https://docs.astral.sh/uv/) and Python 3.13 (uv can install
it). The two model steps need an Anthropic API key; everything else runs
without one.

1. Copy `config.example.toml` to `config.toml` and edit it (see
   [Configure](#configure)). `user_agent` is empty in the template, and the
   app won't start until you fill it in: name your instance and give a
   contact. The committed `config.toml` is Berlin's; a fork replaces it.
2. Copy `.env.example` to `.env`. Set `ANTHROPIC_API_KEY` if you will run the
   model steps.
3. Set up the database and load the councils from the config:

   ```console
   uv sync
   uv run python manage.py migrate
   uv run python manage.py createsuperuser
   uv run python manage.py sync_sources
   ```

## Run the pipeline

Each step works on one council from `config.toml` (`--bvv` takes its name)
and is recorded as an attempt. A rerun never overwrites earlier results.

| Step | What it does | Paid |
|---|---|---|
| `ingest_papers` | reads the council's papers and their files through OParl | no |
| `download_pdfs` | downloads the PDFs | no |
| `extract_text` | extracts the text, page by page | no |
| `extract_findings` | a model drafts findings, each with its quote and page | yes |
| `classify_topics` | a model sorts papers into the configured topics | yes |
| `resolve_places` | looks up the places the findings mention (Nominatim) | no |

```console
uv run python manage.py pipeline ingest_papers --bvv Pankow --newest-pages 3
uv run python manage.py pipeline download_pdfs --bvv Pankow --limit 20
uv run python manage.py pipeline extract_text --bvv Pankow
uv run python manage.py pipeline extract_findings --bvv Pankow --limit 20
uv run python manage.py pipeline classify_topics --bvv Pankow
uv run python manage.py pipeline resolve_places --bvv Pankow --limit 100
```

The paid steps refuse to start without an API key and stop at their spending
cap (`--max-usd` sets another one for a single run). `--verbose` prints when a
step starts and ends. `uv run python manage.py pipeline --help` lists every
option.

To look at the results, start the server and open the read-only admin at
<http://127.0.0.1:8000/admin/>:

```console
uv run python manage.py runserver
```

## Configure

| File | Holds |
|---|---|
| `config.toml` | choices that define this instance; committed |
| `.env` | secrets and per-machine values; never committed |
| `settings.py` | framework internals; not for forks to edit |

The app needs `config.toml` and stops with a clear message without it.
Unknown keys are errors, so a typo is caught. To use another file for one
run, set `KIEZRAUSCH_CONFIG`. After changing `[[sources]]`, run
`uv run python manage.py sync_sources` (running it twice changes nothing).

### config.toml

| Key | Meaning | Example |
|---|---|---|
| `[instance]` `city` | added to place lookups | `"Berlin"` |
| `[instance]` `timezone` | an IANA time zone name | `"Europe/Berlin"` |
| `[instance]` `user_agent` | sent with every OParl and Nominatim request; names your instance and a contact | `"kiezrausch/0.1 (+https://github.com/Wisbits/kiezrausch)"` |
| `[llm]` `provider` | AI provider; only `"anthropic"` is supported | `"anthropic"` |
| `[llm]` `model` | the model the prompts were verified against | `"claude-haiku-4-5"` |
| `[llm]` `max_usd_findings` | estimated spend (USD) at which one findings run stops | `7.5` |
| `[llm]` `max_usd_topics` | the same for one topics run | `0.5` |
| `[topics]` `names` | the topics the classifier chooses from; must include `"Sonstiges"` | `["Verkehr & Mobilität", "Sonstiges"]` |
| `[[sources]]` `name`, `website_url`, `api_url`, `enabled` | one block per council; `api_url` is its OParl System endpoint (https only); only enabled sources can be processed | `enabled = true` |

### .env

| Variable | Meaning |
|---|---|
| `ANTHROPIC_API_KEY` | the AI provider key (secret) |
| `KIEZRAUSCH_CONFIG` | path of another config file |
| `KIEZRAUSCH_EXTRACTION_MODEL` | overrides `[llm] model` for local experiments; a warning is logged at startup |
| `KIEZRAUSCH_HTTP_USER_AGENT` | overrides `[instance] user_agent` |
| `KIEZRAUSCH_DATA_DIR` | where downloaded PDFs are stored (default `.kiezrausch`) |
| `KIEZRAUSCH_OPARL_DELAY` | seconds between OParl requests (default `0.2`) |
| `KIEZRAUSCH_NOMINATIM_URL` | the place lookup service |
| `KIEZRAUSCH_ADMIN_PATH` | the admin's address; on a server, a long random value (default `admin`) |
| `KIEZRAUSCH_DOMAIN`, `KIEZRAUSCH_SECRET_KEY`, `KIEZRAUSCH_DB_PATH`, `KIEZRAUSCH_STATIC_ROOT` | server only; setting the domain turns on production mode |

The app reads `.env` itself. `.env.example` lists every variable with
comments.

### The AI setup

Anthropic is the only supported provider for now. The model in `config.toml`
is the one the extraction prompts were verified against. Results record the
provider, model and prompt version that produced them. All model calls go
through `src/kiezrausch/pipelines/llm.py`, and tests never reach a real
provider.

## Develop

```console
uv run pytest                    # offline: no network, no paid calls, no API key
uv run ruff check . && uv run ruff format --check .
uv run python manage.py check
uv run python manage.py makemigrations --check
```

To contribute, read [CONTRIBUTING.md](CONTRIBUTING.md). Background:
[architecture boundaries](docs/prototype-architecture.md),
[the OParl Paper and File contract](docs/oparl-paper-file-pipeline-contract.md),
[how a BVV paper moves through the assembly](docs/domain/bvv-paper-lifecycle.md).

## Known limits

- The database is SQLite while prototyping; PostgreSQL is the target.
- Anthropic is the only AI provider.
- Prompts live in code; moving them into versioned files is planned.
- Downloads come only from the host of a council's OParl endpoint. Councils
  that serve files from another host, or publish documents only as auxiliary
  files (for example Köln), are not supported yet.
- Some code is still specific to Berlin, such as the council model, the
  prompts and the place lookup. Making it generic is planned.

## Licence

Copyright © 2026 Rafael Can Savastürk and contributors.

This program is free software: you can redistribute it and/or modify it under
the terms of the GNU Affero General Public License as published by the Free
Software Foundation, either version 3 of the License, or (at your option) any
later version. See [LICENSE](LICENSE) for the full text.

The name kiezrausch and its logo are not covered by this licence. If you run
a public instance, give it your own name.
