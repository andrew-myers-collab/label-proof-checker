"""Shared test helpers. No third-party imports."""
import contextlib
import copy
import io
import json

from lpc import rules, sample
from lpc.cli import main


def spec():
    return copy.deepcopy(sample.SPEC)


def record():
    return dict(sample.RECORD)


def good():
    return sample.good()


def ids(findings):
    return sorted(f.rule for f in findings)


def run(spec_doc, doc, rec=None, tol=2.0):
    return rules.check(spec_doc, doc, rec, tol)


def cli(argv):
    """Run the CLI. Return (exit code, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = main(argv)
        except SystemExit as exc:
            code = exc.code
    return code, out.getvalue(), err.getvalue()


def write_json(path, obj):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh)
