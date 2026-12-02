"""Load and check the spec, the record, and element files."""
import json
import re


class LpcError(Exception):
    """A usage error, unreadable file, bad JSON, or invalid spec (exit 2)."""


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def load_json(path):
    try:
        with open(path, "r", encoding="utf-8-sig", newline=None) as fh:
            return json.load(fh)
    except OSError as exc:
        raise LpcError("cannot read %s: %s" % (path, exc.strerror or exc))
    except ValueError as exc:
        raise LpcError("bad JSON in %s: %s" % (path, exc))


def _box(value, what):
    if (not isinstance(value, list) or len(value) != 4
            or not all(_num(v) for v in value)):
        raise LpcError("%s must be a list of four numbers" % what)
    return value


def check_spec(spec):
    """Raise LpcError when the spec fails its own checks."""
    if not isinstance(spec, dict):
        raise LpcError("spec must be a JSON object")
    for key in ("width_mm", "height_mm", "dpi"):
        if not _num(spec.get(key)) or spec[key] <= 0:
            raise LpcError("spec: %s must be a positive number" % key)
    fields = spec.get("fields")
    if not isinstance(fields, list) or not fields:
        raise LpcError("spec: fields must be a non-empty list")
    seen = set()
    for f in fields:
        if not isinstance(f, dict) or not isinstance(f.get("id"), str) or not f["id"]:
            raise LpcError("spec: every field needs a text id")
        fid = f["id"]
        if fid in seen:
            raise LpcError("spec: duplicate field id %s" % fid)
        seen.add(fid)
        if f.get("kind") not in ("text", "barcode"):
            raise LpcError("spec: field %s kind must be text or barcode" % fid)
        if f["kind"] == "text":
            try:
                re.compile(f.get("match"))
            except (re.error, TypeError) as exc:
                raise LpcError("spec: field %s has a bad regex: %s" % (fid, exc))
        elif not isinstance(f.get("format"), str):
            raise LpcError("spec: barcode field %s needs a format" % fid)
        x, y, w, h = _box(f.get("region"), "spec: field %s region" % fid)
        if x < 0 or y < 0 or w <= 0 or h <= 0 or x + w > spec["width_mm"] or y + h > spec["height_mm"]:
            raise LpcError("spec: field %s region is outside the label" % fid)
    for f in fields:
        target = f.get("hri_for")
        if target is not None:
            kinds = {g["id"]: g["kind"] for g in fields}
            if f["kind"] != "text" or kinds.get(target) != "barcode":
                raise LpcError("spec: hri_for in field %s must be a text field naming a barcode field" % f["id"])
    return spec


def check_record(record):
    if not isinstance(record, dict):
        raise LpcError("record must be a JSON object")
    return record


def check_elements(doc, name):
    """Check the shape of an element list and return it."""
    if (not isinstance(doc, dict) or not _num(doc.get("width_mm"))
            or not _num(doc.get("height_mm")) or not isinstance(doc.get("elements"), list)):
        raise LpcError("%s: needs width_mm, height_mm and an elements list" % name)
    for el in doc["elements"]:
        if (not isinstance(el, dict) or el.get("type") not in ("text", "barcode")
                or not isinstance(el.get("text"), str)):
            raise LpcError("%s: each element needs type (text or barcode) and text" % name)
        _box(el.get("bbox_mm"), "%s: bbox_mm" % name)
    return doc
