"""Create a synthetic, deterministic OOXML fixture and check independent change/failure cases."""
import argparse
from io import BytesIO
import json
import sys
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from PIL import Image, ImageDraw
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Inches, Pt
from package_audit import by_id, delta, encode, file_hash, ns, receipt, relpart, replace_image, xml

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'scripts'), str(ROOT / 'examples')]
from presentation_seed import blank_layout, new_presentation, TABLE_STYLE
from rebuild_masters import replace as prepare_example


def raw_part(zipout, name, data):
    info = ZipInfo(name,(2025,1,1,0,0,0))
    info.compress_type = ZIP_DEFLATED
    zipout.writestr(info,data)


def rewrite(src, dst, changes):
    with ZipFile(src) as z, ZipFile(dst,'w') as out:
        for row in z.infolist():
            data = changes.get(row.filename,z.read(row.filename))
            if data is not None:
                raw_part(out,row.filename,data)
        for name in sorted(changes.keys()-set(z.namelist())):
            raw_part(out,name,changes[name])


def graphic(color):
    image=Image.new('RGB',(800,450),'#f1f4f1')
    draw=ImageDraw.Draw(image)
    draw.rounded_rectangle((60,95,210,345),radius=14,fill=color)
    draw.rectangle((258,126,688,149),fill='#1b353e')
    draw.rectangle((258,196,565,222),fill=color)
    draw.rectangle((258,267,633,293),fill='#677b7c')
    out=BytesIO()
    image.save(out,format='PNG')
    return out.getvalue()


def native_id(shape, number, name):
    element = shape._element.find('./*/p:cNvPr', ns)
    element.set('id', str(number))
    shape.name = name


def label(slide, text, rectangle, size, color, identifier=None):
    box = slide.shapes.add_textbox(*(Inches(value) for value in rectangle))
    paragraph = box.text_frame.paragraphs[0]
    run = paragraph.add_run()
    run.text = text
    run.font.name = 'Arial'
    run.font.size = Pt(size)
    run.font.color.rgb = RGBColor.from_string(color)
    if identifier is not None:
        native_id(box, identifier, 'scope-title')


def fixture(path):
    deck = new_presentation(notes=True)
    layout = blank_layout(deck)
    art = graphic('#337c70')
    cover = deck.slides.add_slide(layout)
    cover.notes_slide.notes_text_frame.text = 'Full-page editorial artwork.'
    native_id(cover.shapes.add_picture(BytesIO(art), 0, 0, deck.slide_width, deck.slide_height),
              50, 'shared-illustration')

    bars = deck.slides.add_slide(layout)
    bars.notes_slide.notes_text_frame.text = 'Grouped shapes are individual design objects.'
    label(bars, 'Illustration made with shapes', (.8, .6, 11, .7), 30, '1B353E')
    group = bars.shapes.add_group_shape()
    native_id(group, 40, 'shape-bars')
    for number, width in enumerate((4, 6.9), 1):
        bar = group.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(1.7), Inches(2+number*.9), Inches(width), Inches(.55))
        native_id(bar, 40+number, f'bar-{number}')
        bar.fill.solid()
        bar.fill.fore_color.rgb = RGBColor.from_string('267568')
        bar.line.fill.background()

    evidence = deck.slides.add_slide(layout)
    evidence.notes_slide.notes_text_frame.text = 'Both the data and the surrounding text can be edited.'
    label(evidence, 'Native chart and working data', (.8,.5,11,.65), 30, '1B353E')
    values = CategoryChartData()
    values.categories = ('Baseline', 'Retest')
    values.add_series('Sample units', (30, 52))
    chart = evidence.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(1.1), Inches(1.8),
                                      Inches(7.8), Inches(4.9), values)
    native_id(chart, 4, 'source-chart')
    chart.chart.has_legend = False
    chart.chart.value_axis.minimum_scale = 0
    chart.chart.value_axis.maximum_scale = 60
    table_frame = evidence.shapes.add_table(2, 2, Inches(9.1), Inches(5.9), Inches(3), Inches(.9))
    native_id(table_frame, 20, 'source-table')
    table_frame._element.find('.//a:tableStyleId', ns).text = TABLE_STYLE
    for row, fields in enumerate((('Batch', 'Units'), ('A', '30'))):
        for column, value in enumerate(fields):
            table_frame.table.cell(row,column).text = value

    scoped = deck.slides.add_slide(layout)
    label(scoped, 'Package scope fixture', (.8, 1.7, 5, .85), 30, '173D42', identifier=3)
    picture = scoped.shapes.add_picture(BytesIO(art), Inches(6.1), Inches(2.7), Inches(5.9), Inches(3.31875))
    native_id(picture, 50, 'shared-illustration')
    deck.save(path)
    prepare_example(path)


def save(path, obj):
    path.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def test(out):
    out.mkdir(parents=True,exist_ok=True)
    if any(out.iterdir()):
        import tempfile
        out=Path(tempfile.mkdtemp(prefix='replay-',dir=out))
    base=out/'fixture.pptx'
    fixture(base)
    reference_hash=file_hash(base)
    intent={'objects':[{'page':1,'object':'50','expected':'bitmap-picture','meaning':'full-page artwork'},
                       {'page':2,'object':'40','expected':'group','meaning':'bars drawn as shapes'},
                       {'page':3,'object':'4','expected':'chart-with-workbook'},
                       {'page':3,'object':'20','expected':'native-table'},
                       {'page':4,'object':'3','expected':'native-text'}]}
    save(out/'fixture-intent.json',intent)
    inv=receipt(base,intent); save(out/'fixture-receipt.json',inv)
    assert inv['status']=='inspected', inv['structural_issues']
    assert inv['objects'][0]['full_canvas'] and all(c['status']=='verified' for c in inv['intents'])
    wrong=receipt(base,{'objects':[{'page':2,'object':'40','expected':'chart-with-workbook'}]})
    assert wrong['status']=='review' and wrong['intents'][0]['actual']=='group'
    same=delta(base,base); assert same['status']=='passed-delta' and not same['pre_existing']
    with ZipFile(base) as z:
        p4='ppt/slides/slide4.xml'; doc=xml(z.read(p4))
        text=by_id(doc,'3').find('.//a:t',ns); text.text='Edited package scope fixture'
        revised=out/'title-edit.pptx'; rewrite(base,revised,{p4:encode(doc)})
        scoped=delta(base,revised,allow_objects=[(4,'3')])
        assert scoped['status']=='passed-delta' and len(scoped['changed_parts'])==1
        unauthorized=delta(base,revised,allow_objects=[(4,'50')])
        assert unauthorized['forbidden_changes'][0]['part']==p4
        chart='ppt/charts/chart1.xml'; chartdoc=xml(z.read(chart))
        chartdoc.find('.//c:barChart/c:axId',ns).set('val','9000999')
        relname=relpart(p4); reldoc=xml(z.read(relname))
        next(r for r in reldoc if r.get('Type', '').endswith('/image')).set('Target','../media/missing.png')
        damaged=out/'broken-axis.pptx'; rewrite(base,damaged,{chart:encode(chartdoc)})
        previous=delta(base,damaged,allowed_parts=[chart])
        assert previous['status']=='failed' and previous['introduced'][0]['where']==[{'page':3,'object':'4'}]
        damaged2=out/'broken-axis-and-image.pptx'; rewrite(damaged,damaged2,{relname:encode(reldoc)})
        diff=delta(damaged,damaged2,allowed_parts=[relname])
        assert diff['status']=='failed' and len(diff['pre_existing'])==1 and diff['introduced'][0]['where']==[{'page':4,'object':'50'}]
    img=out/'new-picture.png'; img.write_bytes(graphic('#b86c4b'))
    independent=out/'image-edit.pptx'
    imgresult=replace_image(base,independent,4,'50',img,reference_hash)
    assert imgresult['status']=='passed-delta' and len(imgresult['changed_parts'])==3
    before,after=inv['objects'],receipt(independent)['objects']
    get=lambda rows,p: next(r for r in rows if r['page']==p and r['object']=='50')['media_part']
    assert get(before,1)==get(before,4)==get(after,1) and get(after,4)!=get(after,1)
    try:
        replace_image(base,base,4,'50',img)
        raise AssertionError('Overwrite was accepted')
    except ValueError:
        pass
    assert file_hash(base)==reference_hash
    save(out/'delta-axis-and-missing-image.json',diff)
    save(out/'delta-single-title.json',scoped)
    save(out/'delta-independent-image.json',imgresult)
    failedintent=wrong['intents'][0]
    summary={'status':'passed','fixture_sha256':reference_hash,'checked':[
        'native chart with workbook, native table, shape bars, full-page bitmap, shared picture and text distinguished',
        'unmet editability intent on p2 obj40 goes to review',
        'unchanged healthy source has no structural findings',
        'title edit restricted to p4 obj3; wrong object scope rejected',
        'replacement independent on p4 obj50 while p1 obj50 uses original bytes',
        'source overwrite rejected; source fingerprint unchanged',
        'corrupt chart-axis p3 obj4; inherited defect kept separate from missing picture p4 obj50'],
        'editability_downgrade':failedintent,'image_edit_file':independent.name}
    save(out/'regression-summary.json',summary)
    return summary


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path,help='Use a dedicated scratch directory')
    print(json.dumps(test(parser.parse_args().output),ensure_ascii=False,indent=2))
