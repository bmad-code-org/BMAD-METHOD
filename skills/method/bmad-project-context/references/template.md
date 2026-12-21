# AGENTS.md shape

Target ~60–120 lines for root `AGENTS.md`: a lean routing table plus non-obvious rules. Sections appear in this order; omit any section with nothing that passes its rule — avoid empty sections. Admission rules: `references/best-practices.md`.

1. **Orientation** — two to four sentences: what this is, the stack, and where deeper docs or planning live.
2. **Policy** — what the org requires (branching, frozen paths, generated code, security).
3. **Where things are** — entry points, child `AGENTS.md` files, and **1-line trigger-gated pointers** to existing Tier 1 & Tier 2 repo-native standards (`CONTRIBUTING.md`, `CODING_STANDARDS.md`, `TESTING.md`, `REVIEW.md`, `ARCHITECTURE.md`, `DESIGN.md`, `GLOSSARY.md`, `SECURITY.md`, `docs/adr/` or `docs/decisions/`, `.github/PULL_REQUEST_TEMPLATE.md`, `.env.example`). Point rather than copy, and keep `CODEOWNERS` and Tier 3 files out per `references/best-practices.md`.
4. **Running and verifying** — the right commands and required tool versions, plus caveats that `Makefile`, `justfile`, `.pre-commit-config.yaml`, `package.json`, `pyproject.toml`, or CI config do not already state.
5. **Conventions that differ from defaults**
6. **Known pitfalls**

Write terse imperative lines under plain headings: no prose beyond Orientation, no introduction, no summary. A bare fact appears only as the justification clause of an instruction ("Exclude `vendor/` from searches, it is 60% of tracked files"). Pair prohibitions with the permitted alternative, and keep emphasis minimal.

## Worked example

````markdown
<!-- Verified 2026-08-08 against a1b2c3d. -->

# acme-billing

Payment processing for Acme storefronts. TypeScript/Node, pnpm, Postgres. Planning lives in `docs/planning/`, tickets in Linear (ACME board).

## Policy

- Never push to main; PRs only, one approval.
- Never modify `legacy/` — frozen, being replaced. New work goes in `src/`.
- Never hand-edit `src/generated/` — run `pnpm codegen`.

## Where things are

- Submitting commits, branches, or PRs: follow `CONTRIBUTING.md` and `.github/PULL_REQUEST_TEMPLATE.md`.
- Writing or verifying tests and local live-app checks: follow `TESTING.md`.
- Reviewing code before finalizing: check `REVIEW.md` and `CODING_STANDARDS.md`.
- Changing cross-service boundaries or schemas: read `ARCHITECTURE.md`, `GLOSSARY.md`, and existing ADRs in `docs/adr/`.
- Editing UI components or tokens: follow `DESIGN.md`.
- Touching auth, webhooks, or secrets: follow `SECURITY.md`.
- Configuring local environment variables: see `.env.example`.
- Webhook handling: `src/routes/webhooks.ts`; conventions in `docs/webhooks.md`.
- Billing service has its own guide: `services/billing/AGENTS.md`.

## Running and verifying

- Run `just verify` before opening a PR (runs lint, typecheck, and unit tests matching CI).
- Run single test files while iterating; the full suite takes ~11 minutes.
- Integration tests need `docker compose up -d` first, and fail confusingly without it.

## Conventions that differ from defaults

- Money is integer cents (`amountCents`), never floats — `src/lib/money.ts`.
- All DB access goes through repositories in `src/repos/`; call repositories instead of the DB client directly.

## Known pitfalls

- Stripe webhooks replay in staging every 6h — handlers must be idempotent.
- Use vitest matchers, not jest — agents repeatedly add jest syntax here.
````

Fill the verification provenance comment with the real date and commit SHA verified against so future refreshes can diff deletions and renames from that SHA. Edit `AGENTS.md` directly after showing the exact proposed diff and receiving explicit user approval.
