# Epic Input: Offline Field Inspection Sync (E02)

Product context: Civil & utility inspectors capture structural checklists, meter readings, and photos inside underground vaults where cellular signal drops out completely. They currently lose unsaved drafts when tokens expire or uploads timeout midway.

## What needs to happen
- When the inspector saves an inspection offline, store checklist answers and compressed photo blobs durably on-device in an encrypted local outbox queue with client-generated UUID and server row version.
- As soon as connectivity returns, sync queued inspections in FIFO order without blocking UI navigation.
- Upload idempotency: retrying an already-committed inspection UUID must return the committed server record without creating duplicates.

## Edge cases & failure scenarios we hit in the field
1. **Network drops mid-upload:** If the TCP request times out or connectivity drops before ACK, pause that item cleanly and schedule exponential backoff retry (up to 3 automatic attempts before surfacing "Retry Sync" to the user) — never discard local photos or form state.
2. **Auth session expires offline (HTTP 401):** If the API rejects the batch with 401/expired token, halt background uploads immediately, preserve the local queue untouched, and prompt the inspector to re-authenticate; resume the queue automatically after fresh login.
3. **Concurrent edit conflict (HTTP 409):** If a dispatcher updated the same inspection asset on the server while the inspector was offline, flag the inspection as `conflict_pending`, preserve both server and local versions, and let the inspector pick "Keep Mine" or "Accept Server" rather than silently overwriting.
4. **Disk quota warning:** If local queued blobs exceed 80% of allocated app cache, block adding new raw photos until at least one synced batch frees space and warn the inspector cleanly.

## Target measure
- **OKR-1 Post-reconnect sync latency:** Passable p95 <= 5000ms, Good <= 2000ms, Excellent <= 800ms for text payloads after connectivity restores, measured by `sync_completed_ms` telemetry event emitting payload bytes, retry count, and final outcome (`success | conflict | auth_paused | failed`).

## Out of scope
- Real-time collaborative multi-cursor editing on the same active inspection form.
