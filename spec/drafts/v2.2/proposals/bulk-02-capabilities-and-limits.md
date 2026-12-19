# TAXII 2.2 Proposal: Capabilities and limits on the API Root

Part of the bulk-transfer proposal set (`bulk-*.md`).

## Problem

Clients cannot learn how large a page the server will return, how long a `next` value
stays valid, or which optional features a server supports. Servers cap pages at 100–1,000
objects (medallion 100 by default, OpenCTI 500, Pulsedive 1,000). On a 50 ms / 100 Mbit/s
link, paging 1M objects takes about 586 s at `limit=100` and about 67 s at `limit=10000`
(model on measured numbers). Optional features were rejected in the past when clients could
not discover them (#27).

## Goals

1. Clients can pick the largest page size the server supports.
2. Every optional feature in this proposal set is discoverable.

## Non-Goals

1. Negotiation protocols beyond reading the API Root.

## Proposed changes – 4.2.1 API Root Resource, new properties

| Property Name | Type | Description |
|---|---|---|
| **max_page_size** (optional) | integer | The largest number of objects the server returns in one response of the paginated endpoints. Requests with a **limit** less than or equal to this value **MUST NOT** receive fewer objects for reasons of page size alone. |
| **next_ttl** (optional) | integer | Minimum number of seconds a **next** value stays valid (see section 3.4). Absence means 60. |
| **capabilities** (optional) | list of type string | Optional features this API Root supports. Values defined by this specification: `changes`, `export`, `long-poll`. Custom values **MUST** start with `x-`. |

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

## Backward compatibility

Additive, optional properties. 2.1 clients ignore them.

## Open questions

1. Should limits also be allowed per Collection (override)?
2. Add `max_page_bytes` as well, for servers that bound pages by size (IMX does)?
