"""Compile measured objects to PowerPoint, preserving data and attachment points."""

from PIL import Image
from artboard_cases import focus_for
from artboard_appearance import background
from artboard_scrim import ANGLES, LABEL, fit as fit_scrim
from pptx.oxml.ns import qn
from math import isclose
from io import BytesIO
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_DATA_LABEL_POSITION, XL_LEGEND_POSITION, XL_TICK_MARK
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN, MSO_AUTO_SIZE
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Pt
from artboard_model import SIDES, axis_step, crop, demand, style, weights
import native_links
from presentation_seed import new_presentation, blank_layout


def u(v):
    return Pt(v * 0.75)


def color(v):
    return RGBColor.from_string(v.upper())


def solid(fill, v):
    fill.solid()
    fill.fore_color.rgb = color(v)


def font(f, s):
    f.name = s.get("font_latin", s["font"])
    f.size = u(s["size"])
    f.bold = s["bold"]
    f.color.rgb = color(s["ink"])
    props = f._element
    if not props.xpath("./a:ea"):
        ea = OxmlElement("a:ea")
        ea.set("typeface", s["font"])
        props.append(ea)


def write(tf, value, s):
    tf.clear()
    tf.word_wrap = True
    tf.auto_size = MSO_AUTO_SIZE.NONE
    tf.vertical_anchor = {
        "top": MSO_ANCHOR.TOP,
        "middle": MSO_ANCHOR.MIDDLE,
        "bottom": MSO_ANCHOR.BOTTOM,
    }[s["valign"]]
    tf.margin_top = tf.margin_bottom = tf.margin_left = tf.margin_right = u(s["pad"])
    for i, line in enumerate(str(value).split("\n")):
        p = tf.add_paragraph() if i else tf.paragraphs[0]
        p.space_before = p.space_after = Pt(0)
        p.line_spacing = u(s["size"] * s["line"])
        p.alignment = {"left": PP_ALIGN.LEFT, "right": PP_ALIGN.RIGHT, "center": PP_ALIGN.CENTER}[
            s["align"]
        ]
        r = p.add_run()
        r.text = line
        font(r.font, s)


def table(slide, b, s, coords):
    rows = b["rows"]
    x, y, w, h = coords
    sh = slide.shapes.add_table(len(rows), len(rows[0]), *(u(a) for a in coords))
    obj = sh.table
    obj.first_row = obj.horz_banding = False
    for col, width in zip(obj.columns, weights(b["widths"], w)):
        col.width = u(width)
    for i, (row, height) in enumerate(zip(rows, weights(b.get("heights", [1] * len(rows)), h))):
        obj.rows[i].height = u(height)
        for j, value in enumerate(row):
            c = obj.cell(i, j)
            fill = (
                s.get("accent", "20584F")
                if i == 0
                else (
                    s.get("stripe", "E8EFEB")
                    if i in b.get("highlight_rows", [])
                    else s.get("fill", "FFFFFF")
                )
            )
            solid(c.fill, fill)
            va = "top" if "\n" in str(value) or j in b.get("prose_columns", []) and i > 0 else "middle"
            write(
                c.text_frame,
                value,
                {
                    **s,
                    "bold": i == 0,
                    "ink": s.get("on_accent", "FFFFFF") if i == 0 else s["ink"],
                    "align": "left" if j in b.get("left_columns", [0]) else "right",
                    "valign": va,
                    "pad": 0,
                },
            )
            c.margin_left = c.margin_right = u(9)
            c.margin_top = c.margin_bottom = u(3)
            c.vertical_anchor = c.text_frame.vertical_anchor
            # Native tables inherit lines from tableStyles unless each edge has its own fill.
            props = c._tc.get_or_add_tcPr()
            for side in ("L", "R", "T", "B"):
                border = OxmlElement("a:ln" + side)
                border.set("w", str(int(u(0.8))))
                fill_node = OxmlElement("a:solidFill" if side == "B" else "a:noFill")
                if side == "B":
                    tint = OxmlElement("a:srgbClr")
                    tint.set("val", s.get("stroke", "CAD5D0"))
                    fill_node.append(tint)
                border.append(fill_node)
                props.insert(0, border)
    return sh


def chart(slide, b, s, coords):
    data = CategoryChartData()
    data.categories = b["categories"]
    data.add_series(b["label"], b["values"], number_format=b.get("excel_format", "0.0"))
    sh = slide.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, *(u(a) for a in coords), data)
    c = sh.chart
    c.has_legend = bool(b.get("legend", False))
    if c.has_legend:
        c.legend.position = XL_LEGEND_POSITION.BOTTOM
        c.legend.include_in_layout = False
        c.legend.font.name = s.get("font_latin", s["font"])
        c.legend.font.size = u(s["size"] * .85)
        c.legend.font.color.rgb = color(s["ink"])
    c.has_title = False
    if "ratio_source" in b:
        import xlsxwriter

        mem = BytesIO()
        with xlsxwriter.Workbook(mem, {"in_memory": True}) as book:
            sheet = book.add_worksheet("Sheet1")
            raw = b["ratio_source"]
            sheet.write_row(0, 0, ["", b["label"], raw["numerator_label"], raw["denominator_label"]])
            percent = book.add_format({"num_format": b.get("excel_format", "0.0%")})
            for i, (cat, val, n, d) in enumerate(
                zip(b["categories"], b["values"], raw["numerator"], raw["denominator"]), 1
            ):
                sheet.write_string(i, 0, cat)
                sheet.write_formula(i, 1, f"=C{i+1}/D{i+1}", percent, val)
                sheet.write_row(i, 2, [n, d])
        c.part.chart_workbook.update_from_xlsx_blob(mem.getvalue())
    frame = OxmlElement("c:spPr")
    frame.append(OxmlElement("a:noFill"))
    outline = OxmlElement("a:ln")
    outline.append(OxmlElement("a:noFill"))
    frame.append(outline)
    c._chartSpace.insert_element_before(frame, "c:txPr", "c:externalData", "c:printSettings", "c:extLst")
    ax = c.value_axis
    ax.minimum_scale = 0
    ax.maximum_scale = b["max"]
    ax.major_unit = axis_step(b)
    ax.tick_labels.number_format = b.get("excel_format", "0.0")
    ax.has_major_gridlines = True
    ax.major_gridlines.format.line.color.rgb = color(s.get("stroke", "CAD5D0"))
    for a in (ax, c.category_axis):
        a.major_tick_mark = XL_TICK_MARK.NONE
        a.minor_tick_mark = XL_TICK_MARK.NONE
        a.tick_labels.font.name = s["font"]
        a.tick_labels.font.size = u(s["size"] * 0.85)
        a.tick_labels.font.color.rgb = color(s["ink"])
        a.format.line.fill.background()
    plot = c.plots[0]
    plot.gap_width = 95
    plot.has_data_labels = True
    dl = plot.data_labels
    dl.position = XL_DATA_LABEL_POSITION.OUTSIDE_END
    dl.show_value = True
    dl.number_format = b.get("excel_format", "0.0")
    dl.font.size = u(s["size"])
    dl.font.name = s["font"]
    dl.font.color.rgb = color(s["ink"])
    for i, point in enumerate(c.series[0].points):
        solid(
            point.format.fill,
            s.get("accent", "20584F") if i == b.get("highlight", -1) else s.get("muted", "74978D"),
        )
    return sh


def draw(slide, b, s, coords):
    region = [u(a) for a in coords]
    k = b["kind"]
    if k == "photo":
        sh = slide.shapes.add_picture(str(b["_path"]), *region)
        with Image.open(b["_path"]) as im:
            sh.crop_left, sh.crop_top, sh.crop_right, sh.crop_bottom = crop(
                im.width / im.height,
                coords[2] / coords[3],
                focus_for(b, im.width / im.height, coords[2] / coords[3]),
            )
        sh._element.xpath(".//p:cNvPr")[0].set("descr", b.get("alt", ""))
        return sh
    if k == "table":
        return table(slide, b, s, coords)
    if k == "chart":
        return chart(slide, b, s, coords)
    if k == "polygon":
        pts = [(round(x * 10000), round(y * 10000)) for x, y in b["points"]]
        builder = slide.shapes.build_freeform(*pts[0], scale=(region[2] / 10000, region[3] / 10000))
        builder.add_line_segments(pts[1:], close=True)
        shape = builder.convert_to_shape(*region[:2])
        solid(shape.fill, s.get("fill", s["ink"]))
        shape.line.fill.background()
        return shape
    sh = (
        slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, *region)
        if k in ("rect", "node") or "fill" in s
        else slide.shapes.add_textbox(*region)
    )
    if "fill" in s:
        solid(sh.fill, s["fill"])
    else:
        sh.fill.background()
    if "stroke" in s and k in ("rect", "node"):
        sh.line.color.rgb = color(s["stroke"])
        sh.line.width = u(1)
    else:
        sh.line.fill.background()
    if k in ("text", "node"):
        write(sh.text_frame, b["text"], s)
    return sh


def gradient_stops(scrim):
    top = round(scrim["strength"] * 255) / 255
    positions = {0:round(top * 100000), scrim["hold"]:round(top * 100000),
                 scrim["fade_end"]:0, 100000:0}
    return [(str(pos), str(alpha)) for pos, alpha in sorted(positions.items())]


def add_scrim(slide, box, scrim):
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, *(u(v) for v in box))
    shape.name = LABEL
    shape.line.fill.background()
    shape.fill.gradient()
    shape.fill.gradient_angle = ANGLES[scrim["direction"]]
    gradient = shape._element.spPr.xpath("./a:gradFill")[0]
    color_stops = gradient.xpath("./a:gsLst")[0]
    for stop in list(color_stops):
        color_stops.remove(stop)
    for pos, alpha in gradient_stops(scrim):
        stop = OxmlElement("a:gs")
        stop.set("pos", pos)
        tint = OxmlElement("a:srgbClr")
        tint.set("val", scrim["color"])
        opacity = OxmlElement("a:alpha")
        opacity.set("val", alpha)
        tint.append(opacity)
        stop.append(tint)
        color_stops.append(stop)


def build(doc, layouts, path):
    deck = new_presentation()
    deck.slide_width, deck.slide_height = map(u, doc["canvas"])
    for p in doc["pages"]:
        slide = deck.slides.add_slide(blank_layout(deck))
        fill = slide.background.fill
        pixels = background(p, doc["canvas"])
        if pixels:
            fill.solid()
            props = slide._element.cSld.bg.bgPr
            _, rel = slide.part.get_or_add_image_part(BytesIO(pixels))
            bitmap = OxmlElement("a:blipFill")
            blip = OxmlElement("a:blip")
            blip.set(qn("r:embed"), rel)
            bitmap.append(blip)
            stretch = OxmlElement("a:stretch")
            stretch.append(OxmlElement("a:fillRect"))
            bitmap.append(stretch)
            props.replace(props.xpath("./a:solidFill")[0], bitmap)
        elif "background_end" in p:
            fill.gradient()
            fill.gradient_angle = p.get("_surface", {}).get("angle", 0)
            for stop, tint in zip(
                fill.gradient_stops, [p.get("background", "FFFFFF"), p["background_end"]]
            ):
                stop.color.rgb = color(tint)
        else:
            solid(fill, p.get("background", "FFFFFF"))
        areas = layouts[p["id"]]
        scrim = fit_scrim(doc, p, areas)
        shapes = {}
        for b in p["blocks"]:
            obj = draw(slide, b, style(doc, b), areas[b["id"]])
            obj.name = b["id"]
            shapes[obj.name] = obj
            if scrim and b["id"] == scrim["photo"]:
                add_scrim(slide, areas[b["id"]], scrim)
        tree = slide.shapes._spTree
        objects = native_links.shape_map(tree)
        for e in p.get("edges", []):
            spec = dict(
                slide=len(deck.slides),
                edge=e["id"],
                connection="native",
                meaning=e.get("meaning", e["id"]),
                directed=True,
                from_port=e["start"],
                to_port=e["end"],
                route=e.get("path", "straight"),
                color=p.get("edge_color", "647975"),
                width_pt=1.5,
            )
            spec.update({"from": e["from"], "to": e["to"]})
            if "detour" in e:
                spec["clearance_pt"] = e["detour"] * 0.75
            native_links.draw_link(tree, objects, spec)
    deck.save(path)


def audit(doc, layouts, path):
    from zipfile import ZipFile
    from lxml import etree

    deck = Presentation(path)
    demand(len(deck.slides) == len(doc["pages"]), "Slide count")
    for p, slide in zip(doc["pages"], deck.slides):
        if "_surface" in p:
            pix = background(p, doc["canvas"])
            if pix:
                refs = slide._element.cSld.bg.xpath("./p:bgPr/a:blipFill/a:blip/@r:embed")
                demand(len(refs) == 1 and slide.part.related_part(refs[0]).blob == pix,
                       p["id"] + ": background image differs")
            elif "background_end" in p:
                fill = slide.background.fill
                demand(abs(fill.gradient_angle - p["_surface"]["angle"]) < .001 and
                       [str(s.color.rgb) for s in fill.gradient_stops] == [p["background"], p["background_end"]],
                       p["id"] + ": native gradient differs")
            else:
                demand(str(slide.background.fill.fore_color.rgb) == p["background"], p["id"] + ": base color")
        shapes = {s.name: s for s in slide.shapes}
        areas = layouts[p["id"]]
        scrim = fit_scrim(doc, p, areas)
        names = {i["id"] for i in p["blocks"] + p.get("edges", [])}
        if scrim:
            names.add(LABEL)
            shape, photo = shapes[LABEL], shapes[scrim["photo"]]
            order = list(shapes)
            stops = shape._element.spPr.xpath("./a:gradFill/a:gsLst/a:gs")
            demand(order.index(LABEL) == order.index(photo.name)+1 and
                   all(order.index(LABEL) < order.index(target) for target in scrim["targets"]) and
                   all(getattr(shape, attr) == getattr(photo, attr) for attr in ("left","top","width","height")) and
                   shape.fill.gradient_angle == ANGLES[scrim["direction"]] and
                   [(s.get("pos"), s.xpath("./a:srgbClr/a:alpha/@val")[0]) for s in stops] == gradient_stops(scrim)
                   and all(s.xpath("./a:srgbClr/@val") == [scrim["color"]] for s in stops),
                   p["id"] + ": native photo scrim differs")
        demand(
            set(shapes) == names,
            f"{p['id']}: shape identities",
        )
        from artboard_model import layout_name
        from artboard_overlap import check

        native_boxes = {
            k: [v / u(1) for v in (shapes[k].left, shapes[k].top, shapes[k].width, shapes[k].height)]
            for k in areas
        }
        check(doc, p, layout_name(p), native_boxes)
        for b in p["blocks"]:
            sh = shapes[b["id"]]
            tag = p["id"] + "/" + b["id"]
            kind = b["kind"]
            actual = [sh.left, sh.top, sh.width, sh.height]
            demand(all(abs(a - u(v)) <= u(1.5) for a, v in zip(actual, areas[b["id"]])), tag + ": bounds")
            if kind in ("node", "text"):
                demand(sh.text == b["text"], tag + ": editable text")
                if "_surface" in p:
                    face = style(doc, b)
                    for para in sh.text_frame.paragraphs:
                        for run in para.runs:
                            demand(str(run.font.color.rgb) == face["ink"].upper(), tag + ": text ink differs")
                            demand(run.font.name == face.get("font_latin", face["font"])
                                   and run._r.xpath("./a:rPr/a:ea/@typeface") == [face["font"]],
                                   tag + ": font face differs")
                expected_anchor = {
                    "top": MSO_ANCHOR.TOP,
                    "middle": MSO_ANCHOR.MIDDLE,
                    "bottom": MSO_ANCHOR.BOTTOM,
                }[style(doc, b)["valign"]]
                demand(sh.text_frame.vertical_anchor == expected_anchor, tag + ": native text anchor")
            if kind == "photo":
                demand(sh.image.blob == b["_path"].read_bytes(), tag + ": photo bytes")
                iw, ih = sh.image.size
                w, h = areas[b["id"]][2:]
                desired = crop(iw / ih, w / h, focus_for(b, iw / ih, w / h))
                demand(
                    all(
                        abs(x - y) < 0.00002
                        for x, y in zip(
                            desired, [sh.crop_left, sh.crop_top, sh.crop_right, sh.crop_bottom]
                        )
                    ),
                    tag + ": crop",
                )
            if kind == "table":
                demand(
                    [
                        [sh.table.cell(i, j).text for j in range(len(sh.table.columns))]
                        for i in range(len(sh.table.rows))
                    ]
                    == [[str(v) for v in row] for row in b["rows"]],
                    tag + ": native cells",
                )
                for row in b.get("highlight_rows", []):
                    ink = style(doc, b).get("stripe", "E8EFEB").upper()
                    demand(
                        all(
                            str(sh.table.cell(row, j).fill.fore_color.rgb) == ink
                            for j in range(len(b["widths"]))
                        ),
                        tag + ": native highlighted row",
                    )
                for j in b.get("prose_columns", []):
                    demand(
                        all(
                            sh.table.cell(row, j).vertical_anchor == MSO_ANCHOR.TOP
                            for row in range(1, len(b["rows"]))
                        ),
                        tag + ": native prose alignment",
                    )
            if kind == "chart":
                c = sh.chart
                if "_surface" in p or "major_unit" in b or "integer_ticks" in b or "legend" in b:
                    demand(c.has_legend == bool(b.get("legend", False)) and
                           isclose(c.value_axis.major_unit, axis_step(b)), tag + ": chart scale or legend")
                demand(
                    list(c.plots[0].categories) == b["categories"]
                    and list(c.series[0].values) == b["values"],
                    tag + ": chart cache",
                )
                data = c.part.chart_workbook.xlsx_part.blob
                ns = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
                with ZipFile(BytesIO(data)) as z:
                    xml = etree.fromstring(z.read("xl/worksheets/sheet1.xml"))
                    strings = etree.fromstring(z.read("xl/sharedStrings.xml"))
                    texts = ["".join(si.xpath(".//s:t/text()", namespaces=ns)) for si in strings]
                    for i, (cat, val) in enumerate(zip(b["categories"], b["values"]), 2):
                        getter = lambda ref: xml.xpath(f'string(//s:c[@r="{ref}{i}"]/s:v)', namespaces=ns)
                        demand(
                            texts[int(getter("A"))] == cat
                            and isclose(float(getter("B")), val, rel_tol=1e-12),
                            tag + ": workbook",
                        )
                        if "ratio_source" in b:
                            raw = b["ratio_source"]
                            formula = xml.xpath(f'string(//s:c[@r="B{i}"]/s:f)', namespaces=ns)
                            demand(
                                formula == f"C{i}/D{i}"
                                and float(getter("C")) == raw["numerator"][i - 2]
                                and float(getter("D")) == raw["denominator"][i - 2],
                                tag + ": source formula",
                            )
        for e in p.get("edges", []):
            el = shapes[e["id"]]._element
            for endpoint, role, side in (("stCxn", "from", "start"), ("endCxn", "to", "end")):
                block = el.xpath(".//a:" + endpoint)[0]
                demand(
                    int(block.get("id")) == shapes[e[role]].shape_id
                    and int(block.get("idx")) == SIDES.index(e[side]),
                    e["id"] + ": binding",
                )
    return {"pages": len(deck.slides), "objects": sum(len(s.shapes) for s in deck.slides)}
