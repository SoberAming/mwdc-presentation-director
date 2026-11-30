"""Measure reading-area protection and tonal limits of generated paper."""

import unittest

from PIL import Image, ImageChops, ImageFilter, ImageStat

from visual_spec_art import paper_image


class PaperBackgroundTests(unittest.TestCase):
    def test_leaves_the_reading_area_flat(self):
        ground = (250, 243, 225)
        page = paper_image(ground, (128, 65, 33), (.92, .29), (.1, .1, .68, .78), .6, (480, 270))
        reading = page.crop((48, 27, 374, 237))
        self.assertEqual(((250, 250), (243, 243), (225, 225)), reading.getextrema())

    def test_keeps_edge_wash_and_fiber_restrained_at_full_strength(self):
        ground = (250, 243, 225)
        options = (ground, (128, 65, 33), (.92, .29), (.1, .1, .68, .78), 1, (480, 270))
        page = paper_image(*options)
        self.assertEqual(page.tobytes(), paper_image(*options).tobytes())
        difference = ImageChops.difference(page, Image.new('RGB', page.size, ground))
        self.assertLessEqual(max(maximum for _, maximum in difference.getextrema()), 23)
        self.assertGreater(max(difference.getpixel((462, 79))), 10)
        outside = page.crop((449, 60, 477, 103))
        high_frequency = ImageChops.difference(outside, outside.filter(ImageFilter.GaussianBlur(2)))
        self.assertLess(max(ImageStat.Stat(high_frequency).rms), 3)

    def test_focal_position_changes_which_side_receives_light(self):
        ground = (250, 243, 225)
        right = paper_image(ground, (128, 65, 33), (.94, .35), (.23, .1, .54, .78), .8, (480, 270))
        left = paper_image(ground, (128, 65, 33), (.06, .35), (.23, .1, .54, .78), .8, (480, 270))
        self.assertGreater(sum(right.getpixel((24, 95))), sum(right.getpixel((455, 95))))
        self.assertGreater(sum(left.getpixel((455, 95))), sum(left.getpixel((24, 95))))


if __name__ == '__main__':
    unittest.main()
