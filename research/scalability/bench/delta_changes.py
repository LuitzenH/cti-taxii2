#!/usr/bin/env python3
"""Delta sync after deletions: change feed vs. what TAXII 2.1 offers.

Usage: delta_changes.py BASE_URL CURSOR [--out results/proto.jsonl]
Fetches BASE/changes/?next=CURSOR until more=false and counts adds/deletes, requests
and wire bytes (gzip). For comparison it also computes the size of a TAXII 2.1 manifest
listing all live objects (the only way to detect deletions in 2.1 without a full
object resync).
"""
import argparse, gzip, json, time
import requests

ap = argparse.ArgumentParser()
ap.add_argument("base"); ap.add_argument("cursor", type=int); ap.add_argument("--out")
ap.add_argument("--label", default="")
a = ap.parse_args()
s = requests.Session()
nxt, reqs, wire, adds, dels = a.cursor, 0, 0, 0, 0
t = time.perf_counter()
while True:
    r = s.get(a.base + "/changes/", params={"next": nxt, "limit": 1000},
              headers={"Accept-Encoding": "gzip"}, stream=True)
    r.raw.decode_content = False
    raw = r.raw.read(); reqs += 1; wire += len(raw)
    env = json.loads(gzip.decompress(raw) if r.headers.get("Content-Encoding") == "gzip" else raw)
    for ch in env["changes"]:
        adds += ch["op"] == "add"; dels += ch["op"] == "delete"
    nxt = int(env["next"])
    if not env["more"]:
        break
res = {"label": a.label, "strategy": "changes-since-cursor", "requests": reqs, "adds": adds,
       "deletes": dels, "wire_bytes": wire, "elapsed_s": round(time.perf_counter() - t, 3)}
print(json.dumps(res))
if a.out:
    open(a.out, "a").write(json.dumps(res) + "\n")
