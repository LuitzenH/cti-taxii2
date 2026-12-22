# Phase 2b / 3 – Benchmark

All numbers **[measured]** on 2026-12-19 unless marked **[model]**. Raw results:
`bench/results/*.jsonl`; tables regenerated with `bench/summarize.py`.

## Setup

- Machine: cloud container, 4 vCPU, 15 GB RAM; client and server on the same host
  (loopback, no network latency). Python 3.13.
- Data: `bench/gen_synthetic.py`, seed 1, fully synthetic (example.com domains, RFC 5737
  IPs, random hashes). 1,000,000 STIX 2.1 objects, 641 MB as NDJSON, average 641 bytes
  per object; 60 % indicator, 24 % relationship, 5 % sighting, 4 % malware, 3 %
  attack-pattern, 2 % identity/threat-actor each; ~3.6 % of lines are extra versions of an
  earlier object. Subsets of 1k/10k/100k are generated separately with the same mix.
- `date_added` modes: **unique** (1 ms apart) and **ties** (N consecutive objects share one
  `date_added`, which is what happens when a server stamps a whole POST with the request
  time, as medallion does).
- Client: `bench/sync_client.py` – follows `next` (spec 3.4) or `added_after` +
  `X-TAXII-Date-Added-Last` (spec 3.5 fallback); counts requests, wire bytes, unique
  `(id, modified)` pairs, and objects missing relative to the dataset.
- Servers:
  1. **medallion** (oasis-open/cti-taxii-server master 39e76bf) + MongoDB 7, Flask/Werkzeug
     server as shipped, `max_page_size` 1000. Data loaded straight into its Mongo schema with
     its own indexes (`bench/load_medallion_mongo.py`).
  2. **prototype** (`prototype/proto_server.py`): Starlette/uvicorn + SQLite, stateless
     keyset cursor on an insertion sequence, optional gzip/zstd/br, NDJSON streaming,
     pre-built export file, change feed with tombstones. It is *not* a TAXII server; it
     isolates protocol effects from storage-engine effects.
- Network model **[model]**: `t = t_local + requests × RTT + wire_bytes × 8 / bandwidth`.
  Sequential paging cannot hide RTT because each page needs the previous response. The
  model slightly over-counts (local time already contains loopback transfer), so it is
  conservative for the paging variants and generous to nothing.

## 1. medallion: the reference implementation does not scale

| Collection | Filters | Strategy | limit | Requests | Missing | Time (local) | ms/page first → last |
|---|---|---|---|---|---|---|---|
| 1k | default (`version=last`) | next | 100 | 10 | 0 | **29.5 s** | 2,950 |
| 1k | `match[version]=all&match[spec_version]=2.1` | next | 100 | 10 | 0 | 0.3 s | 31 |
| 10k | default | next | 100 | – | – | did not return a single page in 15 min (aggregation killed) | – |
| 10k | version=all | next | 100 | 100 | 0 | 14.7 s | 162 → 153 |
| 10k | version=all | next | 1000 | 10 | 0 | 2.1 s | 199 |
| 100k | version=all | added_after | 1000 | 100 | 0 | 63.6 s | 1,289 → 129 |
| 100k | version=all | next | 1000 | 100 | 0 | 131.4 s | 1,198 → 1,464 |
| 100k | version=all | added_after | 100 | 1,000 | 0 | 576.7 s | 1,210 → 21 |
| 100k | version=all | next | 100 | 534 (budget 600 s hit) | 46,600 not yet fetched | > 600 s | 1,004 → 1,126 |
| 1M | version=all | next | 1000 | 1 | all | **HTTP 500** after 37.8 s | – |
| 1M | version=all | added_after | 1000 | 2 | 999,000 | first page OK, second **HTTP 500**; 59.9 s | ~30 s per page |

Findings:
- **Default filters are unusable beyond ~1k objects.** With no `match[version]`, medallion
  computes "latest version per id" by aggregating the whole collection and then querying
  Mongo with a `$or` containing one clause per object id – on *every page*. 1k objects take
  30 s; 10k objects never returned. This is the spec default (`version=last`), so a naive
  client hits it. EclecticIQ documents the same effect and advises `version=all`
  (`02-implementations.md`).
- **`next` is offset paging** in the Mongo backend: page cost grows with the offset
  (1.2 s → 1.5 s per page at 100k) and every page also runs a full `$count`. Total work is
  O(N²/limit).
- `added_after` paging is cheaper here because the `date_added` index shrinks the scan as
  the client advances (1.3 s → 0.13 s per page), but it is lossy on ties (next table).
- **At 1M objects medallion fails outright**: each paged request takes 30–38 s, longer than
  medallion's 30 s paging-session timeout, so the session is removed while the page is
  computed and the request ends in HTTP 500 (`KeyError` in `_update_record`). This happens
  for `added_after` too, because medallion creates a paging session for every request with
  a `limit`.
- `limit` 100 vs 1000 costs 4–9× in wall time at 100k because per-page overhead dominates.

### Ties: `added_after` silently loses data

| Server | Collection | date_added | Strategy | limit | Received | **Missing** | Client sees |
|---|---|---|---|---|---|---|---|
| medallion | 10k | 1,000 objects per timestamp | added_after (spec 3.5 fallback) | 100 | 1,000 | **9,000 (90 %)** | `more:false`, success |
| medallion | 10k | same | next | 100 | 10,000 | 0 | |
| prototype | 100k | 5,000 per timestamp | added_after | 1000 | 20,000 | **80,000 (80 %)** | `more:false`, success |
| prototype | 100k | same | next (keyset on seq) | 1000 | 100,000 | 0 | |

The loss is exactly `1 − limit / tie_group_size`: every page after the first in a tie
group is skipped because `added_after` is strictly-after. Nothing in the response tells
the client. Both servers did return a `next` value here (medallion also on the manifest); the
loss occurs when a client uses `added_after` instead, which 3.5 allows, or when a server
omits `next`. It does not mean that medallion users lose 90 %: the official taxii2-client
follows `next`. This is the case raised by Iklody in 2019 and closed as "implementation
specific" in #50.

## 2. Prototype: what each option buys (1M objects, 641 MB)

| Variant | Requests | Wire MB | Local s | LAN 1 ms/1 Gbit **[model]** | WAN 50 ms/100 Mbit **[model]** | 150 ms/50 Mbit **[model]** |
|---|---|---|---|---|---|---|
| envelope, limit 100 (typical default) | 10,000 | 644 | 34.6 | 50 s | **586 s** | **1,638 s** |
| envelope, limit 1000 | 1,000 | 641 | 13.3 | 19 s | 115 s | 266 s |
| envelope, limit 10000 | 100 | 641 | 11.1 | 16 s | 67 s | 129 s |
| envelope, limit 1000 + gzip | 1,000 | 106 | 29.7 | 32 s | 88 s | 197 s |
| envelope, limit 1000 + zstd | 1,000 | 100 | 19.4 | 21 s | 77 s | 185 s |
| envelope, limit 1000 + br | 1,000 | 98 | 19.3 | 21 s | 77 s | 185 s |
| envelope, limit 10000 + zstd | 100 | 97 | 13.8 | 15 s | **27 s** | 44 s |
| NDJSON stream (1 request), identity | 1 | 641 | 9.0 | 14 s | 60 s | 112 s |
| NDJSON stream + zstd (on the fly) | 1 | 97 | 15.5 | 16 s | **23 s** | **31 s** |
| export file + gzip (pre-built) | 1 | 105 | 8.9 | 10 s | 17 s | 26 s |
| export file + zstd (pre-built, level 10) | 1 | 87 | 8.5 | 9 s | **15 s** | **23 s** |

Compression ratios on this data: gzip-6 6.0×, zstd-3 6.4×, brotli-4 6.5×, zstd-10 7.4×
(pre-built export). On-the-fly gzip costs the server more CPU than zstd (29.7 s vs 19.4 s
local wall time for the same pages).

Reading the table:
- On a WAN, **round-trips dominate** small pages: limit 100 spends ~500 s of 586 s waiting
  on RTT [model]. Raising the page size is the single biggest win and needs no new protocol.
- **Compression** cuts bytes ~6× and matters once RTT is amortised (limit 10000:
  67 s → 27 s on WAN) [model].
- **One streamed response** (NDJSON or export) removes RTT entirely; with zstd it brings a
  1M-object initial load to ~15–30 s on WAN vs. ~10 minutes for limit-100 paging [model].
- Pre-built exports are the cheapest for the server (no per-request query/serialisation,
  CDN/cache-friendly, `Range` resumable) – this is the FHIR-bulk / CSAF pattern.
- With a keyset cursor the server cost per page is flat (2.6–6.4 ms local regardless of
  position), unlike medallion's offset paging.

## 3. Delta sync after deletions (100k objects, 1 % deleted after the client synced)

| Method | Requests | Wire bytes | Detects deletions? |
|---|---|---|---|
| Change feed since cursor (prototype, gzip) | 1 | **34,964** | yes, 1,000 tombstones |
| TAXII 2.1: full manifest of live objects (computed, gzip) | ≥ 99 (limit 1000) | 3,277,715 (19.3 MB raw) | yes, by diffing |
| TAXII 2.1: full object resync (gzip, limit 1000) | 99 | 10,438,966 | yes, by diffing |
| TAXII 2.1: `added_after` | 1 | ~100 | **no** |

A change feed with tombstones is ~100× smaller than the cheapest 2.1 alternative and is
the only way to propagate deletions without a full comparison. Revocation does not need it:
a revoked object is a new version and arrives through `added_after`.

## 4. Additional checks (2026-12-22)

- **Real data compresses less.** MITRE ATT&CK enterprise (26,699 objects, average 1,499
  bytes), per page: gzip 4.3× / 4.5× / 4.5× and zstd-3 4.5× / 5.7× / 6.7× at 100 / 1,000 /
  10,000 objects per page. Synthetic data in the same test: gzip 5.7–6.1×, zstd 6.0–7.7×.
- **Late commits (simulated).** Four overlapping writers that stamp `date_added` at the start
  and commit later: a (`date_added`, id) cursor missed 29–33 % of 20,000 objects; with a
  watermark that waits for open writes, 0. The prototype cannot show this because SQLite
  serializes writers. Script: `bench/late_commit_sim.py`.
- **Paging can run in parallel in 2.1.** Eight workers with different `added_after` start
  points loaded 100k objects (unique `date_added`) in 3.1 s against 7.2 s for one worker,
  with 50 ms added delay per request, without loss. `added_before` (#27) would make this
  clean. Script: `bench/parallel_added_after.py`.
- **Many consumers of one feed:** see `06-fan-out.md`.

## Caveats

- Loopback only; network effects are modelled, not measured (no `tc` available in the
  container). A follow-up run between two hosts would make the WAN column [measured].
- The medallion server is the Werkzeug development server; a production WSGI server would
  lower per-request overhead but not the per-page O(N) database work, which dominates.
- The prototype's numbers are an upper bound for what the protocol allows, not a claim
  about any product.
