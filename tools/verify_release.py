"""Offline ZIP verification: no serial, no credentials. Compare against Git
pinned deployment source (or an explicitly selected ref) when available.
"""
import argparse,hashlib,json,pathlib,subprocess,zipfile
ROOT=pathlib.Path(__file__).resolve().parents[1]
def sha(b):return hashlib.sha256(b).hexdigest()
def tracked(root,ref):
    if ref==':':
        names=subprocess.check_output(['git','ls-files','-z'],cwd=root)
    else:
        names=subprocess.check_output(['git','ls-tree','-r','--name-only','-z',ref],cwd=root)
    return [n.decode('utf-8') for n in names.split(b'\0') if n]
def blob(root,ref,name):
    return subprocess.check_output(['git','show',f'{ref}{name}' if ref==':' else f'{ref}:{name}'],cwd=root)
def is_install_member(n):
    return n!='install/NLP_BUS_2.1.0.zip' and not n.startswith(('docs/media/','experiments/flipper-analyzer/media/')) and n!='docs/NLP_BUS_Experimental_Report_20261225.pdf'
def check(root,package,ref=None):
    root=pathlib.Path(root)
    package_metadata={}
    if ref is None:
        # A deployment ZIP is frozen at its release commit, not at every
        # subsequent documentation or research-data commit.
        metadata=json.loads((root/'docs/NLP_BUS_Release_Manifest.json').read_text(encoding='utf-8'))
        package_metadata=metadata.get('windows_package',{})
        ref=package_metadata.get('source_commit','HEAD')
        if 'sha256' in package_metadata and sha(pathlib.Path(package).read_bytes())!=package_metadata['sha256']:
            raise ValueError('Frozen ZIP SHA-256 mismatch')
    with zipfile.ZipFile(package) as z:
        names=z.namelist()
        if 'files' in package_metadata and len(names)!=package_metadata['files']:
            raise ValueError('Frozen ZIP member count mismatch')
        if len(set(names))!=len(names) or any(pathlib.PurePosixPath(n).is_absolute() or '..' in pathlib.PurePosixPath(n).parts for n in names):raise ValueError('Unsafe ZIP members')
        forbidden=('private/','build/','review_build/','.git/')
        if any(n.startswith(forbidden) for n in names):raise ValueError('Private/work files in distribution')
        manifest=json.loads(z.read('docs/NLP_BUS_Release_Manifest.json'))
        for n,h in manifest['firmware_sha256'].items():
            if sha(z.read(n))!=h:raise ValueError('Firmware hash mismatch: '+n)
        if (root/'.git').exists():
            expected={n for n in tracked(root,ref) if is_install_member(n)} if manifest['revision']!='app-v28' else set(tracked(root,ref))-{'install/NLP_BUS_2.1.0.zip'}
            if set(names)!=expected:raise ValueError('ZIP membership differs: '+str(sorted(set(names)^expected)))
            overrides=package_metadata.get('editorial_overrides',{})
            comments=package_metadata.get('comment_overrides',{})
            if set(overrides)&set(comments):raise ValueError('Overlapping source overrides')
            if not (set(overrides)|set(comments))<=set(names):raise ValueError('Unknown source override')
            for n in names:
                original=blob(root,ref,n)
                current=z.read(n)
                if n in overrides:
                    expected_override=overrides[n]
                    if not n.endswith(('.md','.py')) or sha(original)!=expected_override['original_sha256'] or sha(current)!=expected_override['sha256']:
                        raise ValueError('Editorial override mismatch: '+n)
                elif n in comments:
                    expected_override=comments[n]
                    if not n.endswith(('.c','.h','.S','.ps1','.py')) or sha(original)!=expected_override['original_sha256'] or sha(current)!=expected_override['sha256']:
                        raise ValueError('Source comment override mismatch: '+n)
                elif current!=original:raise ValueError('ZIP Git blob mismatch: '+n)
        else:
            for n in names:
                if not (root/n).is_file() or z.read(n)!=(root/n).read_bytes():raise ValueError('ZIP source file mismatch: '+n)
    return {'verified':True,'files':len(names),'firmware':len(manifest['firmware_sha256']),'revision':manifest['revision']}
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=pathlib.Path,default=ROOT);p.add_argument('--zip',type=pathlib.Path,default=ROOT/'install/NLP_BUS_2.1.0.zip');p.add_argument('--ref',default=None,help='Override pinned deployment source revision');a=p.parse_args()
    print(json.dumps(check(a.root,a.zip,a.ref),indent=2))
