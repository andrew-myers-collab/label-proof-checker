"""Command line interface: check, batch, generate-sample, demo."""
import argparse
import os
import sys

from lpc import imageio, report, rules, sample
from lpc.spec import LpcError, check_elements, check_record, check_spec, load_json

ELEMENTS_EXT = ".elements.json"
IMAGE_EXT = (".png", ".jpg", ".jpeg")


class _Parser(argparse.ArgumentParser):
    def error(self, message):  # exit 2 with the same "error:" prefix
        sys.stderr.write("error: %s\n" % message)
        sys.exit(2)


def _stem(name):
    if name.lower().endswith(ELEMENTS_EXT):
        return name[:-len(ELEMENTS_EXT)]
    return os.path.splitext(name)[0]


def _is_label(name):
    low = name.lower()
    return low.endswith(ELEMENTS_EXT) or low.endswith(IMAGE_EXT)


def _check_file(spec, path, record, tol, ocr):
    if path.lower().endswith(ELEMENTS_EXT):
        doc = check_elements(load_json(path), path)
    elif path.lower().endswith(IMAGE_EXT):
        if not imageio.HAVE_IMAGES:
            raise LpcError(imageio.NEED_MSG)
        try:
            doc = imageio.read_image(path, spec["dpi"], ocr)
        except imageio.ImageError as exc:
            raise LpcError(str(exc))
    else:
        raise LpcError("label file must end in .elements.json, .png, .jpg or .jpeg: %s" % path)
    return rules.check(spec, doc, record, tol)


def _finish(results, spec, fmt):
    print(report.render(results, fmt, spec["spec_id"] if "spec_id" in spec else ""))
    return 1 if report.counts(results)[0] else 0


def cmd_check(a):
    spec = check_spec(load_json(a.spec))
    record = check_record(load_json(a.record)) if a.record else None
    found = _check_file(spec, a.label, record, a.tol_mm, a.ocr)
    return _finish([(a.label, found)], spec, a.format)


def _batch(spec, directory, record_dir, fmt, tol, ocr, only_elements=False):
    if not os.path.isdir(directory):
        raise LpcError("not a directory: %s" % directory)
    names = sorted(n for n in os.listdir(directory) if _is_label(n)
                   and (not only_elements or n.lower().endswith(ELEMENTS_EXT)))
    results = []
    for name in names:
        rec_path = os.path.join(record_dir or directory, _stem(name) + ".record.json")
        record = check_record(load_json(rec_path)) if os.path.isfile(rec_path) else None
        results.append((name, _check_file(spec, os.path.join(directory, name), record, tol, ocr)))
    return _finish(results, spec, fmt)


def cmd_batch(a):
    spec = check_spec(load_json(a.spec))
    return _batch(spec, a.dir, a.record_dir, a.format, a.tol_mm, a.ocr)


def cmd_generate(a):
    sample.generate(a.out)
    print("wrote sample files to %s" % a.out)
    return 0


def cmd_demo(a):
    out = "demo_out"
    sample.generate(out)
    spec = check_spec(load_json(os.path.join(out, "label_spec.json")))
    # The demo checks the element files; the images need the optional packages.
    return _batch(spec, out, None, "text", 2.0, False, only_elements=True)


def build_parser():
    p = _Parser(prog="lpc", description="Compare a label with a spec and a data record.")
    sub = p.add_subparsers(dest="command", required=True, parser_class=_Parser)
    for name in ("check", "batch"):
        s = sub.add_parser(name)
        s.add_argument("--spec", required=True)
        s.add_argument("--format", choices=("text", "json", "md"), default="text")
        s.add_argument("--tol-mm", type=float, default=2.0)
        s.add_argument("--ocr", action="store_true", help="read text from images (needs pytesseract)")
        if name == "check":
            s.add_argument("--label", required=True)
            s.add_argument("--record")
        else:
            s.add_argument("--dir", required=True)
            s.add_argument("--record-dir")
    sub.add_parser("generate-sample").add_argument("--out", required=True)
    sub.add_parser("demo")
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    handler = {"check": cmd_check, "batch": cmd_batch,
               "generate-sample": cmd_generate, "demo": cmd_demo}[args.command]
    try:
        return handler(args)
    except LpcError as exc:
        sys.stderr.write("error: %s\n" % exc)
        return 2
