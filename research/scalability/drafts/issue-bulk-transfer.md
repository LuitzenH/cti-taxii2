<!-- DRAFT – not submitted. Target: oasis-tcs/cti-taxii2 issue (or TC mailing list
     discussion). Numbers refer to research/scalability/03-benchmark.md on
     LuitzenH/cti-taxii2 branch research/taxii-scalability. -->

# TAXII 2.2: make bulk transfer of STIX data correct and fast

## Problem

Moving large amounts of STIX through TAXII 2.1 is slow, and in a common case it is
silently incomplete.

1. **Data loss with `added_after` paging.** Section 3.5 lets clients page with
   `added_after` set to `X-TAXII-Date-Added-Last` when `next` is absent. Because
   `added_after` is strictly-after, every object that shares the last `date_added` of a
   page but did not fit on that page is skipped. Servers that stamp all objects of one POST
   with the request time produce exactly these ties. The client receives `"more": false`
   and no error.
2. **No `next` on manifest and versions** (#110), so manifest-first sync can only use the
   lossy path above.
3. **Many round-trips.** Pages are small (100–1,000 objects in the servers and feeds we
   looked at), the client cannot learn the server maximum, and each page needs the previous
   response, so round-trips cannot overlap.
4. **No way to learn about deletions** except a full resync or full manifest diff.
5. **No guidance on compression**, although STIX JSON compresses 6–7×.

## Example (synthetic data, measured)

Setup: 1,000,000 synthetic STIX 2.1 objects (641 MB), server and client on one host.
Network times are modelled as `local time + requests × RTT + bytes / bandwidth`.

| Case | Result |
|---|---|
| medallion (reference server) + MongoDB, 10k objects, 1,000 objects per `date_added`, `limit=100`, paging with `added_after` per 3.5 | **1,000 of 10,000 objects received (90 % missing)**, `more:false` |
| Same with `next` | 10,000 of 10,000 |
| Prototype server, 100k objects, 5,000 per `date_added`, `limit=1000`, `added_after` | 20,000 of 100,000 (80 % missing) |
| 1M objects, `limit=100`, 50 ms RTT / 100 Mbit/s | ≈ 586 s, 10,000 requests |
| 1M objects, `limit=10000` + zstd | ≈ 27 s, 100 requests |
| 1M objects, one NDJSON export file + zstd | ≈ 15 s, 1 request, 87 MB |
| 100k objects, 1 % deleted after sync: change feed vs. 2.1 manifest diff | 35 KB vs. 3.3 MB (gzip) |

The medallion Mongo backend also shows how expensive the default filters are: with no
`match[version]` (so `version=last`), 1,000 objects took 30 s to page through and a
10,000-object collection did not return its first page within 15 minutes; at 1,000,000
objects even with `match[version]=all` the first page took 38 s and failed because the
`next` session (30 s) expired while the page was being computed. Other implementations
avoid this with keyset cursors (OpenTAXII, Pulsedive, OpenCTI); EclecticIQ documents that
`version=first|last` is slow and recommends `all`.

## What the specification says today

- 3.4 `next`: "This value is opaque to clients and may vary between server
  implementations." No rule on lifetime or on behaviour under concurrent inserts/deletes.
- 3.5: "If the **more** property is set to true and the **next** property is empty then the
  client may paginate … by using the added_after URL parameter with the date/time value
  from the X-TAXII-Date-Added-Last header".
- 3.7 and 5.3.1/5.8.1: `next` exists on the envelope, but not on the manifest and versions
  resources (#110).
- 1.6.6 / 3.1: HTTPS is the transport; compression, HTTP versions (#46), retry/back-off and
  page-size limits are not mentioned.
- 5.7 deletes objects, but nothing lets a client learn what was deleted since its last sync.
- Section 6 (Channels) is reserved; polling is the only way to receive new data.

History: item-based ranges were removed for 2.1 (#21, #23, #50); `added_after` paging was
adopted with the tie problem acknowledged and declared implementation-specific (#50,
cti list "TAXII Pagination Example Text", Sept 2019).

## Proposal

Three steps, each backward compatible.

**A. Errata for 2.1 (clarifications only)**
1. Add the optional `next` property to the manifest (5.3.1) and versions (5.8.1)
   resources (#110).
2. Add a note to 3.5 that `added_after` paging can skip objects when several objects share
   the same `date_added`, and that clients should use `next` when it is provided.
3. Clarify that TAXII runs over any HTTP version with TLS (#46) and that HTTP content
   coding (e.g. gzip) may be used.
4. Settle Date-Added headers for responses without objects (#117, #128, PR #129).

**B. TAXII 2.2 (minor, optional features with discovery)**
1. *Tie-safe pagination:* when `more` is true, the server MUST return `next` unless every
   object in the result has a unique `date_added`; `next` continues after the last returned
   object in the 3.3 sort order and stays valid for at least an advertised time.
2. *Capabilities and limits* on the API Root: `max_page_size`, `next_ttl`, and a list of
   supported optional features, so clients can rely on them (the objection raised on #27).
3. *Compression:* servers SHOULD support gzip and MAY support zstd and br; clients SHOULD
   send `Accept-Encoding`.
4. *Change feed:* optional endpoint that returns additions and deletions (tombstones) after
   a cursor; HTTP 410 when the cursor is older than the retention.
5. *Bulk export:* optional endpoint that returns a manifest of pre-built NDJSON files
   (with hashes, resumable with `Range`) plus a cursor to continue with the change feed,
   following the FHIR Bulk Data and CSAF distribution patterns.
6. *Long-poll:* optional `wait` parameter on objects and changes to replace empty polls.
7. *STIX 2.2 alignment:* reference STIX 2.2 for the `type` guarantee in 3.4.1 and the
   envelope wording in 3.7; define the default `spec_version` behaviour for collections that
   hold both 2.1 and 2.2 objects.

**C. Later (3.0 or a separate work product)**: push (webhooks or Channels with
MQTT/Kafka/AMQP bindings), richer queries via HTTP QUERY (#124), graph traversal (#15).

## Why this order

- A fixes correctness for existing deployments at almost no cost.
- B.1–B.3 are small and give most of the speed: larger pages plus compression take the 1M
  example from about 10 minutes to under 30 seconds on a 50 ms link.
- B.4–B.6 are optional, so small servers stay simple; capability discovery (B.2) lets
  clients use them safely.
- C needs delivery-guarantee and authorization design that should not block 2.2.

## Questions for the TC

1. Should B.1 be a MUST for 2.2 servers, or a SHOULD with the note from A.2?
2. Change feed as a new endpoint, or as `match[include_deleted]` on the manifest?
3. Which streaming format: NDJSON or JSON text sequences (RFC 7464, `application/json-seq`),
   and do we register a `stix+json-seq` style media type?
4. Is there interest in a joint test (interop) of these features on two or three servers
   before 2.2 goes to CSD?

The benchmark scripts, the synthetic data generator and a prototype server are available
for anyone who wants to reproduce or extend the numbers.
