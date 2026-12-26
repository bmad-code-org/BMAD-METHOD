# Inventory Service Architecture

## Context

Warehouse scanners post stock movements to the intake API. Intake validates each movement and writes it to the stock store. The reservation service reads the stock store to hold units for open carts, and the reorder job reads the stock store nightly to raise purchase orders.

## Components

| Component | Owner | Responsibility |
| --- | --- | --- |
| scanner | warehouse | Posts stock movements |
| intake | inventory | Validates movements |
| stock-store | inventory | Holds current stock levels |
| reservations | commerce | Holds units for open carts |
| reorder-job | procurement | Raises purchase orders nightly |

## Dependency Graph

```mermaid
flowchart LR
  scanner-->intake-->stock-store
  reservations-->stock-store
  reorder-job-->stock-store
```

## Reservation Sequence

```mermaid
sequenceDiagram
  participant reservations
  participant stock-store
  reservations->>stock-store: read level
  stock-store-->>reservations: level
  reservations->>reservations: hold units
```
