import { readFile } from 'node:fs/promises';
import { PGlite } from '../frontend/node_modules/@electric-sql/pglite/dist/index.js';
const db = new PGlite();
try {
  await db.exec(await readFile(new URL('../postgres/migrations/001_scientific.sql', import.meta.url), 'utf8'));
  await db.exec(await readFile(new URL('../postgres/tests/isolation.sql', import.meta.url), 'utf8'));
  console.log('PASS provider-neutral PostgreSQL migration and tenant, role, missing-identity, public-read isolation assertions (local PGlite)');
} finally { await db.close(); }
