---
template: ux-epic
status: final
---
# Offline Field Sync Experience

## sync-banner

- When HTTP 409 occurs, `SyncBanner` shall display `Keep Mine` and `Accept Server` actions beside timestamps (`E02-REQ-03`).
- When HTTP 401 pauses uploads, `SyncBanner` shall link to re-authentication without clearing queued items (`E02-REQ-02`).
