# Repository Rules

- Every database query in `src/queries/` must scope results by `tenant_id` (no cross-tenant reads).
