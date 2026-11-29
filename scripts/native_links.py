"""Build and verify editable PowerPoint connections between named, top-level nodes."""
import argparse
import json
import math
import os
import re
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile

from pptx_audit import NS, TRUE, arrows

PT = 12700
PORTS = {"top": (0, 0, -1), "left": (1, -1, 0), "bottom": (2, 0, 1), "right": (3, 1, 0)}
STRAIGHT = {"line", "straightConnector1"}
ELBOW = {"bentConnector2", "bentConnector3"}
DASHES = {"solid", "dash", "dot", "dashDot", "lgDash", "lgDashDot", "lgDashDotDot", "sysDash", "sysDot", "sysDashDot", "sysDashDotDot"}
TOLERANCE_PT = 1.25  # Office can save a zero-span bent axis as one point.


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1]


def point_delta(a, b):
    return a[0] - b[0], a[1] - b[1]


def named(shape):
    prop = shape.find("*/p:cNvPr", NS)
    if prop is None:
        raise ValueError("missing nonvisual shape identity")
    return prop


def axes(shape):
    xf = shape.find("p:spPr/a:xfrm", NS)
    if xf is None:
        raise ValueError("a local shape transform is required")
    off, ext = xf.find("a:off", NS), xf.find("a:ext", NS)
    x, y, w, h = [int(el.attrib[key]) / PT for el, key in ((off,"x"),(off,"y"),(ext,"cx"),(ext,"cy"))]
    return xf, (x, y, w, h)


def port(shape, side):
    if named(shape).get("hidden") in TRUE:
        raise ValueError("the attached node is hidden")
    fill_off = transparent_paint(shape.find("p:spPr",NS))
    line_off = transparent_paint(shape.find("p:spPr/a:ln",NS))
    visible_text = any((item.text or "").strip() for item in shape.findall(".//a:t",NS))
    if fill_off and line_off and not visible_text:
        raise ValueError("an invisible helper cannot serve as the semantic node")
    xf, (x, y, w, h) = axes(shape)
    geom = shape.find("p:spPr/a:prstGeom", NS)
    if (geom is None or geom.get("prst") not in {"rect", "roundRect", "ellipse", "diamond"}
            or int(xf.get("rot", 0)) % 21600000 or xf.get("flipH") in TRUE or xf.get("flipV") in TRUE or min(w,h) <= 0):
        raise ValueError("use a top-level, unrotated rectangular, rounded, elliptical or diamond node with its standard ports")
    _, u, v = PORTS[side]
    return (x + w*(1+u)/2, y + h*(1+v)/2)


def transparent_paint(element):
    if element is None:
        return False
    if element.find("a:noFill",NS) is not None:
        return True
    color = element.find("a:solidFill/*",NS)
    if color is None:
        return False
    # A later modulation/offset could alter the effective alpha again.
    changes = [tag for tag in color if tag.tag.split("}")[-1] in {"alpha","alphaOff","alphaMod"}]
    return bool(changes) and changes[-1].tag == "{%s}alpha"%NS["a"] and changes[-1].get("val") == "0"


def site_index(shape, side):
    geom = shape.find("p:spPr/a:prstGeom", NS)
    if geom is None:
        raise ValueError("unsupported binding target geometry")
    index = PORTS[side][0]
    # Ellipses interleave diagonal sites between their four cardinal sites.
    return index * 2 if geom.get("prst") == "ellipse" else index


def preset_path(shape):
    xf, (x, y, w, h) = axes(shape)
    geom = shape.find("p:spPr/a:prstGeom", NS)
    kind = geom.get("prst") if geom is not None else None
    if kind in STRAIGHT:
        points = [(0,0), (w,h)]
    elif kind == "bentConnector2":
        points = [(0,0), (w,0), (w,h)]
    elif kind == "bentConnector3":
        gd = geom.find('a:avLst/a:gd[@name="adj1"]', NS)
        formula = gd.get("fmla", "") if gd is not None else "val 50000"
        if not re.fullmatch(r"val -?\d+", formula):
            raise ValueError("unsupported elbow adjustment expression")
        rail = w * int(formula.split()[1]) / 100000
        points = [(0,0), (rail,0), (rail,h), (w,h)]
    else:
        raise ValueError(f"unsupported connector preset {kind!r}; inspect the actual route")
    angle = math.radians(int(xf.get("rot",0))/60000)
    c, s = math.cos(angle), math.sin(angle)
    world = []
    for px, py in points:
        dx = (w/2-px) if xf.get("flipH") in TRUE else (px-w/2)
        dy = (h/2-py) if xf.get("flipV") in TRUE else (py-h/2)
        world.append((x+w/2+dx*c-dy*s, y+h/2+dx*s+dy*c))
    return kind, world


def validate_spec(spec):
    if spec.get("connection") != "native":
        raise ValueError("this builder/auditor expects only native entries; audit mixed manifests with pptx_audit.py")
    for key in ("edge","from","to","meaning"):
        if not isinstance(spec.get(key),str) or not spec[key].strip():
            raise ValueError(f"expected {key} text")
    if len({spec["edge"],spec["from"],spec["to"]}) != 3:
        raise ValueError("the connector and its two nodes need distinct names")
    if type(spec.get("directed")) is not bool or spec.get("route") not in {"straight","elbow"}:
        raise ValueError("declare boolean directed and route straight/elbow")
    if any(spec.get(k) not in PORTS for k in ("from_port","to_port")):
        raise ValueError("declare the port at each end (top/left/bottom/right)")
    if "clearance_pt" in spec:
        value = spec["clearance_pt"]
        if spec["route"]!="elbow" or spec["from_port"]!=spec["to_port"] or type(value) not in (float,int) or not math.isfinite(value) or value <= 0:
            raise ValueError("clearance_pt is a positive outside rail distance for a same-side elbow")


def check_link(spec, edge, source, target):
    """Shared with pptx_audit; works with either stdlib or lxml elements."""
    validate_spec(spec)
    if edge.tag != "{%s}cxnSp" % NS["p"]:
        raise ValueError("expected a native connector (p:cxnSp)")
    if named(edge).get("hidden") in TRUE:
        raise ValueError("declared connector is hidden")
    props = edge.find("p:nvCxnSpPr/p:cNvCxnSpPr", NS)
    if props is None:
        raise ValueError("missing connection references")
    refs = []
    for key in ("stCxn","endCxn"):
        sites = props.findall("a:"+key, NS)
        if len(sites) != 1:
            raise ValueError("both ends must attach to actual nodes")
        refs.append((sites[0].get("id"), sites[0].get("idx")))
    a, b = spec["from_port"], spec["to_port"]
    expected = [(named(source).get("id"),str(site_index(source,a))), (named(target).get("id"),str(site_index(target,b)))]
    reverse = refs == expected[::-1]
    if refs != expected and not reverse:
        raise ValueError("attached node IDs or ports differ from the declared nodes")
    head, tail = arrows(edge)
    if (head,tail) != ((reverse,not reverse) if spec["directed"] else (False,False)):
        raise ValueError("arrowhead must match declared direction; association has no arrowheads")
    line = edge.find("p:spPr/a:ln", NS)
    if line is not None and (line.get("w") == "0" or transparent_paint(line)):
        raise ValueError("declared connector has no visible stroke")
    kind, points = preset_path(edge)
    if (kind in ELBOW) != (spec["route"] == "elbow"):
        raise ValueError(f"expected {spec['route']}, found {kind}")
    if reverse:
        points.reverse()
    if max(math.dist(points[0], port(source,a)), math.dist(points[-1],port(target,b))) > TOLERANCE_PT:
        raise ValueError("drawn connector endpoints do not land on the declared ports")
    if dot(point_delta(points[1],points[0]), PORTS[a][1:]) <= 0.01 or dot(point_delta(points[-2],points[-1]), PORTS[b][1:]) <= 0.01:
        raise ValueError("route enters or exits through a node interior, or has no visible segment at a port")
    if kind in ELBOW:
        for p, q in zip(points, points[1:]):
            dx, dy = point_delta(q,p)
            if min(abs(dx),abs(dy)) > .05 or math.hypot(dx,dy) < .05:
                raise ValueError("the declared orthogonal route contains a diagonal or empty segment")
    if "clearance_pt" in spec:
        outward = PORTS[a][1:]
        extent = max(dot(p,outward) for p in points)
        boundary = max(dot(port(source,a),outward),dot(port(target,b),outward))
        if abs(extent - boundary - spec["clearance_pt"]) > TOLERANCE_PT:
            raise ValueError("outer rail differs from the declared clearance")
    return {"slide":spec["slide"],"edge":spec["edge"],"from":spec["from"],"to":spec["to"],
            "directed":spec["directed"],"preset":kind,"path_pt":[[round(x,3),round(y,3)] for x,y in points]}


def attribute(tag, key):
    return "{%s}%s" % (NS[tag], key)


def ensure(parent, prefix, tag):
    name = attribute(prefix,tag)
    obj = parent.find(name)
    if obj is None:
        obj = parent.makeelement(name,{})
        # A partly bound or styled Office connector may already have later
        # schema children, notably endCxn, effects, 3-D settings or extensions.
        order = {
            attribute("p","cNvCxnSpPr"): ("cxnSpLocks","stCxn","endCxn","extLst"),
            attribute("p","spPr"): ("xfrm","custGeom","prstGeom","noFill","solidFill","gradFill","blipFill","pattFill","grpFill",
                                    "ln","effectLst","effectDag","scene3d","sp3d","extLst"),
            attribute("a","ln"): ("noFill","solidFill","gradFill","pattFill","prstDash","custDash","round","bevel","miter",
                                  "headEnd","tailEnd","extLst"),
        }.get(parent.tag, ())
        following = set(order[order.index(tag)+1:]) if tag in order else set()
        later = next((child for child in parent if child.tag.split("}")[-1] in following),None)
        if later is None:
            parent.append(obj)
        else:
            parent.insert(parent.index(later),obj)
    return obj


def shape_map(tree):
    objects = {}
    for shape in tree:
        nv = shape.find("*/p:cNvPr", NS)
        if nv is not None:
            objects.setdefault(nv.get("name"),[]).append(shape)
    return objects


def one(objects, key):
    found = objects.get(key,[])
    if len(found) != 1:
        raise ValueError(f"expected exactly one top-level shape named {key!r}")
    return found[0]


def write_geometry(sp, spec, source, target):
    a,b = spec["from_port"],spec["to_port"]
    start,end = port(source,a),port(target,b)
    vertical = a in {"top","bottom"}
    angle = 90 if vertical and spec["route"] == "elbow" else 0
    dx,dy = point_delta(end,start)
    u,v = (dy,-dx) if angle else (dx,dy)
    kind = "straightConnector1"
    adjustment = None
    if spec["route"] == "elbow":
        kind = "bentConnector2"
        if vertical == (b in {"top","bottom"}):
            kind = "bentConnector3"
            sign = PORTS[a][2 if vertical else 1]
            if a == b:
                clearance = spec.get("clearance_pt",18)
                rail = sign*(max(0,sign*u)+clearance)
            else:
                rail = u/2
            if abs(u) < .001:
                # Keep a nonzero adjustment axis for a same-side return on a shared baseline.
                u = sign * .25
            adjustment = round(100000*rail/u)
    if angle:
        actual_end = (start[0]-v,start[1]+u)
    else:
        actual_end = (start[0]+u,start[1]+v)
    w,h=abs(u),abs(v)
    x,y=(start[0]+actual_end[0]-w)/2,(start[1]+actual_end[1]-h)/2
    for child in list(sp):
        if child.tag in {attribute("a",k) for k in ("xfrm","custGeom","prstGeom")}:
            sp.remove(child)
    xf=sp.makeelement(attribute("a","xfrm"),{});sp.insert(0,xf)
    if u < 0: xf.set("flipH","1")
    if v < 0: xf.set("flipV","1")
    if angle: xf.set("rot",str(angle*60000))
    for name,values in (("off",{"x":x,"y":y}),("ext",{"cx":w,"cy":h})):
        item=ensure(xf,"a",name)
        for attr,value in values.items():item.set(attr,str(round(value*PT)))
    geom=sp.makeelement(attribute("a","prstGeom"),{"prst":kind});sp.insert(1,geom)
    av=ensure(geom,"a","avLst")
    if adjustment is not None:
        av.append(av.makeelement(attribute("a","gd"),{"name":"adj1","fmla":f"val {adjustment}"}))


def apply_style(sp, spec, created):
    line=ensure(sp,"a","ln")
    if created or "width_pt" in spec:
        width=spec.get("width_pt",1.6)
        if type(width) not in (int,float) or not math.isfinite(width) or width <= 0:raise ValueError("width_pt must be positive")
        line.set("w",str(round(width*PT)))
    if created or "color" in spec:
        color=spec.get("color","454950")
        if not isinstance(color,str) or not re.fullmatch(r"[0-9a-fA-F]{6}",color):raise ValueError("color must be a six-digit RGB value")
        for child in list(line):
            if child.tag in {attribute("a",k) for k in ("noFill","gradFill","solidFill","pattFill")}:line.remove(child)
        fill=line.makeelement(attribute("a","solidFill"),{});line.insert(0,fill)
        ensure(fill,"a","srgbClr").set("val",color.upper())
    if "dash" in spec:
        if spec["dash"] not in DASHES:raise ValueError("unknown dash preset")
        for child in list(line):
            if child.tag in {attribute("a","prstDash"),attribute("a","custDash")}:line.remove(child)
        dash=line.makeelement(attribute("a","prstDash"),{"val":spec["dash"]})
        fill_count=sum(child.tag in {attribute("a",k) for k in ("noFill","gradFill","solidFill","pattFill")} for child in line)
        line.insert(fill_count,dash)


def apply_tips(sp, directed):
    line=ensure(sp,"a","ln")
    for name,tip in (("headEnd","none"),("tailEnd","triangle" if directed else "none")):
        arrow=line.find("a:"+name,NS)
        if arrow is None and tip=="none":
            continue
        if arrow is None:
            arrow=line.makeelement(attribute("a",name),{})
            ext=line.find("a:extLst",NS)
            if ext is None:line.append(arrow)
            else:line.insert(line.index(ext),arrow)
        arrow.set("type",tip)


def draw_link(tree, objects, spec):
    validate_spec(spec)
    source, target = (one(objects,spec[key]) for key in ("from","to"))
    a,b = spec["from_port"],spec["to_port"]
    key = spec["edge"]
    created = key not in objects
    if created:
        edge = tree.makeelement(attribute("p","cxnSp"),{})
        tree.insert(min(tree.index(source),tree.index(target)),edge)
        nv = ensure(edge,"p","nvCxnSpPr")
        info = ensure(nv,"p","cNvPr")
        info.set("id",str(1+max(int(item.get("id")) for item in tree.iter(attribute("p","cNvPr")) if item.get("id"))))
        info.set("name",key)
        ensure(nv,"p","cNvCxnSpPr")
        ensure(nv,"p","nvPr")
        objects[key] = [edge]
    else:
        edge = one(objects,key)
        if edge.tag != attribute("p","cxnSp"):
            raise ValueError("existing edge name belongs to a non-connector object")
        if "clearance_pt" not in spec:
            try:
                current = check_link(spec,edge,source,target)
            except ValueError:
                pass  # Rebind or reroute this existing connector below.
            else:
                if any(key in spec for key in ("width_pt","color","dash")):
                    apply_style(ensure(edge,"p","spPr"),spec,False)
                return current
    prop = edge.find("p:nvCxnSpPr/p:cNvCxnSpPr",NS)
    for name, node, side in (("stCxn",source,a),("endCxn",target,b)):
        ref=ensure(prop,"a",name)
        ref.set("id",named(node).get("id"));ref.set("idx",str(site_index(node,side)))
    sp = ensure(edge,"p","spPr")
    write_geometry(sp,spec,source,target)
    apply_style(sp,spec,created)
    apply_tips(sp,spec["directed"])
    return check_link(spec,edge,source,target)


def run(mode, source, plan, output=None):
    # Keep pure audit callable by the existing standard-library pptx_audit.
    from lxml import etree as ET
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"stage-engine"))
    from stage_io import dump, presentation, replace_parts

    entries=plan["edges"]
    if not isinstance(entries,list) or not entries:raise ValueError("declare one or more edges")
    report={"status":"PASS_DECLARED_NATIVE_LINKS","links":[],"errors":[]}
    changed={}; seen=set()
    with ZipFile(source) as deck:
        order,_=presentation(deck)
        by_page={}
        for spec in entries:
            page=spec["slide"];key=(page,spec["edge"])
            if type(page) is not int or not 1 <= page <= len(order) or key in seen:raise ValueError(f"invalid or repeated declaration: {key}")
            by_page.setdefault(page,[]).append(spec);seen.add(key)
        for page, rows in by_page.items():
            part=order[page-1];root=ET.fromstring(deck.read(part))
            tree=root.find("p:cSld/p:spTree",NS);objects=shape_map(tree)
            for spec in rows:
                try:
                    if mode=="build": detail=draw_link(tree,objects,spec)
                    else: detail=check_link(spec,*(one(objects,spec[k]) for k in ("edge","from","to")))
                    report["links"].append(detail)
                except (ValueError,KeyError) as exc:
                    report["errors"].append(f"slide {page} {spec['edge']}: {exc}")
            if mode=="build":changed[part]=dump(root)
    if report["errors"]:report["status"]="FAIL"
    elif mode=="build":
        output=Path(output)
        if output.exists() or Path(source).resolve()==output.resolve():raise FileExistsError("choose a new output")
        output.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
            candidate=Path(tmp)/"candidate.pptx";replace_parts(source,candidate,changed)
            report=run("audit",candidate,plan)
            if not report["errors"]:
                if os.name=="nt":os.rename(candidate,output)
                else:os.link(candidate,output)
    return report


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest="mode",required=True)
    for mode in ("audit","build"):
        command=sub.add_parser(mode);command.add_argument("pptx",type=Path);command.add_argument("plan",type=Path)
        if mode=="build":command.add_argument("output",type=Path)
        command.add_argument("--out",type=Path)
    args=parser.parse_args()
    try:
        from pptx_audit import check_report_path, write_report
        check_report_path(args.out, args.pptx, args.plan, getattr(args,"output",None))
        report=run(args.mode,args.pptx,json.loads(args.plan.read_text(encoding="utf-8-sig")),getattr(args,"output",None))
        value=json.dumps(report,ensure_ascii=False,indent=2)
        if args.out:write_report(args.out,value)
    except (ValueError,KeyError,OSError) as exc:
        parser.exit(1,str(exc)+"\n")
    print(value);sys.exit(1 if report["errors"] else 0)
