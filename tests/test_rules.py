import unittest

from lpc import rules
from lpc.spec import LpcError, check_spec
from tests.helpers import good, ids, record, run, spec


class RuleTests(unittest.TestCase):
    def test_good_has_no_findings(self):
        self.assertEqual(run(spec(), good(), record()), [])

    def test_lbl001_missing(self):
        d = good(); del d["elements"][1]
        self.assertEqual(ids(run(spec(), d, record())), ["LBL001"])
        self.assertNotIn("LBL001", ids(run(spec(), good(), record())))

    def test_lbl002_text_value(self):
        d = good(); d["elements"][1]["text"] = "LOT A124"
        found = run(spec(), d, record())
        self.assertEqual(ids(found), ["LBL002"])
        self.assertEqual(found[0].field, "lot")
        self.assertNotIn("LBL002", ids(run(spec(), good(), record())))

    def test_lbl002_ai_value(self):
        d = good(); d["elements"][2]["text"] = "(01)10614141000019(17)261231(10)B999"
        found = [f for f in run(spec(), d, record()) if f.rule == "LBL002"]
        self.assertEqual(len(found), 1)
        self.assertIn("AI 10", found[0].message)
        d["elements"][2]["text"] = "(01)10614141000019(10)A123"  # AI 17 missing
        found = [f for f in run(spec(), d, record()) if f.rule == "LBL002"]
        self.assertTrue(any("AI 17 is missing" in f.message for f in found))

    def test_lbl003_outside_region(self):
        d = good(); d["elements"][0]["bbox_mm"] = [12, 5, 36, 4]
        self.assertEqual(ids(run(spec(), d, record())), ["LBL003"])

    def test_lbl003_inside_tolerance(self):
        d = good(); d["elements"][0]["bbox_mm"] = [11, 5, 36, 4]  # 2 mm past the edge
        self.assertEqual(run(spec(), d, record()), [])
        self.assertEqual(ids(run(spec(), d, record(), tol=1.0)), ["LBL003"])

    def test_lbl004_format(self):
        d = good(); d["elements"][2]["format"] = "QRCode"
        self.assertEqual(ids(run(spec(), d, record())), ["LBL004"])
        d["elements"][2]["format"] = "datamatrix"  # case-insensitive
        self.assertEqual(run(spec(), d, record()), [])

    def test_lbl005_check_digit(self):
        d = good()
        d["elements"][2]["text"] = d["elements"][3]["text"] = "(01)10614141000018(17)261231(10)A123"
        self.assertIn("LBL005", ids(run(spec(), d)))
        d["elements"][2]["text"] = d["elements"][3]["text"] = "(01)1061414100001(17)261231(10)A123"
        self.assertIn("LBL005", ids(run(spec(), d)))  # 13 digits
        self.assertNotIn("LBL005", ids(run(spec(), good())))

    def test_lbl006_extra_barcode(self):
        d = good()
        d["elements"].append({"type": "barcode", "format": "DataMatrix", "text": "(01)10614141000019",
                              "bbox_mm": [5, 30, 15, 15]})
        found = run(spec(), d, record())
        self.assertEqual(ids(found), ["LBL006"])
        self.assertEqual(found[0].severity, "WARN")
        self.assertEqual(run(spec(), good(), record()), [])

    def test_lbl007_hri_mismatch(self):
        d = good(); d["elements"][3]["text"] = "(01)10614141000019(17)261231(10)A128"
        self.assertEqual(ids(run(spec(), d, record())), ["LBL007"])
        d["elements"][3]["text"] = "(01) 10614141000019 (17)261231 (10)A123"  # spaces ignored
        self.assertEqual(run(spec(), d, record()), [])

    def test_lbl008_overlap(self):
        d = good(); d["elements"][0]["bbox_mm"] = [5, 5, 36, 9]; d["elements"][1]["bbox_mm"] = [5, 13, 36, 4]
        found = run(spec(), d, record())
        self.assertEqual(ids(found), ["LBL008"])
        self.assertEqual(found[0].severity, "WARN")
        d["elements"][1]["bbox_mm"] = [5, 13.8, 36, 4]  # overlap 0.2 mm is allowed
        d["elements"][0]["bbox_mm"] = [5, 5, 36, 9]
        self.assertEqual(run(spec(), d, record()), [])

    def test_lbl009_small_text(self):
        d = good(); d["elements"][0]["bbox_mm"] = [5, 5, 36, 1.5]
        self.assertEqual(ids(run(spec(), d, record())), ["LBL009"])
        d["elements"][0]["bbox_mm"] = [5, 5, 36, 2.0]
        self.assertEqual(run(spec(), d, record()), [])

    def test_lbl010_size(self):
        d = good(); d["width_mm"] = 105
        self.assertEqual(ids(run(spec(), d, record())), ["LBL010"])
        d["width_mm"] = 100.9
        self.assertEqual(run(spec(), d, record()), [])

    def test_lbl011_bad_date(self):
        for bad in ("261331", "260031", "260230", "26123"):
            d = good(); d["elements"][2]["text"] = "(01)10614141000019(17)%s(10)A123" % bad
            self.assertIn("LBL011", ids(run(spec(), d)), bad)
        self.assertNotIn("LBL011", ids(run(spec(), good())))

    def test_lbl011_day_zero_ok(self):
        self.assertTrue(rules.valid_date("261200"))
        self.assertFalse(rules.valid_date("260000"))
        self.assertFalse(rules.valid_date("500229"))  # 1950 is not a leap year
        self.assertTrue(rules.valid_date("000229"))  # 2000 is a leap year

    def test_lbl012_only_for_images(self):
        d = good(); d["image"] = True
        self.assertEqual(ids(run(spec(), d, record())), ["LBL012"])
        self.assertNotIn("LBL012", ids(run(spec(), good(), record())))

    def test_lbl013_long_lot(self):
        lot = "A" * 21
        d = good(); d["elements"][2]["text"] = "(01)10614141000019(17)261231(10)" + lot
        self.assertIn("LBL013", ids(run(spec(), d)))
        d["elements"][2]["text"] = "(01)10614141000019(17)261231(10)" + "A" * 20
        self.assertNotIn("LBL013", ids(run(spec(), d)))


class MatchingTests(unittest.TestCase):
    def test_nearest_candidate_wins(self):
        d = good()
        d["elements"].append({"type": "text", "text": "LOT ZZZ", "bbox_mm": [5, 40, 36, 4]})
        found = run(spec(), d, record())
        self.assertEqual(run(spec(), good(), record()), [])
        self.assertNotIn("LBL002", ids(found))  # LOT A123 sits nearer to the region

    def test_element_claimed_once(self):
        s = spec()
        s["fields"].append(dict(s["fields"][1], id="lot2", region=[5, 25, 40, 8]))
        found = run(s, good(), record())
        self.assertEqual([(f.rule, f.field) for f in found], [("LBL001", "lot2")])

    def test_whitespace_normalized(self):
        d = good(); d["elements"][1]["text"] = "  LOT \t A123  "
        self.assertEqual(run(spec(), d, record()), [])


class Gs1Tests(unittest.TestCase):
    def test_check_digit_known_values(self):
        self.assertEqual(rules.check_digit("1061414100001"), 9)
        self.assertTrue(rules.gtin_ok("10614141000019"))
        self.assertFalse(rules.gtin_ok("10614141000018"))

    def test_ai_parse_parentheses(self):
        self.assertEqual(rules.parse_ais("(01)10614141000019(17)261231(10)A123"),
                         [("01", "10614141000019"), ("17", "261231"), ("10", "A123")])
        self.assertEqual(rules.parse_ais("no parentheses"), [])


class SpecCheckTests(unittest.TestCase):
    def test_spec_ok(self):
        check_spec(spec())

    def test_spec_duplicate_id(self):
        s = spec(); s["fields"][1]["id"] = "item"
        with self.assertRaises(LpcError):
            check_spec(s)

    def test_spec_bad_regex(self):
        s = spec(); s["fields"][0]["match"] = "(unclosed"
        with self.assertRaises(LpcError):
            check_spec(s)

    def test_spec_region_outside_label(self):
        s = spec(); s["fields"][0]["region"] = [90, 5, 40, 8]
        with self.assertRaises(LpcError):
            check_spec(s)


if __name__ == "__main__":
    unittest.main()
