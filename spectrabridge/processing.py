"""Immutable numerical processing; fail closed for unsupported comparison."""
import hashlib,json
import numpy as np
from scipy import sparse
from scipy.sparse.linalg import spsolve
from scipy.signal import savgol_filter,find_peaks,peak_widths
from scipy.special import expit
from .core import Spectrum, ImportRejected, ureg, UNITS
from . import __version__

def baseline(y,lam=1e5,p=.01,iterations=20,method="asls"):
    n=len(y)
    if n<4 or not 0<lam<=1e12 or not 0<p<1 or not 1<=iterations<=100:raise ValueError("Invalid baseline parameters")
    d=sparse.diags([1.,-2.,1.],[0,1,2],shape=(n-2,n),format="csc")
    penalty=lam*(d.T@d);w=np.ones(n)
    for _ in range(iterations):
        z=spsolve(sparse.diags(w,format="csc")+penalty,w*y)
        if method=="asls": new=np.where(y>z,p,1-p)
        else:
            neg=(y-z)[y<z]
            if len(neg)<2 or np.std(neg)<1e-15:break
            new=np.maximum(expit(-2*((y-z)-(2*np.std(neg)-np.mean(neg)))/np.std(neg)),1e-10)
        if np.linalg.norm(new-w)/np.linalg.norm(w)<1e-4:break
        w=new
    return z

def process(s:Spectrum,method:str,**params):
    x=s.x.copy();y=s.y.copy();n=len(y);yu=s.y_unit
    if method=="savgol":
        w=int(params.get("window",11));order=int(params.get("order",2));deriv=int(params.get("derivative",0))
        if w%2!=1 or w>n or not 0<=deriv<=order<w or n<3:raise ValueError("Invalid Savitzky-Golay parameters")
        dx=np.diff(x)
        if not np.allclose(dx,dx[0],rtol=1e-4,atol=1e-10):raise ValueError("Requires uniform grid")
        y=savgol_filter(y,w,order,deriv=deriv,delta=dx[0])
        if deriv:yu=f"({s.y_unit})/({s.x_unit})**{deriv}"
    elif method in ("asls","arpls"):
        y-=baseline(y,method=method,**params)
    elif method=="snv":
        std=y.std(ddof=1)
        if std==0:raise ValueError("Constant signal")
        y=(y-y.mean())/std;yu="dimensionless"
    elif method=="vector":
        norm=np.linalg.norm(y)
        if norm==0:raise ValueError("Zero signal")
        y/=norm;yu="dimensionless"
    elif method=="msc":
        ref=np.asarray(params["reference"],float)
        if ref.shape!=y.shape or np.std(ref)==0 or not np.isfinite(ref).all():raise ValueError("Invalid MSC reference")
        b,a=np.polyfit(ref,y,1)
        if abs(b)<1e-15:raise ValueError("Degenerate MSC slope")
        y=(y-a)/b
    elif method=="wavelet":
        import pywt
        wavelet=params.get("wavelet","db4");w=pywt.Wavelet(wavelet)
        if pywt.dwt_max_level(n,w.dec_len)<1:raise ValueError("Signal too short")
        c=pywt.wavedec(y,w);sigma=np.median(np.abs(c[-1]-np.median(c[-1])))/.67449
        y=pywt.waverec([c[0]]+[pywt.threshold(v,sigma*np.sqrt(2*np.log(n)),mode="soft") for v in c[1:]],w)[:n]
    elif method=="resample":
        points=int(params.get("points",1000))
        if not 2<=points<=250000:raise ValueError("Invalid grid size")
        idx=np.argsort(x);xx=np.linspace(x[idx[0]],x[idx[-1]],points);y=np.interp(xx,x[idx],y[idx]);x=xx
        if s.x[0]>s.x[-1]:x=x[::-1];y=y[::-1]
    else:raise ValueError("Unknown processing method")
    if not np.isfinite(y).all():raise ValueError("Nonfinite result")
    lineage={"input_sha256":s.sha256,"method":method,"parameters":params,"code_version":__version__}
    ident=hashlib.sha256(json.dumps(lineage,sort_keys=True,allow_nan=False).encode()+x.astype("<f8").tobytes()+y.astype("<f8").tobytes()).hexdigest()
    return Spectrum(x,y,s.x_unit,yu,s.technique,{"lineage":lineage,"original_metadata":s.metadata},"derived",ident)

def describe(s):
    x,y=s.x,s.y; ix=np.argsort(x);x=x[ix];y=y[ix]
    p,prop=find_peaks(y,prominence=max(float(np.ptp(y))*.05,1e-15))
    widths=peak_widths(y,p,rel_height=.5) if len(p) else ([],[],[],[])
    left=np.interp(widths[2],np.arange(len(x)),x);right=np.interp(widths[3],np.arange(len(x)),x)
    return {"points":len(x),"range":[float(x[0]),float(x[-1])],"min":float(y.min()),"max":float(y.max()),"mean":float(y.mean()),"integral":float(np.trapezoid(y,x)),"median_spacing":float(np.median(np.diff(x))),"peaks":[{"x":float(x[i]),"y":float(y[i]),"prominence":float(a),"fwhm_axis":float(b)} for i,a,b in zip(p,prop.get("prominences",[]),right-left)],"uncertainty":"Not estimated without documented measurement model","snr":"Not estimated without a defined noise region"}

def similarity(a,b):
    if a.technique!=b.technique or a.technique.lower()=="unknown" or a.x_unit!=b.x_unit or a.y_unit!=b.y_unit:
        return {"status":"abstain","reason":"Technique or original unit mismatch"}
    if a.x.shape!=b.x.shape or not np.allclose(a.x,b.x,atol=1e-8,rtol=1e-8):
        return {"status":"abstain","reason":"Different acquisition grids; validate compatibility first"}
    na=np.linalg.norm(a.y);nb=np.linalg.norm(b.y)
    if na==0 or nb==0 or a.y.std()==0 or b.y.std()==0:return {"status":"abstain","reason":"Degenerate signal"}
    cosine=float(np.clip(np.dot(a.y,b.y)/(na*nb),-1,1))
    return {"status":"exploratory","cosine":cosine,"spectral_angle_rad":float(np.arccos(cosine)),"pearson":float(np.corrcoef(a.y,b.y)[0,1]),"euclidean":float(np.linalg.norm(a.y-b.y)),"warning":"Not a certified chemical identification; acquisition conditions require review."}
