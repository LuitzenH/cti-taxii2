# TAXII 2.2 Proposal: Reliable pagination (`next` semantics)

Part of the bulk-transfer proposal set (`bulk-*.md`). Background, measurements and sources:
`research/scalability/REPORT.md` on this branch.

## In short

A server sends a large collection in pages. After each page the client has to say where it
left off. TAXII offers two ways: a bookmark from the server (`next`), or the time at which the
last object was added (`added_after`). The time is not precise enough. If 1,000 objects were
added at the same moment and a page holds 100, asking for "everything after that moment" skips
the other 900, and the client is not told.

**Proposal:** the server always gives a bookmark, also on the last page, so that a client can
come back later and continue. The server also never places a new object before a bookmark it
has already handed out.

## Problem

Section 3.5 lets clients page with `added_after` = `X-TAXII-Date-Added-Last` when `next` is
absent. `added_after` is strictly-after, so when a page ends inside a group of objects that
share one `date_added`, the rest of that group is skipped and the client still receives
`"more": false`. Measured on synthetic data: 90 % of 10,000 objects missed on medallion
(1,000 objects per timestamp, `limit=100`), 80 % of 100,000 on a prototype (5,000 per
timestamp, `limit=1000`). In both tests the client ignored the `next` value that the server
did provide; section 3.5 allows that, and it is the only route when a server omits `next`.
The official taxii2-client follows `next` and is not affected.

Two related gaps remain even when `next` is used:

- **Objects that become visible late.** A server that stamps `date_added` when a request arrives, but makes the
  object visible later, can insert an object before the position a client has already
  passed. A cursor on (`date_added`, `id`) skips it silently. In a simulation with four
  overlapping writers 29–33 % of 20,000 objects were missed; when the server waited for
  writes in progress, none. The percentage depends on the chosen load, the mechanism does not.
- **The last page.** With `more: false` there is no `next`, so a client that continues later
  falls back to `added_after`.

`next` itself has no defined lifetime or behaviour under
concurrent changes, so clients cannot rely on it either.

## Goals

1. Paging never skips objects, also when objects are added at the same time.
2. A client can resume paging after an interruption, or after the last page, within a
   known time.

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
>
> A TAXII Server **MUST NOT** make an object visible at a position in the sort order of
> section 3.3 that lies before a position for which it has already issued a **next** value.

### 3.5 – replace the second paragraph

> If more objects are available, either because the client requested that they be limited
> via the limit parameter or the server limited them, then the response **MUST** have a value
> of true in the **more** property. The response **MUST** also have a **next** property.
> If no more objects are available, the response **SHOULD** have a **next** property that
> the client can use later to request objects added since. Clients use **more**, not the
> presence of **next**, to decide whether to continue immediately.

### 5.3.1 Manifest Resource and 5.8.1 Versions Resource

Add the optional **next** property (same definition as in 3.7; upstream issue 110). It is
proposed here and not as errata, because OASIS errata cannot add features (see Backward
compatibility).

## Backward compatibility

Clients already treat `next` as opaque. A client that continues for as long as `next` is
present, instead of checking `more`, would loop on the last page; this needs a check against
existing clients. Servers that use offset
or session-based `next` keep working if the session outlives `next_ttl`. Servers that never
return `next` must start doing so.

OASIS errata may only contain Non-Material Changes, which do not add or remove a feature. A
new optional property is arguably a feature. If the TC, after asking TC Administration,
sees the missing `next` on manifest and versions as an error correction, that part can move
to the 2.1 errata.

## Open questions

1. Is the visibility rule (MUST NOT insert before an issued cursor) feasible for all servers?
2. Is 410 (Gone) or 400 the better signal for an expired `next`?
