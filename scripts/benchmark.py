"""Synthetic stress benchmark, separate from authentic Grainit evidence."""
import json,time,platform,statistics,tracemalloc
from pathlib import Path
import numpy as np
from spectrabridge.core import parse
from spectrabridge.processing import process
rng=np.random.default_rng(42)
out={"dataset":"SYNTHETIC ONLY","hardware":{"cpu":platform.processor(),"machine":platform.machine(),"platform":platform.platform(),"python":platform.python_version()},"method":"per-file JSON parse + SNV, sequential; tracemalloc Python allocations, not process RSS","runs":[]}
for n in [10,100,1000]:
    durations=[];x=np.linspace(950,1650,351).tolist();raw=[json.dumps({"x":x,"y":(rng.normal(.3,.02,351)+np.sin(np.linspace(0,7,351))*.03).tolist(),"x_unit":"nm","y_unit":"dimensionless","technique":"synthetic"}).encode() for _ in range(n)]
    tracemalloc.start();a=time.perf_counter()
    for item in raw:
        t=time.perf_counter();s=parse(item,"synthetic.json");process(s,"snv");durations.append((time.perf_counter()-t)*1000)
    elapsed=time.perf_counter()-a;_,peak=tracemalloc.get_traced_memory();tracemalloc.stop()
    out["runs"].append({"files":n,"points":n*351,"wall_seconds":elapsed,"files_per_second":n/elapsed,"latency_ms_p50":statistics.median(durations),"latency_ms_p95":float(np.quantile(durations,.95)),"python_peak_bytes":peak})
Path("docs/benchmark.json").write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2))
