"""Write the synthetic sample files. All data is fake."""
import copy
import json
import os

from lpc import imageio

SPEC = {
    "spec_id": "DEMO-LBL-01", "width_mm": 100, "height_mm": 60, "dpi": 300,
    "fields": [
        {"id": "item", "kind": "text", "match": "^REF\\s+(\\S+)$", "record_key": "item_no",
         "required": True, "region": [5, 5, 40, 8], "min_height_mm": 2.0},
        {"id": "lot", "kind": "text", "match": "^LOT\\s+(\\S+)$", "record_key": "lot",
         "required": True, "region": [5, 15, 40, 8], "min_height_mm": 2.0},
        {"id": "barcode", "kind": "barcode", "format": "DataMatrix", "gs1": True,
         "required": True, "region": [55, 5, 40, 40],
         "ai_record_keys": {"01": "gtin", "10": "lot", "17": "expiry"}},
        {"id": "hri", "kind": "text", "match": "^(\\(01\\).+)$", "hri_for": "barcode",
         "required": True, "region": [55, 47, 40, 6], "min_height_mm": 2.0},
    ],
}
RECORD = {"item_no": "DEMO-1001", "lot": "A123", "gtin": "10614141000019", "expiry": "261231"}


def payload(gtin="10614141000019", expiry="261231", lot="A123"):
    return "(01)%s(17)%s(10)%s" % (gtin, expiry, lot)


def good():
    return {"width_mm": 100, "height_mm": 60, "elements": [
        {"type": "text", "text": "REF DEMO-1001", "bbox_mm": [5, 5, 36, 4]},
        {"type": "text", "text": "LOT A123", "bbox_mm": [5, 15, 36, 4]},
        {"type": "barcode", "format": "DataMatrix", "text": payload(), "bbox_mm": [55, 5, 30, 30]},
        {"type": "text", "text": payload(), "bbox_mm": [55, 47, 40, 4]},
    ]}


def _set_payload(doc, **kw):
    text = payload(**kw)
    doc["elements"][2]["text"] = text
    doc["elements"][3]["text"] = text


def variants():
    """Return {name: (element doc, record dict, expected rule IDs)}."""
    out = {"good": (good(), dict(RECORD), [])}

    d = good(); del d["elements"][1]
    out["bad_lbl001"] = (d, dict(RECORD), ["LBL001"])

    d = good(); d["elements"][1]["text"] = "LOT A124"
    out["bad_lbl002"] = (d, dict(RECORD), ["LBL002"])

    d = good(); d["elements"][0]["bbox_mm"] = [12, 5, 36, 4]
    out["bad_lbl003"] = (d, dict(RECORD), ["LBL003"])

    d = good(); d["elements"][2]["format"] = "QRCode"
    out["bad_lbl004"] = (d, dict(RECORD), ["LBL004"])

    d = good(); _set_payload(d, gtin="10614141000018")
    out["bad_lbl005"] = (d, dict(RECORD, gtin="10614141000018"), ["LBL005"])

    d = good(); d["elements"].append(
        {"type": "barcode", "format": "DataMatrix", "text": "(01)10614141000019",
         "bbox_mm": [5, 30, 15, 15]})
    out["extra_barcode"] = (d, dict(RECORD), ["LBL006"])

    d = good(); d["elements"][3]["text"] = payload(lot="A128")
    out["bad_lbl007"] = (d, dict(RECORD), ["LBL007"])

    d = good(); d["elements"][0]["bbox_mm"] = [5, 5, 36, 9]; d["elements"][1]["bbox_mm"] = [5, 13, 36, 4]
    out["overlap"] = (d, dict(RECORD), ["LBL008"])

    d = good(); d["elements"][0]["bbox_mm"] = [5, 5, 36, 1.5]
    out["bad_lbl009"] = (d, dict(RECORD), ["LBL009"])

    d = good(); _set_payload(d, expiry="261331")
    out["bad_lbl011"] = (d, dict(RECORD, expiry="261331"), ["LBL011"])
    return out


def _dump(path, obj):
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, indent=2)
        fh.write("\n")


def generate(out_dir):
    """Write all sample files. Return a list of the written names."""
    os.makedirs(out_dir, exist_ok=True)
    _dump(os.path.join(out_dir, "label_spec.json"), SPEC)
    planted = {}
    for name, (doc, record, expect) in variants().items():
        _dump(os.path.join(out_dir, name + ".elements.json"), doc)
        _dump(os.path.join(out_dir, name + ".record.json"), record)
        planted[name + ".elements.json"] = expect
    _dump(os.path.join(out_dir, "planted.json"), planted)
    if imageio.HAVE_IMAGES:
        v = variants()
        for name in ("good", "bad_lbl002"):
            doc = copy.deepcopy(v[name][0])
            if name == "bad_lbl002":
                _set_payload(doc, lot="A124")  # the barcode carries the wrong lot
            imageio.write_sample_image(os.path.join(out_dir, name + ".png"), doc, SPEC["dpi"])
    else:
        print("images skipped: dependencies not installed")
    return sorted(planted)
