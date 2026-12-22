# TAXII 2.2 Proposal: Long-poll (`wait` parameter)

Part of the bulk-transfer proposal set (`bulk-*.md`). Optional feature, capability `long-poll`.

## In short

Clients that want fresh data ask "anything new?" again and again, and mostly get "no".

**Proposal:** the client may ask the server to wait with its answer until there is something
new, for example for up to 30 seconds. This was moved to "later", because it does not help when
a feed has many consumers.

## Problem

Polling is the only way to receive new data (section 6, Channels, is reserved). Frequent
polls return empty responses (and raise the empty-response header questions of #117/#128);
infrequent polls add latency.

## Goals

1. Low latency without empty polls, using plain HTTP.

## Non-Goals

1. Content push or pub/sub (left for a later version).

## Proposed changes – 3.4, new URL parameter

| URL Query Parameter | Description |
|---|---|
| **wait** | A single integer, seconds. If the response would contain no objects (or no changes), the server **MAY** hold the request for up to this many seconds and respond as soon as new content is available. Servers that support it list `long-poll` in the API Root **capabilities** and **MAY** cap the value. |

Applies to Get Objects (5.4), Get Object Manifests (5.3) and Get Collection Changes.

## Backward compatibility

TAXII 2.1 only allows servers to ignore unknown `match` fields; it says nothing about other
unknown parameters. Clients therefore **MUST NOT** send `wait` unless the server lists
`long-poll`.

## Status

Suggested for later. Each waiting consumer holds a connection and then sends its own query,
so this does not help a feed with many consumers. `bulk-09` covers low latency better if the
shared feed is adopted.
