# OParl Paper and File pipeline contract

Agreed on 2026-10-04. This defines the first source-ingestion data contract;
it does not implement models, migrations, or pipeline code.

## Scope

For every BVV with a known OParl System endpoint, enumerate its complete OParl
`Paper` and `File` records. Do not ingest or normalize meetings, agenda items,
consultations, organizations, people, memberships, or locations at this stage.

This is a selective OParl client, not an OParl mirror. Persist only the fields
listed below and the expressly deferred source context in `extras`.

## Records and selected properties

| Record | Properties |
| --- | --- |
| `Paper` | Stable internal identity, owning `BVV`, canonical OParl URL, and a link to its current source version. |
| `PaperVersion` | Source `created` and `modified` timestamps, deletion state, reference, name, paper type, paper date, browser-facing OParl `web` URL, pipeline attempt, and `extras`. |
| `File` | Stable internal identity, canonical OParl URL, and a link to its current source version. |
| `FileVersion` | Source `created` and `modified` timestamps, deletion state, display name, file name, MIME type, source date, byte size, available source checksum, access URL, download URL, pipeline attempt, optional locally stored PDF blob, and `extras`. |
| `StoredPdf` | Generated SHA-256 content hash, local path, and byte size. A single blob may serve multiple File versions. |
| `PaperFile` | Many-to-many relationship between a Paper version and a File version, including the source role: main or auxiliary. |
| `PipelineAttempt` | The separately agreed attempt, input, configuration, status, timestamp, error, and provenance fields. It is the origin of each source version. |

`Paper` and `File` hold identity. Values supplied by OParl belong to their
version records, so upstream changes do not overwrite earlier source state.

## Deferred source context

Each `PaperVersion` and `FileVersion` has an `extras` JSON field for OParl
fields that are retained but not yet normalized. It may contain, when supplied:

- keywords;
- related-paper references;
- meeting, agenda-item, consultation, organization, person, and location
  references; and
- other expressly selected OParl fields needed to preserve their source
  context.

`extras` must not become an unbounded raw-payload archive. New keys require an
explicit data-contract decision.

## Files and versions

- Enumerate all File records associated with the selected Paper records.
- Download and persist every PDF locally. A file is a PDF when OParl declares
  `mimeType: application/pdf`; use the HTTP response `Content-Type` only when
  OParl does not provide a MIME type.
- Store PDFs by generated SHA-256 hash, deduplicating identical content without
  losing the originating File-version relationship.
- Preserve earlier source versions and local PDFs when OParl changes or deletes
  a Paper or File. Mark deletion as source state; do not treat it as a request
  to erase pipeline history.

## Explicit exclusions

- No raw OParl JSON mirror.
- No OParl license fields in the data model. Licence wording belongs to
  whoever republishes the data.
- No refresh scheduling, purge policy, source discovery, or publishing
  behavior.
- No semantic relationships derived from the references in `extras`.

The relevant source standard is [OParl Specification 1.1](https://dev.oparl.org/spezifikation).
