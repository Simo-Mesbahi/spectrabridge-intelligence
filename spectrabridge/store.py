"""Local content-addressed Bronze/Silver with atomic filesystem writes and SQLite WAL."""
from pathlib import Path
import sqlite3,json,hashlib,os,tempfile
from datetime import datetime, timezone
import pyarrow as pa
import pyarrow.parquet as pq
from .core import parse,ImportRejected,MAX_BYTES

class Store:
    def __init__(self,root):
        self.root=Path(root);self.root.mkdir(parents=True,exist_ok=True)
        for name in ("bronze","silver","gold","quarantine"):(self.root/name).mkdir(exist_ok=True)
        self.db=self.root/"catalog.sqlite"
        with self.connect() as c:
            c.execute("PRAGMA journal_mode=WAL")
            c.execute("CREATE TABLE IF NOT EXISTS imports (sha TEXT PRIMARY KEY, filename TEXT NOT NULL, state TEXT NOT NULL, created TEXT NOT NULL, manifest TEXT NOT NULL)")
    def connect(self):return sqlite3.connect(self.db,timeout=30)
    def atomic(self,path,data):
        if path.exists():
            if path.read_bytes()!=data:raise RuntimeError("Content-address collision")
            return
        fd,tmp=tempfile.mkstemp(dir=path.parent)
        try:
            with os.fdopen(fd,"wb") as f:f.write(data);f.flush();os.fsync(f.fileno())
            try:os.link(tmp,path)
            except FileExistsError:
                if path.read_bytes()!=data:raise RuntimeError("Content-address collision")
        finally:os.unlink(tmp)
    def ingest(self,data,name,metadata=None,provenance=None):
        if len(data)>MAX_BYTES:raise ImportRejected("File exceeds byte limit")
        sha=hashlib.sha256(data).hexdigest()
        with self.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            old=c.execute("SELECT manifest FROM imports WHERE sha=?",(sha,)).fetchone()
            if old:return {**json.loads(old[0]),"replayed":True}
            provenance=dict(provenance or {})
            created=datetime.now(timezone.utc).isoformat()
            try:
                s=parse(data,name,metadata)
                self.atomic(self.root/"bronze"/sha,data)
                out=pa.BufferOutputStream();pq.write_table(pa.table({"x":s.x,"y":s.y}),out,compression="zstd")
                self.atomic(self.root/"silver"/(sha+".parquet"),out.getvalue().to_pybytes())
                m={**s.manifest(),"status":"accepted","filename":Path(name).name,"created":created,"provenance":provenance}
            except ImportRejected as e:
                self.atomic(self.root/"quarantine"/sha,data)
                m={"sha256":sha,"status":"quarantined","reason":str(e),"filename":Path(name).name,"created":created,"provenance":provenance}
            c.execute("INSERT INTO imports VALUES (?,?,?,?,?)",(sha,Path(name).name,m["status"],created,json.dumps(m,allow_nan=False)))
            return {**m,"replayed":False}
    def catalog(self,limit=100,offset=0):
        with self.connect() as c:
            return [json.loads(r[0]) for r in c.execute("SELECT manifest FROM imports ORDER BY created DESC LIMIT ? OFFSET ?",(min(max(1,limit),500),max(0,offset)))]
