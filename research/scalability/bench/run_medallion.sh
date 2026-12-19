#!/usr/bin/env bash
# Benchmark medallion (cti-taxii-server master 39e76bf) + MongoDB 7 with synthetic data.
# Usage: run_medallion.sh DATA.ndjson MODE LABEL EXPECT_LATEST EXPECT_ALL BUDGET_S [LIMITS...]
#   MODE: unique | batch:N   (see load_medallion_mongo.py)
# Requires: venv at $VENV with medallion, pymongo, requests; mongo on localhost:27017.
set -u
VENV=${VENV:-/tmp/venv}
DATA=$1 MODE=$2 LABEL=$3 EXP_LATEST=$4 EXP_ALL=$5 BUDGET=$6; shift 6
LIMITS=${*:-"100 1000"}
HERE=$(cd "$(dirname "$0")" && pwd)
OUT=$HERE/results/medallion.jsonl
export NO_PROXY=localhost,127.0.0.1 no_proxy=localhost,127.0.0.1
U=http://localhost:5000/bench/collections/365fed99-08fa-fdcd-a1b3-fb247eb41d01/objects/
AUTH="--user bench --password bench-only-local"

pkill -f 'bin/medallion' ; sleep 1
"$VENV/bin/python" "$HERE/load_medallion_mongo.py" "$DATA" --mode "$MODE"
(cd /tmp && nohup "$VENV/bin/medallion" --no-conf-dir -c "$HERE/medallion-bench.conf" --port 5000 \
    --log-level ERROR > /tmp/medallion.log 2>&1 &)
sleep 3

for lim in $LIMITS; do
  for st in next added_after; do
    # default filters: version=last, latest spec_version (what a naive client gets)
    timeout $((BUDGET + 120)) "$VENV/bin/python" "$HERE/sync_client.py" "$U" --strategy $st --limit $lim $AUTH \
      --expect "$EXP_LATEST" --budget "$BUDGET" --label "$LABEL default-filters" --out "$OUT" \
      || echo "{\"label\":\"$LABEL default-filters\",\"strategy\":\"$st\",\"limit\":$lim,\"status\":\"killed after $((BUDGET+120))s (single page did not return)\"}" >> "$OUT"
    # explicit filters that avoid medallion's per-id \$or pipeline
    timeout $((BUDGET + 120)) "$VENV/bin/python" "$HERE/sync_client.py" "$U" --strategy $st --limit $lim $AUTH \
      --param 'match[spec_version]=2.1' --param 'match[version]=all' \
      --expect "$EXP_ALL" --budget "$BUDGET" --label "$LABEL version=all" --out "$OUT" \
      || echo "{\"label\":\"$LABEL version=all\",\"strategy\":\"$st\",\"limit\":$lim,\"status\":\"killed after $((BUDGET+120))s\"}" >> "$OUT"
    docker restart mongo > /dev/null; sleep 3   # kill runaway aggregations between runs
  done
done
