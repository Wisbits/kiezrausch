# Prototype architecture: agreed boundaries

Agreed on 2026-09-24. This defines architecture boundaries, not implemented or
verified capabilities. Model and pipeline names below are placeholders.

## Responsibilities

- Models store fields, relationships, source records, intermediate outputs,
  derived records, and processing history. Keep them lightweight, with
  structural integrity constraints and without hidden processing workflows or
  publication side effects.
- API endpoints expose explicit operations with documented request, response,
  and error shapes through an OpenAPI/Swagger-style interface. They authorize
  and initiate operations and expose their progress and results.
- A `pipelines/` module owns transformations between persisted record types.
  Group related processing steps in dedicated files, such as sourcing,
  extraction, and enrichment. Each named step is independently callable with
  explicit input record IDs and options.
- Keep the implementation together initially for simplicity and experiment
  speed. Avoid a generic pipeline engine or speculative reuse abstractions.

## Transformation and history contract

An illustrative flow is discovered source → SourcedDocument →
ExtractionCandidates → typed, enriched records. Machine processing and human
review may contribute to the later stages.

- Distinguish a processing attempt from the records it produces. A single
  processed flag is insufficient to describe reruns or partial failures.
- Record each attempt's inputs, step name and version, configuration, status,
  timestamps, and errors.
- Reruns preserve earlier outputs and create another output set associated
  with the new attempt. They do not overwrite earlier extraction results.
- Require explicit selection of the accepted result. Successful processing
  alone neither selects outputs nor publishes them.
- Link derived records to their inputs so a published claim can be traced
  through its transformations to its source.
- Record human acceptance, rejection, and correction explicitly, including
  the actor and a reason where relevant.
- Use separate tables for meaningfully different record types, rather than
  every workflow status. Review states can belong to one candidate type with
  recorded review decisions.
- Keep processing, acceptance, and publication distinct. Automated preparation
  requires explicit human approval before publication.

## Backend foundation

Use Django with Django Ninja.

- Django supplies the relational ORM, migrations, and future operator identity
  and permission foundation.
- Django Ninja exposes explicit, typed API operations and their request,
  response, and error shapes through OpenAPI documentation.
- Prefer Ninja routes and schemas over Django REST Framework viewsets,
  serializers, and routers. This preserves direct visibility of each public
  and operator operation while retaining Django expertise and persistence.
- Do not put pipeline logic in model `save()` methods or Django signals. API
  operations invoke named pipeline steps explicitly.

## Decisions still open

Database deployment, execution mechanism, final schemas, endpoint shapes, and
tool choices remain undecided. Dagster or another orchestrator is a possible
future execution environment, not a current dependency or promised migration.

The five previously proposed milestones were not accepted. Technical design
preferences are being settled before replacement milestones are defined.
