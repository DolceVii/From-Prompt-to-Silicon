
"""Local issuer policy for authenticated OTA, separate from immutable Stage 0.
The record is reserved before signing. It is not a trusted monotonic counter
against someone with access to the key or filesystem. Keep it with the key.
"""
import hashlib,json,os,pathlib
try:
    from .mailbox_io import write_json
except ImportError:
    from mailbox_io import write_json
class IssuerPolicyError(ValueError):pass

def reserve_image_version(path,uid,region,version,length,image):
    path=pathlib.Path(path)
    if len(uid)!=11 or not 1<=version<=0xffffffff or not 0<length<=len(image) or region not in (1,2):
        raise IssuerPolicyError('Invalid image reservation')
    rec={'length':length,'padded_image_sha256':hashlib.sha256(image).hexdigest()}
    lock=path.with_suffix(path.suffix+'.lock')
    try:fd=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY)
    except FileExistsError as e:raise IssuerPolicyError('Issuer ledger locked; verify the prior reservation before recovery') from e
    os.close(fd)
    try:
        try:d=json.loads(path.read_text(encoding='utf-8-sig'))
        except FileNotFoundError:d={'schema':1,'uid':uid.hex(),'regions':{}}
        if d.get('schema')!=1 or d.get('uid')!=uid.hex() or not isinstance(d.get('regions'),dict):raise IssuerPolicyError('Issuer ledger identity/schema mismatch')
        versions=d['regions'].setdefault(str(region),{})
        if not isinstance(versions,dict) or any(not v.isdecimal() or not 1<=int(v)<=0xffffffff for v in versions):raise IssuerPolicyError('Issuer ledger is invalid')
        if versions and version<max(map(int,versions)):raise IssuerPolicyError('Version below locally reserved floor; use a new version')
        prior=versions.get(str(version))
        if prior is not None:
            if prior!=rec:raise IssuerPolicyError('Same version already reserved for different image bytes/length')
            return {'reserved':True,'exact_replay':True,'version':version}
        versions[str(version)]=rec;write_json(path,d)
        return {'reserved':True,'exact_replay':False,'version':version}
    finally:lock.unlink()
