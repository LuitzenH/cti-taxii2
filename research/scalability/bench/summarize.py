#!/usr/bin/env python3
"""Render benchmark JSONL results as Markdown tables, plus a simple network model.

Model (derived, not measured): on a real network each request adds one round-trip and
the payload is limited by bandwidth, so
    t_net = t_local + requests * RTT + wire_bytes * 8 / bandwidth
Sequential paging cannot overlap round-trips because each page needs the previous
page's `next` / Date-Added header.

Usage: summarize.py results/medallion.jsonl results/proto.jsonl
"""
import json
import sys

PROFILES = [("LAN 1 ms / 1 Gbit/s", 0.001, 1e9), ("WAN 50 ms / 100 Mbit/s", 0.050, 100e6),
            ("intercontinental 150 ms / 50 Mbit/s", 0.150, 50e6)]


def fmt_mb(b):
    return f"{b / 1e6:,.1f}"


def model(r, rtt, bw):
    if r.get("status") not in ("complete",):
        return None
    return r["elapsed_s"] + r["requests"] * rtt + r["wire_bytes"] * 8 / bw


def table(rows, with_model=False):
    hdr = ["scenario", "strategy", "limit", "enc", "status", "req", "objects", "missing", "wire MB",
           "local s", "obj/s", "ms/page first10", "ms/page last10"]
    if with_model:
        hdr += [p[0] for p in PROFILES]
    out = ["| " + " | ".join(hdr) + " |", "|" + "---|" * len(hdr)]
    for r in rows:
        if "requests" not in r:
            out.append(f"| {r['label']} | {r['strategy']} | {r.get('limit')} | | {r['status']} |" + " |" * (len(hdr) - 5))
            continue
        cells = [r["label"], r["strategy"], str(r.get("limit") or "–"), r.get("encoding", ""), r["status"],
                 f"{r['requests']:,}", f"{r['unique']:,}", f"{r['missing']:,}" if r.get("missing") is not None else "",
                 fmt_mb(r["wire_bytes"]), f"{r['elapsed_s']:,.1f}", f"{r['objects_per_s']:,.0f}",
                 str(r["page_ms_first10"]), str(r["page_ms_last10"])]
        if with_model:
            for _, rtt, bw in PROFILES:
                m = model(r, rtt, bw)
                cells.append(f"{m:,.0f} s" if m is not None else "–")
        out.append("| " + " | ".join(cells) + " |")
    return "\n".join(out)


def main():
    for path in sys.argv[1:]:
        rows = [json.loads(l) for l in open(path) if l.strip()]
        sync = [r for r in rows if "status" in r]
        other = [r for r in rows if "status" not in r]
        print(f"\n### {path}\n")
        print(table(sync, with_model="proto" in path))
        for r in other:
            print(f"\n- {r['label']}: {r['strategy']}, {r['requests']} request(s), "
                  f"{r.get('adds', 0)} adds, {r.get('deletes', 0)} deletes, {r['wire_bytes']:,} wire bytes, "
                  f"{r['elapsed_s']} s")


if __name__ == "__main__":
    main()
