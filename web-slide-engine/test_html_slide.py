from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import json
import unittest
from PIL import Image
import html_slide as engine

SAMPLE=Path(__file__).resolve().parents[1]/'examples/p0-native/fixture.pptx'

class StaticTransfer(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);r=self.root
        img=Image.new('RGB',(80,60),'#7b806c');img.save(r/'part.png')
        with ZipFile(SAMPLE) as src,ZipFile(r/'template.pptx','w') as dst:
            part,_=engine.choose(src,1)
            for f in src.infolist():
                data=src.read(f)
                if f.filename==part:
                    slide=engine.getxml(src,part);tree=slide.find('p:cSld/p:spTree',engine.ns)
                    for shape in list(tree):
                        if engine.ET.QName(shape).localname not in ('nvGrpSpPr','grpSpPr'):tree.remove(shape)
                    data=engine.xmlbytes(slide)
                dst.writestr(f,data)
        self.html='<main data-slide><h1 id="head" data-ppt="text">一行<br>二行</h1><img id="pic" data-ppt="image" src="part.png" alt="样件"><div id="swatch" data-ppt="raster"></div></main>'
        (r/'sample.html').write_text(self.html,'utf8')
        def item(name):return dict(path=name,approved=True,basis='synthetic fixture',sha256=engine.file_hash(r/name))
        self.memo=dict(scope=engine.SCOPED,decision='approved',basis='unit fixture',canvas=[1280,720],page=1,html=item('sample.html'),template=item('template.pptx'),assets=[dict(**item('part.png'),mime='image/png')],raster={'swatch':'smooth multistop band'})
        self.path=r/'approval.json';engine.write(self.path,self.memo)

    def test_bound_approval_and_unsupported_content(self):
        r=self.root;m=self.memo
        self.assertEqual(engine.inspect_html(r,m),{'head','swatch','pic'})
        engine.approved(self.path)
        for name,content,needle in [('missing picture',self.html.replace('part.png','private.png'),'unapproved image'),
                                    ('external',self.html.replace('part.png','https://site.test/part.png'),'local approved'),
                                    ('active page',self.html.replace('</main>','<script>demo()</script></main>'),'active'),
                                    ('raster text',self.html.replace('data-ppt="raster"></div>','data-ppt="raster">Title</div>'),'text-free')]:
            with self.subTest(name=name):
                (r/'sample.html').write_text(content,'utf8')
                with self.assertRaisesRegex(ValueError,needle):engine.inspect_html(r,m)
        with self.assertRaisesRegex(ValueError,'changed'):engine.approved(self.path)
        engine.write(self.path,{**m,'decision':'pending'})
        with self.assertRaisesRegex(ValueError,'approval'):engine.approved(self.path)

    def test_native_text_image_and_scoped_decoration(self):
        r=self.root; memo=self.memo
        with ZipFile(r/'template.pptx') as z:
            part,canvas=engine.choose(z,1)
        # The fixture is 16:9; set pixels proportional to its own true canvas.
        memo['canvas']=[1280,round(1280*canvas[1]/canvas[0])]
        rows=[dict(kind='text',id='head',box=[50,40,500,120],fill='rgba(0, 0, 0, 0)',color='rgb(10, 35, 40)',font='Microsoft YaHei',size=45,leading=55,bold=True,italic=False,lines=[{'text':'一行'},{'text':'二行'}]),
              dict(kind='image',id='pic',box=[600,40,400,360],fit='cover',natural=[80,60],source='part.png',alt='样件'),
              dict(kind='raster',id='swatch',box=[50,280,250,12])]
        Image.new('RGBA',(250,12),(40,50,60,221)).save(r/'swatch.png')
        audit=engine.rebuild(r,memo,{'background':'rgb(255, 255, 255)','objects':rows,'browser':'fixture'},r,r/'out.pptx')
        self.assertEqual([x['status'] for x in audit['objects']],['native-text','editable-picture','local-raster'])
        self.assertEqual(audit['objects'][0]['lines'],['一行','二行']);self.assertGreater(audit['protected_master_layout_theme_parts'],0)
        with ZipFile(r/'template.pptx') as old,ZipFile(r/'out.pptx') as new:
            for n in old.namelist():
                if n!=part and n!=engine.relpart(part) and n!='[Content_Types].xml':self.assertEqual(old.read(n),new.read(n))
            slide=engine.getxml(new,part)
            self.assertEqual(len(slide.findall('p:cSld/p:spTree/p:pic',engine.ns)),2)
        nonempty=dict(memo,template={'path':'out.pptx'})
        with self.assertRaisesRegex(ValueError,'empty native'):engine.rebuild(r,nonempty,{'objects':rows},r,r/'declined.pptx')

if __name__=='__main__':unittest.main()
