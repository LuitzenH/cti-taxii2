#!/usr/bin/env python3
"""Prototype TAXII-like server to measure transfer options in isolation.

NOT a conformant TAXII server. It implements only what is needed to compare:

  A. TAXII 2.1 envelope paging with a stateless keyset cursor (`next` = insertion seq)
     - limit up to --max-page (default 100000), `added_after`, match[type]
     - Date-Added headers from a server-side insertion time
  B. HTTP compression (gzip / zstd / br) on any response, negotiated by Accept-Encoding
  C. NDJSON streaming: same endpoint with `Accept: application/x-ndjson`
     streams every matching object in one response (one STIX object per line);
     the server sends `X-TAXII-Snapshot-Cursor` (the seq at stream start) so a client
     can continue with `next=<cursor>` later
  D. Snapshot export: GET .../export/ returns a pre-built NDJSON(.gz/.zst) file of
     the collection with Content-Length, ETag and Range support, plus header
     `X-TAXII-Snapshot-Cursor` to continue with delta paging (FHIR-bulk-like)
  E. Change feed with tombstones: GET .../changes/?next=<seq> returns additions and
     deletions (`{"op":"delete","id":..,"version":..}`) in insertion order

Storage: SQLite (WAL), table `objects(seq INTEGER PRIMARY KEY, id, version, type,
date_added REAL, deleted INTEGER, json TEXT)`. `seq` is the "monotonically increasing
counter" asked for in cti-taxii2 #50.

Usage:
  proto_server.py load DATA.ndjson DB [--batch N]   # N objects share one date_added
  proto_server.py serve DB [--port 5100] [--max-page 100000]
  proto_server.py delete DB --pct P   # delete P % of live objects: mark rows deleted and
                                      # append a tombstone row (new seq) per deleted version
"""
import argparse
import gzip
import hashlib
import json
import os
import sqlite3
import sys
from datetime import datetime, timezone

TAXII = "application/taxii+json;version=2.1"


def iso(f):
    return datetime.fromtimestamp(f, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def parse_iso(s):
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=timezone.utc).timestamp()


# ---------------------------------------------------------------- loading
def load(data, db, batch):
    if os.path.exists(db):
        os.remove(db)
    c = sqlite3.connect(db)
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("CREATE TABLE objects(seq INTEGER PRIMARY KEY, id TEXT, version TEXT, type TEXT,"
              " date_added REAL, deleted INTEGER DEFAULT 0, json TEXT)")
    t0 = datetime(2026, 6, 1, tzinfo=timezone.utc).timestamp()
    rows, n = [], 0
    with open(data) as fh:
        for line in fh:
            o = json.loads(line)
            rows.append((o["id"], o.get("modified", o.get("created")), o["type"],
                         t0 + (n // batch) * 0.001, line.strip()))
            n += 1
            if len(rows) == 20000:
                c.executemany("INSERT INTO objects(id,version,type,date_added,json) VALUES(?,?,?,?,?)", rows)
                rows = []
    if rows:
        c.executemany("INSERT INTO objects(id,version,type,date_added,json) VALUES(?,?,?,?,?)", rows)
    c.execute("CREATE INDEX ix_added ON objects(date_added, seq)")
    c.execute("CREATE INDEX ix_type ON objects(type, seq)")
    c.commit()
    build_exports(c, db)
    print(f"loaded {n} rows into {db}")


def delete_pct(db, pct, seed=7):
    import random
    c = sqlite3.connect(db)
    r = random.Random(seed)
    live = c.execute("SELECT seq, id, version, type FROM objects WHERE deleted=0").fetchall()
    victims = r.sample(live, int(len(live) * pct / 100))
    (now,) = c.execute("SELECT max(date_added) FROM objects").fetchone()
    for seq, oid, ver, typ in victims:
        c.execute("UPDATE objects SET deleted=1 WHERE seq=?", (seq,))
        c.execute("INSERT INTO objects(id,version,type,date_added,deleted,json) VALUES(?,?,?,?,2,NULL)",
                  (oid, ver, typ, now + 1))
    c.commit()
    print(f"deleted {len(victims)} objects (tombstones appended)")


def build_exports(c, db):
    base = db + ".export.ndjson"
    with open(base, "w") as f:
        for (j,) in c.execute("SELECT json FROM objects WHERE deleted=0 ORDER BY seq"):
            f.write(j + "\n")
    raw = open(base, "rb").read()
    with gzip.open(base + ".gz", "wb", compresslevel=6) as g:
        g.write(raw)
    try:
        import zstandard
        with open(base + ".zst", "wb") as z:
            z.write(zstandard.ZstdCompressor(level=10, threads=-1).compress(raw))
    except ImportError:
        pass
    (seq,) = c.execute("SELECT max(seq) FROM objects").fetchone()
    with open(base + ".meta", "w") as m:
        json.dump({"cursor": seq, "sha256": hashlib.sha256(raw).hexdigest(), "count": raw.count(b"\n")}, m)


# ---------------------------------------------------------------- serving
def make_app(db, max_page):
    from starlette.applications import Starlette
    from starlette.responses import FileResponse, Response, StreamingResponse
    from starlette.routing import Route

    def conn():
        c = sqlite3.connect(db, check_same_thread=False)
        c.execute("PRAGMA query_only=1")
        return c

    def where(req, cursor_field="seq"):
        q, args = ["deleted=0"], []
        nxt = req.query_params.get("next")
        if nxt:
            q.append("seq > ?")
            args.append(int(nxt))
        aa = req.query_params.get("added_after")
        if aa:
            q.append("date_added > ?")
            args.append(parse_iso(aa))
        t = req.query_params.get("match[type]")
        if t:
            types = t.split(",")
            q.append("type IN (%s)" % ",".join("?" * len(types)))
            args += types
        return " AND ".join(q), args

    def compress(body, req):
        ae = req.headers.get("accept-encoding", "")
        if "zstd" in ae:
            import zstandard
            return zstandard.ZstdCompressor(level=3).compress(body), "zstd"
        if "br" in ae:
            import brotli
            return brotli.compress(body, quality=4), "br"
        if "gzip" in ae:
            return gzip.compress(body, compresslevel=6), "gzip"
        return body, None

    def objects(req):
        accept = req.headers.get("accept", "")
        w, args = where(req)
        c = conn()
        if "application/x-ndjson" in accept:
            (cursor,) = c.execute("SELECT coalesce(max(seq),0) FROM objects").fetchone()
            ae = req.headers.get("accept-encoding", "")

            def gen():
                enc = None
                if "zstd" in ae:
                    import zstandard
                    enc = zstandard.ZstdCompressor(level=3).compressobj()
                elif "gzip" in ae:
                    import zlib
                    enc = zlib.compressobj(6, zlib.DEFLATED, 31)
                buf = []
                for (j,) in c.execute(f"SELECT json FROM objects WHERE {w} AND seq <= ? ORDER BY seq",
                                      args + [cursor]):
                    buf.append(j)
                    if len(buf) == 2000:
                        chunk = ("\n".join(buf) + "\n").encode()
                        buf = []
                        yield enc.compress(chunk) if enc else chunk
                chunk = ("\n".join(buf) + "\n").encode() if buf else b""
                if enc:
                    yield enc.compress(chunk) + enc.flush()
                elif chunk:
                    yield chunk
            hdr = {"X-TAXII-Snapshot-Cursor": str(cursor)}
            if "zstd" in ae:
                hdr["Content-Encoding"] = "zstd"
            elif "gzip" in ae:
                hdr["Content-Encoding"] = "gzip"
            return StreamingResponse(gen(), media_type="application/x-ndjson", headers=hdr)
        limit = min(int(req.query_params.get("limit", 100)), max_page)
        # spec 3.3 order is date_added; seq breaks ties and equals insertion order here
        order = "date_added, seq" if req.query_params.get("added_after") else "seq"
        rows = c.execute(f"SELECT seq, date_added, json FROM objects WHERE {w} ORDER BY {order} LIMIT ?",
                         args + [limit + 1]).fetchall()
        more = len(rows) > limit
        rows = rows[:limit]
        parts = [b'{"more":', b"true" if more else b"false"]
        if more:
            parts.append(b',"next":"%d"' % rows[-1][0])
        if rows:
            parts.append(b',"objects":[' + ",".join(r[2] for r in rows).encode() + b"]")
        parts.append(b"}")
        body, enc = compress(b"".join(parts), req)
        hdr = {}
        if rows:
            hdr["X-TAXII-Date-Added-First"] = iso(rows[0][1])
            hdr["X-TAXII-Date-Added-Last"] = iso(rows[-1][1])
        if enc:
            hdr["Content-Encoding"] = enc
        return Response(body, media_type=TAXII, headers=hdr)

    def export(req):
        ae = req.headers.get("accept-encoding", "")
        base = db + ".export.ndjson"
        meta = json.load(open(base + ".meta"))
        hdr = {"X-TAXII-Snapshot-Cursor": str(meta["cursor"]), "Digest": "sha-256=" + meta["sha256"]}
        if "zstd" in ae and os.path.exists(base + ".zst"):
            hdr["Content-Encoding"] = "zstd"
            return FileResponse(base + ".zst", media_type="application/x-ndjson", headers=hdr)
        if "gzip" in ae:
            hdr["Content-Encoding"] = "gzip"
            return FileResponse(base + ".gz", media_type="application/x-ndjson", headers=hdr)
        return FileResponse(base, media_type="application/x-ndjson", headers=hdr)

    def changes(req):
        nxt = int(req.query_params.get("next", 0))
        limit = min(int(req.query_params.get("limit", 1000)), max_page)
        c = conn()
        rows = c.execute("SELECT seq, id, version, deleted, json FROM objects WHERE seq > ? AND deleted != 1"
                         " ORDER BY seq LIMIT ?",
                         (nxt, limit + 1)).fetchall()
        more = len(rows) > limit
        rows = rows[:limit]
        items = [(json.dumps({"op": "delete", "id": r[1], "version": r[2]}) if r[3] == 2 else
                  '{"op":"add","object":' + r[4] + "}") for r in rows]
        body = '{"more":%s,"next":"%d","changes":[%s]}' % ("true" if more else "false",
                                                            rows[-1][0] if rows else nxt, ",".join(items))
        b, enc = compress(body.encode(), req)
        return Response(b, media_type=TAXII, headers={"Content-Encoding": enc} if enc else {})

    routes = [
        Route("/api/collections/{cid}/objects/", objects),
        Route("/api/collections/{cid}/export/", export),
        Route("/api/collections/{cid}/changes/", changes),
    ]
    return Starlette(routes=routes)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    lp = sub.add_parser("load")
    lp.add_argument("data")
    lp.add_argument("db")
    lp.add_argument("--batch", type=int, default=1)
    dp = sub.add_parser("delete")
    dp.add_argument("db")
    dp.add_argument("--pct", type=float, default=1.0)
    sp = sub.add_parser("serve")
    sp.add_argument("db")
    sp.add_argument("--port", type=int, default=5100)
    sp.add_argument("--max-page", type=int, default=100000)
    a = ap.parse_args()
    if a.cmd == "load":
        load(a.data, a.db, a.batch)
    elif a.cmd == "delete":
        delete_pct(a.db, a.pct)
    else:
        import uvicorn
        uvicorn.run(make_app(a.db, a.max_page), host="127.0.0.1", port=a.port, log_level="warning")


if __name__ == "__main__":
    sys.exit(main())
