# Contributing to kiezrausch

kiezrausch turns council papers into structured data with sources. Thank you
for helping. This page says how we work, what never changes, and how to get a
change in.

Issues and pull requests can be written in English or German.

## How we work

- **Issues are open to everyone.** Bugs, questions, ideas, a council whose
  OParl data breaks the pipeline: open an issue.
- **Code changes start with an issue.** Describe the change first. Once we
  agree on it in the issue, we invite a pull request. A pull request without
  an agreed issue may be closed without review; that says nothing about the
  quality of the work.
- **Pull requests are on hold for now.** We accept outside pull requests once
  the contributor licence agreement is published (see below). Until then,
  issues are the way to take part.
- **Small slices.** Each change should run end to end on its own. Several
  small pull requests beat one large one.
- **The maintainer reviews and merges.**

## What never changes

The [principles in the README](README.md#principles) are not up for
negotiation. A change that weakens one will not be merged, however useful it
is. In particular, OParl responses are untrusted: do not widen the download
rules to make a download work.

## Rules for code

- **No tracking.** No dependency that sends data to third parties: no
  analytics, no CDNs.
- **Check new dependencies before adding them.** For every Python package or
  GitHub Action, look it up on its registry: publisher, source repository,
  first release date. CI (`scripts/check_lock.py`) fails on Python packages
  that don't exist, are yanked or are less than 30 days old.
- **Pipeline steps are explicit.** Steps are functions in
  `src/kiezrausch/pipelines/`, called with explicit inputs. No pipeline logic
  in model `save()` or in signals.
- **All model calls go through `src/kiezrausch/pipelines/llm.py`.** Models
  produce structured data, never free-form answers.
- **Keep it plain.** Prefer the standard library and what Django already
  provides. No convenience extras or extra dependencies unless the issue asks
  for them.
- **Tests where they earn their keep.** Cover pipeline invariants and
  non-obvious parsing (versioning, rerun behaviour, source quirks). Prefer
  one table-driven test over many near-duplicates. No tests for framework
  boilerplate. Tests never make paid API calls; fake the model call.
- **Security settings are never weakened** to make something start.

## Set up

Follow [Set up an instance](README.md#set-up-an-instance) in the README. You
don't need an API key to work on most of the code: tests run offline, and only
`extract_findings` and `classify_topics` call a model.

Running pipeline steps against a real council downloads public documents and,
for the model steps, costs money. Every paid step has a spending cap; see
`uv run python manage.py pipeline --help`.

## Making a change

1. Agree on the change in an issue.
2. Fork, and branch from `main`.
3. Make the change as a small slice that runs end to end.
4. Run the checks:
   ```console
   uv run ruff check . && uv run ruff format --check .
   uv run python manage.py check && uv run python manage.py makemigrations --check
   uv run pytest
   ```
5. Sign the contributor licence agreement (once it is published).
6. Open a pull request that links the issue and says what changed, what you
   checked and what you did not check.

## Contributor licence agreement (CLA)

Before we can merge your first pull request, you sign our contributor licence
agreement once. You keep the copyright in your contribution. You grant the
maintainer (Rafael Can Savastürk, and later the company that carries the
project) a licence to use your contribution under other terms as well,
including in the maintainer's own non-public software.

Why: we want kiezrausch to be a shared foundation, a data engine that any
newsroom, group or city can run, not a tool for a handful of organisations.
Building and maintaining it takes paid time. So the engine stays free, and
what is built on top of it, such as presenting the data or further analysis,
may earn money. That income pays for the engine.

The CLA makes this possible: it lets the maintainers combine the pipeline
with software of their own without that software falling under the AGPL. The
pledge below makes sure this never takes anything away from the pipeline
itself.

The agreement is being finalised. We'll link it here, with how to sign, when
it is published.

## Our pledge

- **Everything in this repository stays free software.** Every contribution
  is published here under the AGPL-3.0-or-later, now and in every future
  version. The CLA never takes a contribution out of the open pipeline.
- **Pipeline features are never held back.** Improvements to the pipeline,
  its guard rails, prompts, check rules, data schema and test corpus land in
  this repository for everyone. There is no closed or paid edition of the
  pipeline.
- **No private version of the pipeline.** Software the maintainers build on
  top of it uses the pipeline published here, with every improvement to the
  pipeline itself landing here.

## AI coding assistants

You are welcome to use them. You are responsible for every line you submit,
and the rules above apply to generated code as well.

The repository ships no AI configuration (`CLAUDE.md`, `AGENTS.md` and
`.claude/` are git-ignored), so your own setup is never overridden. Keep your
instructions in your user-level configuration or a local, git-ignored file.

## Licence, name and logo

The code and everything else in this repository, including prompts, check
rules, data schema and test corpus, are licensed under the
[GNU Affero General Public License v3.0 or later](LICENSE). Your
contributions are licensed under the same terms, and under the CLA above.

The name kiezrausch and its logo are not covered by that licence. If you run
a public instance, give it your own name and look.

## Reporting a security problem

Do not open a public issue. Use "Report a vulnerability" on the repository's
Security tab, so we can fix it before it is public.
