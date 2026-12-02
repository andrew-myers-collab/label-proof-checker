# label-proof-checker

[![ci](https://github.com/andrew-myers-collab/label-proof-checker/actions/workflows/ci.yml/badge.svg)](https://github.com/andrew-myers-collab/label-proof-checker/actions/workflows/ci.yml)

A label proof is often checked by eye, so a wrong lot, a bad check digit, a barcode of the wrong type, or a field in the wrong place can reach print. `lpc` compares a label (an element list, or a PNG or JPEG image) with a JSON label specification and a JSON data record. It reports each difference with a rule ID. It is a second check for label designers, QA reviewers, and packaging engineers. It does not replace their review.

## Quick start

```
python -m lpc demo
```

This writes synthetic samples to `./demo_out`, checks the 11 element files, prints the findings, and exits 1 (the samples contain planted defects). It needs only Python 3.12 or newer. Other commands:

```
python -m lpc check --spec samples/label_spec.json --label samples/bad_lbl002.elements.json --record samples/bad_lbl002.record.json --format md
python -m lpc batch --spec samples/label_spec.json --dir samples
python -m lpc generate-sample --out my_samples
python -m unittest discover -s tests -t .
```

Exit codes: 0 = no ERROR; 1 = one or more ERROR; 2 = usage error, unreadable file, bad JSON, or an invalid spec. Errors go to stderr as `error: <text>`.

## Sample output (real)

`python -m lpc demo` without the image packages:

```
images skipped: dependencies not installed
bad_lbl001.elements.json: LBL001 ERROR lot: no text element matches this field
bad_lbl002.elements.json: LBL002 ERROR lot: record has A123, label has A124
bad_lbl003.elements.json: LBL003 ERROR item: element bbox [12, 5, 36, 4] is outside region [5, 5, 40, 8] (tolerance 2.0 mm)
bad_lbl004.elements.json: LBL004 ERROR barcode: barcode type is QRCode, spec needs DataMatrix
bad_lbl005.elements.json: LBL005 ERROR barcode: AI 01 value 10614141000018 is not 14 digits with a correct check digit
bad_lbl007.elements.json: LBL007 ERROR hri: text differs from the data in barcode field barcode
bad_lbl009.elements.json: LBL009 ERROR item: text height 1.5 mm is below the minimum 2.0 mm
bad_lbl011.elements.json: LBL011 ERROR barcode: AI 17 value 261331 is not a real date
extra_barcode.elements.json: LBL006 WARN -: barcode '(01)10614141000019' at [5, 30, 15, 15] belongs to no spec field
overlap.elements.json: LBL008 WARN item/lot: elements overlap by 36.0 x 1.0 mm
Checked 11 label(s): 8 ERROR, 2 WARN
```

`good.elements.json` gives no findings, so it adds no line. With `--format md` a file with no findings shows "no differences found".

## Spec, record, and element list

All lengths are millimeters. The origin is the top-left corner. A bbox is `[x, y, w, h]`. See `samples/` for full files.

- Spec: `spec_id`, `width_mm`, `height_mm`, `dpi`, and `fields`. A field has `id` (unique), `kind` (`text` or `barcode`), `region`, and `required` (default true). A text field has `match` (regex, matched in full; group 1 is the value), optional `record_key`, `min_height_mm`, and `hri_for` (the id of a barcode field). A barcode field has `format`, optional `gs1`, and `ai_record_keys` (AI to record key). A spec with a duplicate id, a bad regex, or a region outside the label exits 2.
- Record: a flat JSON object, for example `{"item_no": "DEMO-1001", "lot": "A123", "gtin": "10614141000019", "expiry": "261231"}`. Expiry is YYMMDD.
- Element list (`x.elements.json`): `width_mm`, `height_mm`, and `elements`. Each element has `type` (`text` or `barcode`), `text`, `bbox_mm`, and for a barcode, `format`.
- For `batch`, the record for `x.elements.json` or `x.png` is `x.record.json` in `--record-dir` (default: the label folder). A missing record skips the value checks (LBL002) for that file only.
- Matching runs first: for each field in spec order, the nearest unclaimed element of the right kind (by bbox center to region center) is claimed. An element is claimed once. Text is compared exactly, after the text is trimmed and runs of whitespace are collapsed.

## Rules

| ID | Severity | Meaning |
| --- | --- | --- |
| LBL001 | ERROR | A required field has no matching element. |
| LBL002 | ERROR | Text value, or a GS1 AI value, differs from the record. A missing AI also gives LBL002. |
| LBL003 | ERROR | The element is not inside its region plus `--tol-mm` (default 2.0) on all sides. |
| LBL004 | ERROR | The barcode type differs from the field `format`. |
| LBL005 | ERROR | AI 01 or AI 02 is not 14 digits, or its check digit is wrong. |
| LBL006 | WARN | A barcode on the label belongs to no field. Unclaimed text is not reported. |
| LBL007 | ERROR | Human-readable text (field with `hri_for`) differs from the barcode data. The characters `(`, `)` and space are ignored. |
| LBL008 | WARN | Two matched elements overlap by more than 0.5 mm in both axes. |
| LBL009 | ERROR | A text element is shorter than `min_height_mm`. |
| LBL010 | ERROR | The label size differs from the spec by more than 1 mm. For an image, size = pixels * 25.4 / dpi. |
| LBL011 | ERROR | AI 17, 11, 13, or 15 is not a real date (YYMMDD, day 00 allowed, YY 00-49 is 2000s). |
| LBL012 | INFO | Once per image: text fields are not checked because no OCR ran. INFO never changes the exit code. |
| LBL013 | ERROR | AI 10 or AI 21 is longer than 20 characters. |

The report order is file, then rule ID, then field id.

## Dependencies

- All rules, the element-list input, the spec check, the reports, and the demo use only the standard library. `lpc/rules.py` imports nothing else.
- PNG and JPEG input, and the sample images, need `Pillow` and `zxing-cpp` (`pip install -r requirements-images.txt`). Without them, image input exits 2. The image tests are skipped and the rest of the suite runs.
- `--ocr` is optional. It needs `pytesseract` (`pip install pytesseract`) and the Tesseract program. It is not in the requirements file. It is not covered by a test and was not run during the build.

## Design notes

- The image reader (`lpc/imageio.py`) turns an image into the same element list that the rules use. Barcode pixel positions become mm with `mm = px * 25.4 / dpi`, using the spec `dpi`.
- Without OCR, text elements do not exist in an image, so text fields are skipped and LBL012 is reported once.
- A barcode of the wrong type is still matched (when no barcode has the right type) so LBL004 can fire instead of LBL001.
- `batch` checks every `.elements.json`, `.png`, `.jpg`, and `.jpeg` file in the folder. The `demo` command checks only the element files.

## Limits

- The tool does not grade barcode print quality. ISO/IEC 15416 (linear) and ISO/IEC 15415 (2D) verification needs a calibrated verifier. The editions named in the build spec (2025 and 2024) were not confirmed at build time because the build had no web access.
- The tool does not claim that a label is compliant with any regulation or standard. "No differences found" means the checks listed above found no difference, nothing more.
- No color or font checks, no artwork approval, no neural OCR, no PDF input, no label editing.
- GS1 checks cover check digits, dates, and AI 10 and 21 length only. The GS1 General Specifications release was not confirmed at build time.
- Image text is not read unless `--ocr` is used.

All data in this repository is synthetic. The names, item numbers, lots, and the sample GTIN are fake.

## License

MIT. See `LICENSE`.
