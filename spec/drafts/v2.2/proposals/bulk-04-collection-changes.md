# TAXII 2.2 Proposal: Get Collection Changes (change feed with deletions)

Part of the bulk-transfer proposal set (`bulk-*.md`). Optional feature, capability `changes`.

## Problem

Clients can learn about new objects with `added_after`, but never about removed ones
(Delete an Object, 5.7, or server retention, 1.6.11). To converge they must download a full
manifest or all objects and compare. Measured on 100k synthetic objects with 1 % deleted:
change feed 35 KB in one request; full manifest 3.3 MB gzip; full resync 10.4 MB gzip.
STIX 2.2 revocation guidance makes timely propagation of changes more important.

## Goals

1. Incremental sync that includes deletions.
2. A clear signal when the client is too far behind and must resynchronise.

## Non-Goals

1. Push delivery (see the long-poll proposal for latency).

## Proposed changes – new section 5.9

`GET {api-root}/collections/{id}/changes/`

URL parameters: `next`, `limit`, `added_after` (first request only), `wait` (if long-poll
is supported).

Change Resource:

| Property Name | Type | Description |
|---|---|---|
| **more** (optional) | boolean | As in the envelope. |
| **next** (required) | string | Position after the last change in this response. A client stores it and continues later, also when **more** is false. |
| **changes** (optional) | list of type change-record | In the order the changes were made. |

change-record:

| Property Name | Type | Description |
|---|---|---|
| **op** (required) | string | `add` or `delete`. |
| **date** (required) | timestamp | When the change was made on the server. |
| **id** (required) | string | Object identifier. |
| **version** (required) | string | Version of the object, as in the manifest. |
| **object** (optional) | STIX Object | The object, for `add`, when the request had `include_objects=true`. |

Requirements:
- A server **MUST** keep delete records for at least the period it advertises in a
  `changes_retention` property (seconds) on the Collection; for an older **next** value it
  **MUST** return HTTP 410 (Gone), after which the client resynchronises.
- Deletes caused by 5.7 and by server retention policies (1.6.11) **MUST** both appear.

## Alternative

`match[include_deleted]=true` on the manifest endpoint, returning manifest records with a
`deleted` flag. Simpler, but mixes two meanings into one resource.

## Backward compatibility

New optional endpoint.

## Open questions

1. New endpoint or manifest option?
2. Minimum retention to recommend?
