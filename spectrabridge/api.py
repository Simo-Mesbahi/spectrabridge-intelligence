"""Local-only API. Do not expose this single-user service to the public internet."""
from fastapi import FastAPI, HTTPException, Request, Query
from pydantic import BaseModel, Field
from .core import parse,ImportRejected,MAX_BYTES
from .processing import describe,process,similarity
from .store import Store
import os,base64,binascii
app=FastAPI(title="SpectraBridge Scientific API",version="0.1.0",description="Local trusted-user integration; no remote multi-tenant access.")
class Input(BaseModel):
    filename:str=Field(max_length=255)
    base64_data:str=Field(max_length=(MAX_BYTES//3+1)*4)
    metadata:dict=Field(default_factory=dict)
    provenance:dict=Field(default_factory=dict)
    def bytes(self):
        try:return base64.b64decode(self.base64_data,validate=True)
        except binascii.Error:raise HTTPException(422,"Malformed base64")
class ProcessInput(Input):
    method:str
    parameters:dict=Field(default_factory=dict)
@app.middleware("http")
async def bound_body(request:Request,call_next):
    if request.method=="POST":
        from starlette.responses import JSONResponse
        try:length=int(request.headers.get("content-length","-1"))
        except ValueError:return JSONResponse({"detail":"Invalid content length"},400)
        if length<0 or length>MAX_BYTES*4//3+65536:return JSONResponse({"detail":"Invalid or oversized body"},413)
    return await call_next(request)
@app.get("/health")
def health():return {"status":"ok","mode":"local-only"}
@app.post("/v1/inspect")
def inspect(p:Input):
    try:s=parse(p.bytes(),p.filename,p.metadata);return {"spectrum":s.manifest(True),"analysis":describe(s)}
    except ImportRejected as e:raise HTTPException(422,str(e))
@app.post("/v1/import")
def ingest(p:Input):return Store(os.environ.get("SPECTRA_DATA","./local-data")).ingest(p.bytes(),p.filename,p.metadata,p.provenance)
@app.post("/v1/process")
def processing(p:ProcessInput):
    try:s=parse(p.bytes(),p.filename,p.metadata);q=process(s,p.method,**p.parameters);return {"spectrum":q.manifest(True),"analysis":describe(q)}
    except (ValueError,TypeError,KeyError) as e:raise HTTPException(422,str(e))
@app.get("/v1/catalog")
def catalog(limit:int=Query(100,ge=1,le=500),offset:int=Query(0,ge=0)):return Store(os.environ.get("SPECTRA_DATA","./local-data")).catalog(limit,offset)
