# TAXII for bulk STIX transfer: findings and recommended route

Status: research draft, 2026-12-19. Author: Luitzen Homma (OASIS CTI TC member), with
analysis and measurements prepared in this workspace. Not submitted to the TC.

Details: `01-current-state.md` (spec and history), `02-implementations.md`,
`03-benchmark.md`, `04-options.md`, `05-stix-2.2.md`. Draft TC texts: `drafts/`.

Markers: **[read]** from a source, **[measured]** in this workspace, **[model]** network
model on measured numbers, **[derived]** own inference.

## 1. Key findings

1. **Paging with `added_after` loses data silently.** When objects share a `date_added`
   (servers that stamp a whole POST with one time do this), the 3.5 fallback skips the rest
   of the tie group. medallion: 90 % of 10k objects missing; prototype: 80 % of 100k
   missing; both ended with `more:false` **[measured]**. The problem has been known since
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
4. **Compression is free performance.** STIX JSON compresses 6.0× (gzip) to 7.4× (zstd)
   **[measured]**; TAXII never mentions it **[read]**; only OpenCTI enables it **[read]**.
5. **Deletions cannot be synchronised.** A change feed with tombstones transfers 35 KB where
   TAXII 2.1 needs a 3.3 MB manifest diff or a 10.4 MB resync (100k objects, 1 % deleted)
   **[measured]**.
6. **Implementations already work around the spec.** Keyset cursors (OpenTAXII, Pulsedive,
   OpenCTI), byte-bounded pages (IMX), and non-TAXII bulk paths (OpenCTI streams/CSV, IMX zip
   export) **[read]**. Date-Added semantics drift (`updated_at`, `created`, or one timestamp
   per snapshot at Recorded Future, where "added_after has no effect") **[read]**.
7. **STIX 2.2 adds pressure, not blockers.** New SDOs (Event, Impact, Task, expanded
   Incident) fall outside TAXII 2.1's guaranteed `match[type]` list; mixed 2.1/2.2
   collections have no clean default for 2.1 clients; larger objects and revocation flows
   need byte-aware pages and deletion signals **[read]/[derived]**.

## 2. Headline numbers (1M synthetic objects, 641 MB)

| Approach | Requests | MB on wire | WAN 50 ms / 100 Mbit **[model]** |
|---|---|---|---|
| TAXII 2.1 as commonly deployed (limit 100, no compression) | 10,000 | 644 | ~586 s |
| 2.1 with limit 1000 | 1,000 | 641 | ~115 s |
| limit 10000 + zstd (O2 + O3) | 100 | 97 | ~27 s |
| NDJSON stream + zstd (O4) | 1 | 97 | ~23 s |
| Pre-built export + zstd (O5) | 1 | 87 | ~15 s |

## 3. Recommended route

### Step 1 – now: errata and guidance (TAXII 2.1)
1. Errata: `next` on manifest and versions (#110); note on `added_after` ties in 3.5;
   clarify HTTP versions and content coding (#46); finish Date-Added on empty responses
   (#117/#128/PR #129).
2. Non-normative guidance (best-practice or interop note): use `next`, use large `limit`,
   enable gzip, avoid offset paging, give each object a unique `date_added` or use a keyset.
3. Offer the medallion maintainers the findings (offset paging, per-id `$or`, session
   timeout) – medallion is what new implementers copy.

*Why first:* fixes silent data loss for existing deployments without new features; every
item is a clarification or an additive optional property **[derived]**.

### Step 2 – TAXII 2.2 (minor, backward compatible)
1. Tie-safe `next` (MUST when `date_added` is not unique) with an advertised lifetime.
2. API Root `capabilities`, `max_page_size`, `next_ttl` – the enabler for optional features.
3. Compression: SHOULD gzip, MAY zstd/br.
4. Optional change feed with tombstones (5.9).
5. Optional bulk export with NDJSON files and a cursor hand-off (5.10).
6. Optional long-poll (`wait`).
7. STIX 2.2 alignment (type guarantee, envelope wording, `spec_version` default, POST of
   unsupported spec versions).

*Why:* items 1–3 deliver most of the speed-up (≈ 586 s → ≈ 27 s in the model) at low cost;
4–6 address initial load and deletions for those who need them, without burdening small
servers; capability discovery answers the long-standing objection to optional features
(#27).

### Step 3 – longer term (TAXII 3.0 or a separate work product)
Content push (Channels or MQTT/Kafka/AMQP bindings, webhooks with signatures), richer
queries via HTTP QUERY (#124), graph traversal (#15). These need delivery and authorization
design that should not hold up 2.2.

## 4. Open questions

- Should tie-safe `next` be a MUST (2.2) or remain a SHOULD with a note?
- Change feed as a new endpoint or as an option on the manifest?
- NDJSON vs. JSON text sequences, and whether to register a STIX streaming media type.
- Who in the TC can run the benchmark on a production-grade server (OpenTAXII, IMX, a
  vendor) and between two hosts, so the WAN numbers become measured?

## 5. Limits of this work

- Network effects are modelled; client and server shared one host.
- medallion ran on its development server; the dominant cost is in its database queries.
- The prototype shows what the protocol allows; it is not a product comparison.
- The TC mailing list was searched for pagination threads (2017–2019); later threads may
  exist that search engines do not index.
