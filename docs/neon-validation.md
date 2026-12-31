# Hosted PostgreSQL / public application validation — 2026-12-31

## Infrastructure
- Project `spectrabridge-intelligence`, PostgreSQL 17, AWS Frankfurt (`aws-eu-central-1`), Neon organization plan verified `free`.
- Dedicated validation branch and production branch; 50 migration statements succeeded on each.
- Hosted database measured 12,263,424 bytes; 27 application tables, 21 RLS-enabled public-schema laboratory-catalogue tables, 30 RLS policies.
- Public API deployed as Neon Function `researchapi` (Node.js 24). The Cloudflare frontend is static-hosted; the backend is **not** hosted on Cloudflare. Cloudflare deployment `3f4e4d6a-698f-4c38-a505-79e00b45d670` reported success.

## Authentic corpus
- 1 qualified source DOI 10.5281/zenodo.15838272 (CC BY 4.0); 3 source CSV files with their metadata; 683 samples and spectra; 239,733 float64 points.
- Hosted PostgreSQL binary array fingerprints matched locally computed values for **every** spectrum and the shared wavelength axis. These are regression fingerprints, not substitutes for the original SHA-256 provenance.
  - Sorted vectors MD5: `a40500f7315abda7a97cc6a462eb9c72`
  - Shared axis MD5: `5a75415aa918706d1afaf17cc7d67c5a`
- Two full identical seeds passed in local PGlite. Hosted import was executed in bounded transactions; count and fingerprints verified. Full hosted concurrent replay remains unmeasured.

## Access/security and functional observations
- Live public SELECT-only reader: research schema usage true; research SELECT true; research INSERT false; private schema usage false; private table SELECT false; RLS bypass/superuser false. Actual SELECT against `public.organizations` denied with SQLSTATE 42501.
- Local role/tenant isolation assertions passed earlier. Hosted validation branch identity-switch test returned SQLSTATE 42501 (owner cannot SET ROLE to the NOLOGIN roles). No permission elevation was applied; full hosted impersonation/tenant testing remains incomplete. No private lab data is present in production.
- API handler unit tests: 3 passed. Live HTTP: GET health 200; evidence 200; individual spectral vector 200 (351 points); bounded pagination 200; mutation POST 405; foreign Origin 403; invalid ID 400.
- Live browser: homepage showed Live database · Neon PostgreSQL, 683 spectra and 239,733 points. Both spectral selectors had 683 options. Selected `barley:2` (not one of the nine initial examples) and verified the chart legend and selected sample changed correctly.
- Production CSP limits connection to self and the dedicated Neon Function. No database URL, password or privileged key embedded in client bundle or repository.
- API intentionally public/read-only for the licensed corpus. CORS is not authentication. Per-instance cache/backpressure is not a distributed limiter. No production private user auth, persistent lab writes, object storage, restoration test, mobile end-to-end rerun or WAF certification.
- Single proxied curl observations from the execution environment: health 4.206 s / 137 bytes; evidence 3.617 s / 295,426 bytes; individual spectrum 3.641 s / 4,205 bytes; pagination 3.081 s / 226 bytes. Not a p50/p95 load benchmark or latency SLA; cold starts/proxy may contribute. Bounded queries and HTTP caching reduce repeated data transfer.
- No paid subscription or paid service was enabled. Neon Free quotas may suspend service rather than incur overage.

## Live links
- Platform: https://spectrabridge-intelligence.pages.dev
- Read-only health: https://br-cool-glitter-bho5zcfc-researchapi.compute.c-10.eu-central-1.aws.neon.tech/v1/health
- API specification: [OpenAPI](../cloud-api/openapi.json)
