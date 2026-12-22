# TAXII 2.2 Proposal: Shared feed (one feed, many consumers)

Part of the bulk-transfer proposal set (`bulk-*.md`). Optional feature, capability `feed`.
Measurements: `research/scalability/06-fan-out.md` on this branch.

## In short

Today every consumer asks the server its own question: "what is new since *my* last visit?" The
server has to work out each answer separately. With 1,000 consumers it does the same work about
1,000 times, although everyone wants the same data.

**Proposal:** publish the feed like numbered issues of a newspaper. The server bundles new
objects into block 1, 2, 3 and so on. A finished block gets no new objects, and everyone downloads
the same block from the same address. Ordinary web caches and CDNs can then hand out copies, and
the server makes each block only once.

**Example:** a client has processed block 41. It reads the short overview, sees that block 43 is
the newest, and downloads 42 and 43. A new client starts at the first block and reads them all.

**Access:** a feed belongs to one collection, and each user group gets its own collection.
Everyone in the group sees the same content, which is what makes sharing copies possible.

## Problem

Every consumer of a Collection asks its own question: "what is new after *my* cursor, with
*my* limit and filters". The server runs a query, serializes and compresses for each
request. The cost for the producer therefore grows with the number of consumers, also when all
of them want exactly the same data. A popular feed becomes slow because it is popular.

A cache in front of Get Objects helps when consumers happen to send identical URLs. Measured
with 1,000 consumers polling every 5 s, requests at the origin in ten seconds:

| Setup | Requests at origin | Origin CPU |
|---|---|---|
| Get Objects, no cache | 1,894 | 5.7 s |
| Get Objects, shared cache, all consumers use the same `limit` | 43 | 0.33 s |
| Get Objects, shared cache, consumers use different `limit` values | 1,728 | 5.5 s |
| Shared feed (this proposal), shared cache | 15 | 0.05 s |

So caching already helps in TAXII 2.1 today, but it depends on what consumers send, and it
fails with per-session `next` values or different limits and filters. A shared feed makes
it independent of consumer behaviour: with 100 consumers the origin also got 15 requests.

Larger pages, compression and a change feed (the other `bulk-*` proposals) make one
transfer cheaper. They do not change this growth.

## Goals

1. The work on the origin server depends on how much is published, not on how many
   consumers read it.
2. Plain HTTP caches, CDNs and mirrors can serve the feed without knowing TAXII.
3. Initial load, incremental sync and deletions use one mechanism.

## Non-Goals

1. Per-consumer filtering. Consumers filter locally, or use Get Objects.
2. Low latency by itself; see `bulk-09-notification-channel.md`.

## How it works

The server writes the changes of a Collection into numbered **segments**. A full segment is
sealed and nothing is added to it afterwards. All consumers fetch the same segments from the
same URLs. A small **feed head** tells which segments exist. This is the pattern of archived
Atom feeds (RFC 5005), Kafka log segments and the tiled Certificate Transparency logs.

### Feed Resource: `GET {api-root}/collections/{id}/feed/`

| Property Name | Type | Description |
|---|---|---|
| **first_seq** (required) | integer | Oldest segment that is still available. |
| **last_seq** (required) | integer | Newest sealed segment. |
| **segments** (required) | list of type feed-segment | The most recent segments, in ascending order of **seq**, without gaps. |
| **previous** (optional) | string | URL of a Feed Resource with the segments before the first one in this list. Absent when the list starts at **first_seq**. |

feed-segment: **seq** (required, integer), **url** (required, string),
**count** (optional, integer), **size** (optional, integer, octets),
**sha256** (optional, string, over the segment content before any content coding).

### Segment Resource: the **url** of a feed-segment

| Property Name | Type | Description |
|---|---|---|
| **seq** (required) | integer | Number of this segment. |
| **changes** (required) | list of type change-record | The records defined in `bulk-04-collection-changes.md`, with **object** included for `add`. |

### Server requirements

- Segment numbers **MUST** increase by one. A record **MUST NOT** be added to a sealed
  segment. A server therefore seals only when no write that belongs to it is still in
  progress; this also removes the late-commit problem described in `bulk-01`.
- A server **SHOULD** seal a segment when it reaches a size the server chooses or when its
  oldest record reaches an age the server chooses. That age is the delay a consumer sees.
- Every client that is authorized to read the feed **MUST** receive the same segments. A
  server with several user groups offers one Collection per group. It **MUST NOT** offer a
  feed for a Collection in which it omits objects for individual clients (section 1.6.9).
- When an object is deleted (5.7), the server **MUST** add a `delete` record to a new
  segment and **MUST** publish the older segment again without the object, under a new
  **url** and the same **seq**. The old URL **MUST** stop working at the origin. Copies in
  caches disappear when their freshness lifetime ends, so that lifetime is the longest time
  a deleted object can still be served.

### Client requirements

- A client stores the **seq** of the last segment it processed and continues with the next.
- If that number is lower than **first_seq** minus one, the client **MUST** resynchronize
  from **first_seq** and treat objects it no longer sees as unknown, not as deleted.
- An initial load is: read all segments from **first_seq**, in parallel if desired, and
  apply them in order of **seq**.

### Caching and authorization

- Segments **SHOULD** be sent with a long `max-age`, the head with a short one (seconds).
  Both **SHOULD** have an `ETag`.
- RFC 9111 (3.5) forbids shared caches to reuse a response to a request with an
  Authorization header unless the response allows it (`public`, `s-maxage` or
  `must-revalidate`). A server that allows this for a feed with restricted access **MUST**
  make sure that the cache authorizes each request itself (for example edge
  authentication or short-lived signed URLs), or that the cache revalidates each request
  with the origin. Otherwise the cache hands restricted content to anyone.

## Relation to the other proposals

Segments carry additions and deletions, and reading them from the start is a bulk export.
If the TC adopts this proposal, separate endpoints for changes (`bulk-04`) and export
(`bulk-05`) are probably not needed; the change-record definition of `bulk-04` stays.
Aggregate collections (upstream proposal, PR 122) can mirror a feed by copying segments.

## Backward compatibility

New optional endpoint. Get Objects keeps working; a server can offer both.

## Open questions

1. One mechanism (this one) instead of `bulk-04` and `bulk-05`?
2. JSON segments as above, or NDJSON?
3. Should segments be signed, so that mirrors do not have to be trusted?
