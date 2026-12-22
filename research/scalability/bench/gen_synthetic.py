#!/usr/bin/env python3
"""Generate a synthetic STIX 2.1 dataset as NDJSON (one object per line).

All content is fictitious: names are generated, domains use example.com/.net/.org,
IPv4 addresses come from RFC 5737 documentation ranges, IPv6 from RFC 3849,
hashes are random hex. No real threat intelligence is used.

Type mix (roughly what a large indicator feed looks like):
  indicator 60 %, relationship 25 %, malware 4 %, attack-pattern 3 %,
  threat-actor 2 %, identity 1 %, sighting 5 %

Usage: gen_synthetic.py COUNT OUTFILE [--seed N] [--versions-pct P]
  --versions-pct: share of SDOs that get an extra (newer) version line.
"""
import argparse
import json
import random
import uuid
from datetime import datetime, timedelta, timezone

WORDS = ("amber basalt cinder delta ember fjord garnet harbor iris jade kestrel lumen "
         "marble nimbus onyx pylon quartz raven slate tundra umber vellum willow xenon "
         "yarrow zephyr").split()
TLP_GREEN = "marking-definition--34098fce-860f-48ae-8e50-ebd3cc5e41da"  # TLP 2.0 GREEN (spec constant)
KILL_CHAIN = ["reconnaissance", "delivery", "exploitation", "installation", "command-and-control"]


def ts(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%S.") + f"{dt.microsecond // 1000:03d}Z"


class Gen:
    def __init__(self, seed):
        self.r = random.Random(seed)
        self.t0 = datetime(2026, 1, 1, tzinfo=timezone.utc)
        self.identities, self.malware, self.actors, self.aps, self.indicators = [], [], [], [], []

    def uid(self, t):
        return f"{t}--{uuid.UUID(int=self.r.getrandbits(128), version=4)}"

    def name(self, n=2):
        return " ".join(self.r.choice(WORDS).capitalize() for _ in range(n))

    def when(self):
        return self.t0 + timedelta(seconds=self.r.randint(0, 300 * 86400), milliseconds=self.r.randint(0, 999))

    def base(self, t, created=None):
        c = created or self.when()
        o = {"type": t, "spec_version": "2.1", "id": self.uid(t), "created": ts(c), "modified": ts(c)}
        if self.identities:
            o["created_by_ref"] = self.r.choice(self.identities)
        o["object_marking_refs"] = [TLP_GREEN]
        return o, c

    def identity(self):
        o, _ = self.base("identity")
        o.pop("created_by_ref", None)
        o.update(name=f"{self.name()} Labs (synthetic)", identity_class="organization",
                 sectors=[self.r.choice(["technology", "energy", "finance", "healthcare"])])
        self.identities.append(o["id"])
        return o

    def observable_pattern(self):
        k = self.r.random()
        if k < 0.35:
            return f"[ipv4-addr:value = '192.0.2.{self.r.randint(1, 254)}']" if self.r.random() < .5 else \
                   f"[ipv4-addr:value = '198.51.100.{self.r.randint(1, 254)}']"
        if k < 0.65:
            return f"[domain-name:value = '{self.r.choice(WORDS)}-{self.r.randint(1, 99999)}.example.com']"
        if k < 0.85:
            return f"[file:hashes.'SHA-256' = '{self.r.getrandbits(256):064x}']"
        if k < 0.95:
            return f"[url:value = 'https://{self.r.choice(WORDS)}.example.net/{self.r.getrandbits(40):010x}/payload']"
        return f"[ipv6-addr:value = '2001:db8::{self.r.getrandbits(16):x}']"

    def indicator(self):
        o, c = self.base("indicator")
        o.update(name=f"Synthetic indicator {self.r.getrandbits(32):08x}",
                 description="Generated for TAXII benchmarking; not real intelligence.",
                 indicator_types=[self.r.choice(["malicious-activity", "anomalous-activity", "attribution"])],
                 pattern=self.observable_pattern(), pattern_type="stix",
                 valid_from=ts(c), confidence=self.r.choice([15, 50, 85]),
                 labels=[self.r.choice(WORDS) for _ in range(self.r.randint(0, 3))],
                 kill_chain_phases=[{"kill_chain_name": "lockheed-martin-cyber-kill-chain",
                                     "phase_name": self.r.choice(KILL_CHAIN)}])
        self.indicators.append(o["id"])
        return o

    def malware_(self):
        o, _ = self.base("malware")
        o.update(name=f"{self.name()} (synthetic family)", is_family=True,
                 malware_types=[self.r.choice(["trojan", "ransomware", "backdoor", "dropper"])],
                 description="Fictitious malware family for benchmarking.")
        self.malware.append(o["id"])
        return o

    def actor(self):
        o, _ = self.base("threat-actor")
        o.update(name=f"TA-{self.r.randint(100, 999)} {self.name()} (synthetic)",
                 threat_actor_types=["crime-syndicate"], sophistication="intermediate")
        self.actors.append(o["id"])
        return o

    def attack_pattern(self):
        o, _ = self.base("attack-pattern")
        o.update(name=f"Technique {self.name(3)}", description="Synthetic technique.",
                 external_references=[{"source_name": "example-framework",
                                       "external_id": f"EX{self.r.randint(1000, 9999)}",
                                       "url": "https://framework.example.org/techniques"}])
        self.aps.append(o["id"])
        return o

    def relationship(self):
        o, _ = self.base("relationship")
        src = self.r.choice(self.indicators)
        tgt = self.r.choice(self.malware + self.actors + self.aps)
        o.update(relationship_type="indicates", source_ref=src, target_ref=tgt)
        return o

    def sighting(self):
        o, c = self.base("sighting")
        o.update(sighting_of_ref=self.r.choice(self.indicators), count=self.r.randint(1, 50),
                 first_seen=ts(c), last_seen=ts(c + timedelta(hours=self.r.randint(0, 48))),
                 where_sighted_refs=[self.r.choice(self.identities)])
        return o

    def new_version(self, obj):
        v = dict(obj)
        m = datetime.strptime(obj["modified"], "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=timezone.utc)
        v["modified"] = ts(m + timedelta(days=self.r.randint(1, 30)))
        if "confidence" in v:
            v["confidence"] = min(100, v["confidence"] + 10)
        return v


def generate(count, seed=1, versions_pct=0.0):
    g = Gen(seed)
    out = []
    for _ in range(max(10, count // 100)):
        out.append(g.identity())
    for f in (g.malware_, g.actor, g.attack_pattern, g.indicator):
        for _ in range(5):
            out.append(f())
    weights = [("indicator", .60), ("relationship", .25), ("malware", .04), ("attack-pattern", .03),
               ("threat-actor", .02), ("sighting", .05), ("identity", .01)]
    fns = {"indicator": g.indicator, "relationship": g.relationship, "malware": g.malware_,
           "attack-pattern": g.attack_pattern, "threat-actor": g.actor, "sighting": g.sighting,
           "identity": g.identity}
    names, w = zip(*weights)
    while len(out) < count:
        t = g.r.choices(names, w)[0]
        o = fns[t]()
        out.append(o)
        if versions_pct and t != "relationship" and g.r.random() < versions_pct and len(out) < count:
            out.append(g.new_version(o))
    return out[:count]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("count", type=int)
    ap.add_argument("outfile")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--versions-pct", type=float, default=0.05)
    a = ap.parse_args()
    with open(a.outfile, "w") as f:
        for o in generate(a.count, a.seed, a.versions_pct):
            f.write(json.dumps(o, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
