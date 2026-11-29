"""Regression cases for provenance, master inheritance, scope and held-out matches."""
import tempfile
from pathlib import Path
from zipfile import ZipFile
from reference_rules import extract, NS

def fixture(path):
    ns=' '.join(f'xmlns:{k}="{v}"' for k,v in NS.items())
    def rels(items):
        return '<Relationships>'+''.join(f'<Relationship Id="{i}" Type="urn:demo/{k}" Target="{t}"/>' for i,k,t in items)+'</Relationships>'
    with ZipFile(path,'w') as z:
        z.writestr('ppt/presentation.xml',f'<p:presentation {ns}><p:sldIdLst>'+''.join(f'<p:sldId r:id="s{i}"/>' for i in range(1,5))+'</p:sldIdLst><p:sldSz cx="12192000" cy="6858000"/></p:presentation>')
        z.writestr('ppt/_rels/presentation.xml.rels',rels([(f's{i}','slide',f'slides/slide{i}.xml') for i in range(1,5)]))
        def sh(ph,geom='',style=''):
            return f'<p:sp><p:nvSpPr><p:cNvPr id="5"/><p:nvPr><p:ph idx="1" type="{ph}"/></p:nvPr></p:nvSpPr><p:spPr>{geom}</p:spPr><p:txBody><a:p><a:r>{style}<a:t>测量标记</a:t></a:r></a:p></p:txBody></p:sp>'
        def body(tag,sub):return f'<p:{tag} {ns}><p:cSld><p:spTree>{sub}</p:spTree></p:cSld></p:{tag}>'
        for i in range(1,5):
            style='<a:rPr sz="6000"/>' if i==4 else ''
            z.writestr(f'ppt/slides/slide{i}.xml',body('sld',sh('title',style=style)))
            z.writestr(f'ppt/slides/_rels/slide{i}.xml.rels',rels([('l','slideLayout','../slideLayouts/main.xml')]))
        z.writestr('ppt/slideLayouts/main.xml',body('sldLayout',sh('title','<a:xfrm><a:off x="825500" y="200000"/><a:ext cx="6000000" cy="550000"/></a:xfrm>')))
        z.writestr('ppt/slideLayouts/_rels/main.xml.rels',rels([('m','slideMaster','../slideMasters/main.xml')]))
        m=body('sldMaster',sh('title')).replace('</p:sldMaster>','<p:txStyles><p:titleStyle><a:lvl1pPr><a:defRPr sz="3300"><a:solidFill><a:schemeClr val="accent1"/></a:solidFill><a:ea typeface="原创测试体"/></a:defRPr></a:lvl1pPr></p:titleStyle></p:txStyles></p:sldMaster>')
        z.writestr('ppt/slideMasters/main.xml',m);z.writestr('ppt/slideMasters/_rels/main.xml.rels',rels([('t','theme','../theme/main.xml')]))
        z.writestr('ppt/theme/main.xml',f'<a:theme {ns}><a:themeElements><a:clrScheme><a:accent1><a:srgbClr val="203850"/></a:accent1></a:clrScheme></a:themeElements></a:theme>')

def run():
    with tempfile.TemporaryDirectory() as d:
        ppt=Path(d)/"test.pptx";fixture(ppt)
        rows=[dict(page=i,id=5,use="holdout" if i==3 else "reference",family="cover" if i==4 else "lecture",role="title") for i in range(1,5)]
        result=extract(ppt,{"samples":rows},None)
        by={(r["family"],r["field"]):r for r in result["rules"]}
        assert by['lecture','font_size_pt']['value']==33 and by['cover','font_size_pt']['status']=='candidate'
        assert by['lecture','font_size_pt']['evidence'][0]['source']=='ppt/slideMasters/main.xml'
        assert by['lecture','left_pt']['value']==65 and by['lecture','left_pt']['evidence'][0]['source']=='ppt/slideLayouts/main.xml'
        assert by['lecture','theme_base_color']['value']=='203850' and all(r['state']=='match' for r in result['holdout'])
        rows[-1]['family']='lecture';conf=extract(ppt,{"samples":rows},None)
        rule=next(r for r in conf['rules'] if r['field']=='font_size_pt');assert rule['status']=='conflict' and len(rule['evidence'])==3
        try:extract(ppt,{"samples":rows},{"source_sha256":"outdated"})
        except ValueError:pass
        else:raise AssertionError("Wrong render accepted")
    print("PASS: inheritance, theme, per-role scope, holdout, conflicting overrides, render binding")
if __name__=="__main__":run()
