# Logbook

## 2026-12-19
- Branch `research/taxii-scalability` created from `upstream/2.1_errata1` (5fc5ed9), not
  from `upstream/2.2` (7a0b34d): `2.2` lacks the two newest errata merges (#130, #132) and
  has no own changes yet, so `2.1_errata1` is the most current text.
- Decision: research files in English (they live in a public fork and may be reused for
  the TC); discussion with Luitzen in Dutch.
- Phase 1 done: spec read (sections 1.6, 3, 4.2–4.3, 5, 6, 8), all 134 issues/PRs listed
  via GitHub API (browser, anonymous), relevant ones read with comments; cti list thread
  "TAXII Pagination Example Text" (Sept 2019) read via lists-archive.oasis-open.org.
- Medallion 3.0.0 read: memory backend keeps the full remaining result list per `next`
  in RAM with 30 s session timeout; MongoDB backend implements `next` as skip/limit
  (offset paging) and runs a full `$count` + latest-version `$group` on every page.

## Open questions
- Q1 (for Luitzen): is a pull-based bulk export (FHIR-style) acceptable as an optional
  2.2 feature, or should 2.2 stay strictly within the existing endpoints?
- Q2: are there TC mails after 2019 on pagination/bulk that are not indexed by search?
  (lists-archive pages are behind Cloudflare in the browser; WebFetch works.)

## 2026-12-19 (later)
- Benchmarks run (see `03-benchmark.md`). medallion taken from GitHub master 39e76bf
  (newer than PyPI 3.0.0), MongoDB 7 in Docker, `max_page_size` 1000.
- medallion findings: default filters unusable beyond ~1k objects; Mongo `next` = skip/limit;
  at 1M every paged request > 30 s session timeout -> HTTP 500.
- Prototype (`prototype/proto_server.py`) built to isolate protocol effects; bug found and
  fixed in its own `added_after` query (ORDER BY seq caused a full scan); 1M runs redone.
- No `tc`/netem in the container: WAN effects are modelled (`bench/summarize.py`).
- Phase 2c, 3, 4 written; drafts in `drafts/` (issue text + spec sketch, English).
- Report: `REPORT.md`.

## Decisions
- D1: report and drafts in English; chat in Dutch.
- D2: route = errata now (A), 2.2 optional features with capability discovery (B), push and
  query language later (C). Rationale in `REPORT.md` §3.

## Open questions (for Luitzen / TC)
- Q1: is a pull-based bulk export (FHIR-style) acceptable as an optional 2.2 feature?
- Q2: tie-safe `next`: MUST in 2.2 or SHOULD + note?
- Q3: one umbrella issue vs. separate errata issues first? (draft is written as umbrella
  issue with sections A/B/C, easy to split)
- Q4: share findings with medallion maintainers (oasis-open/cti-taxii-server)?
- Q5: run the benchmark between two hosts / on OpenTAXII or IMX for measured WAN numbers.

## How to continue
1. `python3 -m venv /tmp/venv && /tmp/venv/bin/pip install 'setuptools<81' pymongo requests zstandard brotli starlette uvicorn`
   and `pip install` medallion from github.com/oasis-open/cti-taxii-server (master).
2. Data: `bench/gen_synthetic.py 1000000 /tmp/data/1m.ndjson` (~5 min; smaller sizes:
   generate separately, do not `head` the 1M file – identities come first).
3. medallion: `docker run -d --name mongo -p 27017:27017 mongo:7`, then
   `bench/run_series.sh DATA MODE LABEL EXPECT BUDGET "LIMITS" "STRATEGIES"`.
4. Prototype: `prototype/proto_server.py load DATA DB`, then `bench/run_proto.sh DB LABEL EXPECT`.
5. Tables: `bench/summarize.py bench/results/medallion.jsonl bench/results/proto.jsonl`.
6. Set `NO_PROXY=localhost,127.0.0.1` in environments with an HTTP proxy.

## 2026-12-19 – discussion set-up in the fork
- Luitzen wants to discuss the direction with colleagues before submitting to the TC.
- Issues enabled on the fork. Fork `2.1_errata1` fast-forwarded to upstream 5fc5ed9.
- Umbrella issue #13; errata issues #1–#3; 2.2 issues #4–#10 (B1–B7).
- Draft PR #11: `proposal/errata-bulk-clarifications` → `2.1_errata1` (redline 1.6.6, 3.5, 5.3.1, 5.8.1).
- Draft PR #12: this branch → `2.1_errata1` (research + `spec/drafts/v2.2/proposals/bulk-0*.md`).
- Upstream issues are named in plain text only (no `oasis-tcs/cti-taxii2#N` or URLs), so no
  cross-references appear on the TC repo until Luitzen submits.

## 2026-12-22 – second review and fan-out
- Second review of all texts; corrections applied in `bulk-01` to `bulk-07`, `REPORT.md`, `03`, `04`,
  `05`. Main changes: visibility rule and cursor on the last page (`bulk-01`), decoded size limit
  (`bulk-03`), `expired` vs `deleted` (`bulk-04`), signed URLs and cursor lifetime (`bulk-05`), no
  STIX default based on Accept (`bulk-07`), `next` on manifest moved from errata to 2.2.
- Luitzen: the proposal must also scale to many consumers of one feed, and what about
  Channels? Added `06-fan-out.md`, `bulk-08` (shared feed) and `bulk-09` (notification channel).
- Decision D3 (to confirm with colleagues): if `bulk-08` is adopted, `bulk-04` and `bulk-05` become
  alternatives and `bulk-06` is dropped.
- Q1–Q3 above are answered or replaced by the open questions in `REPORT.md`.

## 2026-12-22 – readability
- Added an "In short" section in plain language to every proposal, the report and all fork issues.
- Decision D4 (Luitzen): one Collection per user group is fine for the shared feed.
