# TAXII scalability research (work in progress)

Personal research workspace of Luitzen Homma (OASIS CTI TC member) on the fork
`LuitzenH/cti-taxii2`, branch `research/taxii-scalability`. Not a TC document and not
an upstream proposal. Nothing here has been submitted to oasis-tcs.

Goal: a well-founded proposal to make TAXII scale for bulk STIX transfer and be ready
for STIX 2.2.

## Layout

| File | Content |
|---|---|
| `LOG.md` | Logbook: decisions, open questions, where to continue |
| `sources.md` | All sources with links and what was taken from them |
| `01-current-state.md` | Phase 1: what TAXII 2.1 says, history of proposals, why bulk is slow |
| `02-implementations.md` | Phase 2a: what implementations do in practice |
| `03-benchmark.md` | Phase 2b: benchmark setup and results |
| `04-options.md` | Phase 3: options compared |
| `05-stix-2.2.md` | Phase 4: STIX 2.2 draft items that touch TAXII |
| `06-fan-out.md` | Many consumers of one feed: measurements and design |
| `REPORT.md` | Final report and recommended route |
| `drafts/` | English draft texts for the TC (issue, spec change sketch) |
| `bench/` | Synthetic data generator, benchmark harness, raw results |
| `prototype/` | Small reference server used to measure options |

Data used in benchmarks is synthetic (generated, `example.com`, RFC 5737/3849
addresses); no real intelligence.

Start with `REPORT.md`; `LOG.md` says how to rerun everything.
