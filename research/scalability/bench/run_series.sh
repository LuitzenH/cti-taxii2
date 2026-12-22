#!/usr/bin/env bash
# Run one medallion scenario with explicit filters (match[spec_version]=2.1, match[version]=all).
# Usage: run_series.sh DATA MODE LABEL EXPECT BUDGET "LIMITS" "STRATEGIES" [ENCODING]
set -u
VENV=${VENV:-/tmp/venv}; HERE=$(cd "$(dirname "$0")" && pwd); OUT=$HERE/results/medallion.jsonl
DATA=$1 MODE=$2 LABEL=$3 EXP=$4 BUDGET=$5 LIMITS=$6 STRATS=$7 ENC=${8:-identity}
export NO_PROXY=localhost,127.0.0.1 no_proxy=localhost,127.0.0.1
U=http://localhost:5000/bench/collections/365fed99-08fa-fdcd-a1b3-fb247eb41d01/objects/
pkill -f 'bin/medallion'; sleep 1
"$VENV/bin/python" "$HERE/load_medallion_mongo.py" "$DATA" --mode "$MODE"
(cd /tmp && nohup "$VENV/bin/medallion" --no-conf-dir -c "$HERE/medallion-bench.conf" --port 5000 --log-level ERROR > /tmp/medallion.log 2>&1 &)
sleep 3
for lim in $LIMITS; do for st in $STRATS; do
  "$VENV/bin/python" "$HERE/sync_client.py" "$U" --strategy $st --limit $lim --user bench --password bench-only-local \
    --param 'match[spec_version]=2.1' --param 'match[version]=all' --encoding $ENC \
    --expect "$EXP" --budget "$BUDGET" --label "$LABEL version=all" --out "$OUT"
done; done
