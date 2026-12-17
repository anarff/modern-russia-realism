"""Descriptive, never prescriptive. Keep locations for close reading."""
import re
from statistics import median

FOOT = re.compile(r"\[\^[^\]]+\]|\[\d+\]")
END = re.compile(r"[^。！？!?…]+[。！？!?…]+|[^。！？!?…]+$")


def profile(db, key, start, end):
    if not 1 <= start <= end:
        raise ValueError("expected first <= last")
    lengths, questions, marks = [], [], []
    records = characters = 0
    for n, tag, line, spans in db.execute(
            "SELECT n,kind,text,marks FROM lines WHERE doc=? AND n BETWEEN ? AND ? ORDER BY n",
            (key, start, end)):
        if tag in ("heading", "note") or line.strip().startswith("<!--"):
            continue
        text = re.sub(r"\s+", "", FOOT.sub("", line))
        if text:
            records += 1
            characters += len(text)
        if "？" in text or "?" in text:
            questions.append(n)
        if spans != "[]":
            marks.append(n)
        for m in END.finditer(text):
            sentence = m.group().strip('”’」』')
            if sentence:
                lengths.append(len(sentence))
    if not lengths:
        raise ValueError("no text in the requested range")
    return dict(doc=key, records=records, characters=characters,
                segments=len(lengths), median_segment=median(lengths),
                question_records=questions, marked_records=marks)
