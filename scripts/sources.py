"""Read-only source adapters. All locations are 1-based; ranges are half-open."""
import hashlib
import io
import json
import re
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
LIMIT = 32 * 1024 * 1024


def read(path):
    with Path(path).open("rb") as stream:
        data = stream.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise ValueError(f"source exceeds 32 MiB: {path}")
    return data


def digest(data):
    return hashlib.sha256(data).hexdigest()


def required(obj, *keys):
    for key in keys:
        if not isinstance(obj.get(key), str) or not obj[key].strip():
            raise ValueError(f"missing or empty string: {key}")


def array(obj, key):
    values = obj.get(key, [])
    if not isinstance(values, list) or not all(isinstance(v, dict) for v in values):
        raise ValueError(f"expected a list of records: {key}")
    return values


def docx(data, color):
    with ZipFile(io.BytesIO(data)) as z:
        with z.open("word/document.xml") as fh:
            raw = fh.read(LIMIT + 1)
    if len(raw) > LIMIT or b"<!DOCTYPE" in raw or b"<!ENTITY" in raw:
        raise ValueError("unexpected DOCX XML")
    body = ET.fromstring(raw).find(W + "body")
    if body is None or any(body.find(".//" + W + x) is not None
                           for x in ("del", "ins", "moveFrom", "moveTo", "txbxContent")):
        raise ValueError("resolve tracked revisions/text boxes in a separate copy first")
    for i, p in enumerate(body.iter(W + "p"), 1):
        text, spans = "", []
        for run in p.iter(W + "r"):
            c = run.find(W + "rPr/" + W + "color")
            start = len(text)
            for item in run:
                if item.tag == W + "t":
                    text += item.text or ""
                elif item.tag in (W + "br", W + "cr", W + "tab"):
                    text += "\t" if item.tag == W + "tab" else "\n"
            if color and c is not None and c.get(W + "val", "").upper() == color and start < len(text):
                if spans and spans[-1][1] == start:
                    spans[-1][1] = len(text)
                else:
                    spans.append([start, len(text)])
        if text.strip():
            yield i, "paragraph", text, spans


def rows(data, item):
    kind = item["format"]
    if kind == "docx":
        color = item.get("mark", "").upper()
        if color and not re.fullmatch("[0-9A-F]{6}", color):
            raise ValueError("mark must be a six-digit RGB value")
        yield from docx(data, color)
        return
    text = data.decode("utf-8-sig")
    if kind == "records":
        records = json.loads(text)
        if not isinstance(records, list):
            raise ValueError("records requires an array")
        for i, row in enumerate(records, 1):
            required(row, "text")
            yield i, "record", row["text"], []
        return
    if kind not in ("text", "markdown"):
        raise ValueError(f"unknown format {kind}")
    stop = item.get("stop_before", [])
    if not isinstance(stop, list) or not all(isinstance(x, str) and x for x in stop):
        raise ValueError("stop_before requires non-empty line prefixes")
    for i, line in enumerate(text.splitlines(), 1):
        if stop and line.startswith(tuple(stop)):
            break
        if not line.strip():
            continue
        tag = "body"
        if kind == "markdown":
            if line.startswith("#"):
                tag = "heading"
            elif line.startswith((">", "[^")):
                tag = "note"
        yield i, tag, line, []
