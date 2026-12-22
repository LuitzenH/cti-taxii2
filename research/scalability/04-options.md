# Phase 3 – Options compared

Gains refer to `03-benchmark.md` (1M objects, 641 MB). **[measured]** = prototype or
medallion run; **[model]** = network model; **[derived]** = reasoning; **[bg]** = from
other standards, described from their published specs (links below; not all re-read in
this session).

Vehicle: **E** = fits TAXII 2.1 errata (clarification, no new feature); **2.2** = minor,
backward compatible (optional feature or new SHOULD); **3.0** = breaking or large.

## Options

### O1. Make pagination correct: tie-safe cursor semantics + `next` everywhere
- What: (a) add `next` to manifest and versions resources (#110); (b) state that a server
  that returns `more:true` **MUST** return `next` when it cannot guarantee that
  `added_after` paging is lossless (i.e. when `date_added` values are not unique), and
  define `next` as continuing *after the last returned record in the 3.3 sort order*
  (a keyset, as OpenTAXII/Pulsedive/OpenCTI already do); (c) state that a `next` value
  remains valid for a server-advertised minimum time; (d) settle Date-Added headers on
  empty responses (#117/#128, PR #129).
- Gain: correctness. Removes the silent loss in `added_after` paging (80–90 % in the tie tests, where the client
  ignored `next`) **[measured]** and makes resume
  possible. Keyset paging also makes per-page server cost flat (2.6–6.4 ms/page at any
  position in the prototype vs. growing 1.2→1.5 s/page with medallion's offset `next`)
  **[measured]**.
- Complexity: low for servers that already use keysets; medium for offset/stateful ones.
- Correction 2026-12-22: tie-safety alone is not enough. Objects that become visible late
  are skipped too, and the last page has no cursor; see `bulk-01`.
- Compatibility: clients unchanged (they already treat `next` as opaque). (a) adds an
  optional property; (b)/(c) tighten server behaviour.
- Vehicle: (d) **E**; (b)/(c) **2.2**; (a) **2.2** unless TC Administration accepts it as an
  error correction (OASIS errata cannot add features).

### O2. Larger and negotiable page sizes
- What: servers advertise `max_page_size` (objects) and optionally `max_page_bytes` on the
  API root or collection; clients may request up to that with `limit`. Optional
  `Prefer: maxpagesize=N` is not needed – `limit` already exists.
- Gain: limit 100 → 10000 cuts WAN time for 1M objects from 586 s to 67 s **[model]**,
  local 34.6 s → 11.1 s **[measured]**. Biggest single win, and available in 2.1 today when the
  server allows large pages; the property only makes the maximum visible.
- Complexity: trivial (one property). Memory: 10k objects ≈ 6.4 MB per page (this data).
- Compatibility: additive. Vehicle: **2.2** (property); the advice "use large limits"
  can go in an interop/best-practice note now.

### O3. HTTP compression
- What: servers **SHOULD** support `Content-Encoding: gzip` and **MAY** support `zstd`
  (RFC 8878) and `br` (RFC 7932); clients **SHOULD** send `Accept-Encoding`. Mention
  that compressed sizes are irrelevant for `max_content_length` (define which one counts)
  and allow compressed request bodies (`Content-Encoding` on POST).
- Gain: 6.0× (gzip) to 7.4× (zstd-10) fewer bytes **[measured]**; WAN time for 1M with
  limit 10000: 67 s → 27 s **[model]**. On-the-fly gzip costs noticeable server CPU
  (29.7 s vs 19.4 s with zstd for the same pages) **[measured]**.
- Complexity: zero to low (web frameworks/proxies do it; OpenCTI already does).
- Compatibility: fully (HTTP content negotiation). Vehicle: **E** as a non-normative note
  that compression is allowed and recommended; normative SHOULD in **2.2**.

### O4. Streaming responses (NDJSON / JSON text sequences)
- What: on the objects endpoint, `Accept: application/stix+json-seq` (or an NDJSON media
  type) returns all matching objects in one streamed response, one object per line, in
  3.3 order. A response header (or the last line, see open question) gives the cursor to
  continue with paging/delta later.
- Gain: 1 request instead of 1,000–10,000; with zstd 23 s on WAN vs 115 s (limit 1000)
  **[model]**; constant client memory (parse line by line) instead of whole-page buffers
  **[derived]**.
- Complexity: medium (new media type, streaming in server stack, error handling mid-stream,
  authz on long responses). Resume after a broken stream needs a cursor per line or
  `Range`; plain NDJSON has none.
- Compatibility: additive via content negotiation (3.1 already allows other media types).
  Vehicle: **2.2** optional, with capability discovery (O10).

### O5. Bulk export / snapshot per collection (FHIR-bulk / CSAF pattern)
- What: optional `GET {api-root}/collections/{id}/export/` returning a manifest:
  `{ "snapshot_time", "cursor", "files":[{"url","media_type","count","bytes","sha256"}] }`.
  Files are NDJSON (optionally pre-compressed), may be split per type or per N objects
  (parallel download), served with `ETag`/`Range` (resumable, CDN-cacheable). After
  loading, the client continues with `next=<cursor>` on objects (O1) or changes (O6).
  Large servers may make this asynchronous (202 + status URL, like FHIR `$export`).
- Gain: fastest initial load: 15 s on WAN for 1M with zstd **[model]**, 8.5 s local
  **[measured]**; cheapest for the server (pre-built, no per-request query) and verifiable
  (hash) **[derived]**.
- Complexity: medium for servers (build and expire snapshots; authz per file: files must
  be per-client or per-access-group if markings filter content).
- Compatibility: additive. Vehicle: **2.2** optional.

### O6. Delta sync / change feed with tombstones
- What: a monotonically increasing collection cursor (like a Kafka offset) and a way to
  read *changes* since a cursor: additions plus deletions (`{"op":"delete","id","version"}`).
  Either a new endpoint `.../changes/` or a `match[include_deleted]=true` on manifest.
- Gain: after 1 % deletions on 100k objects: 35 KB / 1 request vs 3.3 MB manifest diff or
  10.4 MB resync **[measured]**. Only way to propagate DELETE (5.7) without full comparison. Not needed for revocation, which
  is a new version. Retention-based removal needs its own reason (`expired`), so clients do
  not drop valid objects.
- Complexity: medium (tombstone retention window; client must resync if its cursor is
  older than the retention – signal with HTTP 410 Gone).
- Compatibility: additive. Vehicle: **2.2** optional.

### O7. Push: webhooks, SSE/long-poll, or pub/sub (Channels)
- What, three levels:
  1. *Long-poll*: `wait=<seconds>` on objects/changes: hold the request until new data or
     timeout. Removes empty polls, latency ≈ 0. Cheap.
  2. *Notification webhooks*: client registers a callback; server POSTs
     `{"collection","cursor"}` (no content) – the client then pulls with O1/O6. Content stays
     on authenticated TAXII endpoints, so authz/markings are unchanged.
  3. *Content push / pub-sub*: TAXII Channels (#2/#3, section 6 reserved since 2.0), or
     bindings to MQTT 5 / Kafka / AMQP.
- Gain: latency and empty-poll elimination **[derived]**; no throughput gain for bulk. A
  channel is part of the answer for many consumers, but only together with shared,
  cacheable content (O11).
- Complexity: 1 low; 2 medium (registration, retries, signatures, SSRF protection);
  3 high (delivery guarantees, ordering, per-subscriber authz, retention) – the reason
  Channels never left "RESERVED".
- Compatibility: additive. Vehicle: 1 and 2 **2.2** optional; 3 **3.0** or a separate
  "TAXII binding" work product.

### O8. HTTP/2 and HTTP/3
- What: state that TAXII uses HTTP semantics (RFC 9110) over any HTTP version with TLS;
  remove the implicit HTTP/1.1 assumption from examples/interop (#46).
- Gain: connection reuse and header compression; multiplexing does *not* help sequential
  paging (each page depends on the previous) but does help parallel export file downloads
  (O5) and many-collection polling **[derived]**. Not measured (no network shaping here).
- Complexity: none for the spec; deployment-level. Vehicle: **E** (clarification).

### O9. Server-side filtering on STIX (2.2) properties
- What: (a) a registry/extension mechanism for additional `match[...]` fields with
  capability discovery (e.g. `match[modified_after]`, `match[labels]`,
  `match[object_marking_refs]`, `match[confidence_gte]`, STIX 2.2 incident/task fields);
  (b) a richer query body via HTTP QUERY (RFC 10008, #124) for later.
- Gain: fewer bytes for consumers that only need a slice **[derived]**; risk: expensive
  queries on large stores (medallion's `version=last` shows how one default filter can
  make a server unusable **[measured]**).
- Complexity: (a) medium, (b) high. Vehicle: (a) **2.2**, (b) **3.0**.

### O10. Capability discovery (enabler)
- What: API root (or collection) lists supported optional features, e.g.
  `"capabilities": ["next-keyset","export","changes","ndjson","long-poll","match:labels"]`
  and limits (`max_page_size`, `next_ttl`, `changes_retention`).
- Why: the recurring objection to optional features (#27, Thomson: only if "clear in
  capability exchange") **[read]**. Without it O2–O9 cannot be used safely by clients.
- Complexity: low. Vehicle: **2.2**.

### O11. Shared feed: cacheable segments for many consumers (added 2026-12-22)
- What: the server writes changes into numbered, sealed segments. All consumers fetch the
  same URLs; a small head lists the segments (`bulk-08`). An optional notification-only
  channel announces new segments (`bulk-09`).
- Gain: origin load no longer grows with the number of consumers: 1,000 consumers cost the
  origin 15 requests instead of 1,894 in ten seconds **[measured]**, see `06-fan-out.md`.
  Also covers initial load (O5) and deletions (O6).
- Complexity: medium (sealing, rewriting a segment after a delete, authorization in the
  cache). Not possible for Collections whose content is filtered per client.
- Compatibility: additive. Vehicle: **2.2** optional.

### O12. `added_before` (#27)
- What: an upper bound next to `added_after`. Gain: clean parallel paging; 7.2 s → 3.1 s with
  eight workers in a small test **[measured]**. Complexity: low. Vehicle: **2.2** optional.

## Comparison table

| Option | Measured / modelled gain (1M objects) | Server complexity | Client complexity | Backward compatible | Implementer impact | Vehicle |
|---|---|---|---|---|---|---|
| O1 tie-safe `next`, `next` on manifest | silent loss → 0 %; flat page cost | Low–Med | None | Yes | Offset/stateful servers must change | E (d) / 2.2 (a,b,c) |
| O2 larger, advertised pages | WAN 586 s → 67 s | Trivial | None | Yes | Config + property | 2.2 (note now) |
| O3 compression | 6–7.4× fewer bytes; WAN 67 s → 27 s | None–Low | None (libs) | Yes | Enable in web stack | E note / 2.2 SHOULD |
| O4 NDJSON stream | 1 request; WAN 23 s; flat memory | Medium | Low–Med | Yes (negotiated) | New media type | 2.2 optional |
| O5 bulk export | WAN 15 s; cheapest server path; resumable | Medium | Low | Yes | Snapshot jobs, per-group authz | 2.2 optional |
| O6 change feed + tombstones | 35 KB vs 3.3–10.4 MB for deletions | Medium | Low | Yes | Tombstone retention | 2.2 optional |
| O7.1 long-poll | latency → ~0, no empty polls | Low | Low | Yes | Hold connections | 2.2 optional |
| O7.2 webhooks (notify only) | latency, fewer polls | Medium | Medium | Yes | Registration, retries | 2.2 optional |
| O7.3 Channels / pub-sub | latency; no bulk gain | High | High | Yes (new section) | Broker semantics | 3.0 / separate binding |
| O8 HTTP/2-3 | helps parallel downloads only | None | None | Yes | Deployment | E clarification |
| O9a extra match fields | fewer bytes per consumer | Medium | Low | Yes | Indexing | 2.2 |
| O9b QUERY / query language | flexible slicing | High | Medium | Yes | Query engine | 3.0 |
| O10 capability discovery | enabler | Low | Low | Yes | One property | 2.2 |
| O11 shared feed + notification channel | origin load independent of number of consumers | Medium | Low–Med | Yes | Sealing, cache authorization | 2.2 optional |
| O12 `added_before` | parallel paging | Low | Low | Yes | One filter | 2.2 optional |

## Lessons from other standards **[bg]**

| Standard | Mechanism | Lesson for TAXII |
|---|---|---|
| OData 4.01 | Server-driven paging with opaque `@odata.nextLink`; client hint `Prefer: odata.maxpagesize`; **delta links** returning changed and `@removed` entities | Opaque cursor + max page hint + delta with removals is a proven combination (O1, O2, O6). |
| JSON:API cursor pagination profile | `page[size]`, `page[after]`/`page[before]`; server publishes `maxSize` and errors on too-large sizes | Advertise max page size; cursors are keysets; backward paging (#27 `added_before`) via `before`. |
| FHIR Bulk Data Access (v3.0.0, STU3) | Async `$export` kick-off (`Prefer: respond-async`) → 202 + status URL → manifest with `transactionTime` and NDJSON output files; `_since` for incremental; deleted resources reported separately | Direct template for O5 (+ O6 via `_since`/deleted). Built for millions of records with per-client authz. |
| CSAF 2.0 (OASIS) | Static directory distribution: `provider-metadata.json`, per-year folders, `index.txt`, `changes.csv` (path + timestamp), ROLIE feeds, hashes and signatures | Within OASIS, a static snapshot + change list scales via plain web servers/CDNs; hashes/signatures for integrity (O5). |
| ActivityPub (W3C) | Push to inbox (server-to-server POST), paged `OrderedCollection`s | Push-notification model with pull for content (O7.2); signatures needed. |
| Kafka / MQTT 5 | Log with per-partition offsets; consumers resume from offset; retention; MQTT retained messages and shared subscriptions | The change-feed cursor should behave like an offset (O6); define retention and "cursor too old" (410). |
| HTTP QUERY (RFC 10008) | Safe, idempotent method with a request body | Path for complex filters without GET URL limits (#124) (O9b). |

Links: OData https://docs.oasis-open.org/odata/odata/v4.01/odata-v4.01-part1-protocol.html ;
JSON:API cursor profile https://jsonapi.org/profiles/ethanresnick/cursor-pagination/ ;
FHIR Bulk Data https://hl7.org/fhir/uv/bulkdata/ ; CSAF 2.0
https://docs.oasis-open.org/csaf/csaf/v2.0/os/csaf-v2.0-os.html (sections 7.1.x distribution);
ActivityPub https://www.w3.org/TR/activitypub/ ; RFC 10008
https://www.rfc-editor.org/rfc/rfc10008.html ; zstd RFC 8878; brotli RFC 7932;
JSON text sequences RFC 7464.
