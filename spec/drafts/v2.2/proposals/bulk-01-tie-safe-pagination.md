# TAXII 2.2 Proposal: Tie-safe pagination (`next` semantics)

Part of the bulk-transfer proposal set (`bulk-*.md`). Background, measurements and sources:
`research/scalability/REPORT.md` on this branch.

## Problem

Section 3.5 lets clients page with `added_after` = `X-TAXII-Date-Added-Last` when `next` is
absent. `added_after` is strictly-after, so when a page ends inside a group of objects that
share one `date_added`, the rest of that group is skipped and the client still receives
`"more": false`. Measured on synthetic data: 90 % of 10,000 objects missed on medallion
(1,000 objects per timestamp, `limit=100`), 80 % of 100,000 on a prototype (5,000 per
timestamp, `limit=1000`). `next` itself has no defined lifetime or behaviour under
concurrent changes, so clients cannot rely on it either.

## Goals

1. Paging never skips objects that were in the Collection when paging started.
2. A client can resume paging after an interruption within a known time.

## Non-Goals

1. Prescribing how servers encode `next` (it stays opaque).
2. Snapshot isolation for the whole paging sequence.

## Proposed changes

### 3.4, row `next` – replace the description

> A single string value that indicates the next record or set of records in the dataset
> that the client is requesting. A client would get this value from the **next** property of
> a previous response and use it along with the original query/filter parameters to
> paginate through additional records. This value is opaque to clients.
>
> A response to a request that includes a **next** value **MUST** contain the records that
> follow the last record of the response that provided it, in the sort order of section 3.3,
> and **MUST NOT** repeat records of earlier pages unless they were added again. Records
> added to the Collection after the first request of a paging sequence **MAY** be returned.
>
> A **next** value **MUST** remain valid for at least the number of seconds given in the
> **next_ttl** property of the API Root (section 4.2.1). If a server receives an expired or
> unknown **next** value, it **MUST** return an HTTP 400 (Bad Request) or HTTP 410 (Gone).

### 3.5 – replace the second paragraph

> If more objects are available, either because the client requested that they be limited
> via the limit parameter or the server limited them, then the response **MUST** have a value
> of true in the **more** property. The response **MUST** also have a **next** property,
> unless no object in the response shares its **date_added** value with an object that is
> not in the response.

### 5.3.1 Manifest Resource and 5.8.1 Versions Resource

Add the optional **next** property (same definition as in 3.7). This is also proposed as a
2.1 errata item (upstream #110).

## Backward compatibility

Clients already treat `next` as opaque; nothing changes for them. Servers that use offset
or session-based `next` keep working if the session outlives `next_ttl`. Servers that never
return `next` must start doing so when `date_added` values are not unique.

## Open questions

1. MUST (as above) or SHOULD plus the 2.1 errata note?
2. Is 410 (Gone) or 400 the better signal for an expired `next`?
