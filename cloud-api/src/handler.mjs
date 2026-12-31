import { createHash } from 'node:crypto';
const DOI = '10.5281/zenodo.15838272';
const ORIGIN = 'https://spectrabridge-intelligence.pages.dev';
const MAX_CACHE = 72;
const ID = /^(barley|corn|wheat):[1-9][0-9]{0,3}$/;
const EVIDENCE = `
with src as (select provenance,axis from research.sources where doi=$1),
a as (select evidence from research.analytics where doi=$1)
select jsonb_build_object(
 'source',src.provenance,'axis',to_jsonb(src.axis),
 'files',(select coalesce(jsonb_agg(metadata order by filename),'[]'::jsonb) from (select filename,metadata from research.source_files where doi=$1 order by filename limit 100) f),
 'samples',(select coalesce(jsonb_agg(metadata order by id),'[]'::jsonb) from (select id,metadata from research.samples where doi=$1 order by id limit 1000) m),
 'spectra',(select coalesce(jsonb_agg(s.metadata||jsonb_build_object('y',sp.reflectance) order by wanted.ord),'[]'::jsonb)
   from jsonb_array_elements_text(a.evidence->'example_ids') with ordinality wanted(id,ord)
   join research.samples s on s.doi=$1 and s.id=wanted.id
   join research.spectra sp on sp.doi=s.doi and sp.sample_id=s.id)
 ) || (a.evidence-'example_ids') as payload from src cross join a`;
const HEALTH = `select jsonb_build_object('status','ok','database','PostgreSQL','provider','Neon',
 'dataset', $1::text, 'samples',(select count(*) from research.samples where doi=$1),
 'spectra',(select count(*) from research.spectra where doi=$1),
 'points',(select coalesce(sum(points),0) from research.spectra where doi=$1)) as payload`;
const SPECTRUM = `select s.metadata||jsonb_build_object('y',sp.reflectance) as payload
 from research.samples s join research.spectra sp on sp.doi=s.doi and sp.sample_id=s.id where s.doi=$1 and s.id=$2`;
const SAMPLES = `select id,cereal,country,year,metadata->>'protein' as protein,metadata->>'moisture' as moisture
 from research.samples where doi=$1 and id>$2 and ($3::text='' or cereal=$3) order by id limit $4`;

export function createHandler(query,{origin=ORIGIN,now=()=>Date.now()}={}) {
 const cache=new Map(), active=new Map();
 let minute=0,misses=0;
 function json(request,data,status=200,maxAge=0,etag) {
  const headers=new Headers({'Content-Type':'application/json; charset=utf-8','X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer','X-SpectraBridge-Source':'neon-postgresql','Vary':'Origin','Cache-Control':maxAge?'public, max-age='+maxAge:'no-store'});
  if(request.headers.get('Origin')===origin)headers.set('Access-Control-Allow-Origin',origin);
  if(etag)headers.set('ETag',etag);
  if(status===429)headers.set('Retry-After','60');
  if(status===405)headers.set('Allow','GET, OPTIONS');
  return new Response(status===304?null:JSON.stringify(data),{status,headers});
 }
 return async request=>{
  const u=new URL(request.url);
  if(request.headers.has('Origin')&&request.headers.get('Origin')!==origin)return json(request,{error:'Origin not allowed'},403);
  if(request.method==='OPTIONS'){
   return new Response(null,{status:204,headers:{'Access-Control-Allow-Origin':origin,'Access-Control-Allow-Methods':'GET, OPTIONS','Access-Control-Max-Age':'600','Vary':'Origin'}});
  }
  if(request.method!=='GET')return json(request,{error:'Read-only API'},405);
  let ttl=900, key=u.pathname, sql,params,transform=rows=>rows[0]?.payload;
  const keys=[...u.searchParams.keys()];
  if(u.pathname==='/v1/health'&&keys.length===0){sql=HEALTH;params=[DOI];ttl=60}
  else if(u.pathname==='/v1/evidence'&&keys.length===0){
   sql=EVIDENCE;params=[DOI];ttl=3600;
   transform=rows=>{const p=rows[0]?.payload;if(!p||p.samples?.length!==p.metrics?.spectra||p.spectra?.length!==9)throw Error('Corpus incomplete');return p};
  } else if(u.pathname==='/v1/spectrum'&&keys.length===1&&keys[0]==='id'&&ID.test(u.searchParams.get('id')||'')){
   const id=u.searchParams.get('id');key+='?id='+id;sql=SPECTRUM;params=[DOI,id];ttl=3600;
  } else if(u.pathname==='/v1/samples'&&keys.every(k=>['after','cereal','limit'].includes(k))&&new Set(keys).size===keys.length){
   const after=u.searchParams.get('after')||'',cereal=u.searchParams.get('cereal')||'',limitText=u.searchParams.get('limit')||'25';
   if((after&&!ID.test(after))||!['','Barley','Corn','Wheat'].includes(cereal)||!/^\d{1,3}$/.test(limitText)||Number(limitText)<1||Number(limitText)>100)return json(request,{error:'Invalid pagination'},400);
   const limit=Number(limitText);key+='?after='+after+'&cereal='+cereal+'&limit='+limit;sql=SAMPLES;params=[DOI,after,cereal,limit+1];
   transform=rows=>({items:rows.slice(0,limit),next:rows.length>limit?rows[limit-1].id:null});ttl=900;
  } else if(['/v1/evidence','/v1/health','/v1/spectrum','/v1/samples'].includes(u.pathname))return json(request,{error:'Invalid query'},400);
  else return json(request,{error:'Not found'},404);
  try{
   let hit=cache.get(key);
   if(!hit||hit.until<=now()){
    let promise=active.get(key);
    if(!promise){
     // Per-instance backpressure only; not a cross-instance security rate limit.
     const m=Math.floor(now()/60000);if(m!==minute){minute=m;misses=0}
     if(misses>=60)return json(request,{error:'Temporarily rate limited'},429);
     misses++;
     promise=(async()=>{const rows=await query(sql,params);const payload=transform(rows);
      if(payload===undefined)return null;
      const etag='"'+createHash('sha256').update(JSON.stringify(payload)).digest('hex')+'"';
      const entry={payload,etag,until:now()+ttl*1000};
      if(cache.size>=MAX_CACHE)cache.delete(cache.keys().next().value);
      cache.set(key,entry);return entry;
     })();
     active.set(key,promise);
    }
    try{hit=await promise}finally{active.delete(key)}
   }
   if(!hit)return json(request,{error:'Spectrum not found'},404);
   const remaining=Math.max(1,Math.floor((hit.until-now())/1000));
   if(request.headers.get('If-None-Match')===hit.etag)return json(request,null,304,remaining,hit.etag);
   return json(request,hit.payload,200,remaining,hit.etag);
  }catch{console.error(JSON.stringify({event:'research_read_failed',route:u.pathname}));return json(request,{error:'Scientific database temporarily unavailable'},503)}
 }
}
