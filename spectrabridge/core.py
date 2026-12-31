"""Fail-closed parsers with explicit supported scientific array conventions."""
from __future__ import annotations
import csv, hashlib, io, json, re, zipfile
from dataclasses import dataclass, asdict
from pathlib import Path
import numpy as np
import pint
from . import __version__

MAX_BYTES = 16 * 1024 * 1024
MAX_POINTS = 250_000
UNITS = {"1/CM":"1/cm","CM-1":"1/cm","CM^-1":"1/cm","WAVENUMBER":"1/cm",
         "NANOMETERS":"nm","NM":"nm","KEV":"keV","EV":"eV","COUNTS":"count",
         "ABSORBANCE":"dimensionless","TRANSMITTANCE":"dimensionless",
         "ARBITRARY UNITS":"dimensionless","A.U.":"dimensionless","%":"percent",
         "MICROMETERS":"um","UM":"um"}
ureg = pint.UnitRegistry()
class ImportRejected(ValueError): pass
@dataclass(frozen=True)
class Spectrum:
    x: np.ndarray
    y: np.ndarray
    x_unit: str
    y_unit: str
    technique: str
    metadata: dict
    format: str
    sha256: str
    parser_version: str = __version__
    schema_version: str = "1.0"
    def __post_init__(self):
        for arr in (self.x,self.y): arr.setflags(write=False)
    def manifest(self, arrays=False):
        d = asdict(self)
        if arrays: d.update(x=self.x.tolist(),y=self.y.tolist())
        else:
            d.pop("x");d.pop("y");d.update(points=len(self.x),x_min=float(self.x.min()),x_max=float(self.x.max()))
        return d

def validate_unit(unit: str) -> str:
    if not isinstance(unit,str) or not unit.strip(): raise ImportRejected("Missing unit")
    unit = unit.strip()
    mapped = UNITS.get(unit.upper(),unit)
    try: ureg.parse_units(mapped)
    except Exception as e: raise ImportRejected(f"Unknown unit: {unit}") from e
    return unit

def _text(data):
    try: return data.decode("utf-8-sig")
    except UnicodeDecodeError as e: raise ImportRejected("Unsupported encoding; use UTF-8/ASCII") from e

def _jcamp(data):
    # Metadata, including nonstandard labels, retained verbatim. Only one block.
    lines=_text(data).splitlines()
    h={}; rows=[]; mode=None; ended=False; current=None
    for raw in lines:
        line=raw.split("$$",1)[0].strip()
        if not line: continue
        if ended: raise ImportRejected("Content after END / multiple blocks")
        if line.startswith("##"):
            key,sep,val=line[2:].partition("=")
            if not sep: raise ImportRejected("Malformed JCAMP label")
            key=key.strip().upper();val=val.strip()
            if key in h: raise ImportRejected("Repeated JCAMP label")
            h[key]=val;current=key
            if key=="END": ended=True;mode=None
            elif key in ("XYDATA","XYPOINTS","PEAK TABLE"):
                if rows: raise ImportRejected("Multiple JCAMP arrays")
                mode=key
            else: mode=None
        elif mode: rows.append(line)
        elif current: h[current]+="\n"+line
        else: raise ImportRejected("Orphan JCAMP content")
    if not ended: raise ImportRejected("Missing JCAMP END")
    if not rows: raise ImportRejected("No spectral array")
    if "JCAMP-DX" not in h: raise ImportRejected("Missing JCAMP version")
    if not re.fullmatch(r"[45](?:\.\d+)?",h["JCAMP-DX"]): raise ImportRejected("Unqualified JCAMP version")
    kind=next((k for k in ("XYDATA","XYPOINTS","PEAK TABLE") if k in h),None)
    xf=float(h.get("XFACTOR","1")); yf=float(h.get("YFACTOR","1"))
    if not np.isfinite([xf,yf]).all() or xf==0 or yf==0: raise ImportRejected("Invalid scale factors")
    n=int(h["NPOINTS"])
    if not 2<=n<=MAX_POINTS: raise ImportRejected("Point count outside limit")
    def nums(s):
        # AFFN/PAC only; SQZ/DIF/DUP require an independently qualified decoder.
        if re.search(r"[A-DF-Za-df-z@%?]",s): raise ImportRejected("Compressed/unknown JCAMP encoding")
        t=re.findall(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[Ee][+-]?\d+)?",s)
        residue=re.sub(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[Ee][+-]?\d+)?","",s)
        if residue.strip(" ,;\t"): raise ImportRejected("Malformed numeric data")
        return [float(i) for i in t]
    x=[];y=[]
    if kind=="XYDATA":
        if h[kind].replace(" ","").upper()!="(X++(Y..Y))": raise ImportRejected("Unsupported XYDATA descriptor")
        start=float(h["FIRSTX"]);end=float(h["LASTX"])
        step=(end-start)/(n-1)
        if "DELTAX" in h and not np.isclose(float(h["DELTAX"]),step,rtol=2e-4,atol=1e-8):
            raise ImportRejected("Inconsistent DELTAX")
        for row in rows:
            v=nums(row)
            if len(v)<2: raise ImportRejected("Empty JCAMP row")
            anchor=v[0]*xf
            expected=start+len(y)*step
            if abs(anchor-expected)>max(abs(step)*0.03,abs(xf)*0.51,1e-9):
                raise ImportRejected("JCAMP x anchor mismatch")
            y.extend(v[1:])
        x=np.linspace(start,end,n); y=np.array(y)*yf
    elif kind:
        for row in rows:
            v=nums(row)
            if len(v)%2: raise ImportRejected("Incomplete XY pair")
            x.extend(v[::2]);y.extend(v[1::2])
        x=np.array(x)*xf;y=np.array(y)*yf
    if len(x)!=n or len(y)!=n: raise ImportRejected(f"NPOINTS mismatch: {len(y)} != {n}")
    for k,v in (("FIRSTX",x[0]),("LASTX",x[-1])):
        if k in h and not np.isclose(float(h[k]),v,rtol=1e-5,atol=1e-8): raise ImportRejected(k+" mismatch")
    t=h.get("DATA TYPE","").upper()
    technique="FTIR" if "INFRARED" in t or "IR SPECTRUM" in t else "Raman" if "RAMAN" in t else t or "Unknown"
    return x,y,h.get("XUNITS",""),h.get("YUNITS",""),technique,h

def _rruff(data):
    meta={}; pairs=[];ended=False
    for line in _text(data).splitlines():
        line=line.strip()
        if not line: continue
        if ended: raise ImportRejected("Content after RRUFF END")
        if line.startswith("##"):
            k,s,v=line[2:].partition("=")
            if k.strip().upper()=="END": ended=True;continue
            if not s: raise ImportRejected("Malformed RRUFF metadata")
            if k in meta:raise ImportRejected("Duplicate RRUFF header")
            meta[k.strip()]=v.strip()
        elif not line.startswith("#"):
            parts=re.split(r"[,;\s]+",line)
            if len(parts)!=2: raise ImportRejected("RRUFF requires explicit XY pairs")
            pairs.append([float(z) for z in parts])
    if not ended:raise ImportRejected("Missing RRUFF END")
    a=np.asarray(pairs)
    return a[:,0],a[:,1],meta.get("XUNITS",""),meta.get("YUNITS",""),meta.get("TECHNIQUE","Raman"),meta

def _xy_table(data,suffix,metadata):
    import pandas as pd
    if suffix in (".csv",".tsv",".txt"):
        f=io.StringIO(_text(data))
        frame=pd.read_csv(f,sep="\t" if suffix==".tsv" else ",",nrows=MAX_POINTS+1)
    elif suffix==".xlsx":
        _safe_zip(data)
        frame=pd.read_excel(io.BytesIO(data),engine="openpyxl",nrows=MAX_POINTS+1)
    elif suffix==".parquet":
        import pyarrow.parquet as pq
        q=pq.ParquetFile(io.BytesIO(data)); 
        if q.metadata.num_rows>MAX_POINTS or q.metadata.num_columns!=2: raise ImportRejected("Parquet dimensions outside contract")
        frame=q.read().to_pandas()
    elif suffix==".arrow":
        import pyarrow.ipc as ipc
        q=ipc.open_file(io.BytesIO(data)); batches=[];n=0
        for i in range(q.num_record_batches):
            b=q.get_batch(i);n+=b.num_rows
            if n>MAX_POINTS or b.num_columns!=2: raise ImportRejected("Arrow dimensions outside contract")
            batches.append(b)
        import pyarrow as pa
        frame=pa.Table.from_batches(batches,schema=q.schema).to_pandas()
    elif suffix==".npy":
        # Parse header before allocation; reject pickles/archives and oversized shapes.
        f=io.BytesIO(data); version=np.lib.format.read_magic(f)
        reader=np.lib.format.read_array_header_1_0 if version==(1,0) else np.lib.format.read_array_header_2_0
        shape,_,dtype=reader(f)
        if len(shape)!=2 or shape[1]!=2 or shape[0]>MAX_POINTS or dtype.kind not in "iuf":
            raise ImportRejected("NPY must be numeric Nx2")
        f.seek(0); a=np.load(f,allow_pickle=False);frame=pd.DataFrame(a,columns=["x","y"])
    elif suffix==".h5":
        import h5py
        with h5py.File(io.BytesIO(data),"r") as f:
            for key in ("x","y"):
                link=f.get(key,getlink=True)
                if not isinstance(link,h5py.HardLink):raise ImportRejected("HDF5 links not permitted")
                obj=f[key]
                if not isinstance(obj,h5py.Dataset) or obj.is_virtual or obj.external or len(obj.shape)!=1 or obj.size>MAX_POINTS or obj.dtype.kind not in "iuf":raise ImportRejected("HDF5 array outside contract")
            frame=pd.DataFrame({"x":f["x"][:],"y":f["y"][:]})
    else: raise ImportRejected("Unsupported table format")
    if list(frame.columns)!=["x","y"]:raise ImportRejected("Expected exactly x,y columns; no silent column loss")
    return frame.x.to_numpy(float),frame.y.to_numpy(float),metadata.get("x_unit",""),metadata.get("y_unit",""),metadata.get("technique","Unknown"),metadata

def _safe_zip(data):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        entries=z.infolist()
        if len(entries)>500 or sum(i.file_size for i in entries)>64*1024*1024:raise ImportRejected("Expanded archive exceeds limit")
        for i in entries:
            if i.filename.startswith(("/", "\\")) or ".." in Path(i.filename).parts or i.flag_bits&1:raise ImportRejected("Unsafe archive member")
def _json(data):
    def pairs(p):
        d={}
        for k,v in p:
            if k in d:raise ImportRejected("Duplicate JSON key")
            d[k]=v
        return d
    d=json.loads(_text(data),object_pairs_hook=pairs)
    if not isinstance(d,dict) or set(d)-{"x","y","x_unit","y_unit","technique","metadata"}:raise ImportRejected("Unknown JSON fields")
    return d["x"],d["y"],d["x_unit"],d["y_unit"],d.get("technique","Unknown"),d.get("metadata",{})
def _xml(data,meta):
    from xml.etree import ElementTree as ET
    if re.search(br"<!\s*(?:DOCTYPE|ENTITY)",data,re.I):raise ImportRejected("DTD/entity declarations prohibited")
    root=ET.fromstring(data)
    if root.tag!="spectrum" or [c.tag for c in root]!=["x","y"] or any(len(c) for c in root):raise ImportRejected("Expected spectrum/x/y XML schema")
    return [float(v) for v in root[0].text.split()],[float(v) for v in root[1].text.split()],root.attrib.get("x_unit",""),root.attrib.get("y_unit",""),root.attrib.get("technique","Unknown"),dict(root.attrib)

def parse(data: bytes,name: str,metadata: dict|None=None)->Spectrum:
    if not data or len(data)>MAX_BYTES:raise ImportRejected("File outside byte limit")
    metadata=dict(metadata or {})
    suffix=Path(name).suffix.lower()
    try:
        if suffix in (".jdx",".dx"): result=_jcamp(data)
        elif suffix==".rruff" or suffix==".txt" and data.startswith(b"##RRUFF"):result=_rruff(data)
        elif suffix==".json":result=_json(data)
        elif suffix==".xml":result=_xml(data,metadata)
        else:result=_xy_table(data,suffix,metadata)
        x,y,xu,yu,t,m=result
        if not isinstance(m,dict):raise ImportRejected("Metadata must be an object")
        x=np.asarray(x,dtype=np.float64);y=np.asarray(y,dtype=np.float64)
        if x.ndim!=1 or y.ndim!=1 or len(x)!=len(y) or not 2<=len(x)<=MAX_POINTS:raise ImportRejected("Invalid array dimensions")
        if not np.isfinite(x).all() or not np.isfinite(y).all():raise ImportRejected("Nonfinite data")
        if not (np.all(np.diff(x)>0) or np.all(np.diff(x)<0)):raise ImportRejected("Axis must be strictly monotonic")
        return Spectrum(x,y,validate_unit(xu),validate_unit(yu),str(t),m,suffix,hashlib.sha256(data).hexdigest())
    except ImportRejected:raise
    except Exception as e:raise ImportRejected(f"Invalid {suffix} file: {type(e).__name__}: {str(e)[:140]}") from e
