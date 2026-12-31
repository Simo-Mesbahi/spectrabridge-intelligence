/// <reference types="vite/client" />
// Public API URL only; database credentials stay in Neon Functions.
export const API_BASE = "https://br-cool-glitter-bho5zcfc-researchapi.compute.c-10.eu-central-1.aws.neon.tech/";
export const LOCAL_MODE = import.meta.env.DEV;
export async function researchFetch(path:string){
  const response=await fetch(new URL(path,API_BASE),{signal:AbortSignal.timeout(20000),headers:{Accept:'application/json'}});
  if(!response.ok)throw Error('Scientific database unavailable ('+response.status+')');
  return response.json();
}
export async function loadEvidence(){
  if(!LOCAL_MODE)return researchFetch('v1/evidence');
  const response=await fetch('/evidence.json');
  if(!response.ok)throw Error('Local evidence unavailable');
  return response.json();
}
