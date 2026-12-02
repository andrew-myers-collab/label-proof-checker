"""Image reader and sample-image writer. Needs Pillow and zxing-cpp.

The packages are imported inside the functions, so this module loads without them.
"""
import importlib.util
import os

HAVE_IMAGES = all(importlib.util.find_spec(n) for n in ("PIL", "zxingcpp"))
NEED_MSG = "image input needs Pillow and zxing-cpp (pip install -r requirements-images.txt)"
OCR_MSG = "--ocr needs pytesseract and the Tesseract program (pip install pytesseract)"


class ImageError(Exception):
    pass


def pixel_to_mm(px, dpi):
    return px * 25.4 / dpi


def mm_to_pixel(mm, dpi):
    return int(round(mm * dpi / 25.4))


def read_image(path, dpi, ocr=False):
    """Return an element-list dict for a PNG or JPEG file."""
    from PIL import Image  # pip install Pillow
    import zxingcpp  # pip install zxing-cpp
    try:
        img = Image.open(path).convert("L")
    except (OSError, ValueError) as exc:
        raise ImageError("cannot read image %s: %s" % (path, exc))
    try:
        results = zxingcpp.read_barcodes(img, text_mode=zxingcpp.TextMode.HRI)
    except TypeError:  # older zxing-cpp has no text_mode
        results = zxingcpp.read_barcodes(img)
    elements = []
    for r in results:
        pts = [r.position.top_left, r.position.top_right,
               r.position.bottom_right, r.position.bottom_left]
        x0, x1 = min(p.x for p in pts), max(p.x for p in pts)
        y0, y1 = min(p.y for p in pts), max(p.y for p in pts)
        elements.append({
            "type": "barcode", "format": r.format.name, "text": r.text,
            "bbox_mm": [pixel_to_mm(x0, dpi), pixel_to_mm(y0, dpi),
                        pixel_to_mm(x1 - x0, dpi), pixel_to_mm(y1 - y0, dpi)]})
    if ocr:
        elements.extend(_ocr_lines(img, dpi))
    return {"width_mm": pixel_to_mm(img.width, dpi), "height_mm": pixel_to_mm(img.height, dpi),
            "elements": elements, "image": True, "ocr": bool(ocr)}


def _ocr_lines(img, dpi):
    try:
        import pytesseract  # pip install pytesseract
    except ImportError:
        raise ImageError(OCR_MSG)
    try:
        data = pytesseract.image_to_data(img, output_type=pytesseract.Output.DICT)
    except pytesseract.TesseractNotFoundError:
        raise ImageError(OCR_MSG)
    lines = {}
    for i, word in enumerate(data["text"]):
        if not word.strip():
            continue
        key = (data["block_num"][i], data["par_num"][i], data["line_num"][i])
        x, y, w, h = (data[k][i] for k in ("left", "top", "width", "height"))
        old = lines.get(key)
        if old is None:
            lines[key] = [[word], x, y, x + w, y + h]
        else:
            old[0].append(word)
            old[1], old[2] = min(old[1], x), min(old[2], y)
            old[3], old[4] = max(old[3], x + w), max(old[4], y + h)
    return [{"type": "text", "text": " ".join(ws),
             "bbox_mm": [pixel_to_mm(x0, dpi), pixel_to_mm(y0, dpi),
                         pixel_to_mm(x1 - x0, dpi), pixel_to_mm(y1 - y0, dpi)]}
            for ws, x0, y0, x1, y1 in lines.values()]


def write_sample_image(path, doc, dpi):
    """Draw an element-list dict as a PNG: text with Pillow, DataMatrix with zxing-cpp."""
    from PIL import Image, ImageDraw, ImageFont  # pip install Pillow
    import zxingcpp  # pip install zxing-cpp
    import warnings
    img = Image.new("L", (mm_to_pixel(doc["width_mm"], dpi), mm_to_pixel(doc["height_mm"], dpi)), 255)
    draw = ImageDraw.Draw(img)
    for el in doc["elements"]:
        x, y, w, h = (mm_to_pixel(v, dpi) for v in el["bbox_mm"])
        if el["type"] == "text":
            draw.text((x, y), el["text"], fill=0, font=ImageFont.load_default(size=max(h, 8)))
        else:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")  # write_barcode is deprecated in new releases
                bits = zxingcpp.write_barcode(zxingcpp.BarcodeFormat.DataMatrix, el["text"], w, h)
            img.paste(Image.fromarray(bits), (x, y))
    img.save(path, dpi=(dpi, dpi))
    return os.path.getsize(path)
