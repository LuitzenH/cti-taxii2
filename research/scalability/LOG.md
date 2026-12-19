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
