import copy
import json
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile
from PIL import Image
from photo_use import bind, file_sha, trial

class PhotoUse(unittest.TestCase):
    def test_crop_bind_and_fallbacks(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp); Image.new('RGB',(100,200),'#326759').save(d/'source.png')
            job={'role':'generic_photo','canvas':[200,100],'slot':[.5,0,.5,1],
                 'title_zones':[[.05,.05,.4,.2]],'candidates':[{'id':'tool','path':'source.png','focus':[.5,.65]}]}
            t=trial(job,d,d/'trial')
            self.assertEqual(t['candidates']['tool']['source_box_px'],(0,80,100,180))
            self.assertEqual(trial({**job,'candidates':[]},d,d/'empty')['status'],'missing')
            r='http://schemas.openxmlformats.org/officeDocument/2006/relationships'
            p='http://schemas.openxmlformats.org/presentationml/2006/main'
            a='http://schemas.openxmlformats.org/drawingml/2006/main'
            package=d/'unit.pptx'
            with ZipFile(package,'w') as z:
                z.writestr('ppt/presentation.xml',f'<p:presentation xmlns:p="{p}" xmlns:r="{r}"><p:sldIdLst><p:sldId r:id="r1"/></p:sldIdLst><p:sldSz cx="200" cy="100"/></p:presentation>')
                z.writestr('ppt/_rels/presentation.xml.rels','<Relationships><Relationship Id="r1" Target="slides/slide7.xml"/></Relationships>')
                z.writestr('ppt/slides/slide7.xml',f'<p:sld xmlns:p="{p}" xmlns:r="{r}" xmlns:a="{a}"><p:cSld><p:spTree><p:pic><p:nvPicPr><p:cNvPr id="9"/></p:nvPicPr><p:blipFill><a:blip r:embed="image"/></p:blipFill><p:spPr><a:xfrm><a:off x="100" y="0"/><a:ext cx="100" cy="100"/></a:xfrm></p:spPr></p:pic></p:spTree></p:cSld></p:sld>')
                z.writestr('ppt/slides/_rels/slide7.xml.rels','<Relationships><Relationship Id="image" Target="../media/image1.png"/></Relationships>')
                z.write(d/'trial/tool.png','ppt/media/image1.png')
            rights=dict(license_id='CC0',license_url='https://example.test/terms',source_url='https://example.test/image',
                        author='fixture',reviewer='test',checked_at='2026-11-28',basis='synthetic example',
                        commercial_ok=True,redistribution_ok=True,third_party_cleared=True,attribution_required=False,
                        attribution='',modifications=['crop'])
            asset=dict(id='tool',path='source.png',sha256=file_sha(d/'source.png'),backend='stock',role='generic_photo',
                       slides=[1],status='approved',rights=rights)
            m={'schema_version':'1.3','assets':[asset]}; receipt=d/'trial/trial.json'
            def check():return bind(package,d,receipt,m,'tool',1,9,'subject remains visible')
            self.assertEqual(check()['status'],'bound')
            asset['rights']['license_id']='UNKNOWN'
            with self.assertRaisesRegex(ValueError,'unknown'):check()
            asset['rights']['license_id']='CC0'
            t['role']='evidence';receipt.write_text(json.dumps(t))
            asset.update(role='evidence',backend='existing')
            with self.assertRaisesRegex(ValueError,'approval'):check()
            asset['owner_approval']='original-owner record #18'; self.assertEqual(check()['status'],'bound')
            Image.new('RGB',(20,20),'white').save(d/'trial/tool.png')
            with self.assertRaisesRegex(ValueError,'changed'):check()

if __name__=='__main__':unittest.main()
