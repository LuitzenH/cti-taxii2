#!/usr/bin/env python3
"""Many consumers of one feed. Measures load on the origin, completeness and delay.

Modes
  poll-direct   TAXII 2.1 today: every consumer polls /objects/ with its own added_after
  poll-cache    same, through the shared cache; all consumers use the same limit
  poll-mixed    same, through the shared cache; consumers use different limits
  feed-cache    consumer polls the feed head, fetches new segments, both through the cache
  channel       consumer listens to the channel (direct) and fetches segments through the cache
  init-poll     N new consumers load the whole collection by paging (direct)
  init-feed     N new consumers load the whole collection from segments (cache)
Usage: fanout.py MODE N [--seconds 30] [--interval 5] [--out FILE]
"""
import argparse
import asyncio
import json
import random
import statistics
import time

import aiohttp

ap = argparse.ArgumentParser()
ap.add_argument("mode")
ap.add_argument("n", type=int)
ap.add_argument("--seconds", type=float, default=30)
ap.add_argument("--interval", type=float, default=5)
ap.add_argument("--out")
a = ap.parse_args()
O, C = "http://127.0.0.1:5200", "http://127.0.0.1:5201"
H = {"Authorization": "Bearer demo", "Accept-Encoding": "gzip"}
delay, errors, gaps, got_bytes, count = [], [], 0, 0, 0


async def get(s, url, parse=True):
    global got_bytes
    async with s.get(url, headers=H) as r:
        b = await r.read()
        got_bytes += len(b)
        if r.status != 200:
            errors.append(r.status)
            return None
    return json.loads(b) if parse else b


async def poll(s, base, st, end, rnd):
    # every consumer starts from its own cursor, somewhere in the past interval
    after = st["last_ts"] - rnd.randrange(int(a.interval * 1e6))
    limit = rnd.randrange(500, 1001) if a.mode == "poll-mixed" else 1000
    await asyncio.sleep(rnd.random() * a.interval)
    while time.time() < end:
        t = time.time()
        while True:
            e = await get(s, f"{base}/objects/?added_after={after}&limit={limit}")
            if not e:
                break
            after = e["last"]
            if not e["more"]:
                break
        await asyncio.sleep(max(0, min(end, t + a.interval) - time.time()))


async def feed(s, st, end, rnd):
    global gaps
    seq = st["last_seq"]
    await asyncio.sleep(rnd.random() * a.interval)
    while time.time() < end:
        t = time.time()
        h = await get(s, C + "/feed/")
        if h:
            for n in range(seq + 1, h["last_seq"] + 1):
                x = await get(s, f"{C}/feed/segments/{n}/")
                gaps += not x or x["seq"] != seq + 1
                seq = n
        await asyncio.sleep(max(0, min(end, t + a.interval) - time.time()))


async def channel(s, st, end, rnd):
    global gaps
    seq = None
    async with s.get(O + "/channel/", timeout=aiohttp.ClientTimeout(total=None)) as r:
        while time.time() < end:
            try:
                line = await asyncio.wait_for(r.content.readline(), end - time.time())
            except (asyncio.TimeoutError, ValueError):
                break
            if line.startswith(b"data:"):
                m = json.loads(line[5:])
                await asyncio.sleep(rnd.random() * 0.2)  # spread the consumers a little
                x = await get(s, f"{C}/feed/segments/{m['seq']}/")
                gaps += not x or (seq is not None and m["seq"] != seq + 1)
                seq = m["seq"]
                delay.append(time.time() - m["t"])


async def init(s, st, end, rnd):
    global count
    if a.mode == "init-poll":
        after = 0
        while after < st["last_ts"]:
            e = await get(s, f"{O}/objects/?added_after={after}&limit=1000")
            after = e["last"]
            count += 1
    else:
        for n in range(st["last_seq"] + 1):
            await get(s, f"{C}/feed/segments/{n}/", parse=False)
            count += 1


async def main():
    async with aiohttp.ClientSession(connector=aiohttp.TCPConnector(limit=0), auto_decompress=True) as s:
        async def stats():
            async with s.get(O + "/stats/") as r:
                return await r.json()
        s0 = await stats()
        t = time.time()
        steady = not a.mode.startswith("init")
        total = a.seconds + (a.interval if steady else 0)
        f = {"poll-direct": lambda r: poll(s, O, s0, t + total, r), "poll-cache": lambda r: poll(s, C, s0, t + total, r),
             "poll-mixed": lambda r: poll(s, C, s0, t + total, r),
             "feed-cache": lambda r: feed(s, s0, t + total, r), "channel": lambda r: channel(s, s0, t + total, r)}
        fn = f.get(a.mode, lambda r: init(s, s0, None, r))
        jobs = asyncio.gather(*(fn(random.Random(i)) for i in range(a.n)), return_exceptions=True)
        if steady:  # skip the first interval: all consumers still share the same start cursor
            await asyncio.sleep(a.interval)
            s0, t = await stats(), time.time()
            globals()["got_bytes"] = 0
            delay.clear()
        res = await jobs
        el = time.time() - t
        s1 = await stats()
    d = lambda k: {x: s1[k].get(x, 0) - s0[k].get(x, 0) for x in s1[k] if s1[k].get(x, 0) != s0[k].get(x, 0)}
    out = {"mode": a.mode, "consumers": a.n, "elapsed_s": round(el, 1), "origin_requests": d("requests"),
           "origin_bytes": sum(d("bytes").values()), "origin_cpu_s": round(s1["cpu"] - s0["cpu"], 2),
           "client_decoded_bytes": got_bytes, "http_errors": len(errors), "gaps": gaps,
           "exceptions": [repr(x) for x in res if isinstance(x, Exception)][:3],
           "delay_ms_median": round(1000 * statistics.median(delay)) if delay else None,
           "delay_ms_p99": round(1000 * sorted(delay)[int(len(delay) * .99)]) if delay else None}
    print(json.dumps(out))
    if a.out:
        open(a.out, "a").write(json.dumps(out) + "\n")

asyncio.run(main())
