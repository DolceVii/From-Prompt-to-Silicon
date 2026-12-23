"""Offline virtual timing comparison, never opens a serial port."""
import pathlib,sys,statistics,json
root=pathlib.Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root),str(root/'tests')]
from virtual_pipeline_wire import VirtualWire
from nlp_read_pipeline import ReadPipeline

result=[]
for window in (1,2):
    wire=VirtualWire();client=ReadPipeline(wire,1,[2,3],window=window,timeout=.25,io_factory=wire.io,clock=wire.clock)
    cold=client.read();samples=[]
    for i in range(256):
        r=client.read();assert not r['transport_uncertain'] and all(n['status']=='ok' for n in r['nodes']);samples.append(r['elapsed_s']*1000)
    result.append(dict(window=window,cold_ms=cold['elapsed_s']*1000,mean_ms=statistics.mean(samples),median_ms=statistics.median(samples),p95_ms=sorted(samples)[int(.95*(len(samples)-1))],samples=len(samples)))
print(json.dumps(dict(simulated_only=True,assumptions='single bus, 17.625ms/frame, 8ms idle, nominal ID/seq queue backoff; no errors, serial delay or physical noise',results=result,mean_speedup=result[0]['mean_ms']/result[1]['mean_ms']),indent=2))
