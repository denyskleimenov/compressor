import tempfile
import unittest
from pathlib import Path

import pikepdf as pdf
from PIL import Image, ImageCms

from compress import compress, parse_mb


class CompressionTests(unittest.TestCase):
    def test_scan(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "Scan.pdf"
            Image.effect_noise((2150, 2150), 60).save(path, quality=95)
            LIMIT = parse_mb("3")
            original = path.read_bytes()
            self.assertGreater(len(original), LIMIT)
            dest, size = compress(path, LIMIT)
            self.assertLessEqual(size, LIMIT)
            self.assertEqual(original, path.read_bytes())
            with pdf.open(dest) as doc:
                self.assertEqual(len(doc.pages), 1)
                scan = pdf.PdfImage(next(iter(doc.pages[0].get_images().values())))
                scan.as_pil_image().load()

    def test_color_profile(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "Color.pdf"
            profile = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
            with pdf.new() as doc:
                page = doc.add_blank_page()
                icc = doc.make_stream(profile)
                icc.N = 3
                scan = doc.make_stream(Image.effect_noise((800, 800), 50).convert("RGB").tobytes())
                scan.Type, scan.Subtype = pdf.Name.XObject, pdf.Name.Image
                scan.Width = scan.Height = 800
                scan.BitsPerComponent = 8
                scan.ColorSpace = [pdf.Name.ICCBased, icc]
                page.Resources.XObject = pdf.Dictionary(Scan=scan)
                page.Contents = doc.make_stream(b"q 500 0 0 500 0 0 cm /Scan Do Q")
                doc.save(path)
            limit = parse_mb("0,5")
            dest, size = compress(path, limit)
            self.assertLessEqual(size, limit)
            with pdf.open(dest) as result:
                scan = result.pages[0].Resources.XObject.Scan
                self.assertEqual(scan.ColorSpace[1].read_bytes(), profile)
                self.assertEqual(scan.Filter, pdf.Name.DCTDecode)

    def test_duplicate(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "Photo.jpg"
            Image.effect_noise((800, 800), 60).save(path, quality=99)
            first, _ = compress(path)
            second, _ = compress(path)
            self.assertNotEqual(first, second)
            self.assertEqual(first.read_bytes(), second.read_bytes())
