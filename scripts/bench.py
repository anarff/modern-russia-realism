"""A fixed, transparent retrieval check. No model calls or network traffic."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import archive

# Relevance is about matching evidence notes as well as statements.
GOLD = {
    "法令": {"calendar", "replace"},
    "шутливо": {"exchange"},
    "机场": {"symbol"},
    "普希金日": {"calendar", "replace"},
    "休息日": {"calendar"},
    "托尔斯泰": {"symbol"},
    "11月7日": {"exchange"},
    "拿破仑": set(),
}


def run():
    counts = {mode: dict(hits=0, missed=0, extra=0) for mode in ("statement", "linked", "expanded")}
    details = []
    with closing(sqlite3.connect(":memory:")) as db:
        archive.ingest(db, Path(__file__).resolve().parents[1] / "examples/pushkin.json")
        all_rows = archive.evidence(db)
        for term, expected in GOLD.items():
            plain = {r["id"] for r in all_rows if archive.fold(term) in archive.fold(r["statement"])}
            linked = {r["id"] for r in archive.evidence(db, term)}
            aliases = {"法令": ["总统令", "указ"]}.get(term, [])
            expanded = {r["id"] for r in archive.evidence(db, term, aliases)}
            for mode, found in (("statement", plain), ("linked", linked), ("expanded", expanded)):
                counts[mode]["hits"] += len(expected & found)
                counts[mode]["missed"] += len(expected - found)
                counts[mode]["extra"] += len(found - expected)
            details.append(dict(term=term, expected=sorted(expected),
                                statement=sorted(plain), linked=sorted(linked), expanded=sorted(expanded)))
    return dict(counts=counts, details=details)


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False, indent=2))
