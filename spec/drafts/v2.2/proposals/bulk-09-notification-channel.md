# TAXII 2.2 Proposal: Notification channel

Part of the bulk-transfer proposal set (`bulk-*.md`). Optional feature, capability
`channel`. First, limited use of section 6 (Channels), which has been reserved since 2.0.

## In short

With the shared feed (`bulk-08`) a client still has to check regularly whether there is a new
block. A channel turns this around: the client keeps a connection open and the server reports
"block 43 is ready". The client then downloads the block in the normal way.

The message contains no threat information. If a message is lost, the client finds the
block at its next check, so nothing is missing. It is like a notification on your phone: it tells
you there is something new, but the content is in the app.

## Problem

Polling forces a choice between delay and empty requests, and with many consumers those
requests add up. Section 1.6.5 describes Channels as publish-subscribe, but section 6 was
never written: delivery guarantees, ordering, retention, authorization per subscriber and
the choice of broker all have to be settled at once if a channel carries the content.

## Proposal in short

Split the two jobs. The **shared feed** (`bulk-08`) carries the content and scales through
caches. The **channel** only says "segment 1234 is available". A lost message then costs
some delay and never data, so no delivery guarantee is needed.

A channel alone does not solve scale: if each notified consumer then sends its own
Get Objects query, all queries arrive at the same moment. That is why this proposal depends
on `bulk-08`.

## Proposed changes: section 6

`GET {api-root}/collections/{id}/channel/` with `Accept: text/event-stream` opens a stream of
Server-Sent Events. Each event has the segment number as `id` and a JSON object as `data`:

| Property Name | Type | Description |
|---|---|---|
| **collection** (required) | string | Collection id. |
| **seq** (required) | integer | Newest sealed segment. |
| **url** (required) | string | URL of that segment. |

- The channel **MUST NOT** carry STIX content.
- The server **SHOULD** send an event for each sealed segment and **MAY** skip events; a
  later event covers the earlier ones.
- After connecting, and after any gap in **seq**, the client **MUST** read the feed head.
- Clients **SHOULD** wait a short random time before fetching, to spread the load.
- Clients **MUST** keep working by polling the feed head when no channel is available.

## Other transports

The message is small and independent of the transport, so the same JSON can be carried by
MQTT, Kafka, AMQP or WebSub (W3C). Bindings belong in a separate document, for communities
that already run a broker. A relay can re-publish events for its own consumers, which
spreads open connections over several servers.

## Non-Goals

1. Clients publishing to a channel (1.6.5 mentions it); publishing stays with Add Objects.
2. Content push, delivery receipts, replay from the channel.

## Backward compatibility

Section 6 is reserved; no existing behaviour changes. Replaces `bulk-06` (long-poll) if both
the feed and the channel are adopted.

## Open questions

1. Is a notification-only channel what the TC wants to call "Channel", or should that name
   stay free for content-carrying pub/sub?
2. Is SSE the right baseline, or WebSub for server-to-server use?
