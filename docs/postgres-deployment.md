# Independent PostgreSQL deployment

Neon PostgreSQL 17 is the deployed database, replacing the planned Supabase service. A dedicated project `spectrabridge-intelligence` runs in Frankfurt, with a production and validation branch, on the verified Neon Free plan. No other project was modified. Do not apply this migration to an unrelated database.

## Reproducible corpus and migrations
```bash
cd frontend && npm ci && cd ..
node scripts/test-postgres.mjs
PYTHONPATH=. python scripts/grainit.py  # rights-checked source; verify published checksum
python scripts/prepare-postgres-corpus.py
node scripts/import-postgres-corpus.mjs
python scripts/prepare-neon-seed.py
cd cloud-api && npm ci && npm test && npm run build
```
Apply the versioned SQL migration to a new dedicated branch; validate before applying to production. After creating the research schema, import `01-setup.json` statements, `02-samples-*.sql`, then `03-spectra-*.sql`, using bounded transactions, and compare the numerical fingerprints in `expected.json` to the hosted database. Never import an unqualified source. The local corpus is ignored by Git; the original licensed data can be reproduced from the source register.

Deploy the bundled `cloud-api/dist/index.mjs` as a Neon Function (Node.js 24) with a server-only `RESEARCH_DATABASE_URL` using the dedicated SELECT-only research login. Do not use the injected owner connection or commit a URL with credentials. The frontend points to the deployed invocation URL in `frontend/src/api.ts`. Static Cloudflare Pages production deployment excludes `evidence.json` (it remains a local-development fixture) and includes the versioned CSP in `frontend/public/_headers`. Use the OpenAPI contract to verify all routes before publishing.

## Security boundary
The migration defines a NOLOGIN, NOBYPASSRLS `spectrabridge_api` role and a provider-neutral private identity mapping, plus a separate NOLOGIN research reader role. The online public reader is a distinct SELECT-only Neon login scoped to research. Live checks verified that it lacks private schema usage, private-table SELECT, write permissions and RLS bypass. The private API role requires a trusted server to verify token claims and set transaction-local identity; never expose this role or direct SQL access to the browser. The hosted private identity flow is not connected. Public imports/reviews remain local.

See [hosted validation](neon-validation.md) for verified measurements and remaining limitations.
