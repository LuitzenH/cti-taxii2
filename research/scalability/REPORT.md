# TAXII for bulk STIX transfer: findings and recommended route

Status: research draft, 2026-12-19, revised 2026-12-22 after a second review. Author: Luitzen Homma (OASIS CTI TC member), with
analysis and measurements prepared in this workspace. Not submitted to the TC.

Details: `01-current-state.md` (spec and history), `02-implementations.md`,
`03-benchmark.md`, `04-options.md`, `05-stix-2.2.md`, `06-fan-out.md`. Proposal texts:
`spec/drafts/v2.2/proposals/bulk-*.md`.

Markers: **[read]** from a source, **[measured]** in this workspace, **[model]** network
model on measured numbers, **[derived]** own inference.

## In short

TAXII is the protocol for exchanging threat information (in STIX format) over the web. A server
offers *collections*, and clients fetch objects from them. This works for small amounts. We found
three problems when it grows:

- **Many consumers.** The server answers every consumer separately, so a popular feed needs more
  and more capacity. Solution: publish the data in numbered blocks that everyone downloads from the
  same address, so that ordinary web caches can hand out copies.
- **Missing data.** Under some conditions a client skips objects without noticing. Solution: the
  server always gives a reliable bookmark to continue from.
- **Slow transfers.** Many small, uncompressed pages. Solution: larger pages and compression, which
  TAXII 2.1 already allows.

The rest of this report gives the details, measurements and the order in which to do this.

**Terms:** *origin* = the server of the producer itself; *cache/CDN* = servers in front of it that
hand out copies; *cursor* or `next` = bookmark for where the client left off; *manifest* = overview
list of a collection; *errata* = official corrections to a published standard.

## 1. Key findings

1. **Paging with `added_after` can lose data silently.** When objects share a `date_added`
   (servers that stamp a whole POST with one time do this), the 3.5 fallback skips the rest
   of the tie group. medallion: 90 % of 10k objects missing; prototype: 80 % of 100k
   missing; both ended with `more:false` **[measured]**. In both tests the server did return `next`
   and the client ignored it, which 3.5 allows; clients that follow `next`, such as
   taxii2-client, are not affected. Using `next` is still not enough: objects that become
   visible late are skipped **[simulated]** and the last page has no cursor **[read]**. The problem has been known since
   2019 and was left to implementations (#50, cti list Sept 2019) **[read]**.
2. **The reference server does not scale.** medallion's Mongo backend implements `next` as
   offset paging, runs a full count on every page, and with default filters builds a `$or`
   with one clause per object id: 1k objects take 30 s, 10k never returned a page, and at
   1M every paged request failed with HTTP 500 because the query outlived the 30 s
   paging-session timeout **[measured]**. EclecticIQ documents the same `version=last` cost
   **[read]**.
3. **Round-trips dominate on real networks.** 1M objects at limit 100 = 10,000 sequential
   requests ≈ 586 s on a 50 ms / 100 Mbit link, of which ~500 s is waiting **[model]**.
   Servers cap pages at 100–1,000 and cannot advertise the cap **[read]**.
4. **Compression is cheap performance.** Synthetic STIX compresses 6.0× (gzip) to 7.4× (zstd),
   real ATT&CK data 4.3× to 6.7× **[measured]**; TAXII never mentions it **[read]**; only OpenCTI enables it **[read]**.
5. **Deletions cannot be synchronised.** A change feed with tombstones transfers 35 KB where
   TAXII 2.1 needs a 3.3 MB manifest diff or a 10.4 MB resync (100k objects, 1 % deleted)
   **[measured]**.
6. **Implementations already work around the spec.** Keyset cursors (OpenTAXII, Pulsedive,
   OpenCTI), byte-bounded pages (IMX), and non-TAXII bulk paths (OpenCTI streams/CSV, IMX zip
   export) **[read]**. Date-Added semantics drift (`updated_at`, `created`, or one timestamp
   per snapshot at Recorded Future, where "added_after has no effect") **[read]**.
7. **STIX 2.2 adds pressure, not blockers.** New SDOs (Event, Impact, Task, expanded
   Incident) fall outside TAXII 2.1's guaranteed `match[type]` list; mixed 2.1/2.2
   collections have no clean default for 2.1 clients; larger objects
   need byte-aware pages **[read]/[derived]**. Revocation is a new version and needs no
   deletion signal.
8. **The load on a producer grows with the number of consumers.** Each consumer has its own
   cursor and query. With 1,000 consumers the origin handled 1,894 requests in ten seconds,
   against 15 with shared, cacheable segments **[measured]** (`06-fan-out.md`).

## 2. Headline numbers (1M synthetic objects, 641 MB)

| Approach | Requests | MB on wire | WAN 50 ms / 100 Mbit **[model]** |
|---|---|---|---|
| TAXII 2.1 as commonly deployed (limit 100, no compression) | 10,000 | 644 | ~586 s |
| 2.1 with limit 1000 | 1,000 | 641 | ~115 s |
| limit 10000 + zstd (O2 + O3) | 100 | 97 | ~27 s |
| NDJSON stream + zstd (O4) | 1 | 97 | ~23 s |
| Pre-built export + zstd (O5) | 1 | 87 | ~15 s |

## 3. Recommended route

### Step 1 – now, no change to the specification
1. Best-practice note and interop tests for 2.1: follow `next`, ask for a large `limit`, allow
   large pages, enable gzip, use a unique `date_added` or a keyset cursor. Pages of 10,000 plus
   zstd give the step from ≈ 586 s to ≈ 27 s in the model, and 2.1 already allows both.
2. For popular feeds: put a shared cache that authorizes every request in front of Get
   Objects, and recommend one `limit` to all consumers (`06-fan-out.md`).
3. Offer the medallion maintainers the findings.

### Step 2 – errata for TAXII 2.1
1. Note on `added_after` ties in 3.5.
2. HTTP versions, and content coding of responses (#46).
3. Date-Added on empty responses (#117/#128/PR #129).
4. `next` on manifest and versions (#110) only if TC Administration accepts it as an error
   correction. OASIS errata may not add features, and a new property is arguably one.

### Step 3 – TAXII 2.2, core
1. Reliable pagination: `next` always present when `more` is true, resumable after the last
   page, on manifest and versions too, and no object may appear before an issued cursor.
2. Compression: SHOULD gzip, with a limit on the decoded size of requests.
3. STIX 2.2 alignment.

### Step 4 – TAXII 2.2, optional features with discovery (`capabilities`)
1. **Shared feed** (`bulk-08`): numbered segments that every consumer fetches from the same
   URL. Makes origin load independent of the number of consumers, and also covers initial
   load and deletions.
2. **Notification channel** (`bulk-09`): announces new segments; first use of section 6.
3. Change feed (`bulk-04`) and export (`bulk-05`): alternatives if the shared feed is not adopted.
4. `max_page_size` and `added_before` (#27).

### Later
Long-poll (`bulk-06`), channels that carry content, broker bindings (MQTT, Kafka, AMQP), HTTP
QUERY (#124), graph traversal (#15).

*Why this order:* the core is small and about correctness, so it can be agreed separately. The
shared feed answers the problem of many consumers, which faster individual transfers do not.

## 4. Open questions

- One mechanism (shared feed) instead of separate change feed and export endpoints?
- Is a notification-only channel what the TC wants "Channel" to mean?
- Is the visibility rule for cursors feasible for all servers?
- Who can run the benchmark on a production-grade server and between two hosts?

## 5. Limits of this work

- The fan-out test ran on one host, and its test client was saturated at 1,000 consumers.
- Network effects are modelled; client and server shared one host.
- medallion ran on its development server; the dominant cost is in its database queries.
- The prototype shows what the protocol allows; it is not a product comparison.
- The TC mailing list was searched for pagination threads (2017–2019); later threads may
  exist that search engines do not index.
