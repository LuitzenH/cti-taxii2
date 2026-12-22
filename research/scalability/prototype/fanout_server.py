#!/usr/bin/env python3
"""Origin server for the fan-out test: many consumers, one feed. NOT a TAXII server.

Endpoints (one collection):
  /objects/?added_after=TS&limit=N   TAXII 2.1 style page (SQLite query + gzip per request)
  /feed/                             feed head: recent sealed segments, short max-age
  /feed/segments/{seq}/              sealed segment, gzip made once at sealing, long max-age
  /channel/                          Server-Sent Events: announces each sealed segment
  /stats/                            request counts, body bytes and CPU seconds of this process

A writer task adds --rate objects per second; a segment is sealed every --seal seconds.
Usage: fanout_server.py DATA.ndjson --preload N [--rate 100] [--seal 1] [--port 5200]
"""
import argparse
import asyncio
import contextlib
import gzip
import json
import sqlite3
import time
from collections import Counter

import uvicorn
from starlette.applications import Starlette
from starlette.responses import JSONResponse, Response, StreamingResponse
from starlette.routing import Route

ap = argparse.ArgumentParser()
ap.add_argument("data")
ap.add_argument("--preload", type=int, default=100000)
ap.add_argument("--rate", type=int, default=100)
ap.add_argument("--seal", type=float, default=1.0)
ap.add_argument("--port", type=int, default=5200)
ap.add_argument("--segment-size", type=int, default=1000)
a = ap.parse_args()

db = sqlite3.connect(":memory:", check_same_thread=False)
db.execute("CREATE TABLE o(ts INTEGER PRIMARY KEY, j TEXT)")  # ts: unique date_added in microseconds
lines = [x.strip() for x in open(a.data)]
segments, sealed_at, waiters = [], [], set()
reqs, sent = Counter(), Counter()
last_ts = 0


def add(js, start=0, step=0):
    global last_ts
    rows = []
    for i, j in enumerate(js):
        last_ts = max(last_ts + 1, start + i * step if start else time.time_ns() // 1000)
        rows.append((last_ts, j))
    db.executemany("INSERT INTO o VALUES(?,?)", rows)


def seal(js):
    segments.append(gzip.compress(('{"seq":%d,"objects":[' % len(segments) + ",".join(js) + "]}").encode(), 6))
    sealed_at.append(time.time())
    for q in list(waiters):
        q.put_nowait(len(segments) - 1)


def out(kind, body, cache, gz=True):
    reqs[kind] += 1
    sent[kind] += len(body)
    h = {"Cache-Control": cache}
    if gz:
        h["Content-Encoding"] = "gzip"
    return Response(body, media_type="application/taxii+json", headers=h)


async def objects(r):
    after, limit = int(r.query_params.get("added_after", 0)), int(r.query_params.get("limit", 1000))
    rows = db.execute("SELECT ts,j FROM o WHERE ts>? ORDER BY ts LIMIT ?", (after, limit + 1)).fetchall()
    more, rows = len(rows) > limit, rows[:limit]
    body = '{"more":%s,"last":%d,"objects":[%s]}' % ("true" if more else "false", rows[-1][0] if rows else after,
                                                     ",".join(x[1] for x in rows))
    return out("objects", gzip.compress(body.encode(), 6), "public, max-age=1")


async def head(r):
    n = len(segments)
    body = json.dumps({"last_seq": n - 1, "sealed": sealed_at[-1],
                       "segments": [{"seq": i} for i in range(max(0, n - 20), n)]}).encode()
    return out("head", body, "public, max-age=1", gz=False)


async def segment(r):
    n = int(r.path_params["n"])
    if n >= len(segments):
        return Response(status_code=404, headers={"Cache-Control": "no-store"})
    return out("segment", segments[n], "public, max-age=86400")


async def channel(r):
    q = asyncio.Queue()
    waiters.add(q)
    reqs["channel"] += 1

    async def gen():
        try:
            while True:
                n = await q.get()
                m = b'id: %d\ndata: {"seq":%d,"t":%.3f}\n\n' % (n, n, sealed_at[n])
                sent["channel"] += len(m)
                yield m
        finally:
            waiters.discard(q)
    return StreamingResponse(gen(), media_type="text/event-stream")


async def stats(r):
    return JSONResponse({"requests": reqs, "bytes": sent, "cpu": time.process_time(), "last_seq": len(segments) - 1,
                         "last_ts": last_ts})


async def writer():
    pos, buf, t_seal = a.preload, [], time.time() + a.seal
    while True:
        await asyncio.sleep(0.1)
        js = [lines[(pos + i) % len(lines)] for i in range(a.rate // 10)]
        pos += len(js)
        add(js)
        buf += js
        if time.time() >= t_seal and buf:
            seal(buf)
            buf, t_seal = [], time.time() + a.seal


@contextlib.asynccontextmanager
async def life(app):
    step = 1_000_000 // a.rate  # the preloaded objects arrived at the same rate, before now
    add(lines[:a.preload], time.time_ns() // 1000 - a.preload * step, step)
    for i in range(0, a.preload, a.segment_size):
        seal(lines[i:min(i + a.segment_size, a.preload)])
    t = asyncio.create_task(writer())
    yield
    t.cancel()

app = Starlette(lifespan=life, routes=[Route("/objects/", objects), Route("/feed/", head), Route("/channel/", channel),
                                       Route("/feed/segments/{n}/", segment), Route("/stats/", stats)])
uvicorn.run(app, host="127.0.0.1", port=a.port, log_level="warning", timeout_graceful_shutdown=1)
