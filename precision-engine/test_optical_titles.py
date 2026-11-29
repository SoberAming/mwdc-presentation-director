"""Pixel-isolation checks, including duplicated and wrapped text and stale evidence."""
import json,tempfile
from pathlib import Path
from PIL import Image,ImageDraw
from optical_titles import audit,digest,repair_spec

def run():
    with tempfile.TemporaryDirectory() as d:
        p=Path(d);deck=p/"in.pptx";deck.write_bytes(b"original local test")
        blank=Image.new("RGB",(200,110),"white")
        rows=[]
        for sid,x in [(5,20),(9,102)]:
            lines=["中英 GEO","第二行"];img=blank.copy();draw=ImageDraw.Draw(img)
            for y in [14,38]:draw.rectangle((x,y,x+43,y+11),fill="black")
            vis=f"v{sid}.png";off=f"off{sid}.png";img.save(p/vis);blank.save(p/off)
            rows.append(dict(page=1,id=sid,rect_pt=[x-2,10,48,43],native_lines=[dict(text=s,top_pt=y,height_pt=14) for s,y in zip(lines,[13,37])],text="\n".join(lines),visible=vis,erased=off,visible_sha256=digest(p/vis),erased_sha256=digest(p/off)))
        meta=dict(source_sha256=digest(deck),slide_size_pt=[200,110],objects=rows)
        (p/"optical-render.json").write_text(json.dumps(meta),encoding='utf8')
        ref=dict(objects=[dict(page=1,id=5,target_pt=28,tolerance_pt=1,art_top_pt=60),dict(page=1,id=9,exception="stage"),dict(page=2,id=8)])
        r=audit(deck,p,ref);assert [o['state'] for o in r['objects']]==['fail','exception','unverified']
        assert len(r['objects'][0]['lines'])==2 and r['objects'][0]['clearance_to_art_pt']==10
        assert r['objects'][1]['ink_left_pt']==102 and r['objects'][0]['ink_left_pt']==20
        spec=repair_spec(r,meta);assert len(spec['operations'])==1 and spec['operations'][0]['rect_pt'][0]==26
        deck.write_bytes(b"changed")
        try:audit(deck,p,ref)
        except ValueError:pass
        else:raise AssertionError("Stale deck accepted")
        deck.write_bytes(b"original local test");(p/"v5.png").write_bytes(b"stale")
        try:audit(deck,p,ref)
        except ValueError:pass
        else:raise AssertionError("Stale pixels accepted")
    print("PASS: shape-specific pixels, mixed/wrapped text, exceptions, missing selectors, correction plan, stale image and document")
if __name__=="__main__":run()
