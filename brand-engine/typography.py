#!/usr/bin/env python3
"""Exact local font matching and optional cmap/weight/embedding metadata inspection. No downloads or font files exported."""
import argparse, hashlib, json, os, re, shutil, struct, subprocess, unicodedata
from pathlib import Path
ROOT=Path(__file__).resolve().parent
CAT=json.loads((ROOT/'font-catalog.json').read_text(encoding='utf8'))
FAMILIES={f['id']:f for f in CAT['families']}
ROLES={'hero':('title',46,700),'title':('title',32,700),'subtitle':('body',22,400),'body':('body',20,400),'label':('body',15,400),'footnote':('body',11,400),'number':('title',48,700)}

def norm(s):return re.sub(r'\s+',' ',s.strip()).casefold()
def font_family_names(font):
    names = set()
    for record in font['name'].names:
        if record.nameID not in (1, 16):
            continue
        try:
            value = record.toUnicode().strip()
        except (UnicodeError, LookupError):
            continue
        if value:
            names.add(value)
    return sorted(names)

def check_preferences(data):
    """Validate role -> script -> ordered list of exact local family names."""
    if not isinstance(data, dict):
        raise ValueError('preferences must be a role-keyed JSON object')
    for role, scripts in data.items():
        if role not in ROLES or not isinstance(scripts, dict):
            raise ValueError(f'invalid preferences for role {role!r}')
        for script, names in scripts.items():
            if script not in ('cjk', 'latin') or not isinstance(names, list):
                raise ValueError(f'{role}.{script} must be an array of exact family names')
            if not all(isinstance(s, str) and s.strip() for s in names):
                raise ValueError(f'{role}.{script} contains an invalid family name')
    return data
def load_font(path,index=0):
    from fontTools.ttLib import TTFont
    return TTFont(path,fontNumber=int(index)&65535,lazy=True)

def sfnt_names(parser):
    """Read Unicode family aliases and style from a ReportLab SFNT directory."""
    table = parser.get_table('name')
    _, count, start = struct.unpack_from('>3H', table)
    names, styles = set(), set()
    for i in range(count):
        platform, encoding, _, key, size, offset = struct.unpack_from('>6H', table, 6+12*i)
        if key not in (1, 2, 16, 17):
            continue
        codec = 'utf-16-be' if platform == 0 or (platform == 3 and encoding in (0, 1, 10)) else 'mac_roman' if (platform, encoding) == (1, 0) else None
        if not codec:
            continue
        value = table[start+offset:start+offset+size].decode(codec).strip()
        if value:
            (names if key in (1,16) else styles).add(value)
    return sorted(names), ' '.join(sorted(styles))

def reportlab_faces(path):
    from reportlab.pdfbase.ttfonts import TTFontParser
    first = TTFontParser(str(path))
    for index in range(getattr(first, 'numSubfonts', 1)):
        parser = first if index == 0 else TTFontParser(str(path), subfontIndex=index)
        names, style = sfnt_names(parser)
        if names:
            yield {'file': str(path), 'index': index, 'names': names, 'style': style}

def inventory(dirs=()):
    rows=[]
    if shutil.which('fc-list'):
        p=subprocess.run(['fc-list','--format=%{file}\t%{index}\t%{family}\t%{style}\n'],capture_output=True,text=True,encoding='utf8',errors='replace',timeout=30,check=True)
        for line in p.stdout.splitlines():
            v=line.split('\t');
            if len(v)!=4 or not Path(v[0]).is_file():continue
            try:idx=int(v[1] or 0)
            except ValueError:continue
            rows.append({'file':v[0],'index':idx,'names':v[2].split(','),'style':v[3]})
    ds=list(map(Path,dirs))
    if os.name=='nt':
        ds.extend([Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts',Path(os.environ.get('LOCALAPPDATA',''))/'Microsoft/Windows/Fonts'])
    if not rows and not ds and os.name=='posix':
        ds=[Path('/System/Library/Fonts'),Path('/Library/Fonts'),Path.home()/'Library/Fonts']
    for d in ds:
        if not d.is_dir():continue
        for path in d.rglob('*'):
            if path.suffix.lower() not in ('.ttf','.otf','.ttc','.otc'):continue
            try:
                from fontTools.ttLib import TTCollection
                if path.suffix.lower() in ('.ttc','.otc'):
                    col=TTCollection(str(path),lazy=True);n=len(col.fonts);col.close()
                else:n=1
                for i in range(n):
                    with load_font(str(path),i) as f:
                        names=font_family_names(f)
                        if names:rows.append({'file':str(path),'index':i,'names':names,'style':f['name'].getDebugName(2) or ''})
            except ImportError:
                try:
                    rows.extend(reportlab_faces(path))
                except Exception:
                    continue
            except Exception:continue
    return list({(r['file'],r['index']):r for r in rows}.values())

def chars(text,script):
    # Latin/digits use separate font; Han, full-width punctuation, Kana/Hangul and non-ASCII other symbols use CJK candidate.
    return {ord(c) for c in text if not c.isspace() and unicodedata.category(c) not in ('Cc','Cf') and ((ord(c)<128 or 'LATIN' in unicodedata.name(c,''))==(script=='latin'))}

def inspect_face(row,points):
    try:
        with load_font(row['file'],row['index']) as f:
            cmap=f.getBestCmap() or {};os2=f.get('OS/2');ft=int(os2.fsType) if os2 else None;w=int(os2.usWeightClass) if os2 else None
            axes={a.axisTag:[a.minValue,a.defaultValue,a.maxValue] for a in f['fvar'].axes} if 'fvar' in f else {}
            return {'coverage':'checked','missing':[f'U+{p:04X}' for p in sorted(points-set(cmap))],'weight':w,'fsType':ft,'variable_axes':axes,'version':f['name'].getDebugName(5),'embedded_license_metadata':f['name'].getDebugName(13),'embedding_hint':'restricted' if ft is not None and ft&2 else 'preview-print' if ft is not None and ft&4 else 'editable-flag' if ft is not None and ft&8 else 'installable-flag' if ft==0 else 'review','no_subsetting':bool(ft is not None and ft&256),'bitmap_only':bool(ft is not None and ft&512)}
    except ImportError:
        try:
            from reportlab.pdfbase.ttfonts import TTFontFile, TTFontParser
            parser = TTFontParser(row['file'], subfontIndex=row['index'])
            if 'fvar' in parser.table:
                return {'coverage':'unknown','missing':None,'weight':None,'fsType':None,'variable_axes':{},'error':'variable_font_requires_FontTools'}
            os2 = parser.get_table('OS/2')
            weight, _, fs_type = struct.unpack_from('>3H', os2, 4)
            font = TTFontFile(row['file'], subfontIndex=row['index'])
            missing=[f'U+{p:04X}' for p in sorted(points) if not font.charToGlyph.get(p)]
            return {'coverage':'checked','missing':missing,'weight':weight,'fsType':fs_type,'variable_axes':{},'reader':'ReportLab','no_subsetting':bool(fs_type&256),'bitmap_only':bool(fs_type&512)}
        except Exception as e:
            return {'coverage':'unknown','missing':None,'weight':None,'fsType':None,'variable_axes':{},'error':type(e).__name__}
    except Exception as e:return {'coverage':'unknown','missing':None,'weight':None,'fsType':None,'variable_axes':{},'error':type(e).__name__}

def choose(candidates,rows,points,weight,locked=None,preferred=()):
    # exact names only; fc-match fallback is deliberately not used
    options=[]
    if locked:options.append((None,[locked]))
    else:
        catalog_by_name = {norm(name): family for family in FAMILIES.values() for name in family['names']}
        options.extend((catalog_by_name.get(norm(name)), [name.strip()]) for name in preferred)
        options.extend((FAMILIES[i],FAMILIES[i]['names']) for i in candidates)
    for family,names in options:
        found=[]
        for row in rows:
            name=next((n for n in names if norm(n) in {norm(x) for x in row['names']}),None)
            if not name:continue
            meta=inspect_face(row,points)
            if meta['coverage']!='checked' or meta['missing']:continue
            if meta['variable_axes']:continue # conservative PPT static-face default
            if 'italic' in row['style'].lower() or 'oblique' in row['style'].lower():continue
            w=meta['weight']
            if w is None or (weight>=600 and w<600) or (weight<600 and not 350<=w<=550):continue
            found.append((abs(w-weight),name,row,meta))
        if found:
            _,name,row,meta=min(found,key=lambda x:(x[0],x[1],x[2]['file']))
            return {'status':'installed_glyphs_checked','family':name,'requested_weight':weight,'actual_weight':meta['weight'],'file_sha256':hashlib.sha256(Path(row['file']).read_bytes()).hexdigest(),'face_index':row['index'],'font_license_candidate':family['license'] if family else None,'license_url':family['license_url'] if family else None,'rights_status':'needs_exact_file_provenance_review','metadata':meta}
    return {'status':'blocked_locked_font' if locked else 'no_verified_static_face','requested_weight':weight,'locked_family':locked,'missing_or_unverified':True,'candidates':[x for _,ns in options for x in ns]}

def plan(style,texts,rows,locks=None,approved_hashes=(),preferences=None,weights=None):
    profile=CAT['profiles'][style];locks=locks or {};approved=set(approved_hashes);out={}
    preferences = check_preferences({} if preferences is None else preferences)
    for role,(kind,size,w) in ROLES.items():
        role_config=profile.get('roles',{}).get(role,{})
        size=role_config.get('size_pt',size);w=(weights or {}).get(role,role_config.get('weight',w))
        text=texts.get(role,'品牌表达 · 业务增长 0123456789 ABC % ¥')
        pair={}
        for script in ('cjk','latin'):
            points=chars(text,script)
            if not points:
                pair[script]={'status':'not_required'};continue
            candidates=role_config.get(script,profile[f'{script}_{kind}'])
            locked=locks.get(f'{script}_{role}',locks.get(f'{script}_{kind}'))
            preferred = preferences.get(role, {}).get(script, [])
            if preferred:
                v = choose(candidates,rows,points,w,locked,preferred=preferred)
                source = 'no_verified_face'
                if locked:
                    source = 'brand_lock'
                elif 'family' in v:
                    source = 'reference' if norm(v['family']) in {norm(n) for n in preferred} else 'profile_fallback'
                v['preference'] = {'requested': preferred, 'selection': source}
            else:
                v = choose(candidates,rows,points,w,locked)
            if v.get('file_sha256') in approved:v['rights_status']='operator_confirmed_exact_file' # caller verifies, not legal determination
            pair[script]=v
        out[role]={'size_pt':size,'weight':w,'sample':text,'fonts':pair}
    return {'version':'1.4','style_id':style,'roles':out,'limits':['Sample cmap checks are not proof of complex-script shaping or final layout; supply actual per-role text.','Use original licensed files installed locally; no binaries shipped or generated. Brand-locked fonts missing => blocked, ask/record substitution rather than silently changing.','OS/2 fsType is technical metadata, not a license determination. Never promise embedding.','Static face preferred. If no candidate, verify and authorize alternate font and rerender; no invented font name.']}

def apply_to_tokens(tokens,font_plan):
    """Single canonical token object; retain old keys for existing consumers."""
    tokens["typography"]["role_plan"] = font_plan["roles"]
    tokens["typography"]["status"] = "per-role plan; check provenance and rendering before final"
    chosen=[f.get("family") for r in font_plan["roles"].values() for f in r["fonts"].values() if f.get("family")]
    tokens["typography"]["font_candidates"]=list(dict.fromkeys(chosen))
    return tokens

def set_run_font(run,cjk,latin,weight=400):
    # Explicit OOXML East Asian + Latin font assignment; original text stays editable.
    from pptx.oxml.xmlchemy import OxmlElement
    from pptx.oxml.ns import qn
    run.font.name=latin or cjk;run.font.bold=weight>=600;rpr=run._r.get_or_add_rPr()
    for tag,face in [('a:latin',latin or cjk),('a:ea',cjk or latin)]:
        for old in list(rpr.findall(qn(tag))):rpr.remove(old)
        node=OxmlElement(tag);node.set('typeface',face);rpr.append(node)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--style',default='enterprise-tech',choices=list(CAT['profiles']));p.add_argument('--texts',type=Path,help='JSON role->actual text');p.add_argument('--font-dir',action='append',default=[]);p.add_argument('--locks',type=Path,help='JSON script_kind->exact approved font family');p.add_argument('--approved-hashes',type=Path,help='JSON array of operator-confirmed font hashes');p.add_argument('--tokens',type=Path,help='Existing canonical design-tokens JSON; merges role plan into this object');p.add_argument('--out',type=Path,required=True)
    p.add_argument('--preferences',type=Path,help='JSON role -> cjk/latin -> exact reference families, in preference order')
    a=p.parse_args();load=lambda p,d:json.loads(p.read_text(encoding='utf-8-sig')) if p else d
    preferences = check_preferences(load(a.preferences, {}))
    result=plan(a.style,load(a.texts,{}),inventory(a.font_dir),load(a.locks,{}),load(a.approved_hashes,[]),preferences);result=apply_to_tokens(load(a.tokens,{}),result) if a.tokens else result;a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8');print(a.out)
if __name__=='__main__':main()
