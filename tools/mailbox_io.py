"""Atomic JSON mailbox I/O, tolerant of brief Windows sharing violations."""
import json,os,time,uuid
from pathlib import Path

def retry_io(fn,attempts=8):
    for i in range(attempts):
        try:return fn()
        except PermissionError:
            if i+1==attempts:raise
            time.sleep(min(.25,.02*2**i))

def read_json(path):
    return retry_io(lambda:json.loads(Path(path).read_text(encoding="utf-8")))

def write_json(path,value):
    path=Path(path);temp=path.with_name(path.name+"."+uuid.uuid4().hex+".tmp")
    try:
        retry_io(lambda:temp.write_text(json.dumps(value,indent=2),encoding="utf-8"))
        retry_io(lambda:os.replace(temp,path))
    finally:
        try:retry_io(lambda:temp.unlink(missing_ok=True))
        except PermissionError:pass

def unlink(path):
    retry_io(lambda:Path(path).unlink(missing_ok=True))
