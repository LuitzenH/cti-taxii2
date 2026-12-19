# Phase 4 – STIX 2.2 draft items that touch TAXII

Source: `oasis-tcs/cti-stix2` branch `v2.2-draft`, `spec/drafts/v2.2/stix-v2.2.md` at
2b2766d (2026-12-11), plus its commit log since b236f16 (2026-07-16, "Copied current
spec document into a draft 2.2 directory"). TAXII text: `2.1_errata1` @5fc5ed9.

## 1. What changes in STIX 2.2 so far **[read]**

| Change | Where | Commit(s) |
|---|---|---|
| New SDOs **Event**, **Impact**, **Task**; **Incident** expanded (incident extension moved into core), new data types Entity Count, Score, State Change | §4.4, 4.7, 4.8, 4.19, §2.4, 2.16, 2.17 | c7f9791, d42f0cf, f6face7 |
| `report.published` optional | §4.18 | 8ceca15 |
| UUID reference RFC 4122 → **RFC 9562**; other UUID versions explicitly permitted for SDOs/SROs ("Producers using another UUID version need to be mindful…") | §2.10 | 301bf44, d178e34, 18ac706 |
| SCO UUIDv4 fallback relaxed MUST → SHOULD; `email-addr.value` optional | §2.10, §6.5 | b22ef31, bb44140, acb8926 |
| File `entropy`, Directory `parent_directory_ref`, PE `imports` | §6.3, §6.7 | 04c388f, ef9045a, 97be089 |
| Indicator validity/revocation guidance | §4.9 | 7169570, ca3bdcc |
| Log-event (from OCA `x-oca-event`) moved to a separate branch/MR | – | 6e175d7 |
| Examples use `"spec_version": "2.2"` | throughout | – |

## 2. Where TAXII 2.1 does not fit STIX 2.2

| # | Issue | Basis |
|---|---|---|
| S1 | **Type filter guarantee is tied to STIX 2.1.** TAXII 3.4.1: "Requests for types defined in [STIX Version 2.1] MUST NOT result in an error"; other types "MAY be fulfilled". A TAXII 2.1 server may reject `match[type]=event,impact,task`. | [read] TAXII 3.4.1 |
| S2 | **Envelope `objects` list is closed**: "MUST be a STIX Object (e.g., SDO, SCO, SRO, Language Content object, or a Marking Definition object)" – already omits Extension Definition (STIX 2.1 §7.3). Fine for new SDOs, but the wording should reference the STIX object categories generically. | [read] TAXII 3.7; STIX §7.3 |
| S3 | **Mixed spec versions in one collection.** Default `spec_version` behaviour is "only the latest specification version that it can provide for each object". Once a collection contains 2.2 objects, a 2.1-only client that does not send `match[spec_version]=2.1` receives 2.2 objects. The client cannot say this in `Accept`: the envelope is `application/taxii+json`, the STIX version is only visible per object in the manifest `media_type`. | [read] TAXII 3.4.1, 5.3.1; [derived] consequence |
| S4 | **Collection `media_types`** must list `application/stix+json;version=2.2`; nothing says what a server does with a 2.2 object POSTed to a collection that only lists 2.1 (415? 422? accept?). | [read] TAXII 5.2.1; [derived] gap |
| S5 | **Versioning and filters on new semantics.** Incident/Task/Impact carry state (`state_changes`, statuses, scores). Consumers will want server-side filters on these (e.g. open tasks, incident determination). TAXII has only `id/type/version/spec_version` (#105, #115). | [read] STIX §4.7–4.19; TAXII 3.4.1 |
| S6 | **Revocation and validity**: the 2.2 indicator guidance relies on new versions with `revoked`/`valid_until`. Delta sync must deliver every new version promptly; with `version=last` default, a consumer that missed intermediate versions is fine, but a consumer that relies on *deletions* (TAXII DELETE) gets no signal (no tombstones). | [read] STIX §4.9; TAXII 5.7; [derived] |
| S7 | **Object size grows.** Incident with embedded `state_changes`/`*_refs` lists, Malware Analysis, Artifact `payload_bin` (base64) and Grouping/Report with large `object_refs` can make single objects large. TAXII only bounds *requests* (`max_content_length`); pages are bounded by count, not bytes. IMX already bounds pages by bytes. | [read] TAXII 4.2.1; IMX code; [derived] |
| S8 | **UUID versions.** RFC 9562 allows UUIDv7 (time-ordered). This does not help TAXII ordering because `date_added` is server-side, but implementers may be tempted to use object ids as cursors; TAXII should keep cursor semantics independent of id format. | [read] STIX §2.10; [derived] |
| S9 | **Draft inconsistency (STIX side):** §3.2 still says `spec_version` "MUST be 2.1 for STIX Objects defined according to this specification" while examples use `2.2`. Not a TAXII issue, but TAXII 2.2 needs the final value to define `match[spec_version]` examples and media types. | [read] STIX §3.2 line 1469 vs. examples |
| S10 | **Normative references.** TAXII 2.1 references STIX 2.1 throughout (1.6.10, 3.4.1, 3.7, 8.2.1). The STIX 2.2 draft's related-work entry for "TAXII Version 2.2" still links to the 2.1 document. | [read] TAXII; STIX line 51 |

## 3. What TAXII 2.2 needs for STIX 2.2 **[derived]**

1. Reference "STIX 2.1 or later" (or 2.2) in 1.6.10, 3.4.1 (`type` guarantee), 3.7, 8.2.1.
2. Define default `spec_version` behaviour for mixed collections in a way that does not
   surprise 2.1 clients: e.g. a server-advertised default per API root, or
   `Accept: application/taxii+json;version=2.2` implying "2.2 content allowed", while
   `version=2.1` implies `match[spec_version]=2.0,2.1` unless stated.
3. Specify POST behaviour for objects whose `spec_version` is not in the collection's
   `media_types` (reject with 422 + status failure is the least surprising).
4. Generalise the envelope `objects` wording to "any STIX Object as defined by the
   STIX version(s) the collection supports" (covers Extension Definition and future types).
5. Allow pages to be bounded by size, and let servers advertise both limits (see option
   "negotiable page size" in `04-options.md`).
6. Provide a deletion/tombstone signal for delta sync (see option "change feed").
7. Provide an extension point for additional `match[...]` fields so 2.2 properties can
   be filtered without a new TAXII version (see `04-options.md`).
