import json
import os
import tempfile
import unittest

from lpc import imageio
from tests.helpers import cli

HAVE_IMAGES = imageio.HAVE_IMAGES


class ImageTests(unittest.TestCase):
    def test_pixel_to_mm(self):
        self.assertAlmostEqual(imageio.pixel_to_mm(300, 300), 25.4)
        self.assertAlmostEqual(imageio.pixel_to_mm(1181, 300), 99.99, places=2)

    @unittest.skipUnless(HAVE_IMAGES, "Pillow and zxing-cpp not installed")
    def test_png_good_passes(self):
        with tempfile.TemporaryDirectory() as d:
            cli(["generate-sample", "--out", d])
            code, out, err = cli(["check", "--spec", os.path.join(d, "label_spec.json"),
                                  "--label", os.path.join(d, "good.png"),
                                  "--record", os.path.join(d, "good.record.json"), "--format", "json"])
        data = json.loads(out)
        self.assertEqual(code, 0, err)
        self.assertEqual([f["rule"] for f in data["findings"]], ["LBL012"])
        self.assertEqual(data["errors"], 0)

    @unittest.skipUnless(HAVE_IMAGES, "Pillow and zxing-cpp not installed")
    def test_png_wrong_lot_lbl002(self):
        with tempfile.TemporaryDirectory() as d:
            cli(["generate-sample", "--out", d])
            code, out, _ = cli(["check", "--spec", os.path.join(d, "label_spec.json"),
                                "--label", os.path.join(d, "bad_lbl002.png"),
                                "--record", os.path.join(d, "bad_lbl002.record.json"), "--format", "json"])
        rules_found = sorted(f["rule"] for f in json.loads(out)["findings"])
        self.assertEqual(code, 1)
        self.assertEqual(rules_found, ["LBL002", "LBL012"])


if __name__ == "__main__":
    unittest.main()
