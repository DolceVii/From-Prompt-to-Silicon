"""Export only the measured, pseudonymized trial fields from the private evidence archive.
No UID, key, frame content, host path or calendar timestamp is exported.
"""
import argparse,csv,hashlib,json,zipfile
from pathlib import Path
RUNS={
 "E1":"journal_rtc_ablation_20261225.json",
 "E2R":"journal_load_reacquisition_20261225.json",
 "E3":"journal_tinyml_policy_20261225.json",
 "E4":"journal_peer_ablation_20261226.json",
}
FIELDS=["experiment","block","pair","arm","complete","node","sequence","payload_bytes","first_ok","final_ok","retries","rtt_ms","block_duration_s","delay_ms","predicted_failure"]
def sha(data):return hashlib.sha256(data).hexdigest()
def export(archive,docs):
 docs=Path(docs);data=json.loads((docs/"NLP_BUS_Research_Results_20261226.json").read_text(encoding="utf-8-sig"))
 rows=[];raw_hashes={}
 with zipfile.ZipFile(archive) as z:
  for name,digest in data["sources_sha256"].items():
   if sha(z.read("build/stability/"+name))!=digest:raise ValueError("Source archive hash mismatch: "+name)
  for exp,name in RUNS.items():
   blob=z.read("build/stability/"+name);raw_hashes[name]=sha(blob)
   run=json.loads(blob)
   for i,block in enumerate(run["blocks"],1):
    for trial in block["trials"]:
     target=trial["target"]
     if target not in ("Node1","Node2","Node3"):raise ValueError("Unexpected target; pseudonym required")
     rows.append(dict(experiment=exp,block=i,pair=block.get("pair",block.get("repetition")),arm=block["arm"],complete=int(block["complete"]),node=target,sequence=trial["seq"],payload_bytes=block.get("payload_bytes",run["design"].get("payload_bytes")),first_ok=int(trial["first"]),final_ok=int(trial["ok"]),retries=trial["retries"],rtt_ms=trial["ms"],block_duration_s=block.get("duration_s",""),delay_ms=trial.get("delay_ms",""),predicted_failure=trial.get("predicted_failure","")))
 out=docs/"NLP_BUS_Research_Trials_20261226.csv"
 with out.open("w",encoding="utf-8",newline="") as f:
  w=csv.DictWriter(f,fieldnames=FIELDS,lineterminator="\n");w.writeheader();w.writerows(rows)
 manifest={"scope":"Selected actual E1, E2R, E3, E4 per-request original fields; block/sequence preserve measured order; no invented timestamps; no UID or keys. Original archive verified privately, not uploaded.","rows":len(rows),"csv_sha256":sha(out.read_bytes()),"archived_analysis_sha256":data["sources_sha256"],"archived_trial_sha256":raw_hashes}
 (docs/"NLP_BUS_Research_Trial_Manifest_20261226.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
 return manifest
if __name__=="__main__":
 p=argparse.ArgumentParser(description=__doc__);p.add_argument("--archive",required=True);p.add_argument("--docs",default=str(Path(__file__).resolve().parents[1]/"docs"));a=p.parse_args();print(json.dumps(export(a.archive,a.docs),indent=2))
