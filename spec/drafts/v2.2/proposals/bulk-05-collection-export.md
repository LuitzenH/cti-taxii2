# TAXII 2.2 Proposal: Get Collection Export (bulk snapshot)

Part of the bulk-transfer proposal set (`bulk-*.md`). Optional feature, capability `export`.

## Problem

An initial load of a large collection needs thousands of sequential requests. On 1M
synthetic objects (641 MB) a pre-built NDJSON export with zstd is 87 MB, one request, and
about 15 s on a 50 ms / 100 Mbit/s link (model), against about 586 s for `limit=100`
paging. Implementations already offer bulk paths outside TAXII (OpenCTI streams and CSV
feeds, IMX zip export). FHIR Bulk Data (`$export`) and CSAF 2.0 distribution use the same
pattern.

## Goals

1. Fast, resumable, verifiable initial load.
2. A defined hand-off from the snapshot to incremental sync.

## Proposed changes – new section 5.10

`GET {api-root}/collections/{id}/export/`

Export Resource:

| Property Name | Type | Description |
|---|---|---|
| **snapshot_time** (required) | timestamp | Point in time of the content. |
| **next** (required) | string | Value to use with Get Objects or Get Collection Changes to receive everything after the snapshot. |
| **files** (required) | list of type export-file | |

export-file: **url** (required), **media_type** (required), **count** (optional),
**size** (optional, octets), **sha256** (optional).

Requirements:
- Files **MUST** contain one STIX Object per line (newline-delimited JSON). A server **MAY**
  pre-compress files and serve them with a content coding.
- File URLs **MUST** require the same authorization as the Collection and **SHOULD** support
  HTTP range requests so downloads can be resumed.
- A server **MAY** answer with HTTP 202 (Accepted) and a status resource while the export
  is built (as FHIR Bulk Data `$export` does); the client polls until it is ready.

## Backward compatibility

New optional endpoint.

## Open questions

1. Media type for the files: NDJSON, JSON text sequences (RFC 7464), or a registered
   `application/stix+json-seq`?
2. How do servers handle marking-based access control: one export per access group, or
   generated per client?
