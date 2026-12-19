<!-- DRAFT – not submitted. Layout follows spec/drafts/v2.2/proposals/*.md (see PR #122).
     Section numbers refer to spec/taxii-v2.1.md on branch 2.1_errata1 @5fc5ed9.
     New text is shown as it would appear; [E] = candidate errata, [2.2] = TAXII 2.2. -->

# TAXII 2.2 Proposal: Scalable bulk transfer

## Goals

1. Paging never loses or silently skips objects.
2. A client can move a large collection with few requests and few bytes.
3. A client can stay in sync, including deletions, without re-reading the collection.
4. Every new feature is optional for servers and discoverable by clients.

## Non-goals

1. Changing the envelope format or the existing endpoints in a breaking way.
2. A query language (see #124) or graph traversal (#15).
3. Content push / Channels (section 6 stays reserved).

## Summary of changes

| # | Section | Change | Vehicle |
|---|---|---|---|
| 1 | 5.3.1, 5.8.1 | add optional `next` to manifest and versions resources | [E] |
| 2 | 3.5 | note on ties with `added_after` paging | [E] |
| 3 | 1.6.6 | HTTP versions and content coding | [E] text, [2.2] SHOULD |
| 4 | 3.4, 3.5, 3.7 | tie-safe `next` semantics and lifetime | [2.2] |
| 5 | 4.2.1 | `max_page_size`, `next_ttl`, `capabilities` on the API Root | [2.2] |
| 6 | 5.9 (new) | Get Collection Changes (change feed with tombstones) | [2.2] optional |
| 7 | 5.10 (new) | Get Collection Export (bulk snapshot) | [2.2] optional |
| 8 | 3.4 | `wait` URL parameter (long-poll) | [2.2] optional |
| 9 | 1.6.10, 3.4.1, 3.7 | STIX 2.2 alignment | [2.2] |

---

## 1. [E] `next` on manifest and versions (5.3.1, 5.8.1)

Add a row to both property tables, after **more**:

| Property Name | Type | Description |
|---|---|---|
| **next** (optional) | string | This property identifies the server provided value of the next record or set of records in the paginated data set. This property **MAY** be populated if the **more** property is set to true. This value is opaque to the client. See section 3.5. |

## 2. [E] Note on ties (3.5)

Append after the paragraph that introduces the `added_after` fallback:

> Note: The **added_after** URL parameter selects objects added strictly after the given
> timestamp. When several objects share the same **date_added** value and a page ends among
> them, paging with the value of the X-TAXII-Date-Added-Last header skips the remaining
> objects with that value. Clients therefore use the **next** property whenever it is
> provided, and servers that can store several objects with the same **date_added** value
> are encouraged to always provide **next** when **more** is true.

## 3. Transport (1.6.6)

[E] text:

> The TAXII protocol defined in this specification uses HTTPS (HTTP over TLS) as the
> transport for all communications. TAXII uses HTTP semantics as defined in [RFC9110] and
> does not depend on a particular HTTP version; HTTP/1.1, HTTP/2 and HTTP/3 can be used.
> HTTP content coding (section 8.4 of [RFC9110]), for example gzip, can be applied to
> requests and responses.

[2.2] normative addition:

> TAXII Servers **SHOULD** support the gzip content coding for responses and **MAY** support
> other registered content codings such as zstd [RFC8878] and br [RFC7932]. TAXII Clients
> **SHOULD** include an Accept-Encoding header. The **max_content_length** of an API Root
> applies to the request body as transmitted, after content coding.

## 4. [2.2] Tie-safe `next` (3.4 `next` row, 3.5)

Replace the description of `next` in the 3.4 table:

> A single string value that indicates the next record or set of records in the dataset
> that the client is requesting. A client would get this value from the **next** property of
> a previous response and use it along with the original query/filter parameters to
> paginate through additional records. This value is opaque to clients.
>
> A response to a request that includes a **next** value **MUST** contain the records that
> follow the last record of the response that provided it, in the sort order of section 3.3,
> and **MUST NOT** repeat records of earlier pages unless they were added again. Records
> added to the Collection after the first request of a paging sequence **MAY** be returned.
>
> A **next** value **MUST** remain valid for at least the number of seconds given in the
> **next_ttl** property of the API Root (section 4.2.1). If a server receives an expired or
> unknown **next** value, it **MUST** return an HTTP 400 (Bad Request) or HTTP 410 (Gone).

Replace the second paragraph of 3.5:

> If more objects are available … then the response **MUST** have a value of true in the
> **more** property. The response **MUST** also have a **next** property, unless every object
> in the response has a **date_added** value that no other object in the Collection shares.

## 5. [2.2] API Root properties (4.2.1)

| Property Name | Type | Description |
|---|---|---|
| **max_page_size** (optional) | integer | The largest number of objects the server returns in one response of the paginated endpoints. Requests with a **limit** less than or equal to this value **MUST NOT** be answered with fewer objects for reasons of page size alone. |
| **next_ttl** (optional) | integer | Minimum number of seconds a **next** value stays valid. Absence means 60. |
| **capabilities** (optional) | list of type string | Optional features this API Root supports. Values defined by this specification: `changes`, `export`, `long-poll`, `compression-zstd`. Custom values **MUST** start with `x-`. |

Example:

```json
{
  "title": "Malware Research Group",
  "versions": ["application/taxii+json;version=2.2"],
  "max_content_length": 104857600,
  "max_page_size": 10000,
  "next_ttl": 3600,
  "capabilities": ["changes", "export", "long-poll"]
}
```

## 6. [2.2] New 5.9 Get Collection Changes (optional)

`GET {api-root}/collections/{id}/changes/`

Returns additions and deletions in the Collection after a position. Supports `next`,
`limit`, `added_after` (only for the first request) and `wait` (item 8).

Change Resource:

| Property Name | Type | Description |
|---|---|---|
| **more** (optional) | boolean | As in the envelope. |
| **next** (required) | string | Position after the last change in this response. A client stores it to continue later, also when **more** is false. |
| **changes** (optional) | list of type change-record | In the order the changes were made. |

change-record:

| Property Name | Type | Description |
|---|---|---|
| **op** (required) | string | `add` or `delete`. |
| **date** (required) | timestamp | When the change was made on the server. |
| **id** (required) | string | Object identifier. |
| **version** (required) | string | Version of the object, as in the manifest. |
| **object** (optional) | STIX Object | The object, for `add` when the request had `include_objects=true`. |

Requirements:
- A server **MUST** keep delete records for at least the period it advertises (e.g. a
  `changes_retention` value in seconds on the Collection); for an older **next** value it
  **MUST** return HTTP 410 (Gone), after which the client resynchronises.
- Deletes caused by the Delete an Object endpoint (5.7) and by server retention policies
  (1.6.11) **MUST** both appear.

## 7. [2.2] New 5.10 Get Collection Export (optional)

`GET {api-root}/collections/{id}/export/`

Returns an Export Resource describing one or more files that together contain the
Collection's content visible to the requesting client at **snapshot_time**.

| Property Name | Type | Description |
|---|---|---|
| **snapshot_time** (required) | timestamp | Point in time of the content. |
| **next** (required) | string | Value to use with Get Objects or Get Collection Changes to receive everything after the snapshot. |
| **files** (required) | list of type export-file | |

export-file: **url** (required), **media_type** (required, e.g. `application/stix+json-seq;version=2.1`),
**count** (optional), **size** (optional, octets), **sha256** (optional).

Requirements:
- Files **MUST** contain one STIX Object per line (newline-delimited JSON). A server
  **MAY** pre-compress files and serve them with a content coding.
- File URLs **MUST** require the same authorization as the Collection and **SHOULD** support
  HTTP range requests so downloads can be resumed.
- A server **MAY** answer with HTTP 202 (Accepted) and a Status-like resource while the export
  is built (as in FHIR Bulk Data `$export`); the client polls until the export is ready.

## 8. [2.2] `wait` URL parameter (3.4, optional)

| URL Query Parameter | Description |
|---|---|
| **wait** | A single integer, seconds. If the response would contain no objects (or no changes), the server **MAY** hold the request for up to this many seconds and respond as soon as new content is available. Servers that support it list `long-poll` in **capabilities** and **MAY** cap the value. |

## 9. [2.2] STIX 2.2 alignment

- 1.6.10, 3.4.1 (`type`), 3.7, 8.2.1: reference STIX 2.2 in addition to 2.1; "Requests for
  types defined in [STIX Version 2.1] or [STIX Version 2.2] **MUST NOT** result in an error
  due to an invalid type."
- 3.7 envelope `objects`: "Objects in this list **MUST** be STIX Objects as defined by a
  STIX version listed in the Collection's **media_types**."
- 3.4.1 `spec_version`: define the default when no `spec_version` filter is given and the
  request's Accept header carries `version=2.1`: the server **SHOULD** return only
  objects with spec_version 2.0 or 2.1.
- 5.5: an object whose spec_version is not in the Collection's **media_types** **MUST** be
  reported as a failure in the status resource.

## Media type registration (Appendix B)

If the TC chooses a dedicated streaming type: register `application/stix+json-seq` (or reuse
`application/x-ndjson`/`application/jsonl` with a `version` parameter). Open question.
