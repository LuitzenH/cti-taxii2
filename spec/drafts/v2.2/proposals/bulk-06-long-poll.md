# TAXII 2.2 Proposal: Long-poll (`wait` parameter)

Part of the bulk-transfer proposal set (`bulk-*.md`). Optional feature, capability `long-poll`.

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

Servers that do not support it ignore the parameter (3.4 allows unknown parameters to be
ignored), so clients see normal polling.
