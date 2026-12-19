# Phase 2a – What implementations do in practice

Read on 2026-12-19. **[read]** = code or vendor documentation read directly;
**[derived]** = my inference from that.

## Open-source servers

| Implementation | How `next` works | Page size | Date-Added headers | Compression | Notes |
|---|---|---|---|---|---|
| **medallion** (oasis-open/cti-taxii-server, master 39e76bf, 2023-06; PyPI 3.0.0) – Memory backend | Server keeps the *whole remaining result list* in RAM under a UUID; 30 s session timeout. **[read]** `memory_backend.py` | `max_page_size` config, default 100 **[read]** | from manifest | none (Flask dev server) | Reference/prototype server. |
| medallion – MongoDB backend | UUID → `{skip, limit}`: classic **offset paging** (`$skip`/`$limit`), exactly what #23 rejected for 2.1. **[read]** `mongodb_backend.py` `_process_params` | same | from manifest | none | Every page runs a `$count` over the full match set and, for default `version=last`/latest `spec_version`, two `$group` passes over the *whole collection* that are turned into a `$or` with one clause per object id. **[read]** `filters/mongodb_filter.py`. Measured effect in `03-benchmark.md`. |
| **OpenTAXII** (EclecticIQ, 1506bb7, 2026-01) | **Stateless keyset cursor**: `base64("<date_added>|<id>")`; next page = rows after that compound key. **[read]** `persistence/sqldb/api.py` `get_next_param` | client `limit` | from `date_added` | none in app | This is the "date_added + id" tie-breaker Varner proposed in 2018 (#23/#52), implemented outside the spec. |
| **IMX-TAXII-Server** (CISA, 261382e, 2026-12-18) | `next` = UUID stored in an OpenSearch index, pointing to the original filters with `added_after` set to the last object's `date_added`. **[read]** `DbNexts.java`, `ObjectsBase.java` | Pages are bounded by **bytes** (1 MiB internal `max_content_length`) rather than by count **[read]** | per collection `date_added` | not found in code | `next` inherits the tie problem of `added_after` unless `date_added` is unique per object **[derived]**. Has zip import/export utilities (`ZipPoster`, `Exporter`) **[read]**. |
| **OpenCTI** TAXII server (1324bc5, 2026-12-19) | Elasticsearch `search_after` cursor of the last edge **[read]** `taxiiCollection-domain.ts` | max 500 (`app:data_sharing:taxii:max_pagination_result`) **[read]** | uses object `updated_at`/version, **not** insertion time **[read]** `httpTaxii.js` L189–247 | gzip via Express `compression` middleware **[read]** `httpPlatform.js` L375 | Also offers non-TAXII bulk paths: live streams (SSE) and CSV/rolling feeds **[read]**. |

## Clients / consumers

| Client | Behaviour | Source |
|---|---|---|
| **taxii2-client** (oasis-open, 54dabad) | `as_pages()` follows `next` only; if `more=true` and `next` is missing it sends `next=""` — no `added_after` fallback. Uses `requests`, which sends `Accept-Encoding: gzip, deflate` by default, so compression works *if* the server offers it. **[read]** | `taxii2client/v21/__init__.py` |
| **OpenCTI TAXII ingestion** | Stores `next` as `current_state_cursor` between runs; when the feed ends, moves `added_after_start` to `X-TAXII-Date-Added-Last` (or *now* if absent). Optional fixed `limit`. **[read]** | `ingestion-taxii-utils.ts` |
| **Microsoft Sentinel TAXII connector** | Only "polling frequency" is configurable; no page-size or lookback guidance in the docs. **[read]** | learn.microsoft.com, connect-threat-intelligence-taxii |
| **LogRhythm** (per Recorded Future docs) | Does not paginate: imports only the first page (max 1,000 IOCs per collection). **[read]** | docs.recordedfuture.com/reference/stix-taxii-collections |

## Commercial feeds (documentation)

| Provider | What they do | Source |
|---|---|---|
| **Recorded Future** | Collections are generated live; "all objects in a response share the same timestamp", so `added_after` "has no effect". Refresh every 60/120/1,440 min. For >100k records: reduce `limit`. Separate `opencti` API root capped at 1,000 objects. **[read]** | docs.recordedfuture.com |
| **EclecticIQ** (Intelligence Center TAXII 2.1) | Known issue: `match[version]=first|last` is slower than `all`; they recommend `all` and filtering client-side — i.e. the opposite of the spec default (`last`). **[read]** | docs.eclecticiq.com/extensions/current/generic/taxii21 |
| **Pulsedive** | Max `limit` 1000; `next` looks like `"<timestamp>|<id>"`; Date-Added headers carry the objects' `created` time. **[read]** | docs.pulsedive.com/taxii/pagination.md |

## Patterns across implementations **[derived]**

1. Every server that scales has replaced the spec's implicit model with a **keyset cursor**
   (OpenTAXII, Pulsedive, OpenCTI) – the spec permits this because `next` is opaque, but
   clients cannot rely on its properties (stateless? resumable after hours? stable under
   inserts?).
2. Servers cap pages at **100–1,000 objects**; nobody advertises the cap.
3. **Date-Added semantics drift**: OpenCTI uses `updated_at`, Pulsedive `created`,
   Recorded Future one shared timestamp per snapshot. A client that relies on
   `added_after` for delta sync gets different results per server, sometimes none.
4. **`version=last` is expensive** on general-purpose stores (medallion Mongo, EclecticIQ);
   vendors quietly move to `all`.
5. Bulk/initial loads go **around TAXII**: OpenCTI live streams and CSV feeds, IMX zip
   export/import, Recorded Future guidance to shrink pages.
6. **Compression** is present only where the web framework adds it (OpenCTI); nothing in
   TAXII asks for it, so it is untested in interop.
