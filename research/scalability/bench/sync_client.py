#!/usr/bin/env python3
"""Minimal TAXII 2.1 bulk-sync client used as benchmark harness.

Strategies
  next         follow the envelope `next` value (spec 3.4 / 3.5)
  added_after  use X-TAXII-Date-Added-Last as the next `added_after` (spec 3.5 fallback)
  ndjson       prototype only: one streamed request, application/stix+json-seq style NDJSON

Measures requests, wire bytes, decoded bytes, wall time, per-page latency, objects
received and unique (id, modified) pairs, so lost or duplicated objects are visible.

Usage: sync_client.py URL --strategy next|added_after|ndjson [--limit N]
                      [--encoding identity|gzip|zstd|br] [--budget SECONDS]
                      [--user U --password P] [--expect N] [--out result.json]
URL is the objects endpoint, e.g. http://localhost:5000/bench/collections/<id>/objects/
"""
import argparse
import gzip
import json
import statistics
import time
import zlib

import requests

ACCEPT = "application/taxii+json;version=2.1"


def decode(body, enc):
    if enc in (None, "", "identity"):
        return body
    if enc == "gzip":
        return gzip.decompress(body)
    if enc == "deflate":
        return zlib.decompress(body)
    if enc == "zstd":
        import zstandard
        return zstandard.ZstdDecompressor().decompressobj().decompress(body)
    if enc == "br":
        import brotli
        return brotli.decompress(body)
    raise ValueError(enc)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("--strategy", default="next")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--encoding", default="identity")
    ap.add_argument("--budget", type=float, default=1e9)
    ap.add_argument("--user", default=None)
    ap.add_argument("--password", default=None)
    ap.add_argument("--expect", type=int, default=None)
    ap.add_argument("--label", default="")
    ap.add_argument("--out", default=None)
    ap.add_argument("--param", action="append", default=[], help="extra query parameter k=v, kept on every page")
    a = ap.parse_args()

    s = requests.Session()
    if a.user:
        s.auth = (a.user, a.password)
    hdr = {"Accept": ACCEPT, "Accept-Encoding": a.encoding}
    seen, dup, objs = set(), 0, 0
    reqs, wire, decoded = 0, 0, 0
    lat = []
    t_start = time.perf_counter()
    extra = dict(p.split("=", 1) for p in a.param)
    params = dict(extra)
    if a.limit:
        params["limit"] = a.limit
    status = "complete"
    if a.strategy == "ndjson":
        hdr["Accept"] = "application/x-ndjson"
        t = time.perf_counter()
        r = s.get(a.url, headers=hdr, params=params, stream=True)
        reqs = 1
        r.raw.decode_content = False
        raw = r.raw.read()
        wire = len(raw)
        body = decode(raw, r.headers.get("Content-Encoding"))
        decoded = len(body)
        for line in body.splitlines():
            if not line.strip():
                continue
            o = json.loads(line)
            k = (o["id"], o.get("modified", o.get("created")))
            dup += k in seen
            seen.add(k)
            objs += 1
        lat.append(time.perf_counter() - t)
    else:
        while True:
            t = time.perf_counter()
            r = s.get(a.url, headers=hdr, params=params, stream=True)
            r.raw.decode_content = False
            raw = r.raw.read()
            lat.append(time.perf_counter() - t)
            reqs += 1
            wire += len(raw) + sum(len(k) + len(v) + 4 for k, v in r.headers.items())
            if r.status_code != 200:
                status = f"http {r.status_code}: {raw[:200]!r}"
                break
            body = decode(raw, r.headers.get("Content-Encoding"))
            decoded += len(body)
            env = json.loads(body)
            for o in env.get("objects", []):
                k = (o["id"], o.get("modified", o.get("created")))
                dup += k in seen
                seen.add(k)
                objs += 1
            if not env.get("more"):
                break
            if time.perf_counter() - t_start > a.budget:
                status = "budget"
                break
            if a.strategy == "next":
                if not env.get("next"):
                    status = "more=true without next"
                    break
                params = dict(extra, next=env["next"])
                if a.limit:
                    params["limit"] = a.limit
            else:
                last = r.headers.get("X-TAXII-Date-Added-Last")
                params = dict(extra, added_after=last)
                if a.limit:
                    params["limit"] = a.limit
    elapsed = time.perf_counter() - t_start
    res = {
        "label": a.label, "params": extra, "strategy": a.strategy, "limit": a.limit, "encoding": a.encoding,
        "status": status, "requests": reqs, "objects": objs, "unique": len(seen), "duplicates": dup,
        "expected": a.expect, "missing": (a.expect - len(seen)) if a.expect else None,
        "wire_bytes": wire, "decoded_bytes": decoded, "elapsed_s": round(elapsed, 3),
        "objects_per_s": round(objs / elapsed, 1) if elapsed else None,
        "page_ms_first10": round(1000 * statistics.mean(lat[:10]), 1) if lat else None,
        "page_ms_last10": round(1000 * statistics.mean(lat[-10:]), 1) if lat else None,
        "page_ms_median": round(1000 * statistics.median(lat), 1) if lat else None,
    }
    print(json.dumps(res))
    if a.out:
        with open(a.out, "a") as f:
            f.write(json.dumps(res) + "\n")


if __name__ == "__main__":
    main()
