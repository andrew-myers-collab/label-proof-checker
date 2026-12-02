"""Format findings as text, JSON, or Markdown."""
import json


def counts(results):
    sev = [f.severity for _, found in results for f in found]
    return sev.count("ERROR"), sev.count("WARN")


def summary_line(results):
    e, w = counts(results)
    return "Checked %d label(s): %d ERROR, %d WARN" % (len(results), e, w)


def render(results, fmt, spec_id=""):
    """results is a list of (file name, [Finding]) in report order."""
    if fmt == "json":
        e, w = counts(results)
        return json.dumps({
            "spec_id": spec_id, "checked": len(results), "errors": e, "warnings": w,
            "findings": [{"file": name, "rule": f.rule, "severity": f.severity,
                          "field": f.field, "message": f.message}
                         for name, found in results for f in found]}, indent=2)
    if fmt == "md":
        lines = ["# Label proof check", "", "Spec: %s" % spec_id, ""]
        for name, found in results:
            lines.append("## %s" % name)
            lines.append("")
            if not found:
                lines += ["no differences found", ""]
                continue
            lines += ["| Rule | Severity | Field | Message |", "| --- | --- | --- | --- |"]
            lines += ["| %s | %s | %s | %s |" % (f.rule, f.severity, f.field,
                                                f.message.replace("|", "\\|")) for f in found]
            lines.append("")
        lines += [summary_line(results), "",
                  "This report lists differences only. It does not grade barcode print "
                  "quality and makes no compliance claim."]
        return "\n".join(lines)
    lines = ["%s: %s %s %s: %s" % (name, f.rule, f.severity, f.field, f.message)
             for name, found in results for f in found]
    lines.append(summary_line(results))
    return "\n".join(lines)
