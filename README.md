# SpectraBridge Intelligence

**Scientific Data Integration, Spectroscopy, Laboratory Interoperability & Analytical Intelligence**

Independent research workbench for structured, traceable and reproducible scientific data. Initial research release v0.1; not a certified laboratory system.

[Public Cloudflare workspace](https://spectrabridge-intelligence.pages.dev) · [Source register](docs/sources.md) · [Scientific report](docs/scientific-report.md) · [Architecture](docs/architecture.md) · [Format matrix](docs/formats.md) · [Data dictionary](docs/data-dictionary.md) · [User guide](docs/user-guide.md)

## Verified evidence
- Authentic, rights-checked **683 NIR spectra / 239,733 numerical points** from sensAIfood Grainit (CC BY 4.0), original checksum matched.
- 38 automated regression tests passing with 97% overall statement coverage (97% core parser; 92% local store), including property-based, concurrent idempotency, format, numerical and local API tests.
- 21 normalized organization-scoped PostgreSQL tables; local actual PostgreSQL-compatible PGlite isolation assertions passed. Provider-neutral PostgreSQL migration also passes local isolation assertions; hosted database still pending.
- 15 public research views; source provenance, sample filtering, selected original spectral rows, processing, PCA/clustering, model fold results, flags, exports and browser-local review.
- No synthetic points presented as authentic data.

## Local workflows
Python 3.12:
```bash
python -m venv .venv
# activate your virtual environment
pip install -r requirements.txt
python -m pytest -q
python -m uvicorn spectrabridge.api:app --host 127.0.0.1 --port 8000
# Open http://127.0.0.1:8000/docs for live OpenAPI
streamlit run streamlit_app.py
PYTHONPATH=. python scripts/grainit.py
PYTHONPATH=. python scripts/benchmark.py
```
Frontend:
```bash
cd frontend
npm ci
npm run check
npm run build
npm run dev
node ../scripts/test-postgres.mjs
```
Regenerating evidence updates frontend/public/evidence.json; rebuild the frontend to publish it. For the independent PostgreSQL migration and corpus round-trip see [PostgreSQL deployment guide](docs/postgres-deployment.md).

## Scope
The full brief is a multi-phase engineering programme, not complete. NIST has SRD copyright restrictions; no redistribution without permission. Additional real Raman/XRF/FTIR, compressed JCAMP variants and production scientific/ML validation remain open. The public frontend exclusively serves a static, rights-cleared snapshot and browser-local operations. Local FastAPI/Streamlit are **not** deployed on Cloudflare. No production multitenant auth integration or certification is represented. No paid service authorized by this release.
