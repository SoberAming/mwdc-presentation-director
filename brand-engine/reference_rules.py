"""Extract scoped brand rules and validate a held-out page against visible, attributed evidence."""
import argparse
import collections
import hashlib
import json
import posixpath
from pathlib import Path
from zipfile import ZipFile
from lxml import etree as ET

NS={"p":"http://schemas.openxmlformats.org/presentationml/2006/main","a":"http://schemas.openxmlformats.org/drawingml/2006/main","r":"http://schemas.openxmlformats.org/officeDocument/2006/relationships"}
def walk(e,path):
    return e.xpath(path,namespaces=NS) if e is not None else []
def child(e,path):
    nodes=walk(e,path)
    return nodes[0] if nodes else None
def local(e):return ET.QName(e).localname
def read(p):return json.loads(Path(p).read_text(encoding="utf-8-sig"))
def relationships(z,part):
    dirname,base=posixpath.split(part);rels=posixpath.join(dirname,"_rels",base+".rels")
    if rels not in z.namelist():return {}
    def target(t):
        return t.lstrip("/") if t.startswith("/") else posixpath.normpath(posixpath.join(dirname,t))
    return {r.get("Id"):(r.get("Type").split("/")[-1],target(r.get("Target"))) for r in ET.fromstring(z.read(rels)) if r.get("TargetMode")!="External"}
def next_part(z,part,kind):return next((t for k,t in relationships(z,part).values() if k==kind),None)
def ph(e):return child(e,"./*/p:nvPr/p:ph")
def placeholder(root,ref,idx_first):
    kind=ref.get("type","obj"); index=ref.get("idx","0")
    shapes=walk(root,"./p:cSld/p:spTree/p:sp")
    for s in shapes:
        n=ph(s)
        if n is not None and (n.get("idx","0")==index if idx_first else n.get("type","obj")==kind):return s
    return None
def sample(z,part,item,optics,canvas):
    tree=ET.fromstring(z.read(part)); matches=walk(tree,f'.//p:cNvPr[@id="{int(item["id"])}"]/../..')
    if len(matches)!=1:raise ValueError(f"Unresolved page {item['page']} object {item['id']}")
    shape=matches[0]; ref=ph(shape); chain=[(part,shape)]
    layout=next_part(z,part,"slideLayout"); master=next_part(z,layout,"slideMaster") if layout else None
    theme=next_part(z,master,"theme") if master else None
    for key,idx_first in [(layout,True),(master,False)]:
        if key and ref is not None:
            inherited=placeholder(ET.fromstring(z.read(key)),ref,idx_first)
            if inherited is not None:
                chain.append((key,inherited));ref=ph(inherited)
    values={}; sources={}
    def setonce(key,value,origin):
        if key not in values and value is not None:values[key]=value;sources[key]=origin
    size_pt=canvas
    for location,sp in chain:
        for field,path in [("shape_fill","./p:spPr/a:solidFill/*"),("line_color","./p:spPr/a:ln/a:solidFill/*")]:
            paint=child(sp,path)
            if paint is not None:setonce(field,local(paint)+":"+str(paint.get("val")),location)
        geom=child(sp,"./p:spPr/a:xfrm")
        if not walk(shape,"./ancestor::p:grpSp") and geom is not None and geom.find("a:off",NS) is not None and geom.find("a:ext",NS) is not None:
            off=geom.find("a:off",NS); ext=geom.find("a:ext",NS)
            left=int(off.get("x"))/12700;right=size_pt[0]-left-int(ext.get("cx"))/12700
            setonce("left_pt",round(left,3),location);setonce("right_margin_pt",round(right,3),location)
    if local(shape)=="pic":
        src=child(shape,"./p:blipFill/a:srcRect")
        values["crop_fraction"]={k:int(src.get(k,"0"))/100000 if src is not None else 0 for k in ["l","t","r","b"]}
        sources["crop_fraction"]=part
        if child(shape,"./p:blipFill/a:tile") is not None:values["image_mode"]="tile"
        else:values["image_mode"]="crop" if any(values["crop_fraction"].values()) else "full"
        sources["image_mode"]=part
    styles=[]
    para=child(shape,'./p:txBody/a:p');ppr=child(para,'./a:pPr')
    lvl=(int(ppr.get("lvl","0")) if ppr is not None else 0)+1
    for i,(location,sp) in enumerate(chain):
        if i==0:
            for xpath in ["./p:txBody/a:p[1]/*[self::a:r or self::a:fld][a:t][1]/a:rPr","./p:txBody/a:p[1]/a:pPr/a:defRPr"]:
                styles.extend((location,n) for n in walk(sp,xpath))
        styles.extend((location,n) for n in walk(sp,f"./p:txBody/a:lstStyle/a:lvl{lvl}pPr/a:defRPr"))
    if master:
        ph_kind=ref.get("type","obj") if ref is not None else ""
        group="titleStyle" if ph_kind in ("title","ctrTitle") else "bodyStyle" if ph_kind in ("body","obj") else "otherStyle"
        m=ET.fromstring(z.read(master))
        styles.extend((master,n) for n in walk(m,f"./p:txStyles/p:{group}/a:lvl{lvl}pPr/a:defRPr"))
    if para is not None:
        for location,n in styles:
            if n.get("sz"):setonce("font_size_pt",int(n.get("sz"))/100,location)
            for language in ["latin","ea"]:
                face=child(n,"./a:"+language)
                if face is not None:setonce("font_"+language,face.get("typeface") or None,location)
            color=child(n,"./a:solidFill/*")
            if color is not None:setonce("text_color",local(color)+":"+str(color.get("val")),location)
    if theme and para is not None:
        t=ET.fromstring(z.read(theme))
        for lang in ["ea","latin"]:
            token=values.get("font_"+lang,"")
            if token.startswith(("+mj-","+mn-")):
                group="majorFont" if token.startswith("+mj-") else "minorFont"
                face=child(t,f".//a:{group}/a:{lang}")
                if face is not None and face.get("typeface"):setonce("resolved_font_"+lang,face.get("typeface"),theme)
        color=values.get("text_color","")
        if color.startswith("schemeClr:"):
            scheme=color.split(":",1)[1]
            aliases={}
            if master:
                mapped=child(ET.fromstring(z.read(master)),"./p:clrMap")
                if mapped is not None:aliases.update(mapped.attrib)
            for scoped in [layout,part]:
                if scoped:
                    override=child(ET.fromstring(z.read(scoped)),"./p:clrMapOvr/a:overrideClrMapping")
                    if override is not None:aliases.update(override.attrib)
            c=child(t,".//a:clrScheme/a:"+aliases.get(scheme,scheme)+"/*")
            if c is not None:setonce("theme_base_color",c.get("lastClr") or c.get("val"),theme)
    optical=optics.get((item["page"],item["id"]))
    if optical and optical.get("state") in ("measured","pass","exception"):
        setonce("ink_left_pt",optical["ink_left_pt"],"render:"+part)
    return {**item,"values":values,"sources":sources,"inheritance_chain":[x for x in [part,layout,master,theme] if x]}

def extract(deck, spec, optics):
    hashvalue=hashlib.sha256(Path(deck).read_bytes()).hexdigest()
    if optics and optics["source_sha256"]!=hashvalue:raise ValueError("Render evidence belongs to a different deck")
    optical={(r["page"],r["id"]):r for r in (optics or {}).get("objects",[])}
    samples=spec["samples"]
    train={r["page"] for r in samples if r["use"]=="reference"};hold={r["page"] for r in samples if r["use"]=="holdout"}
    if len(train)<2 or not hold or train & hold:raise ValueError("At least two reference pages and a separate holdout are required")
    with ZipFile(deck) as z:
        p="ppt/presentation.xml"; tree=ET.fromstring(z.read(p)); links=relationships(z,p)
        pages=[links[r][1] for r in walk(tree,"./p:sldIdLst/p:sldId/@r:id")]
        sz=child(tree,"./p:sldSz");canvas=[int(sz.get(a))/12700 for a in ["cx","cy"]]
        if any(not 1<=int(item["page"])<=len(pages) or item["use"] not in ("reference","holdout") for item in samples):
            raise ValueError("Invalid sample page or role in selection")
        rows=[sample(z,pages[int(item["page"])-1],item,optical,canvas) for item in samples]
    grouped=collections.defaultdict(list)
    for row in rows:
        if row["use"]=="reference":grouped[(row["family"],row["role"])].append(row)
    rules=[];holds=[]
    for (family,role),refs in grouped.items():
        for fld in sorted(set().union(*(r["values"].keys() for r in refs))):
            vals=[(r,r["values"][fld]) for r in refs if fld in r["values"]]
            evidence=[{"page":r["page"],"id":r["id"],"source":r["sources"][fld],"value":v} for r,v in vals]
            vals_only=[v for _,v in vals]
            tol=float(spec.get("tolerance_pt",1.5)) if fld in ("left_pt","right_margin_pt","ink_left_pt") else 0
            consistent=all(abs(v-vals_only[0])<=tol if isinstance(v,(int,float)) else v==vals_only[0] for v in vals_only)
            status="candidate" if len({r["page"] for r,_ in vals})<2 else "consistent" if consistent else "conflict"
            rule={"family":family,"role":role,"field":fld,"status":status,"evidence":evidence}
            if status=="consistent":
                target=sum(vals_only)/len(vals_only) if isinstance(vals_only[0],(int,float)) else vals_only[0]
                rule["value"]=target
                for h in (r for r in rows if r["use"]=="holdout" and (r["family"],r["role"])==(family,role)):
                    v=h["values"].get(fld)
                    state="unverified" if v is None else "match" if (abs(v-target)<=tol if isinstance(target,(int,float)) else v==target) else "mismatch"
                    holds.append({"page":h["page"],"id":h["id"],"role":role,"field":fld,"state":state,"expected":target,"observed":v})
            rules.append(rule)
    return {"source_sha256":hashvalue,"approval":spec.get("approval","unconfirmed"),"scope":spec.get("scope","listed page families only"),"samples":rows,"rules":rules,"holdout":holds}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("deck");p.add_argument("spec");p.add_argument("out");p.add_argument("--optical")
    a=p.parse_args();result=extract(a.deck,read(a.spec),read(a.optical) if a.optical else None)
    Path(a.out).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
