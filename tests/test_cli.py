import json
import os
import tempfile
import unittest
from unittest import mock

from lpc import sample
from tests.helpers import cli, write_json


class CliTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.dir = cls.tmp.name
        with mock.patch("lpc.imageio.HAVE_IMAGES", False):
            cli(["generate-sample", "--out", cls.dir])
        cls.spec = os.path.join(cls.dir, "label_spec.json")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def p(self, name):
        return os.path.join(self.dir, name)

    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.scratch = scratch.name

    def sp(self, name):
        return os.path.join(self.scratch, name)

    def check(self, name, *extra):
        return cli(["check", "--spec", self.spec, "--label", self.p(name + ".elements.json"),
                    "--record", self.p(name + ".record.json"), *extra])

    def test_exit_0_good(self):
        code, out, err = self.check("good")
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "Checked 1 label(s): 0 ERROR, 0 WARN")
        self.assertEqual(err, "")

    def test_exit_1_bad(self):
        code, out, _ = self.check("bad_lbl002")
        self.assertEqual(code, 1)
        self.assertIn("bad_lbl002.elements.json: LBL002 ERROR lot:", out)
        self.assertTrue(out.strip().endswith("Checked 1 label(s): 1 ERROR, 0 WARN"))

    def test_warn_only_exit_0(self):
        code, out, _ = self.check("extra_barcode")
        self.assertEqual(code, 0)
        self.assertIn("LBL006 WARN", out)

    def test_exit_2_bad_json(self):
        bad = self.sp("broken.elements.json")
        with open(bad, "w") as fh:
            fh.write("{not json")
        code, out, err = cli(["check", "--spec", self.spec, "--label", bad])
        self.assertEqual(code, 2)
        self.assertTrue(err.startswith("error: bad JSON"))
        code, _, err = cli(["check", "--spec", self.spec, "--label", self.p("missing.elements.json")])
        self.assertEqual(code, 2)
        code, _, err = cli(["check"])
        self.assertEqual(code, 2)
        self.assertIn("error:", err)

    def test_exit_2_bad_spec(self):
        s = sample.SPEC.copy()
        s["fields"] = s["fields"] + [dict(s["fields"][0])]  # duplicate id
        path = self.sp("dup_spec.json")
        write_json(path, s)
        code, _, err = cli(["check", "--spec", path, "--label", self.p("good.elements.json")])
        self.assertEqual(code, 2)
        self.assertIn("duplicate field id", err)

    def test_exit_2_image_without_deps(self):
        png = self.sp("fake.png")
        with open(png, "wb") as fh:
            fh.write(b"not a real image")
        with mock.patch("lpc.imageio.HAVE_IMAGES", False):
            code, out, err = cli(["check", "--spec", self.spec, "--label", png])
        self.assertEqual(code, 2)
        self.assertEqual(err.strip(), "error: image input needs Pillow and zxing-cpp "
                                      "(pip install -r requirements-images.txt)")

    def test_format_json_shape(self):
        code, out, _ = self.check("bad_lbl004", "--format", "json")
        data = json.loads(out)
        self.assertEqual(code, 1)
        self.assertEqual(set(data), {"spec_id", "checked", "errors", "warnings", "findings"})
        self.assertEqual(set(data["findings"][0]), {"file", "rule", "severity", "field", "message"})
        self.assertEqual((data["checked"], data["errors"], data["warnings"]), (1, 1, 0))

    def test_format_md(self):
        _, out, _ = self.check("good", "--format", "md")
        self.assertIn("no differences found", out)
        self.assertIn("does not grade barcode print quality", out)
        _, out, _ = self.check("bad_lbl004", "--format", "md")
        self.assertIn("| LBL004 | ERROR |", out)

    def test_batch_counts(self):
        code, out, _ = cli(["batch", "--spec", self.spec, "--dir", self.dir])
        self.assertEqual(code, 1)
        self.assertTrue(out.strip().endswith("Checked 11 label(s): 8 ERROR, 2 WARN"), out)

    def test_batch_missing_record_skips_value_checks(self):
        with tempfile.TemporaryDirectory() as d:
            for name in ("bad_lbl002.elements.json",):
                with open(self.p(name), "rb") as src, open(os.path.join(d, name), "wb") as dst:
                    dst.write(src.read())
            code, out, _ = cli(["batch", "--spec", self.spec, "--dir", d])
            self.assertEqual(code, 0)
            code, out, _ = cli(["batch", "--spec", self.spec, "--dir", d, "--record-dir", self.dir])
            self.assertEqual(code, 1)

    def test_planted_match(self):
        with open(self.p("planted.json")) as fh:
            planted = json.load(fh)
        self.assertEqual(len(planted), 11)
        for name, expected in planted.items():
            stem = name[:-len(".elements.json")]
            _, out, _ = self.check(stem, "--format", "json")
            got = sorted(f["rule"] for f in json.loads(out)["findings"])
            self.assertEqual(got, sorted(expected), name)

    def test_crlf_checkout(self):
        with tempfile.TemporaryDirectory() as d:
            for name in os.listdir(self.dir):
                with open(self.p(name), "rb") as src:
                    data = src.read().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
                with open(os.path.join(d, name), "wb") as dst:
                    dst.write(data)
            code, out, _ = cli(["batch", "--spec", os.path.join(d, "label_spec.json"), "--dir", d])
            self.assertEqual(code, 1)
            self.assertTrue(out.strip().endswith("Checked 11 label(s): 8 ERROR, 2 WARN"), out)

    def test_demo(self):
        old = os.getcwd()
        with tempfile.TemporaryDirectory() as d:
            os.chdir(d)
            try:
                with mock.patch("lpc.imageio.HAVE_IMAGES", False):
                    code, out, _ = cli(["demo"])
            finally:
                os.chdir(old)
        self.assertEqual(code, 1)
        self.assertEqual(out.count("images skipped"), 1)
        for rule in ("LBL001", "LBL002", "LBL003", "LBL004", "LBL005", "LBL006",
                     "LBL007", "LBL008", "LBL009", "LBL011"):
            self.assertIn(rule, out)
        self.assertTrue(out.strip().endswith("Checked 11 label(s): 8 ERROR, 2 WARN"))


if __name__ == "__main__":
    unittest.main()
