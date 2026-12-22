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
- cti-taxii-server (medallion) GitHub master 39e76bf (2023-06-06): mongodb_backend.py
  (`_process_params`, `_update_record`), filters/mongodb_filter.py (`process_filter`),
  backends/base.py (session_timeout 30 s)
- OpenTAXII 1506bb7: opentaxii/persistence/sqldb/api.py (`get_next_param`), taxii2/validation.py
- IMX-TAXII-Server 261382e: taxii4j2-servlet-ce .../store/DbNexts.java, .../method/impl/ObjectsBase.java
- OpenCTI 1324bc5: modules/dataSharing/taxiiCollection-domain.ts (max 500, cursor),
  http/httpTaxii.js (Date-Added from updated_at), http/httpPlatform.js (compression),
  modules/ingestion/ingestion-taxii-utils.ts (client state)
- taxii2-client 54dabad: taxii2client/v21/__init__.py (`as_pages`)

## Vendor documentation
- Recorded Future collections: https://docs.recordedfuture.com/reference/stix-taxii-collections
- EclecticIQ TAXII 2.1 extension (known issue on version=first/last): https://docs.eclecticiq.com/extensions/current/generic/taxii21
- Pulsedive pagination: https://docs.pulsedive.com/taxii/pagination.md
- Microsoft Sentinel TAXII connector: https://learn.microsoft.com/azure/sentinel/connect-threat-intelligence-taxii

## STIX 2.2
- oasis-tcs/cti-stix2 v2.2-draft @2b2766d, spec/drafts/v2.2/stix-v2.2.md and commit log since b236f16

## Other standards (background, see 04-options.md for links)
- OData 4.01, JSON:API cursor pagination profile, FHIR Bulk Data Access v3.0.0,
  CSAF 2.0 distribution, ActivityPub, RFC 10008 (HTTP QUERY), RFC 8878 (zstd),
  RFC 7932 (brotli), RFC 7464 (JSON text sequences), RFC 9110 (HTTP semantics)

## Added 2026-12-22
- OASIS Defined Terms (Material / Non-Material Change):
  https://www.oasis-open.org/policies-guidelines/oasis-defined-terms-2018-05-22/
- OASIS TC Process, Approved Errata: https://www.oasis-open.org/policies-guidelines/tc-process-2017-05-26/
  (check whether a newer version applies)
- RFC 9111 section 3.5 (shared caches and Authorization): https://www.rfc-editor.org/rfc/rfc9111.html
- MITRE ATT&CK STIX data (compression check): https://github.com/mitre-attack/attack-stix-data
- Background, not re-read in detail: RFC 5005 (archived feeds), W3C WebSub https://www.w3.org/TR/websub/ ,
  static Certificate Transparency logs https://letsencrypt.org/2024/03/14/introducing-sunlight
