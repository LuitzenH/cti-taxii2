# TAXII 2.2 Proposal: Get Collection Export (bulk snapshot)

Part of the bulk-transfer proposal set (`bulk-*.md`). Optional feature, capability `export`.

## In short

A new client that wants a complete collection has to fetch it page by page, which can take
thousands of requests.

**Proposal:** the server prepares the whole collection as one or more files. The client
downloads those and gets a bookmark to continue from there with normal updates.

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
| **next_expires** (required) | timestamp | Until when **next** can be used. **MUST** leave enough time to download all files; `next_ttl` does not apply. |
| **files** (required) | list of type export-file | |

export-file: **url** (required), **media_type** (required), **count** (optional),
**size** (optional, octets), **sha256** (optional, over the file content before any HTTP
content coding), **expires** (optional, timestamp, when the URL stops working).

Requirements:
- Files **MUST** contain one STIX Object per line (newline-delimited JSON). A server **MAY**
  pre-compress files and serve them with a content coding.
- File URLs **MUST NOT** give access to clients that cannot read the Collection. A server
  uses the same authorization as for the Collection, or short-lived signed URLs, which
  also work with a CDN. File URLs **SHOULD** support HTTP range requests so downloads can be
  resumed.
- A server **MAY** answer with HTTP 202 (Accepted) and a status resource while the export
  is built (as FHIR Bulk Data `$export` does); the client polls until it is ready.

## Backward compatibility

New optional endpoint.

## Open questions

1. Media type for the files: `application/x-ndjson` or a registered STIX type? A `+json-seq`
   suffix does not fit: it means JSON text sequences (RFC 7464), which put a record
   separator before each object, not one object per line.
2. How do servers handle marking-based access control: one export per access group, or
   generated per client?
3. Is a separate export needed if the shared feed (`bulk-08`) is adopted? Reading all
   segments is the same initial load.
