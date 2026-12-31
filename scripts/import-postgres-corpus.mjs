// Locally verify all original numerical arrays in a real PostgreSQL-compatible engine.
// For a hosted database, use a server-side Postgres driver with the same parameters.
import { readFile } from 'node:fs/promises';
import { PGlite } from '../frontend/node_modules/@electric-sql/pglite/dist/index.js';
const db = new PGlite();
const corpus = JSON.parse(await readFile(new URL('../local-data/grainit/postgres-corpus.json', import.meta.url),'utf8'));
const {source,axis,files,samples,spectra,analytics} = corpus;
const d=source.doi;
const q=(sql,params)=>db.query(sql,params);
const j=JSON.stringify;
try {
 await db.exec(await readFile(new URL('../postgres/migrations/001_scientific.sql',import.meta.url),'utf8'));
 // Complete, transactional, idempotent seed. No public user has insert rights.
 for(let replay=0;replay<2;replay++){
  await db.exec('BEGIN');
  try {
   await q('insert into research.sources values($1,$2,$3,$4::jsonb,$5::float8[]) on conflict do nothing',[d,source.license,source.archive_sha256,j(source),axis]);
   for(const f of files) await q('insert into research.source_files values($1,$2,$3,$4::jsonb) on conflict do nothing',[d,f.sha256,f.filename,j(f)]);
   for(const s of samples) await q('insert into research.samples values($1,$2,$3,$4,$5,$6,$7,$8::jsonb) on conflict do nothing',[d,s.id,s.source_sha256,s.normalized_sha256,s.cereal,s.country,s.year,j(s)]);
   for(const s of spectra) await q('insert into research.spectra values($1,$2,$3,$4::float8[]) on conflict do nothing',[d,s.id,s.y.length,s.y]);
   await q('insert into research.analytics values($1,$2::jsonb) on conflict do nothing',[d,j(analytics)]);
   await db.exec('COMMIT');
  } catch(e){await db.exec('ROLLBACK');throw e;}
 }
 const counts=(await q('select count(*)::int spectra, sum(points)::int points from research.spectra where doi=$1',[d])).rows[0];
 if(counts.spectra!==spectra.length||counts.points!==spectra.reduce((total,s)=>total+s.y.length,0))throw Error('Unexpected counts');
 const result=(await q('select sample_id,reflectance from research.spectra where doi=$1',[d])).rows;
 const expected=new Map(spectra.map(s=>[s.id,s.y]));
 for(const row of result){const y=expected.get(row.sample_id);if(!y||row.reflectance.length!==y.length||row.reflectance.some((v,i)=>v!==y[i]))throw Error('Numerical mismatch: '+row.sample_id)}
 console.log('PASS two replays, exact SQL round-trip of every numerical value:',counts);
} finally {await db.close()}
