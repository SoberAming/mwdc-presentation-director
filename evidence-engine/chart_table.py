"""Synchronize one native categorical chart and its labeled PowerPoint table from a checked source."""
import argparse
from decimal import Decimal
from io import BytesIO
from hashlib import sha256
import os
import json
from pathlib import Path
import sys
import tempfile
from zipfile import ZipFile

from lxml import etree as ET
from openpyxl import load_workbook
from pptx import Presentation
from pptx.chart.data import CategoryChartData

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'package-audit'))
from package_audit import relpart, target, ns, encode

def issues(data):
    missing = []
    for key in ('source', 'unit', 'period'):
        if not isinstance(data.get(key), str) or not data[key].strip():
            missing.append(key)
    if type(data.get('precision')) != int or not 0 <= data['precision'] <= 8:
        missing.append('precision')
    if type(data.get('additive')) != bool:
        missing.append('additive')
    categories = data.get('categories', [])
    if not isinstance(categories,list) or not categories or not all(isinstance(x,str) and x.strip() for x in categories) or len(categories) != len(set(categories)):
        missing.append('categories')
        return missing
    series = data.get('series',[])
    if not isinstance(series,list) or not series:
        return missing+['series']
    names=set()
    for i, row in enumerate(series):
        if not isinstance(row,dict) or not isinstance(row.get('name'),str) or not row['name'].strip() or row['name'] in names:
            missing.append(f'series[{i}].name')
            continue
        names.add(row['name'])
        vals = row.get('values')
        if not isinstance(vals,list) or len(vals)!=len(categories):
            missing.append(f'series[{i}].values')
            continue
        for j, v in enumerate(vals):
            if type(v) not in (int,float) or not Decimal(str(v)).is_finite():
                missing.append(f'series[{i}].values[{j}]')
    return missing

def rows(data):
    def fmt(v):
        return f"{Decimal(str(v)):.{data['precision']}f}"
    head=['类别']+[f"{s['name']}（{data['unit']}）" for s in data['series']]
    result=[head]+[[cat]+[fmt(s['values'][i]) for s in data['series']] for i,cat in enumerate(data['categories'])]
    if data['additive']:
        result.append(['合计']+[fmt(sum(Decimal(str(x)) for x in s['values'])) for s in data['series']])
    return result

def linked(z,owner, rel_id):
    rel=ET.fromstring(z.read(relpart(owner)))
    matches=[r for r in rel if r.get('Id')==rel_id and r.get('TargetMode')!='External']
    if len(matches)!=1:
        raise ValueError(f'内部引用不能唯一定位：{owner} {rel_id}')
    return target(owner,matches[0].get('Target'))

def parts(z, page, shape):
    presentation=ET.fromstring(z.read('ppt/presentation.xml'))
    ids=presentation.findall('p:sldIdLst/p:sldId',ns)
    if not 1<=page<=len(ids):
        raise ValueError('页码超出范围')
    rid='{'+ns['r']+'}id'
    slide=linked(z,'ppt/presentation.xml',ids[page-1].get(rid))
    raw=ET.fromstring(z.read(slide))
    found=raw.xpath('.//p:graphicFrame[p:nvGraphicFramePr/p:cNvPr/@name=$name]//c:chart',namespaces=ns,name=shape)
    if len(found)!=1:
        raise ValueError('无法唯一定位原生图表：'+shape)
    chart=linked(z,slide,found[0].get(rid))
    root=ET.fromstring(z.read(chart))
    refs=root.findall('c:externalData',ns)
    if len(refs)!=1:
        raise ValueError('图表缺少唯一的内嵌源表')
    book=linked(z,chart,refs[0].get(rid))
    return slide,chart,book

def native(slide,name):
    matches=[shape for shape in slide.shapes if shape.name==name]
    if len(matches)!=1:
        raise ValueError(f'未唯一定位到对象 {name}')
    return matches[0]

def expected_format(data):
    return '0'+('.'+'0'*data['precision'] if data['precision'] else '')

def audit(deck, data):
    if pending:=issues(data):
        return {'status':'needs_source','fields':pending}
    page=data['page']
    slide=Presentation(deck).slides[page-1]
    chart=native(slide,data['chart']).chart
    table=native(slide,data['table']).table
    errors=[]
    def check(value, expected, loc):
        if value!=expected:
            errors.append({'page':page,'object':loc,'expected':expected,'actual':value})
    if len(chart.plots)!=1:
        raise ValueError('组合图需分别登记各组坐标轴和序列。')
    categories=data['categories']; series=data['series']; matrix=rows(data)
    check([x.label for x in chart.plots[0].categories],categories,data['chart']+'/类别')
    check([(s.name,list(s.values)) for s in chart.series],[(s['name'],s['values']) for s in series],data['chart']+'/序列')
    check([[cell.text for cell in row.cells] for row in table.rows],matrix,data['table'])
    check(chart.plots[0].has_data_labels,True,data['chart']+'/原生数值标签')
    if chart.plots[0].has_data_labels:
        labels=chart.plots[0].data_labels
        check(labels.show_value,True,data['chart']+'/显示数值')
        check(labels.number_format,expected_format(data),data['chart']+'/显示精度')
    source=native(slide,data['source_shape']).text
    for key in ('source','unit','period'):
        if data[key] not in source:
            errors.append({'page':page,'object':data['source_shape'],'missing':key})
    with ZipFile(deck) as z:
        _,_,book=parts(z,page,data['chart'])
        wb=load_workbook(BytesIO(z.read(book)),read_only=True,data_only=True)
        vals=[list(row) for row in wb.active.values]
        expected=[[None]+[s['name'] for s in series]]+[[c]+[s['values'][j] for s in series] for j,c in enumerate(categories)]
        check(vals,expected,book);wb.close()
    return {'status':'review' if errors else 'verified','page':page,'route':'native_chart_and_workbook',
            'unit':data['unit'],'source':data['source'],'period':data['period'],'table':matrix,'issues':errors}

def sync(source,out,data):
    if pending:=issues(data):
        return {'status':'needs_source','fields':pending}
    source,out=Path(source),Path(out)
    if source.resolve()==out.resolve() or out.exists():
        raise ValueError('请使用新的输出路径')
    page=data['page']
    source_hash=sha256(source.read_bytes()).digest()
    pres=Presentation(source); slide=pres.slides[page-1]
    chart=native(slide,data['chart']).chart
    table=native(slide,data['table']).table
    if len(chart.plots)!=1:
        raise ValueError('组合图需分别登记各组坐标轴和序列。')
    matrix=rows(data)
    if len(table.rows)!=len(matrix) or len(table.columns)!=len(matrix[0]):
        raise ValueError('表格行列不同，需按新数据尺寸重新排版')
    with ZipFile(source) as z:
        slidepart, chartpart, bookpart=parts(z,page,data['chart'])
        # Changing a shared chart or workbook affects other slides. Request scoped reauthoring.
        from package_audit import relowner
        count={chartpart:0,bookpart:0}
        for name in z.namelist():
            if not name.endswith('.rels'):continue
            for rel in ET.fromstring(z.read(name)):
                if rel.get('TargetMode')=='External':continue
                ref=target(relowner(name),rel.get('Target',''))
                if ref in count:count[ref]+=1
        if set(count.values())!={1}:
            raise ValueError('存在共享图表或工作簿；请先分离引用')
        data_for_chart=CategoryChartData(); data_for_chart.categories=data['categories']
        for s in data['series']:
            data_for_chart.add_series(s['name'],s['values'],number_format=expected_format(data))
        chart.replace_data(data_for_chart)
        plot=chart.plots[0];plot.has_data_labels=True;plot.data_labels.show_value=True
        plot.data_labels.number_format=expected_format(data)
        for i,row in enumerate(matrix):
            for j,val in enumerate(row):
                body=table.cell(i,j).text_frame
                p=body.paragraphs[0]
                if p.runs and len(body.paragraphs)==1:
                    p.runs[0].text=val
                    for extra in p.runs[1:]:extra.text=''
                else:body.text=val
        ss=native(slide,data['source_shape']).text_frame.paragraphs[0]
        source_line=f"来源：{data['source']}　｜　统计期：{data['period']}　｜　单位：{data['unit']}"
        if ss.runs:
            ss.runs[0].text=source_line
            for extra in ss.runs[1:]:extra.text=''
        else:ss.text=source_line
        patches={slidepart:encode(slide._element),chartpart:chart.part.blob,bookpart:chart.part.chart_workbook.xlsx_part.blob}
        out.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=out.parent) as temp:
            new=Path(temp)/'updated.pptx'
            with ZipFile(new,'w') as dst:
                for record in z.infolist():
                    dst.writestr(record,patches.get(record.filename,z.read(record)))
            result=audit(new,data)
            if result['status']!='verified':raise ValueError(result)
            if sha256(source.read_bytes()).digest()!=source_hash:
                raise ValueError('源稿已变更，请重新读取。')
            os.link(new,out)
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('deck');p.add_argument('definition',type=Path);p.add_argument('--write',type=Path)
    a=p.parse_args();data=json.loads(a.definition.read_text('utf-8-sig'))
    result=sync(a.deck,a.write,data) if a.write else audit(a.deck,data)
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return 0 if result['status']=='verified' else 1

if __name__=='__main__':
    raise SystemExit(main())
