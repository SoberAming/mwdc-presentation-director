"""Regression checks for final-file visual decisions and photographic blends."""
from io import BytesIO
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from PIL import Image
from photo_field import blend
from visual_delivery import NS, check_background, check_icon, named_shapes


def slide(background='', objects=''):
    return ET.fromstring(f'<p:sld xmlns:p="{NS["p"]}" xmlns:a="{NS["a"]}" xmlns:r="{NS["r"]}">'
                         f'<p:cSld>{background}<p:spTree>{objects}</p:spTree></p:cSld></p:sld>')


class TestVisualDelivery(unittest.TestCase):
    def test_flat_gradient_rejected(self):
        for color, passes in [('FFFFFF',False), ('CCDDCC',True)]:
            stops = ''.join(f'<a:gs pos="{pos}"><a:srgbClr val="{val}"/></a:gs>'
                            for pos,val in [(0,'FFFFFF'),(100000,color)])
            root = slide(f'<p:bg><p:bgPr><a:gradFill><a:gsLst>{stops}</a:gsLst></a:gradFill></p:bgPr></p:bg>')
            with ZipFile(BytesIO(), 'w') as z:
                if passes:
                    check_background(z, 'ppt/slides/slide1.xml', root, {}, {'kind':'gradient'}, (960,540))
                else:
                    with self.assertRaisesRegex(ValueError, 'distinct stops'):
                        check_background(z, 'ppt/slides/slide1.xml', root, {}, {'kind':'gradient'}, (960,540))

    def test_named_icon_and_wrong_page(self):
        root = slide(objects='<p:grpSp><p:nvGrpSpPr><p:cNvPr name="Locator" id="2"/></p:nvGrpSpPr>'
                            '<p:sp><p:spPr><a:prstGeom prst="ellipse"/></p:spPr></p:sp></p:grpSp>')
        icon = {'object':'Locator','label':'North entrance','meaning':'Public access'}
        with ZipFile(BytesIO(), 'w') as z:
            self.assertEqual(check_icon(z, {}, named_shapes(root), icon, ['North entrance'])['type'],'grpSp')
            with self.assertRaisesRegex(ValueError, '0 objects'):
                check_icon(z, {}, {}, icon, ['North entrance'])
            with self.assertRaisesRegex(ValueError, 'label is missing'):
                check_icon(z, {}, named_shapes(root), icon, ['Exit'])

    def test_inherited_with_local_cover(self):
        root = slide(objects='<p:pic><p:nvPicPr><p:cNvPr name="Local cover" id="2"/></p:nvPicPr>'
                            '<p:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="960" cy="540"/>'
                            '</a:xfrm></p:spPr></p:pic>')
        with ZipFile(BytesIO(), 'w') as z:
            z.writestr('ppt/slides/_rels/slide1.xml.rels',
                       '<Relationships><Relationship Id="rId1" Target="../slideLayouts/slideLayout1.xml"/></Relationships>')
            z.writestr('ppt/slideLayouts/slideLayout1.xml', ET.tostring(slide('<p:bg><p:bgPr/></p:bg>')))
            with self.assertRaisesRegex(ValueError, 'full-page graphic'):
                check_background(z, 'ppt/slides/slide1.xml', root, {}, {'kind':'inherited'}, (960,540))

    def test_photo_quiet_field_and_feather(self):
        photo = Image.new('RGB', (160,90), 'black')
        out = blend(photo, {'background':'#FFFFFF','text':'#111111'}, (640,360),
                    (0,0,1,1), [(0,.1,.55,.8)], 'right', 1., .1, (.5,.5))
        self.assertEqual(out.getpixel((352,180)),(255,255,255))
        self.assertEqual(out.getpixel((639,180)),(0,0,0))
        levels = [out.getpixel((x,180))[0] for x in range(352,385)]
        self.assertTrue(all(0 <= a-b < 20 for a,b in zip(levels,levels[1:])))


if __name__ == '__main__':
    unittest.main()
