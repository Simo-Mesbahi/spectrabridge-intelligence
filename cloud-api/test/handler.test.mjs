import test from 'node:test';
import assert from 'node:assert/strict';
import {createHandler} from '../src/handler.mjs';
const base='https://test.invalid';
const origin='https://spectrabridge-intelligence.pages.dev';
test('GET health uses database and caches, rejects mutations and foreign origin',async()=>{
 let calls=0;
 const handler=createHandler(async()=>{calls++;return [{payload:{status:'ok',spectra:683}}]});
 const first=await handler(new Request(base+'/v1/health',{headers:{origin}}));
 assert.equal(first.status,200);assert.equal((await first.json()).spectra,683);
 assert.equal(first.headers.get('Access-Control-Allow-Origin'),origin);
 const again=await handler(new Request(base+'/v1/health',{headers:{'If-None-Match':first.headers.get('etag')}}));
 assert.equal(again.status,304);assert.equal(calls,1);
 assert.equal((await handler(new Request(base+'/v1/health',{method:'POST'}))).status,405);
 assert.equal((await handler(new Request(base+'/v1/health',{headers:{origin:'https://other.invalid'}}))).status,403);
 assert.equal(calls,1);
});
test('bounded parameterized routes and fail closed',async()=>{
 let args=[];
 const handler=createHandler(async(q,p)=>{args=p;return [{payload:{id:'wheat:410',y:[1,2]}}]});
 assert.equal((await handler(new Request(base+'/v1/spectrum?id=wheat:410'))).status,200);
 assert.equal(args[1],'wheat:410');
 assert.equal((await handler(new Request(base+'/v1/spectrum?id=%27%20OR%201=1'))).status,400);
 assert.equal((await handler(new Request(base+'/v1/samples?limit=999'))).status,400);
 assert.equal((await handler(new Request(base+'/v1/spectrum?id=wheat:1&id=wheat:2'))).status,400);
 const failing=createHandler(async()=>{throw new Error('sensitive database error')});
 const r=await failing(new Request(base+'/v1/health'));assert.equal(r.status,503);assert.ok(!(await r.text()).includes('sensitive'));
});
test('cursor pagination returns bounded page',async()=>{
 const handler=createHandler(async(q,p)=>{assert.equal(p[3],3);return [{id:'wheat:1'},{id:'wheat:2'},{id:'wheat:3'}]});
 const r=await handler(new Request(base+'/v1/samples?cereal=Wheat&limit=2'));
 assert.deepEqual(await r.json(),{items:[{id:'wheat:1'},{id:'wheat:2'}],next:'wheat:2'});
});
