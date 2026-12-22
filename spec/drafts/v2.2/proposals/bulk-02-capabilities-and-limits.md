# TAXII 2.2 Proposal: Capabilities and limits on the API Root

Part of the bulk-transfer proposal set (`bulk-*.md`).

## In short

A client cannot ask a TAXII server what it supports: how large a page may be, how long a
bookmark (`next`) stays valid, or which optional features exist. It has to guess or read the
documentation of each vendor.

**Proposal:** the server lists this in the API Root, the information page a client already
reads first.

## Problem

Clients cannot learn how large a page the server will return, how long a `next` value
stays valid, or which optional features a server supports. Servers cap pages at 100–1,000
objects (medallion 100 by default, OpenCTI 500, Pulsedive 1,000). On a 50 ms / 100 Mbit/s
link, paging 1M objects takes about 586 s at `limit=100` and about 67 s at `limit=10000`
(model on measured numbers). A client can already ask for a large `limit` in 2.1 and gets
the server's own maximum; this proposal makes that maximum visible, it does not raise it. Optional features were rejected in the past when clients could
not discover them (#27).

## Goals

1. Clients can pick the largest page size the server supports.
2. Every optional feature in this proposal set is discoverable.

## Non-Goals

1. Negotiation protocols beyond reading the API Root.

## Proposed changes – 4.2.1 API Root Resource, new properties

| Property Name | Type | Description |
|---|---|---|
| **max_page_size** (optional) | integer | The largest number of objects the server returns in one response of the paginated endpoints. This is an upper bound, not a guarantee: a server **MAY** return fewer objects, for example because it also limits responses by size. |
| **next_ttl** (optional) | integer | Minimum number of seconds a **next** value from a paginated endpoint stays valid (see section 3.4). It does not apply to change feed and export cursors, which have their own lifetime. Absence means 60. |
| **capabilities** (optional) | list of type string | Optional features this API Root supports. Values defined by this specification: `changes`, `export`, `feed`, `channel`, `long-poll`. Custom values **MUST** start with `x-`. |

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
3. Should `capabilities` be per Collection? A server may offer a feed for only some of them.
