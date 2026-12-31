# Independent PostgreSQL deployment
## Current state
Neon PostgreSQL is the preferred replacement for Supabase: the original PostgreSQL schema, scientific relationships, RLS and transaction semantics are retained. A new, dedicated free-plan project is required. No hosted Neon project, connection, storage or production authentication is currently provisioned; Cloudflare Pages still serves the verified snapshot. The existing Supabase migration remains historical reference only. Do not apply any migration to an unrelated database.

## Validated local workflow
```bash
cd frontend && npm ci && cd ..
node scripts/test-postgres.mjs
PYTHONPATH=. python scripts/grainit.py # rights-checked source; verify published checksum
python scripts/prepare-postgres-corpus.py
node scripts/import-postgres-corpus.mjs
```
Measured locally (PGlite PostgreSQL engine): schema and isolation checks passed; all 683 spectra and 239,733 float64 values exactly round-tripped; the second identical seed added zero duplicate spectra. Corpus SHA-256 in this execution: `146c5954635695874d3c87b1ed5bdf39dbe1895039f7eb935adb8060123b3ac9`. The analytical report includes environment-specific timing and may differ on reproduction.

## Security boundary
The migration defines a NOLOGIN, NOBYPASSRLS `spectrabridge_api` role, a provider-neutral private identity mapping, and a separate NOLOGIN `spectrabridge_public_reader` role with SELECT only in the dedicated public research schema. The public role cannot read private laboratory tables. The API role requires a trusted server to verify token claims and set the transaction-local user identity from the mapping, not from the request body. Never expose this role, direct SQL access, owner credentials, or the session context setter to a browser. No production authentication is implied by the local RLS tests. No cloud storage is provisioned.

## Hosted deployment gates
1. Connect a dedicated Neon account and verify actual free plan and hard usage limits; never start a paid subscription or alter an existing database.
2. Create a new project and database, apply the migration as its owner, provision only necessary server-side runtime roles.
3. Load the qualified corpus in a transaction; repeat seed idempotently, verify exact sample counts and all numerical values against the checksum-verified local corpus.
4. Connect the public Cloudflare frontend through a bounded read-only API, server-side credentials only; adopt a separately reviewed authentication integration for private labs.
5. Test hosted RLS, tenant isolation, negative authorization, API, browser, free quotas, performance and restoration before representing production readiness.
