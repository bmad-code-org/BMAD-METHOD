# Orders Platform Architecture

## Context

The orders platform accepts customer orders from the storefront, authenticates each request, posts the charge to the ledger, and tells the customer the outcome. The orders service calls the ledger to post every charge; the ledger never calls back into orders. The gateway also forwards a copy of every inbound request to the audit-log service for compliance retention.

## Components

| Component | Owner | Responsibility |
| --- | --- | --- |
| gateway | platform | Terminates TLS, routes requests |
| auth | identity | Verifies session tokens |
| orders | commerce | Validates and records orders |
| ledger | finance | Posts charges and refunds |
| notifier | comms | Sends order confirmations |
| audit-log | compliance | Retains a copy of every inbound request for seven years |

## Dependency Graph

```mermaid
flowchart LR
  gateway-->auth
  gateway-->orders
  ledger-->orders
  orders-->payments
  ledger-->notifier
```

## Login Sequence

```mermaid
sequenceDiagram
  participant gateway
  participant auth
  gateway->>auth: verify token
  auth->>auth: check revocation list
  auth-->>gateway: token valid
```
