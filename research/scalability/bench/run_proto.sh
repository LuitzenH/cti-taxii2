#!/usr/bin/env bash
# Benchmark transfer options against prototype/proto_server.py (SQLite, keyset cursor).
# Usage: run_proto.sh DB LABEL EXPECT
set -u
VENV=${VENV:-/tmp/venv}; HERE=$(cd "$(dirname "$0")" && pwd); OUT=$HERE/results/proto.jsonl
DB=$1 LABEL=$2 EXP=$3
export NO_PROXY=localhost,127.0.0.1 no_proxy=localhost,127.0.0.1
B=http://127.0.0.1:5100/api/collections/bench
pkill -f 'proto_server.py serve'; sleep 1
(nohup "$VENV/bin/python" "$HERE/../prototype/proto_server.py" serve "$DB" --port 5100 > /tmp/proto.log 2>&1 &)
sleep 3
run() { "$VENV/bin/python" "$HERE/sync_client.py" "$@" --expect "$EXP" --out "$OUT"; }
# A. envelope paging with keyset next, by page size
for lim in 100 1000 10000; do run $B/objects/ --strategy next --limit $lim --label "$LABEL envelope"; done
# A'. the spec fallback: added_after paging
run $B/objects/ --strategy added_after --limit 1000 --label "$LABEL envelope"
# B. compression on envelope pages
for enc in gzip zstd br; do run $B/objects/ --strategy next --limit 1000 --encoding $enc --label "$LABEL envelope"; done
for enc in gzip zstd; do run $B/objects/ --strategy next --limit 10000 --encoding $enc --label "$LABEL envelope"; done
# C. NDJSON stream
for enc in identity gzip zstd; do run $B/objects/ --strategy ndjson --encoding $enc --label "$LABEL ndjson-stream"; done
# D. snapshot export file
for enc in identity gzip zstd; do run $B/export/ --strategy ndjson --encoding $enc --label "$LABEL export-file"; done
