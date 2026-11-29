"""Build a full skill and a shallow WorkBuddy upload from a declared, reviewed source inventory."""
import argparse
from pathlib import Path,PurePosixPath
import json
import re
from io import BytesIO
from zipfile import ZipFile,ZIP_DEFLATED,ZipInfo
from prepare_workbuddy import sha

LIMIT=3_000_000
NUMERIC_VERSION = re.compile(r'(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)')
SKILL_ID = 'mwdc-presentation-director'
DISPLAY_ZH = 'PPT视觉总监'
DISPLAY_EN = 'PPT Visual Director'
DESCRIPTION_ZH = ('由Sober阿铭开发。制作、优化和审阅可编辑的 PowerPoint，从每页的阅读焦点安排字体、图文空间、背景与配色，'
                  '按内容选择逻辑图和图标，校准图注、留白与表格对齐，编排讲解动画并检查成稿。')
DESCRIPTION_EN = ('Create and refine editable PowerPoint slides. Set type, visual proportions, backgrounds and colors '
                  'around each page’s reading focus. Choose diagrams and icons, align tables and captions, and review native animation and pacing across slides.')
ENTRY_FIELDS = {
    'name': SKILL_ID,
    'display_name': DISPLAY_ZH,
    'display_name_zh': DISPLAY_ZH,
    'display_name_en': DISPLAY_EN,
    'description': DESCRIPTION_ZH,
    'description_zh': DESCRIPTION_ZH,
    'description_en': DESCRIPTION_EN,
    'author': 'Sober阿铭',
}
def source_files(root):
    return {p.relative_to(root).as_posix():p for p in root.rglob('*') if p.is_file() and '__pycache__' not in p.parts and p.suffix not in {'.pyc','.pyo'}}

def license_gate(record):
    if record['origin'] in ('original','inherited') and record.get('basis'):return
    if record['origin']=='third-party' and all(record.get(k) for k in ('source','version','license','basis')) and record.get('redistribution') is True:return
    raise ValueError('file lacks recorded redistribution basis')

def shortened(name):
    p=PurePosixPath(name)
    if len(p.parts)<=2:return name
    return p.parts[0]+'/'+'~'.join(p.parts[1:])

def bundle(entries):
    stream=BytesIO()
    with ZipFile(stream,'w') as z:
        for n,data in sorted(entries.items()):
            i=ZipInfo(n,(2026,11,28,0,0,0));z.writestr(i,data,compress_type=ZIP_DEFLATED,compresslevel=9)
    return stream.getvalue()

def validate_workbuddy_version(version, previous=None):
    current = NUMERIC_VERSION.fullmatch(version or '')
    if current is None:
        raise ValueError('WorkBuddy upload version must use three numbers without a suffix, such as 2.1.6')
    if previous is not None:
        published = NUMERIC_VERSION.match(previous)
        if published is None or (published.end() < len(previous) and previous[published.end()] not in '-+'):
            raise ValueError('Expected the current WorkBuddy version as shown by the publishing platform')
        if tuple(map(int, current.groups())) <= tuple(map(int, published.groups())):
            raise ValueError(f'WorkBuddy upload version {version} must exceed the numeric part of {previous}')
    return version


def validate_entry(archive, *, previous_version=None):
    """Check our published bilingual release header against the resolved root member."""
    candidates = [p for p in archive.namelist() if p.casefold() == 'skill.md']
    if candidates != ['SKILL.md']:
        raise ValueError('WorkBuddy upload must contain one root SKILL.md')
    lines = archive.read('SKILL.md').decode('utf-8-sig').splitlines()
    if not lines or lines[0] != '---' or '---' not in lines[1:]:
        raise ValueError('root SKILL.md lacks YAML frontmatter')
    values = {}
    # This packager emits a flat mapping of single-line strings. Check its own output
    # without requiring a YAML library in a lightweight host.
    for line in lines[1:lines.index('---', 1)]:
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        key, sep, value = line.partition(':')
        key, value = key.strip(), value.strip()
        if not sep or not key:
            raise ValueError('invalid field in WorkBuddy release header')
        if key in values:
            raise ValueError('duplicate WorkBuddy release field: '+key)
        if value.startswith('"'):
            value = json.loads(value)
        elif value.startswith("'") and value.endswith("'"):
            value = value[1:-1].replace("''", "'")
        if not isinstance(value, str) or not value.strip():
            raise ValueError('empty WorkBuddy release field: '+key)
        values[key] = value
    for key, expected in ENTRY_FIELDS.items():
        if values.get(key) != expected:
            raise ValueError('missing or incorrect WorkBuddy release field: '+key)
    version = validate_workbuddy_version(values.get('version'), previous_version)
    if 'profile-map.json' in archive.namelist():
        manifest = json.loads(archive.read('profile-map.json'))
        if manifest.get('version') != version:
            raise ValueError('WorkBuddy entry version differs from profile-map.json')
    return values

def validate_workbuddy(data, *, check_entry=False, previous_version=None):
    """Count all expanded ZIP members. A release also checks the final root entry."""
    with ZipFile(BytesIO(data)) as archive:
        unpacked = sum(member.file_size for member in archive.infolist())
        if unpacked >= LIMIT:
            raise ValueError(f'WorkBuddy ZIP unpacked size is {unpacked:,} bytes; it must be below {LIMIT:,} bytes')
        if len(data) > LIMIT:
            raise ValueError('WorkBuddy ZIP exceeds 3,000,000 bytes')
        if check_entry or previous_version is not None:
            validate_entry(archive, previous_version=previous_version)
    return unpacked

def workbuddy_entry(original, version, source_version=None):
    _,_,body=original.decode('utf-8-sig').split('---',2)
    fields = '\n'.join(key+': '+val for key,val in ENTRY_FIELDS.items())
    header = '---\n'+fields+'\nversion: '+json.dumps(version,ensure_ascii=False)+'\n---\n\n'
    intro="""
# PPT视觉总监 · WorkBuddy 轻量版

从本页链接可以阅读适配浅层目录的说明。遇到正文里的原始路径，可在 `profile-map.json` 的 `files` 中查找。条目中的 `view` 指向可阅读的版本，`file` 指向可还原的原始文件。只有 `file` 的条目可直接打开该文件。

使用脚本时，在解压目录运行下例。第一种写法将工具的原始相对路径传给代理；使用项目素材、计划或输出文件时，把这些项目路径写为绝对路径。需要连续操作时用第二种写法，在项目内新建一份目录结构完整的本地副本，再从该副本执行规则里的命令。

```sh
python release-engine/run_workbuddy.py scripts/find_model.py --family F15 --limit 1
python release-engine/prepare_workbuddy.py --into "<项目目录下的新技能副本>"
```

轻量发行保留规则、脚本、关系图谱与可编辑示例。部分历史预览图可用随附的 PPT 重新渲染。各版本实际省略的演示和图片列在 `profile-map.json` 的 `omitted_examples`。
"""
    if source_version and source_version != version:
        heading = '# PPT视觉总监 · WorkBuddy 轻量版\n'
        channel = f'\nWorkBuddy 发布版本 {version}，对应完整版 {source_version}。\n'
        intro = intro.replace(heading, heading + channel, 1)
    return (header+intro.lstrip('\n')+body[body.find('\n',body.find('# '))+1:]).encode('utf8')

def generate(root, records, version, *, workbuddy_version=None, previous_workbuddy_version=None):
    upload_version = validate_workbuddy_version(
        version if workbuddy_version is None else workbuddy_version, previous_workbuddy_version)
    sources=source_files(root)
    if set(records)!=set(sources):raise ValueError('unreviewed, stale or missing files in release inventory')
    full={};light={};mapping={};omitted=[]
    for name,p in sorted(sources.items()):
        record=records[name];data=p.read_bytes()
        if sha(data)!=record['sha256']:raise ValueError('source changed: '+name)
        license_gate(record)
        full['mwdc-presentation-director/'+name]=data
        if record.get('lite') is False:
            if not name.startswith('examples/') or p.suffix not in {'.png','.jpg','.pptx','.pdf'}:
                raise ValueError('a non-example file was removed from lite: '+name)
            omitted.append(name);continue
        slot='release-engine/canonical-entry.md' if name=='SKILL.md' else shortened(name)
        if slot in light:raise ValueError('two files mapped to '+slot)
        light[slot]=data;mapping[name]={'file':slot,'sha256':sha(data)}
    light['SKILL.md']=workbuddy_entry(sources['SKILL.md'].read_bytes(), upload_version, version)
    light['profile-map.json']=json.dumps({'version':upload_version,'source_version':version,'edition':'workbuddy',
                                         'files':mapping,'omitted_examples':omitted},ensure_ascii=False,separators=(',',':')).encode()
    if any(len(PurePosixPath(n).parts)>2 for n in light):raise ValueError('directory limit exceeded')
    from workbuddy_links import project_links
    light=project_links(light)
    a,b=bundle(full),bundle(light)
    unpacked = validate_workbuddy(b, check_entry=True, previous_version=previous_workbuddy_version)
    return a,b,{'version':version,'workbuddy_version':upload_version,'full_files':len(full),'workbuddy_files':len(light),'full_size':len(a),'workbuddy_size':len(b),'omitted_examples':omitted,
               'workbuddy_unpacked_size':unpacked, 'full_sha256':sha(a),'workbuddy_sha256':sha(b),'source_files':records}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('inventory',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--workbuddy-version', help='Numeric version for the upload when it differs from the full version')
    p.add_argument('--previous-workbuddy-version', help='Latest version shown by the publishing platform')
    a=p.parse_args()
    meta=json.loads(a.inventory.read_text('utf8'));root=Path(__file__).resolve().parents[1]
    try:
        x,y,receipt=generate(root,meta['files'],meta['version'],workbuddy_version=a.workbuddy_version,
                             previous_workbuddy_version=a.previous_workbuddy_version)
    except ValueError as error:
        p.error(str(error))
    a.output.mkdir(exist_ok=False,parents=True);(a.output/'full.zip').write_bytes(x);(a.output/'workbuddy.zip').write_bytes(y);(a.output/'profiles.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2),'utf8')

