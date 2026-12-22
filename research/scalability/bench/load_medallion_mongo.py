#!/usr/bin/env python3
"""Load an NDJSON STIX dataset straight into medallion's MongoDB schema.

Mirrors MongoBackend.initialize_mongodb_with_data() (cti-taxii-server master 39e76bf)
but uses insert_many so 1M objects load in minutes instead of hours.

date_added modes:
  unique      every object gets its own date_added (1 ms apart)
  batch:N     N consecutive objects share one date_added, as happens when a client
              POSTs an envelope of N objects (medallion stamps all objects of one
              request with the request time)

Usage: load_medallion_mongo.py DATA.ndjson --mode unique|batch:N [--uri mongodb://localhost:27017/]
"""
import argparse
import json
from datetime import datetime, timezone

from pymongo import ASCENDING, IndexModel, MongoClient

COLL_ID = "365fed99-08fa-fdcd-a1b3-fb247eb41d01"
API_ROOT = "bench"


def f(ts):
    return datetime.strptime(ts, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=timezone.utc).timestamp()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("data")
    ap.add_argument("--mode", default="unique")
    ap.add_argument("--uri", default="mongodb://localhost:27017/")
    a = ap.parse_args()
    batch = 1 if a.mode == "unique" else int(a.mode.split(":")[1])

    c = MongoClient(a.uri)
    for db in ("discovery_database", API_ROOT):
        c.drop_database(db)
    d = c["discovery_database"]
    d["discovery_information"].insert_one({
        "title": "Benchmark TAXII server (synthetic data)", "default": f"http://localhost:5000/{API_ROOT}/",
        "api_roots": [f"http://localhost:5000/{API_ROOT}/"]})
    d["api_root_info"].insert_one({
        "title": "bench", "versions": ["application/taxii+json;version=2.1"],
        "max_content_length": 104857600, "_url": f"http://localhost:5000/{API_ROOT}/", "_name": API_ROOT})
    db = c[API_ROOT]
    db.create_collection("status")
    db["collections"].insert_one({"id": COLL_ID, "title": "bulk", "can_read": True, "can_write": True,
                                  "media_types": ["application/stix+json;version=2.1"]})
    t0 = datetime(2026, 6, 1, tzinfo=timezone.utc).timestamp()
    buf, n = [], 0
    with open(a.data) as fh:
        for line in fh:
            o = json.loads(line)
            added = t0 + (n // batch) * 0.001
            o["_collection_id"] = COLL_ID
            o["_manifest"] = {"id": o["id"], "date_added": added,
                              "version": f(o.get("modified", o["created"])),
                              "media_type": "application/stix+json;version=2.1"}
            o["created"] = f(o["created"])
            if "modified" in o:
                o["modified"] = f(o["modified"])
            buf.append(o)
            n += 1
            if len(buf) == 10000:
                db["objects"].insert_many(buf)
                buf = []
    if buf:
        db["objects"].insert_many(buf)
    db["objects"].create_indexes([IndexModel([(k, ASCENDING)]) for k in (
        "id", "type", "_collection_id", "_manifest.date_added", "_manifest.version")] + [
        IndexModel([("_manifest.media_type", ASCENDING), ("_manifest.date_added", ASCENDING)]),
        IndexModel([("_manifest.media_type", ASCENDING), ("_manifest.version", ASCENDING)]),
        IndexModel([("_collection_id", ASCENDING), ("_manifest.date_added", ASCENDING)])])
    print(f"loaded {n} objects, date_added mode={a.mode}")


if __name__ == "__main__":
    main()
