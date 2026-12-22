# TAXII 2.2 Proposal: Alignment with STIX 2.2

Part of the bulk-transfer proposal set (`bulk-*.md`). Based on `oasis-tcs/cti-stix2`
branch `v2.2-draft` @2b2766d.

## In short

TAXII transports STIX, and STIX 2.2 adds new object types such as Event, Impact and Task. TAXII
2.1 only guarantees the types of STIX 2.1.

**Proposal:** update the references so that the new types are covered, and describe what a
client should do when a collection contains both versions.

## Problem

- 3.4.1 guarantees `match[type]` only for types "defined in [STIX Version 2.1]"; STIX 2.2
  adds Event, Impact and Task (and expands Incident).
- 3.7 lists allowed envelope objects (SDO, SCO, SRO, Language Content, Marking Definition)
  and already misses Extension Definition.
- When a Collection holds 2.1 and 2.2 objects, the default `spec_version` behaviour ("the
  latest specification version that it can provide") sends 2.2 objects to 2.1 clients that
  do not filter.
- 5.5 does not say what happens when an object's spec version is not in the Collection's
  `media_types`.

## Proposed changes

- 1.6.10, 3.4.1 (`type`), 3.7, 8.2.1: reference STIX 2.2 in addition to 2.1; "Requests for
  types defined in [STIX Version 2.1] or [STIX Version 2.2] **MUST NOT** result in an error
  due to an invalid type."
- 3.7 `objects`: "Objects in this list **MUST** be STIX Objects as defined by a STIX version
  listed in the Collection's **media_types**."
- 3.4.1 `spec_version`: no change to the default. Add a note that clients which cannot
  process every STIX version in the Collection's **media_types** should send
  `match[spec_version]`. Returning fewer objects based on the TAXII version in the Accept
  header would conflict with the existing **MUST** ("return only the latest specification
  version that it can provide for each object") and would hide objects without telling the
  client.
- 5.5: an object whose spec version is not in the Collection's **media_types** **MUST** be
  reported as a failure in the status resource.

## Open questions

1. Is a note enough, or should 2.2 clients be required to send `match[spec_version]`?
