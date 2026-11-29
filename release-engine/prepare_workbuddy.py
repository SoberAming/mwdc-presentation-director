"""Restore the skill's normal resource paths inside a new project directory."""
import argparse,hashlib,json
from pathlib import Path
import tempfile

def sha(data):return hashlib.sha256(data).hexdigest()
def safe(base,name):
    if not isinstance(name,str) or not name or Path(name).is_absolute() or '\\' in name or ':' in name or '..' in Path(name).parts:
        raise ValueError('invalid release path')
    result=(base/name).resolve()
    if not result.is_relative_to(base.resolve()):raise ValueError('invalid release path')
    return result

def restore(package,dest):
    package,dest=Path(package).resolve(),Path(dest).resolve()
    if dest.exists():raise ValueError('choose a new path for the restored copy')
    if dest.is_relative_to(package):raise ValueError('choose a project directory outside the uploaded skill')
    manifest=json.loads((package/'profile-map.json').read_text('utf8'))
    if manifest['edition']!='workbuddy':raise ValueError('unexpected package profile')
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        working=Path(tmp)/'source';working.mkdir()
        for name,entry in manifest['files'].items():
            src=safe(package,entry['file']); dst=safe(working,name); data=src.read_bytes()
            if sha(data)!=entry['sha256']:raise ValueError('release fingerprint mismatch: '+name)
            dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(data)
        working.rename(dest)
    return len(manifest['files'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--into',type=Path,required=True)
    a=p.parse_args();print(restore(Path(__file__).resolve().parents[1],a.into),'files restored')

