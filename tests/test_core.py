import io,json,concurrent.futures
import numpy as np, pytest
from hypothesis import given,strategies as st
from spectrabridge.core import parse,ImportRejected
from spectrabridge.processing import process,describe,similarity
from spectrabridge.store import Store
M={"x_unit":"nm","y_unit":"dimensionless","technique":"NIR"}
J=b"##TITLE=Test synthetic\n##JCAMP-DX=5.00\n##DATA TYPE=INFRARED SPECTRUM\n##XUNITS=1/CM\n##YUNITS=ABSORBANCE\n##XFACTOR=1\n##YFACTOR=0.1\n##FIRSTX=1\n##LASTX=4\n##NPOINTS=4\n##XYDATA=(X++(Y..Y))\n1 1 2\n3 3 4\n##END=\n"
def js(x,y):return json.dumps({"x":x,"y":y,**M}).encode()
def test_jcamp():
 s=parse(J,"test.jdx");assert np.allclose(s.x,[1,2,3,4]);assert np.allclose(s.y,[.1,.2,.3,.4])
@pytest.mark.parametrize("raw",[J.replace(b"##END=",b""),J.replace(b"NPOINTS=4",b"NPOINTS=5"),J.replace(b"3 3 4",b"5 3 4"),J.replace(b"1 1 2",b"1 A3 B"),J+b"junk",b""])
def test_reject_jcamp(raw):
 with pytest.raises(ImportRejected):parse(raw,"test.dx")
@pytest.mark.parametrize("raw",[b'{"x":[1,2],"x":[2,3],"y":[1,2]}',js([1,1],[1,2]),js([1,2],[1,float("nan")]),js([1],[1]),js([1,2],[1]),js([[1],[2]],[[1],[2]])])
def test_reject_json(raw):
 with pytest.raises(ImportRejected):parse(raw,"x.json")
@given(st.lists(st.floats(min_value=-10,max_value=10,allow_nan=False,allow_infinity=False),min_size=2,max_size=100))
def test_roundtrip(y):
 s=parse(js(list(range(len(y))),y),"x.json");assert np.array_equal(s.y,y);assert not s.y.flags.writeable
def test_csv():
 s=parse(b"x,y\n1,2\n2,4\n","a.csv",M);assert s.manifest()["points"]==2
 with pytest.raises(ImportRejected):parse(b"x,y,z\n1,2,3\n2,4,5","a.csv",M)
def test_rruff():
 s=parse(b"##RRUFFID=TEST\n##XUNITS=1/CM\n##YUNITS=COUNTS\n1,2\n2,3\n##END=\n","test.rruff");assert s.technique=="Raman"
def test_xml():
 s=parse(b'<spectrum x_unit="nm" y_unit="dimensionless" technique="NIR"><x>1 2</x><y>2 3</y></spectrum>',"a.xml");assert s.y[1]==3
 with pytest.raises(ImportRejected):parse(b'<!DOCTYPE x><x/>',"a.xml")
@pytest.mark.parametrize("ext",["npy","xlsx","h5","parquet","arrow"])
def test_binary(ext):
 import pandas as pd,pyarrow as pa,pyarrow.parquet as pq,h5py
 f=io.BytesIO()
 if ext=="npy":np.save(f,np.array([[1,2],[2,3]]))
 elif ext=="xlsx":pd.DataFrame({"x":[1,2],"y":[2,3]}).to_excel(f,index=False)
 elif ext=="h5":
  with h5py.File(f,"w") as h:h["x"]=[1,2];h["y"]=[2,3]
 elif ext=="parquet":pq.write_table(pa.table({"x":[1,2],"y":[2,3]}),f)
 else:
  tab=pa.table({"x":[1,2],"y":[2,3]})
  with pa.ipc.new_file(f,tab.schema) as w:w.write_table(tab)
 s=parse(f.getvalue(),"test."+ext,M);assert np.array_equal(s.y,[2,3])
@pytest.mark.parametrize("method",["savgol","asls","arpls","snv","vector","wavelet","resample"])
def test_processing(method):
 x=np.linspace(0,10,101);y=np.sin(x)+2;s=parse(js(x.tolist(),y.tolist()),"s.json")
 q=process(s,method);assert np.isfinite(q.y).all();assert np.array_equal(s.y,y);assert q.sha256!=s.sha256;assert q.metadata["lineage"]["input_sha256"]==s.sha256
def test_stats():
 s=parse(js([1,2,3,4,5],[0,1,3,1,0]),"v.json");assert len(describe(s)["peaks"])==1;assert similarity(s,s)["cosine"]==pytest.approx(1)
def test_similarity_abstention():
 s=parse(js([1,2,3],[0,1,2]),"v.json");q=parse(js([2,3,4],[0,1,2]),"v.json");assert similarity(s,q)["status"]=="abstain"
def test_concurrency(tmp_path):
 s=Store(tmp_path);raw=js([1,2],[2,3])
 with concurrent.futures.ThreadPoolExecutor(max_workers=5) as p:r=list(p.map(lambda _:s.ingest(raw,"a.json"),range(10)))
 assert sum(not x["replayed"] for x in r)==1;assert len(s.catalog())==1
 assert (tmp_path/"bronze"/r[0]["sha256"]).read_bytes()==raw
 assert s.ingest(b"error","a.json")["status"]=="quarantined"
def test_api(tmp_path,monkeypatch):
 from fastapi.testclient import TestClient
 from spectrabridge.api import app
 import base64
 monkeypatch.setenv("SPECTRA_DATA",str(tmp_path));c=TestClient(app);payload={"filename":"a.json","base64_data":base64.b64encode(js([1,2],[2,3])).decode()}
 assert c.get("/health").status_code==200;assert c.post("/v1/inspect",json=payload).status_code==200
 assert c.post("/v1/import",json=payload).json()["status"]=="accepted";assert len(c.get("/v1/catalog").json())==1
 assert c.post("/v1/inspect",json={"filename":"x","base64_data":"!!"}).status_code==422
def test_independent_jcamp(tmp_path):
 from jcamp import readfile
 p=tmp_path/"test.jdx";p.write_bytes(J)
 other=readfile(str(p));s=parse(J,"test.jdx")
 assert np.allclose(other["x"],s.x);assert np.allclose(other["y"],s.y)
def test_more_jcamp_variants():
 b=J.replace(b"NPOINTS=4",b"NPOINTS=4").replace(b"XYDATA=(X++(Y..Y))\n1 1 2\n3 3 4",b"XYPOINTS=(XY..XY)\n1,1 2,2\n3,3 4,4")
 assert np.allclose(parse(b,"v.dx").y,[.1,.2,.3,.4])
 for raw in [b.replace(b"1,1 2,2",b"1,1 2"),b.replace(b"##TITLE=Test synthetic",b"##TITLE=Test synthetic\n##TITLE=duplicate"),b.replace(b"##JCAMP-DX=5.00",b"##JCAMP-DX=6.00"),J.replace(b"##YFACTOR=0.1",b"##YFACTOR=0"),J.replace(b"1 1 2",b"1"),J.replace(b"1 1 2",b"1,1 !2")]:
  with pytest.raises(ImportRejected):parse(raw,"a.dx")
def test_msc_and_invalid_processing():
 s=parse(js([1,2,3,4,5],[3,5,7,9,11]),"a.json")
 q=process(s,"msc",reference=[1,2,3,4,5]);assert np.allclose(q.y,[1,2,3,4,5])
 with pytest.raises(ValueError):process(s,"msc",reference=[1])
 with pytest.raises(ValueError):process(s,"not_supported")
 with pytest.raises(ValueError):process(s,"savgol",window=4)
 z=parse(js([1,2],[0,0]),"v.json");assert similarity(z,z)["status"]=="abstain"
 with pytest.raises(ValueError):process(z,"snv")
def test_chemometrics():
 from spectrabridge.chemometrics import explore,evaluate
 rng=np.random.default_rng(1);X=rng.normal(size=(30,6));y=np.tile([0,1],15);groups=np.repeat(np.arange(5),6)
 a=evaluate(X,y,groups);assert a["folds"]==5 and "dummy" in a["models"]
 b=evaluate(X,X[:,0],groups,"regression");assert "pls" in b["models"]
 assert len(explore(X)["pca"])==30
 with pytest.raises(ValueError):evaluate(X,y,np.zeros(30))
 with pytest.raises(ValueError):explore([[1]])
def test_api_process(tmp_path,monkeypatch):
 from fastapi.testclient import TestClient
 from spectrabridge.api import app
 import base64
 c=TestClient(app);payload={"filename":"a.json","base64_data":base64.b64encode(js([1,2],[2,3])).decode(),"method":"snv"}
 assert c.post("/v1/process",json=payload).status_code==200
 payload["method"]="unknown";assert c.post("/v1/process",json=payload).status_code==422
