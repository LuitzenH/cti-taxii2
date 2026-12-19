# TAXII 2.2 Proposal: HTTP versions and compression

Part of the bulk-transfer proposal set (`bulk-*.md`).

## Problem

TAXII says nothing about HTTP content coding or HTTP versions (#46). STIX JSON compresses
well: on 1M synthetic objects (641 MB) gzip gives 6.0×, zstd 6.4× (level 3) to 7.4×
(level 10), brotli 6.5×. With large pages this halves transfer time on a WAN in our model
(67 s to 27 s for 1M objects at `limit=10000`). Only some servers enable it, so it is not
covered by interop tests.

## Goals

1. Compression is expected and interoperable.
2. No doubt that HTTP/2 and HTTP/3 may be used.

## Proposed changes – 1.6.6 Transport

Clarifying text (also proposed as 2.1 errata):

> TAXII uses HTTP semantics as defined in [RFC9110] and does not depend on a particular
> HTTP version; HTTP/1.1, HTTP/2 and HTTP/3 can be used. HTTP content coding (section 8.4 of
> [RFC9110]), for example gzip, can be applied to requests and responses.

Normative addition for 2.2:

> TAXII Servers **SHOULD** support the gzip content coding for responses and **MAY** support
> other registered content codings such as zstd [RFC8878] and br [RFC7932]. TAXII Clients
> **SHOULD** include an Accept-Encoding header. The **max_content_length** of an API Root
> applies to the request body as transmitted, after content coding.

Add RFC 9110, RFC 8878 and RFC 7932 to the normative references.

## Backward compatibility

Plain HTTP content negotiation: clients that do not send Accept-Encoding get identity.

## Open questions

1. Should servers be required (MUST) to accept gzip-coded POST bodies?
