"""Label rules LBL001-LBL013. Standard library only.

All rules work on an element list (a dict), never on pixels.
"""
import datetime
import re
from collections import namedtuple

Finding = namedtuple("Finding", "rule severity field message")

SEVERITY = {
    "LBL001": "ERROR", "LBL002": "ERROR", "LBL003": "ERROR", "LBL004": "ERROR",
    "LBL005": "ERROR", "LBL006": "WARN", "LBL007": "ERROR", "LBL008": "WARN",
    "LBL009": "ERROR", "LBL010": "ERROR", "LBL011": "ERROR", "LBL012": "INFO",
    "LBL013": "ERROR",
}
RULE_TEXT = {
    "LBL001": "A required field has no matching element.",
    "LBL002": "A label value differs from the data record.",
    "LBL003": "An element is outside its region (plus tolerance).",
    "LBL004": "The barcode type differs from the spec.",
    "LBL005": "AI 01 or AI 02 is not 14 digits or has a wrong check digit.",
    "LBL006": "A barcode on the label belongs to no spec field.",
    "LBL007": "The human-readable text differs from the barcode data.",
    "LBL008": "Two matched elements overlap.",
    "LBL009": "Text is shorter than the minimum height.",
    "LBL010": "The label size differs from the spec size.",
    "LBL011": "A GS1 date is not a real calendar date.",
    "LBL012": "Text fields in an image are not checked (no OCR ran).",
    "LBL013": "AI 10 or AI 21 is longer than 20 characters.",
}
DATE_AIS = ("17", "11", "13", "15")
AI_RE = re.compile(r"\((\d{2,4})\)([^(]*)")
EPS = 1e-9
SIZE_TOL_MM = 1.0
OVERLAP_MM = 0.5


# --- GS1 helpers ---------------------------------------------------------

def check_digit(digits13):
    """Return the GS1 check digit for the first 13 digits."""
    total = 0
    for i, ch in enumerate(reversed(digits13)):
        total += int(ch) * (3 if i % 2 == 0 else 1)
    return (10 - total % 10) % 10


def gtin_ok(value):
    """True when value is 14 digits with a correct check digit."""
    return (len(value) == 14 and value.isdigit()
            and check_digit(value[:13]) == int(value[13]))


def parse_ais(payload):
    """Split '(01)123(10)ABC' into [('01', '123'), ('10', 'ABC')]."""
    return [(m.group(1), m.group(2)) for m in AI_RE.finditer(payload)]


def valid_date(value):
    """Check a GS1 YYMMDD date. Day 00 is allowed."""
    if len(value) != 6 or not value.isdigit():
        return False
    yy, mm, dd = int(value[:2]), int(value[2:4]), int(value[4:])
    year = 2000 + yy if yy < 50 else 1900 + yy
    try:
        datetime.date(year, mm, dd if dd else 1)
    except ValueError:
        return False
    return True


# --- geometry (millimeters) ---------------------------------------------

def normalize(text):
    """Trim and collapse runs of whitespace."""
    return " ".join(text.split())


def _center(b):
    return (b[0] + b[2] / 2.0, b[1] + b[3] / 2.0)


def _inside(b, region, tol):
    return (b[0] >= region[0] - tol - EPS
            and b[1] >= region[1] - tol - EPS
            and b[0] + b[2] <= region[0] + region[2] + tol + EPS
            and b[1] + b[3] <= region[1] + region[3] + tol + EPS)


def _overlap(a, b):
    ox = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])
    oy = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
    return ox, oy


# --- matching ------------------------------------------------------------

def _pick(cands, region):
    """Choose the candidate whose center is nearest to the region center."""
    rc = _center(region)

    def dist(c):
        cx, cy = _center(c["el"]["bbox_mm"])
        return ((cx - rc[0]) ** 2 + (cy - rc[1]) ** 2, c["idx"])
    return min(cands, key=dist)


def match_fields(spec, elements):
    """Return {field id: match dict} in spec order. Each element is claimed once."""
    claimed = set()
    found = {}
    for f in spec["fields"]:
        cands = []
        if f["kind"] == "text":
            for i, el in enumerate(elements):
                if el["type"] != "text" or i in claimed:
                    continue
                m = re.fullmatch(f["match"], normalize(el["text"]))
                if m:
                    value = m.group(1) if m.re.groups else m.group(0)
                    cands.append({"idx": i, "el": el, "value": value})
        else:
            free = [(i, el) for i, el in enumerate(elements)
                    if el["type"] == "barcode" and i not in claimed]
            same = [(i, el) for i, el in free
                    if str(el.get("format", "")).lower() == f["format"].lower()]
            for i, el in (same or free):
                cands.append({"idx": i, "el": el, "value": el["text"]})
        if cands:
            best = _pick(cands, f["region"])
            claimed.add(best["idx"])
            found[f["id"]] = best
    found["_claimed"] = claimed
    return found


# --- rules ---------------------------------------------------------------

def _add(out, rule, field, message):
    out.append(Finding(rule, SEVERITY[rule], field, message))


def _check_barcode(out, f, m, record):
    el = m["el"]
    fid = f["id"]
    if str(el.get("format", "")).lower() != f["format"].lower():
        _add(out, "LBL004", fid,
             "barcode type is %s, spec needs %s" % (el.get("format"), f["format"]))
    ais = parse_ais(el["text"])
    values = {}
    for ai, val in ais:
        values.setdefault(ai, val)
    if f.get("gs1"):
        for ai, val in ais:
            if ai in ("01", "02") and not gtin_ok(val):
                _add(out, "LBL005", fid,
                     "AI %s value %s is not 14 digits with a correct check digit" % (ai, val))
            if ai in DATE_AIS and not valid_date(val):
                _add(out, "LBL011", fid, "AI %s value %s is not a real date" % (ai, val))
            if ai in ("10", "21") and len(val) > 20:
                _add(out, "LBL013", fid,
                     "AI %s is %d characters, the limit is 20" % (ai, len(val)))
    if record is not None:
        for ai, key in (f.get("ai_record_keys") or {}).items():
            if key not in record:
                _add(out, "LBL002", fid, "record has no key %s for AI %s" % (key, ai))
            elif ai not in values:
                _add(out, "LBL002", fid, "AI %s is missing from the barcode" % ai)
            elif normalize(values[ai]) != normalize(str(record[key])):
                _add(out, "LBL002", fid, "AI %s: record has %s, barcode has %s"
                     % (ai, record[key], values[ai]))


def check(spec, doc, record=None, tol_mm=2.0):
    """Compare one label (element list) with the spec and the record."""
    out = []
    elements = doc["elements"]
    is_image = bool(doc.get("image"))
    text_checked = (not is_image) or bool(doc.get("ocr"))
    if is_image and not text_checked:
        _add(out, "LBL012", "-", RULE_TEXT["LBL012"])

    dw = abs(doc["width_mm"] - spec["width_mm"])
    dh = abs(doc["height_mm"] - spec["height_mm"])
    if dw > SIZE_TOL_MM + EPS or dh > SIZE_TOL_MM + EPS:
        _add(out, "LBL010", "label", "label is %.1f x %.1f mm, spec is %s x %s mm"
             % (doc["width_mm"], doc["height_mm"], spec["width_mm"], spec["height_mm"]))

    matches = match_fields(spec, elements)
    claimed = matches.pop("_claimed")
    by_id = {f["id"]: f for f in spec["fields"]}

    for f in spec["fields"]:
        fid = f["id"]
        if f["kind"] == "text" and not text_checked:
            continue
        m = matches.get(fid)
        if m is None:
            if f.get("required", True):
                _add(out, "LBL001", fid, "no %s element matches this field" % f["kind"])
            continue
        el = m["el"]
        if not _inside(el["bbox_mm"], f["region"], tol_mm):
            _add(out, "LBL003", fid, "element bbox %s is outside region %s (tolerance %s mm)"
                 % (list(el["bbox_mm"]), list(f["region"]), tol_mm))
        if f["kind"] == "text":
            key = f.get("record_key")
            if record is not None and key:
                if key not in record:
                    _add(out, "LBL002", fid, "record has no key %s" % key)
                elif normalize(m["value"]) != normalize(str(record[key])):
                    _add(out, "LBL002", fid, "record has %s, label has %s"
                         % (record[key], m["value"]))
            if el["bbox_mm"][3] < f.get("min_height_mm", 0) - EPS:
                _add(out, "LBL009", fid, "text height %s mm is below the minimum %s mm"
                     % (el["bbox_mm"][3], f["min_height_mm"]))
            target = f.get("hri_for")
            if target and target in matches:
                strip = str.maketrans("", "", "() ")
                hri = el["text"].translate(strip)
                code = matches[target]["el"]["text"].translate(strip)
                if hri != code:
                    _add(out, "LBL007", fid, "text differs from the data in barcode field %s" % target)
        else:
            _check_barcode(out, f, m, record)

    for i, el in enumerate(elements):
        if el["type"] == "barcode" and i not in claimed:
            _add(out, "LBL006", "-", "barcode %r at %s belongs to no spec field"
                 % (el["text"], list(el["bbox_mm"])))

    ids = [fid for fid in (f["id"] for f in spec["fields"]) if fid in matches
           and (by_id[fid]["kind"] != "text" or text_checked)]
    for a in range(len(ids)):
        for b in range(a + 1, len(ids)):
            ox, oy = _overlap(matches[ids[a]]["el"]["bbox_mm"], matches[ids[b]]["el"]["bbox_mm"])
            if ox > OVERLAP_MM + EPS and oy > OVERLAP_MM + EPS:
                _add(out, "LBL008", ids[a] + "/" + ids[b],
                     "elements overlap by %.1f x %.1f mm" % (ox, oy))
    return sorted(out, key=lambda x: (x.rule, x.field, x.message))
