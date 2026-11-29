"""Measure visible title ink, isolated by hiding one native text object per paired export."""
import argparse
import hashlib
import json
import math
from pathlib import Path

from PIL import Image, ImageChops

def digest(file):
    return hashlib.sha256(Path(file).read_bytes()).hexdigest()

def read(file):
    return json.loads(Path(file).read_text(encoding="utf-8-sig"))

def check_pair(folder, obj, size_pt):
    for key in ("visible", "erased"):
        if digest(folder / obj[key]) != obj[key + "_sha256"]:
            raise ValueError("Changed render: " + obj[key])
    with Image.open(folder / obj["visible"]) as a, Image.open(folder / obj["erased"]) as b:
        if a.size != b.size or abs(a.width / a.height - size_pt[0] / size_pt[1]) > 0.005:
            raise ValueError("Canvas mismatch")
        channels = ImageChops.difference(a.convert("RGB"), b.convert("RGB")).split()
        mask = ImageChops.lighter(ImageChops.lighter(channels[0], channels[1]), channels[2]).point(lambda v: 255 if v >= 24 else 0)
    sx, sy = mask.width / size_pt[0], mask.height / size_pt[1]
    x,y,w,h = obj["rect_pt"]
    native = [line for line in obj.get("native_lines", []) if line["text"].strip()]
    # Each line's own native half-way boundary permits ascenders and punctuation.
    regions = []
    for line in native:
        center = (line["top_pt"] + line["height_pt"] / 2) * sy
        regions.append([center, line["text"].strip()])
    if "".join(str(obj.get("text","")).split()) != "".join("".join(net[1].split()) for net in regions):
        return {"state":"unverified","reason":"Native line text and the complete object text disagree"}
    if not regions or any(a[0]>=b[0] for a,b in zip(regions,regions[1:])):
        return {"state":"unverified", "reason":"Renderer did not expose distinct lines"}
    ink = mask.getbbox()
    if not ink:
        return {"state":"unverified", "reason":"No visible text pixels"}
    # Distant pixels indicate a shift, animation or a non-identical control export.
    outside = ink[0] < (x-8)*sx or ink[1] < (y-12)*sy or ink[2] > (x+w+8)*sx or ink[3] > (y+h+12)*sy
    if outside:
        return {"state":"unverified", "reason":"Differences extend outside the selected text object"}
    cuts=[ink[1]]+[round((a[0]+b[0])/2) for a,b in zip(regions,regions[1:])]+[ink[3]]
    lines=[]
    for k,(_,text) in enumerate(regions):
        top=max(ink[1],cuts[k]); bottom=min(ink[3],cuts[k+1])
        if bottom<=top:return {"state":"unverified","reason":"Text-to-line positions inconsistent"}
        box=mask.crop((0,top,mask.width,bottom)).getbbox()
        if not box:return {"state":"unverified","reason":"Visible line missing"}
        rect=[box[0]/sx,(box[1]+top)/sy,box[2]/sx,(box[3]+top)/sy]
        lines.append({"text":text,"ink_ltrb_pt":[round(n,3) for n in rect]})
    return {"state":"measured", "lines":lines, "ink_left_pt":lines[0]["ink_ltrb_pt"][0], "units":"points at 72/in"}

def audit(deck, folder, spec):
    folder=Path(folder)
    meta=read(folder/"optical-render.json")
    if digest(deck)!=meta["source_sha256"]: raise ValueError("Stale deck/render pair")
    rows={(o["page"],o["id"]):o for o in meta["objects"]}
    if len(rows)!=len(meta["objects"]): raise ValueError("Duplicate object in render receipt")
    unresolved={(r["page"],r["id"]):r["reason"] for r in meta.get("unresolved",[])}
    results=[]
    for ref in spec["objects"]:
        key=ref["page"],ref["id"]; row={"page":key[0],"id":key[1],"family":ref.get("family","unspecified")}
        if key not in rows: row.update(state="unverified",reason=unresolved.get(key,"Page/object missing from render"))
        else:
            obj=rows[key]; row.update(check_pair(folder,obj,meta["slide_size_pt"]))
            if row["state"]=="measured":
                if "art_top_pt" in ref: row["clearance_to_art_pt"]=round(ref["art_top_pt"]-row["lines"][-1]["ink_ltrb_pt"][3],3)
                if "exception" in ref:
                    if not str(ref["exception"]).strip():raise ValueError("Exception requires a reason")
                    row.update(state="exception",reason=ref["exception"])
                elif "target_pt" in ref:
                    target=float(ref["target_pt"]); tol=float(ref["tolerance_pt"])
                    if not math.isfinite(target) or not math.isfinite(tol) or tol<=0: raise ValueError("Invalid optical target")
                    row.update(target_pt=target,tolerance_pt=tol,offset_pt=round(row["ink_left_pt"]-target,3))
                    row["state"]="pass" if abs(row["offset_pt"])<=tol else "fail"
        results.append(row)
    return {"source_sha256":meta["source_sha256"],"objects":results,
            "result":"review" if not results or any(r["state"] in ("fail","unverified") for r in results) else "measured"}

def repair_spec(result, meta, threshold_pt=0.5):
    """Translate measured ink offsets into right-edge-preserving native place operations."""
    if result["source_sha256"]!=meta["source_sha256"]:raise ValueError("Source hash mismatch")
    if not 0 <= threshold_pt <= 5: raise ValueError("Threshold outside 0–5 pt")
    by_id={(r["page"],r["id"]):r for r in meta["objects"]}
    operations=[]
    for row in result["objects"]:
        if row["state"] not in ("pass","fail") or abs(row["offset_pt"])<=threshold_pt:continue
        ref={"page":row["page"],"id":row["id"]}
        amount=-row["offset_pt"]
        x,y,w,h=by_id[row["page"],row["id"]]["rect_pt"]
        if w-amount<=0:raise ValueError("Required correction would collapse the text box")
        operations.append({"kind":"place","label":"optical title correction","items":[ref],"rect_pt":[x+amount,y,w-amount,h]})
    return {"source_sha256":result["source_sha256"],"operations":operations}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("deck");p.add_argument("renders");p.add_argument("spec");p.add_argument("out");p.add_argument("--repair-spec",help="Optional input to precision.py plan; inspect the selected IDs before applying")
    a=p.parse_args();result=audit(a.deck,a.renders,read(a.spec))
    Path(a.out).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    if a.repair_spec:
        plan=repair_spec(result,read(Path(a.renders)/"optical-render.json"))
        Path(a.repair_spec).write_text(json.dumps(plan,ensure_ascii=False,indent=2),encoding="utf-8")
    raise SystemExit(result["result"]=="review")

