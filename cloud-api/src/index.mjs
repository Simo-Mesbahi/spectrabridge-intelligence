import { neon } from '@neondatabase/serverless';
import { createHandler } from './handler.mjs';
const url=process.env.RESEARCH_DATABASE_URL;
if(!url)throw new Error('RESEARCH_DATABASE_URL missing');
const sql=neon(url);
export default {fetch:createHandler((query,params)=>sql.query(query,params,{fetchOptions:{signal:AbortSignal.timeout(15000)}}))};
