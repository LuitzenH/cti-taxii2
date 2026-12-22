# Many consumers of one feed (fan-out)

Added 2026-12-22. The earlier phases looked at one client moving much data. This one asks what
happens to the producer when many consumers read the same feed.

**In short:** today the server does the work again for each consumer. If it publishes numbered
blocks ("segments") that everyone downloads from the same address, a web cache can hand out
copies. The server then had 15 requests to answer in ten seconds, for 100 as well as for 1,000
consumers. ("Origin" below means the server of the producer itself.)

## Setup **[measured]**

- `prototype/fanout_server.py` (Python, SQLite in memory) as origin; nginx 1.24 as shared cache
  (`bench/fanout-nginx.conf`) that checks a token on every request; `bench/fanout.py` as N
  consumers. All on one 4-vCPU container, no network delay.
- Collection of 100,000 synthetic objects, 100 new objects per second, one segment per second.
- Each consumer polls every 5 s at its own moment, with its own start cursor. After one
  interval of warm-up, ten seconds are measured. No consumer missed a segment, no HTTP errors.

## Incremental sync: load on the origin in ten seconds

| Mode | 100 consumers: requests / MB / CPU s | 1,000 consumers: requests / MB / CPU s |
|---|---|---|
| TAXII 2.1 polling, no cache | 200 / 9.0 / 1.21 | 1,894 / 53.6 / 5.71 |
| Same, shared cache, same `limit` for all | 77 / 4.0 / 0.59 | 43 / 2.0 / 0.33 |
| Same, shared cache, different `limit` values | 200 / 10.5 / 1.40 | 1,728 / 50.9 / 5.53 |
| Feed segments, shared cache | 15 / 0.12 / 0.05 | 15 / 0.12 / 0.05 |
| Channel (SSE) + segments through the cache | 10 / 0.16 / 0.08 | 9 / 0.56 / 0.37 |

## Initial load: 20 new consumers read all 100,000 objects at the same time

| Mode | Requests at origin | MB from origin | Origin CPU | Time until all 20 were done |
|---|---|---|---|---|
| Paging, limit 1000, gzip, no cache | 2,300 | 241 | 26.3 s | 26.4 s |
| Feed segments, shared cache | 220 | 11.6 | 0.11 s | 5.3 s |

## What this shows

1. **Without sharing, origin load grows with the number of consumers**; with segments it stays
   the same.
2. **A cache helps TAXII 2.1 today, if consumers behave the same.** Consumers that poll with the
   same `limit` end up on the same cursors, because a cursor is the time of the last object.
   Different limits, filters or per-session `next` values (medallion, IMX) break this. A
   producer can use it now: deterministic cursors, a recommended `limit`, short
   `Cache-Control` lifetimes and a cache that authorizes each request.
3. **A channel removes polling, not the transfer.** It needs one open connection per consumer at
   the origin or a relay, and its cost still grows with N, but with a tiny message. It is
   useful for low delay, and only scales together with shared content.

With 100 consumers the channel delivered a sealed segment in 0.1 s (median) and 0.2 s (p99).
With 1,000 consumers this was 1.5 s and 3.1 s; I attribute that to the test client, one Python
process that had to parse more than 500 MB of JSON in ten seconds **[derived]**.

## Limits

- Total traffic to consumers is not reduced; it moves from the origin to the cache or CDN.
- At 1,000 consumers the test client was saturated, so the uncached polling numbers are a
  little low (1,894 of about 2,000 expected requests).
- No TLS, no real network, one cache node. Deletes and segment rewriting are designed in
  `bulk-08` but not part of this test.
- Origin CPU differs per implementation; the request counts are the transferable result.

## Design

See `spec/drafts/v2.2/proposals/bulk-08-shared-feed.md` and `bulk-09-notification-channel.md`.

## Reproduce

`fanout_server.py DATA.ndjson --preload 100000`, `nginx -c bench/fanout-nginx.conf -p /tmp/fanout`
(create `/tmp/fanout` first), then `fanout.py MODE N --seconds 10`. Needs aiohttp, starlette,
uvicorn and nginx. Raw results: `bench/results/fanout.jsonl`.
