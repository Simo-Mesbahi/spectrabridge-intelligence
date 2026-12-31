"""Reproduce open CC BY 4.0 Grainit provenance, import and exploratory analysis."""
import io,zipfile,hashlib,json,sys,platform,time
from pathlib import Path
import numpy as np,pandas as pd,pyarrow as pa,pyarrow.parquet as pq
from sklearn.decomposition import PCA
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans
from spectrabridge.core import parse
from spectrabridge.chemometrics import evaluate
from spectrabridge.processing import process,describe
ROOT=Path(__file__).resolve().parents[1]
URL="https://zenodo.org/records/15838272/files/sensAIfood_Grainit.zip?download=1"
MD5="c90367e4d260943c7076cb3e0409da3a"
ATTRIBUTION="sensAIfood (IG19145), Paolo Berzaghi (University of Padua / GRAINIT); Dário Passos (curation); 2025, v1, DOI 10.5281/zenodo.15838272, CC BY 4.0."
def run(path):
    raw=Path(path).read_bytes()
    if hashlib.md5(raw).hexdigest()!=MD5:raise ValueError("Archive differs from published checksum")
    source={"url":URL,"record":"https://zenodo.org/records/15838272","doi":"10.5281/zenodo.15838272","license":"CC BY 4.0","license_url":"https://creativecommons.org/licenses/by/4.0/","attribution":ATTRIBUTION,"version":"1","acquired":"2026-12-31","archive_sha256":hashlib.sha256(raw).hexdigest(),"published_md5":MD5,"license_evidence":"https://api.datacite.org/dois/10.5281/zenodo.15838272"}
    store=ROOT/"local-data"/"grainit";store.mkdir(parents=True,exist_ok=True)
    original=store/(source["archive_sha256"]+".zip");original.write_bytes(raw)
    samples=[];vectors=[];files=[];t0=time.perf_counter()
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        if sum(i.file_size for i in z.infolist())>20_000_000:raise ValueError("Archive expanded size")
        notebook=json.loads(z.read("Import_data_example.ipynb"))
        if not any("Reflectance" in "".join(c.get("source",[])) for c in notebook["cells"]):raise ValueError("Reflectance documentation missing")
        for cereal in ("Barley","Corn","Wheat"):
            name=f"{cereal}_sensAIfood_Grainit.csv";mname=f"{cereal}_sensAIfood_Grainit_metadata.xlsx"
            b=z.read(name);mb=z.read(mname)
            table=pd.read_csv(io.BytesIO(b));meta=pd.read_excel(io.BytesIO(mb)).dropna().astype(str)
            md=dict(zip(meta.Field,meta.Value));axis=np.array([int(c) for c in table.columns[8:]],float)
            assert np.array_equal(axis,np.arange(950,1651,2))
            digest=hashlib.sha256(b).hexdigest();mhash=hashlib.sha256(mb).hexdigest()
            files.append({"filename":name,"sha256":digest,"metadata_filename":mname,"metadata_sha256":mhash,"rows":len(table),"points_each":len(axis),"metadata":md})
            for i,row in table.iterrows():
                y=row.iloc[8:].to_numpy(float);meta_row=row.iloc[:8].to_dict()
                sample_id=f"{cereal.lower()}:{meta_row['ID']}"
                x=axis.tolist()
                doc={"x":x,"y":y.tolist(),"x_unit":"nm","y_unit":"dimensionless","technique":"NIR","metadata":{"sample":meta_row,"acquisition":md,"original_y_quantity":"Reflectance (source example notebook)","original_row":i+2,"original_file_sha256":digest,"source_doi":source["doi"]}}
                s=parse(json.dumps(doc,allow_nan=False).encode(),"normalized.json")
                item={"id":sample_id,"cereal":cereal,"country":meta_row["Country"],"year":int(meta_row["Year"]),"protein":float(meta_row["Protein"]),"moisture":float(meta_row["Moisture"]),"instrument":meta_row["Spectrometer"],"row":i+2,"source_sha256":digest,"normalized_sha256":s.sha256}
                samples.append(item);vectors.append(s.y)
    X=np.stack(vectors);labels=np.array([s["cereal"] for s in samples]);groups=np.array([s["country"]+":"+str(s["year"]) for s in samples])
    pq.write_table(pa.table({"sample_id":[s["id"] for s in samples],"reflectance":[a.tolist() for a in X]}),store/"silver.parquet",compression="zstd")
    elapsed=time.perf_counter()-t0
    # Not instrument-held-out: only one instrument model and no serial IDs.
    scale=StandardScaler().fit_transform(X);pca=PCA(n_components=2,random_state=42);scores=pca.fit_transform(scale)
    clusters=KMeans(n_clusters=3,random_state=42,n_init=10).fit_predict(scores)
    for a,b,c in zip(samples,scores,clusters):a.update(pc1=float(b[0]),pc2=float(b[1]),cluster=int(c))
    # country/year grouped only, not an independent instrument validation; no production claim.
    model=evaluate(X,labels,groups)
    selection=[]
    for cereal in ("Barley","Corn","Wheat"):
        idx=np.flatnonzero(labels==cereal)
        for j in idx[[0,len(idx)//2,-1]]:
            item=dict(samples[j]);item["y"]=X[j].tolist();selection.append(item)
    issues=[{"sample":s["id"],"issue":"Zero moisture reference; retained, review before regression"} for s in samples if s["moisture"]==0]
    public={"source":source,"files":files,"samples":samples,"axis":axis.tolist(),"spectra":selection,"pca_variance":pca.explained_variance_ratio_.tolist(),"model":model,"quality_issues":issues,"metrics":{"spectra":len(samples),"points":int(X.size),"sources":1,"groups":len(set(groups)),"parse_pipeline_seconds":elapsed},"limitations":["One reported spectrometer model, serial/lot identifiers unavailable; instrument-separated validation not possible.","Country/year grouping is a proxy, not proof of batch independence.","Reflectance axis inferred from the source example notebook; 2 nm is grid spacing, detector FWHM reported as 8 nm.","Zero moisture values are not corrected or imputed.","PCA/clusters are exploratory and trained on the full dataset."]}
    out=ROOT/"frontend"/"public"/"evidence.json";out.write_text(json.dumps(public,ensure_ascii=False,separators=(",",":"),allow_nan=False))
    (ROOT/"docs"/"grainit-report.json").write_text(json.dumps({k:v for k,v in public.items() if k not in ("samples","spectra","axis")},indent=2,ensure_ascii=False))
    print("Authentic spectra",len(samples),"points",X.size,"groups",len(set(groups)),"quality flags",len(issues),"seconds",elapsed,"archive SHA",source["archive_sha256"])
if __name__=="__main__":
    if len(sys.argv)==1:
        import requests
        r=requests.get(URL,timeout=60);r.raise_for_status()
        p=ROOT/"local-data"/"download.zip";p.parent.mkdir(exist_ok=True);p.write_bytes(r.content)
    else:p=Path(sys.argv[1])
    run(p)
