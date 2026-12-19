# Sources

## Specifications
- TAXII 2.1 OS + errata draft: `spec/taxii-v2.1.md` on oasis-tcs/cti-taxii2 branch
  `2.1_errata1` @5fc5ed9 — https://github.com/oasis-tcs/cti-taxii2/blob/2.1_errata1/spec/taxii-v2.1.md
- TAXII 2.1 OS (HTML): https://docs.oasis-open.org/cti/taxii/v2.1/taxii-v2.1.html
- TAXII 2.1 Interop: https://docs.oasis-open.org/cti/taxii-2.1-interop/v1.0/taxii-2.1-interop-v1.0.html

## cti-taxii2 issues / PRs (read 2026-12-19)
- #2, #3 Channels — https://github.com/oasis-tcs/cti-taxii2/issues/3
- #15 graph traversal; #105, #111, #112, #115 filtering
- #21, #23, #50 pagination history — https://github.com/oasis-tcs/cti-taxii2/issues/23 , /50
- #27 added_before — https://github.com/oasis-tcs/cti-taxii2/issues/27
- #45 BLOB store; #46 HTTP2 — https://github.com/oasis-tcs/cti-taxii2/issues/46
- #52 microsecond date_added
- #110 manifest/versions `next` — https://github.com/oasis-tcs/cti-taxii2/issues/110
- #117, #128, PR #129 Date-Added headers on empty responses
- #120, PR #122 aggregate collections (proposal file `spec/drafts/v2.2/proposals/aggregate_collection.md`)
- #124 HTTP QUERY (RFC 10008)

## Mailing list
- cti list, Sept 2019, thread "TAXII Pagination Example Text" (Jordan, Iklody, Thomson,
  Keirstead, Brown, Mates):
  https://lists-archive.oasis-open.org/archive/lists/cti/months/201909/threads/taxii-pagination-example-text
  (msgs 1, 4, 8, 12, 37 read)

## Implementations
- medallion 3.0.0 (PyPI wheel, read source): backends/memory_backend.py, backends/mongodb_backend.py,
  filters/mongodb_filter.py, views/objects.py
