# Phase 1 – Current state of bulk transfer in TAXII 2.1

Base text: `spec/taxii-v2.1.md` on `oasis-tcs/cti-taxii2` branch `2.1_errata1`
(commit 5fc5ed9, 2026-11-27). Branch `2.2` (7a0b34d) is the same text minus the two
latest errata merges (#130, #132); it contains no 2.2-specific changes yet.

Legend: **[read]** = taken directly from the spec, an issue or a mail; **[derived]** = my
own inference; **[measured]** = see `03-benchmark.md`.

## 1. What the spec says (mechanics relevant to bulk transfer)

| Topic | What the 2.1 text says | Section |
|---|---|---|
| Transport | HTTPS only. HTTP/2 is cited only for the TLS 1.2 cipher blacklist; nothing about HTTP version, keep-alive, or compression. **[read]** | 1.6.6, 8.2.2 |
| Serialization | UTF-8 JSON (RFC 7493 / 8259) for *all* TAXII resources. One media type `application/taxii+json` with optional `version` parameter. **[read]** | 1.6.7, 1.6.8 |
| Envelope | Every STIX response is one JSON object `{more, next, objects[]}`. No other wrapper allowed: "This specification does not define any other form of content wrapper". **[read]** | 3.7 |
| Sorting | Object and manifest endpoints MUST sort ascending by `date_added`. **[read]** | 3.3 |
| `added_after` | Strictly-after timestamp filter on `date_added` (server time, not STIX time). No `added_before`. **[read]** | 3.4 |
| `limit` | Client hint; server may impose its own lower limit; no way to learn the server maximum. **[read]** | 3.4 |
| `next` | Opaque string, server MAY populate when `more=true`; used "along with the original query/filter parameters". No lifetime, no consistency guarantee. **[read]** | 3.4, 3.7 |
| Pagination fallback | If `next` is absent, client pages with `added_after = X-TAXII-Date-Added-Last`. **[read]** | 3.5 |
| Date-Added headers | `X-TAXII-Date-Added-First/Last` MUST be present on 200 responses of objects/manifest/object/versions; undefined for empty responses (#117, #128, PR #129). **[read]** | 3.2 |
| Manifest / versions | Resource has `more` but **no `next`** property (#110, called "an oversight" on Slack 2022). **[read]** | 5.3.1, 5.8.1 |
| Filters | `match[id|type|version|spec_version]` only; `version` defaults to `last`, `spec_version` to latest. No filter on STIX content (labels, markings, `modified`, confidence…). **[read]** | 3.4.1 |
| Upload | POST envelope, limited by `max_content_length` (request only). Async status resource with polling; no callback. **[read]** | 4.2.1, 4.3, 5.5 |
| Push / channels | Section 6 "Channels" is `RESERVED`. Only polling exists. **[read]** | 1.6.5, 6 |
| Caching | No ETag, Last-Modified, Cache-Control, 304 semantics. **[read]** (grep for these terms: no hits) | – |
| Rate limiting | No 429 / Retry-After guidance. **[read]** | – |
| Extensibility | Custom properties `x_…` on TAXII resources; servers MAY implement other methods, content types and URLs (8.2.1 item 4). **[read]** | 7.1, 8.2.1 |

## 2. History: what has been proposed and why it stalled

| Item | Proposal | Outcome / reason | Source |
|---|---|---|---|
| TAXII 2.0 item ranges | HTTP `Range: items` pagination (limit/offset) | Dropped for 2.1 CSD01: offset paging "only works well if your collections are small" and breaks on changing data. | [#23](https://github.com/oasis-tcs/cti-taxii2/issues/23), [#21](https://github.com/oasis-tcs/cti-taxii2/issues/21), [#50](https://github.com/oasis-tcs/cti-taxii2/issues/50) |
| Date-based paging | `added_after` + `X-TAXII-Date-Added-Last` | Adopted in 2.1. Known flaw acknowledged at close of #50: millions of records with the same `date_added` cannot be paged; declared "an implementation specific problem". | [#50](https://github.com/oasis-tcs/cti-taxii2/issues/50) (2019-01-22), mail thread "TAXII Pagination Example Text" Sept 2019 |
| ID+modified iteration / `id_after` | Deterministic compound key (Varner, F2F 2018) | Not adopted; `next` left opaque instead. | #23 (F2F 2018-02-01), #50, #52 |
| Microsecond `date_added` | Reduce ties | Adopted (WD04), Varner: "only makes it less bad". | [#52](https://github.com/oasis-tcs/cti-taxii2/issues/52) |
| Server-side continuation tokens | Keirstead (IBM) favoured AWS/Azure-style tokens; Brown (Lookingglass) warned cursors "impose a heavy cost" (thousands of open ES scrolls blocked shard compaction). | Ended as optional opaque `next`. | cti list 2019-09, msgs 1–37 (link in `sources.md`) |
| Streaming sources | Iklody (MISP/CIRCL): sensors that proxy queries cannot provide stable insertion time; asked how to paginate. Jordan: pagination implies storage. | "No conclusion reached"; Iklody declined to write a proposal. | cti list 2019-09 msg 37 |
| `added_before` | Walk backwards from newest data; start a 100M-object collection without downloading history | Supported on 2018-01-23 call, objection (Thomson: only if optional + discoverable). Still open. | [#27](https://github.com/oasis-tcs/cti-taxii2/issues/27) |
| Channels (pub/sub) | Data-bus without permanent storage; alt: TTL on collections | Section reserved since 2.0; never specified. | [#2](https://github.com/oasis-tcs/cti-taxii2/issues/2), [#3](https://github.com/oasis-tcs/cti-taxii2/issues/3) |
| HTTP/2 | "No reason not to allow this in 2.1" (Varner, implemented) | Deferred on 2018-05-22 call "perhaps when we do channels, or perhaps in TAXII 2.2". Open. | [#46](https://github.com/oasis-tcs/cti-taxii2/issues/46) |
| BLOB store | Binary out of JSON, range requests, resumable downloads | Contested (Keirstead: "TAXII is not an FTP server"). Open. | [#45](https://github.com/oasis-tcs/cti-taxii2/issues/45) |
| Manifest `next` | Add `next` to manifest/versions | Open since 2022, recognised as bug. | [#110](https://github.com/oasis-tcs/cti-taxii2/issues/110) |
| Richer filters | Relationship pivots, markings, confidence, partial match | Open (#105 with Google-doc proposal, #111, #112, #115). | [#105](https://github.com/oasis-tcs/cti-taxii2/issues/105), [#115](https://github.com/oasis-tcs/cti-taxii2/issues/115) |
| HTTP QUERY | RFC 10008 for large queries | Open; working call 2026-11-20: "may become a requirement once we implement more complex filter options". | [#124](https://github.com/oasis-tcs/cti-taxii2/issues/124) |
| Aggregate collections | Read-only collection over others | Proposal in `spec/drafts/v2.2/proposals/aggregate_collection.md` (PR #122); next step: put it into the 2.2 draft. | [#120](https://github.com/oasis-tcs/cti-taxii2/issues/120), [PR #122](https://github.com/oasis-tcs/cti-taxii2/pull/122) |
| Empty-response headers | Value of Date-Added headers when no objects | Stop-gap PR #129 (Luitzen) under discussion. | #117, #128, PR #129 |

Nothing was found on compression, NDJSON/streaming responses, bulk export,
snapshots or webhooks in the GitHub tracker (all 134 issues/PRs listed on
2026-12-19). **[read]** The repo has GitHub Discussions disabled.

Recurring reasons for stalling **[derived from the above]**:
1. Backward compatibility fear (Davidson on #23: redesigning paging "will effectively
   destroy any value that the TAXII 2.0 specification has").
2. "TAXII is not a database" principle vs. features that need stable server-side order.
3. Cost of server state (cursors, scrolls) on large backends.
4. No shared measurements: arguments were made from individual implementation experience.
5. Optional features without capability discovery are distrusted (Thomson on #27).

## 3. Why bulk transfer is slow or fragile today

Each point is marked with its basis. Numbers come from the benchmark in Phase 2.

1. **One round-trip per page, strictly sequential.** [read + derived] The next page needs
   either `next` or `X-TAXII-Date-Added-Last` from the previous response, so pages cannot
   be fetched in parallel. Total time ≈ pages × (RTT + server query + serialization).
2. **Page size is a server decision the client cannot discover.** [read] `limit` is only an
   upper bound; servers commonly cap at 100–1000 (see `02-implementations.md`).
   Small pages multiply (1).
3. **`added_after` paging is lossy on ties.** [read] Strictly-after semantics skip objects
   that share the last `date_added` of a page when the page boundary falls inside the
   tie group (#50, Iklody 2019). Bulk imports in one transaction are exactly the case
   where this happens. **[measured]** see benchmark scenario "ties".
4. **`next` has no defined semantics.** [read] No lifetime, no snapshot guarantee, no rule
   for interaction with concurrent inserts/deletes; clients cannot resume after expiry
   and must fall back to (3).
5. **Manifest/versions cannot use `next`.** [read] #110. A client doing a manifest-first
   sync of a large collection is forced onto lossy (3).
6. **No delta sync with deletions or tombstones.** [read] DELETE (5.7) removes objects but
   there is no way to learn *what was deleted since T*; a full resync is the only way to
   converge. `added_after` only sees additions.
7. **Polling only.** [read] Section 6 reserved. Latency = poll interval; cost = repeated
   empty polls (#117/#128 show even empty responses are under-specified).
8. **No resume / no snapshot.** [derived] An interrupted initial sync of 1M objects restarts
   from the last `added_after` the client stored; there is no export artifact that can be
   downloaded once, verified (hash) and resumed with HTTP Range.
9. **Server-side filter cost.** [derived] `version=last` and `spec_version=latest` defaults
   require per-request "latest per id" computation unless the backend materialises it;
   sorting on `date_added` is mandated for every page.
10. **Compression is not mentioned.** [read] It is legal HTTP, but no TAXII text says that
    clients SHOULD send `Accept-Encoding` or servers SHOULD honour it, so interop testing
    never covered it. STIX JSON is highly repetitive (keys, ids, timestamps) and compresses
    well **[measured]**.
11. **Single-document JSON forces buffering.** [derived] An envelope is one JSON object; most
    clients parse it in memory (#45, Varner: "Most JSON libraries decode the entire
    structure into memory"). This pushes servers toward small pages, which brings back (1).
12. **Version negotiation per request only.** [read] `application/taxii+json;version=2.1`;
    STIX version is not part of the TAXII media type, only `match[spec_version]`.
