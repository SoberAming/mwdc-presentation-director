"""Offline visual proof with browser-measured objects and text-overflow checks."""

import base64
import json
import math
from contextlib import contextmanager
from html import escape
import mimetypes
import os
from pathlib import Path
from artboard_model import axis_step, formatted, port, style
from artboard_cases import focus_for
from artboard_appearance import web_surface
from artboard_scrim import fit as fit_scrim
from PIL import Image


class BrowserUnavailable(RuntimeError):
    pass


@contextmanager
def browser_session():
    try:
        from playwright.sync_api import sync_playwright

        manager = sync_playwright().start()
    except Exception as exc:
        raise BrowserUnavailable(f"Playwright unavailable: {exc}") from exc
    client = None
    try:
        try:
            client = manager.chromium.launch()
        except Exception as first:
            try:
                client = manager.chromium.launch(channel="msedge" if os.name == "nt" else "chrome")
            except Exception as second:
                raise BrowserUnavailable(f"No local Chromium browser: {second}") from first
        yield client
    finally:
        if client:
            client.close()
        manager.stop()


def esc(s):
    return escape(str(s), quote=True)


def img_src(b):
    p = b["_path"]
    mime = mimetypes.guess_type(p.name)[0] or "image/png"
    return f"data:{mime};base64,{base64.b64encode(p.read_bytes()).decode()}"


def chart_svg(b, s, w, h):
    n = len(b["values"])
    l, r, t, bottom = 50, w - 12, 28, h - 42
    if b.get("legend"):
        bottom -= s["size"] * 1.45
    slot = (r - l) / n
    pieces = [
        f'<svg width="100%" height="100%" viewBox="0 0 {w} {h}" role="img" aria-label="{esc(b["label"])}" fill="#{s["ink"]}" font-size="{s["size"]}" text-anchor="middle">'
    ]
    step = axis_step(b)
    for i in range(math.floor(b["max"] / step + 1e-9) + 1):
        value = i * step
        y = bottom - (bottom - t) * value / b["max"]
        pieces.append(
            f'<line x1="{l}" x2="{r}" y1="{y}" y2="{y}" stroke="#{s.get("stroke","CCD5D2")}" /><text x="{l-5}" y="{y+4}" text-anchor="end" font-size="{s["size"]*.76}">{esc(formatted(b,value))}</text>'
        )
    for i, (label, val) in enumerate(zip(b["categories"], b["values"])):
        x = l + (i + 0.5) * slot
        y = bottom - (bottom - t) * val / b["max"]
        color = s.get("accent", "1F6259") if i == b.get("highlight", -1) else s.get("muted", "74978D")
        pieces.append(
            f'<rect x="{x-slot*.24}" y="{y}" width="{slot*.48}" height="{bottom-y}" fill="#{color}"/><text x="{x}" y="{y-5}">{esc(formatted(b,val))}</text><text x="{x}" y="{bottom+25}">{esc(label)}</text>'
        )
    if b.get("legend"):
        pieces.append(f'<text x="{w/2}" y="{h-6}">{esc(b["label"])}</text>')
    return "".join(pieces) + "</svg>"


def content(b, s, w, h):
    k = b["kind"]
    if k == "photo":
        with Image.open(b["_path"]) as im:
            fx, fy = focus_for(b, im.width / im.height, w / h)
        return f'<img alt="{esc(b.get("alt",""))}" style="object-position:{100*fx}% {100*fy}%" src="{img_src(b)}">'
    if k in ("text", "node"):
        return '<div class="copy">' + esc(b["text"]).replace("\n", "<br>") + "</div>"
    if k == "table":
        rows = b["rows"]
        out = [
            "<table><colgroup>"
            + "".join(f'<col style="width:{v/sum(b["widths"])*100}%">' for v in b["widths"])
            + "</colgroup>"
        ]
        heights = b.get("heights", [1] * len(rows))
        for i, row in enumerate(rows):
            out.append(f'<tr style="height:{heights[i]/sum(heights)*100}%">')
            for j, v in enumerate(row):
                bg = (
                    s.get("accent", "20584F")
                    if i == 0
                    else (
                        s.get("stripe", "E8EFEB")
                        if i in b.get("highlight_rows", [])
                        else s.get("fill", "FFFFFF")
                    )
                )
                ink = s.get("on_accent", "FFFFFF") if i == 0 else s["ink"]
                align = "left" if j in b.get("left_columns", [0]) else "right"
                va = "top" if "\n" in str(v) or j in b.get("prose_columns", []) and i > 0 else "middle"
                out.append(
                    f'<td style="background:#{bg};color:#{ink};text-align:{align};vertical-align:{va};font-weight:{700 if i==0 else 400};border-bottom:1px solid #{s.get("stroke","CAD5D0")}">{esc(v).replace(chr(10),"<br>")}</td>'
                )
            out.append("</tr>")
        return "".join(out) + "</table>"
    if k == "chart":
        return chart_svg(b, s, w, h)
    if k == "polygon":
        pts = " ".join(f"{x*100},{y*100}" for x, y in b["points"])
        return f'<svg viewBox="0 0 100 100" preserveAspectRatio="none" width="100%" height="100%"><polygon points="{pts}" fill="#{s.get("fill",s["ink"])}"/></svg>'
    return ""


def html(doc, p, name):
    w, h = doc["canvas"]
    areas = p["layouts"][name]
    scrim = fit_scrim(doc, p, areas)
    items = []
    for b in p["blocks"]:
        x, y, bw, bh = areas[b["id"]]
        s = style(doc, b)
        gap = s["pad"] if b["kind"] in ("text", "node") else 0
        v = {"middle": "center", "top": "flex-start", "bottom": "flex-end"}[s["valign"]]
        face = s["font"].replace("\\", "").replace("'", "").replace(";", "")
        css = f"left:{x}px;top:{y}px;width:{bw}px;height:{bh}px;font-family:'{face}',sans-serif;font-size:{s['size']}px;line-height:{s['line']};font-weight:{700 if s['bold'] else 400};color:#{s['ink']};background:{'#'+s['fill'] if 'fill' in s else 'transparent'};text-align:{s['align']};justify-content:{v};padding:{gap}px"
        if b["kind"] == "polygon":
            css += ";background:transparent"
        if s.get("font_latin"):
            latin = s["font_latin"].replace("\\", "").replace("'", "").replace(";", "")
            css += f";font-family:'{latin}','{face}',sans-serif"
        if b.get("fit_height") and b["kind"] == "text":
            css += ";height:auto"
        if s.get("stroke") and b["kind"] in ("rect", "node"):
            css += f";border:1px solid #{s['stroke']}"
        items.append(
            f'<div class="box" data-id="{b["id"]}" style="{esc(css)}">{content(b,s,bw,bh)}</div>'
        )
        if scrim and b["id"] == scrim["photo"]:
            direction = {"left":"right", "right":"left", "top":"bottom", "bottom":"top"}[scrim["direction"]]
            color = "#" + scrim["color"]
            rgba = color + f'{round(255 * scrim["strength"]):02x}'
            fade = f'linear-gradient(to {direction},{rgba} {scrim["hold"]/1000}%,{color}00 {scrim["fade_end"]/1000}%)'
            pos = f"left:{x}px;top:{y}px;width:{bw}px;height:{bh}px"
            items.append(f'<div class="box" aria-hidden="true" style="{pos};pointer-events:none;background:{fade}"></div>')
    edge_parts = []
    for e in p.get("edges", []):
        x, y = port(areas[e["from"]], e["start"])
        xx, yy = port(areas[e["to"]], e["end"])
        coords = [(x, y), (xx, yy)]
        if e.get("path") == "elbow":
            vertical = e["start"] in ("top", "bottom")
            if vertical != (e["end"] in ("top", "bottom")):
                coords.insert(1, (x, yy) if vertical else (xx, y))
            elif e["start"] == e["end"]:
                sign = 1 if e["start"] in ("bottom", "right") else -1
                a, b = (y, yy) if vertical else (x, xx)
                rail = sign * (max(sign * a, sign * b) + e.get("detour", 24))
                coords[1:1] = [(x, rail), (xx, rail)] if vertical else [(rail, y), (rail, yy)]
            elif vertical:
                coords[1:1] = [(x, (y + yy) / 2), (xx, (y + yy) / 2)]
            else:
                coords[1:1] = [((x + xx) / 2, y), ((x + xx) / 2, yy)]
        points = " ".join(f"{a},{b}" for a, b in coords)
        edge_parts.append(
            f'<polyline points="{points}" fill="none" stroke="currentColor" stroke-width="2" marker-end="url(#tip)"/>'
        )
    edges = f'<svg class="edges" viewBox="0 0 {w} {h}" style="color:#{p.get("edge_color","647975")}"><defs><marker id="tip" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="5" markerHeight="5" orient="auto"><path d="M0 0 L10 5 L0 10 Z" fill="currentColor"/></marker></defs>{"".join(edge_parts)}</svg>'
    css = "*{box-sizing:border-box}html,body{margin:0}main{position:relative;overflow:hidden}.box{position:absolute;display:flex;flex-direction:column;overflow:hidden}.copy{white-space:pre-wrap;overflow-wrap:anywhere;min-height:0;flex:none}img,.edges{width:100%;height:100%}img{object-fit:cover}.edges{position:absolute;inset:0}table{table-layout:fixed;border-collapse:collapse;width:100%;height:100%}td{padding:3px 9px}"
    bg = web_surface(p, doc["canvas"])
    return f'<!doctype html><html lang="{esc(doc.get("lang","zh-CN"))}"><meta charset="utf-8"><title>{esc(p["id"])}</title><style>{css}</style><main style="width:{w}px;height:{h}px;background:{bg}">{edges}{"".join(items)}</main></html>'


def measure(client, doc, path, page=None, layout=None):
    w, h = doc["canvas"]
    tab = client.new_page(viewport={"width": int(w), "height": int(h)}, device_scale_factor=1)
    try:
        tab.goto(path.resolve().as_uri(), wait_until="load", timeout=30000)
        tab.evaluate("document.fonts.ready")
        result = tab.locator("[data-id]").evaluate_all("""els => Object.fromEntries(els.map(e=>{
          const r=e.getBoundingClientRect(), c=e.querySelector('.copy,table'), img=e.querySelector('img');
          if(img && !img.naturalWidth)throw new Error('Image failed: '+e.dataset.id);
          if(c){const a=c.getBoundingClientRect(); if(a.top<r.top-1||a.bottom>r.bottom+1||a.right>r.right+1||c.scrollWidth>c.clientWidth+1)throw new Error('Content overflow: '+e.dataset.id)}
          return [e.dataset.id,[r.x,r.y,r.width,r.height]]}))""")
        line_details = tab.locator(".copy").evaluate_all(
            """elements => Object.fromEntries(elements.map(el=>{
          const range=document.createRange(); range.selectNodeContents(el);
          const lines=Array.from(range.getClientRects()).filter(r=>r.width && r.height)
            .map(r=>[r.x,r.y,r.width,r.height]);
          const css=getComputedStyle(el);
          return [el.parentElement.dataset.id,{declaredFont:css.fontFamily,fontSize:css.fontSize,fragments:lines}];
        }))"""
        )
        if page is not None:
            from artboard_overlap import check
            check(doc, page, layout, result, line_details)
        path.with_suffix(".measure.json").write_text(
            json.dumps(
                {"viewport": [w, h], "bounds": result, "text": line_details}, ensure_ascii=False, indent=2
            ),
            encoding="utf-8",
        )
        tab.screenshot(path=str(path.with_suffix(".png")), animations="disabled")
        return result
    finally:
        tab.close()
