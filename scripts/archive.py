"""Build and query a private research snapshot, using Python's standard library."""
import argparse
import difflib
import json
import re
import sqlite3
import sys
import unicodedata
from contextlib import closing
from pathlib import Path
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

from profile_notes import profile
from sources import array, digest, read, required, rows

SCHEMA = """
CREATE TABLE files(id TEXT PRIMARY KEY, path TEXT UNIQUE, sha TEXT, role TEXT);
CREATE TABLE lines(doc TEXT REFERENCES files, n INTEGER, kind TEXT, text TEXT,
                   folded TEXT, marks TEXT, PRIMARY KEY(doc,n));
CREATE TABLE sources(id TEXT PRIMARY KEY, origin TEXT, title TEXT, locator TEXT);
CREATE TABLE claims(id TEXT PRIMARY KEY, status TEXT, statement TEXT, gap TEXT);
CREATE TABLE links(claim TEXT REFERENCES claims, source TEXT REFERENCES sources,
                   stance TEXT, note TEXT, PRIMARY KEY(claim,source));
CREATE TABLE meta(manifest TEXT, sha TEXT);
PRAGMA user_version=1;
"""


def fold(s):
    return unicodedata.normalize("NFKC", s).casefold()


def ingest(db, manifest):
    data = read(manifest)
    cfg = json.loads(data.decode("utf-8-sig"))
    db.execute("PRAGMA foreign_keys=ON")
    db.executescript(SCHEMA)
    db.execute("INSERT INTO meta VALUES (?,?)", (str(manifest), digest(data)))
    for spec in array(cfg, "documents"):
        required(spec, "id", "path", "role", "format")
        f = (manifest.parent / spec["path"]).resolve(strict=True)
        content = read(f)
        sha = digest(content)
        if spec.get("sha256", sha) != sha:
            raise ValueError("source hash changed: " + spec["id"])
        db.execute("INSERT INTO files VALUES (?,?,?,?)", (spec["id"], str(f), sha, spec["role"]))
        start, end = spec.get("first", 1), spec.get("last", sys.maxsize)
        if type(start) is not int or type(end) is not int or start < 1 or end < start:
            raise ValueError("invalid first/last range")
        records = [r for r in rows(content, spec) if start <= r[0] <= end]
        if not records:
            raise ValueError("empty source: " + spec["id"])
        db.executemany("INSERT INTO lines VALUES (?,?,?,?,?,?)",
                       ((spec["id"], n, kind, text, fold(text), json.dumps(spans))
                        for n, kind, text, spans in records))
    for src in array(cfg, "sources"):
        required(src, "id", "origin", "title", "locator")
        db.execute("INSERT INTO sources VALUES (?,?,?,?)",
                   (src["id"], src["origin"], src["title"], src["locator"]))
    for claim in array(cfg, "claims"):
        required(claim, "id", "status", "statement")
        cid, status = claim["id"], claim["status"]
        if status not in ("reported", "inference", "open", "judgment"):
            raise ValueError(f"bad claim status: {cid}")
        if status in ("inference", "open"):
            required(claim, "gap")
        db.execute("INSERT INTO claims VALUES (?,?,?,?)",
                   (cid, status, claim["statement"], claim.get("gap", "")))
        links = array(claim, "links")
        for edge in links:
            required(edge, "source", "stance", "note")
            if edge["stance"] not in ("supports", "challenges", "context"):
                raise ValueError("bad evidence relation")
            db.execute("INSERT INTO links VALUES (?,?,?,?)",
                       (cid, edge["source"], edge["stance"], edge["note"]))
        if status == "reported" and not any(x["stance"] == "supports" for x in links):
            raise ValueError(f"reported without supporting source: {cid}")
    if not any(cfg.get(k) for k in ("documents", "claims", "sources")):
        raise ValueError("empty manifest")
    db.commit()


def build(manifest, target):
    manifest = Path(manifest).resolve(strict=True)
    target = Path(target)
    if target.suffix != ".sqlite" or target.exists() or target.is_symlink():
        raise ValueError("use a NEW .sqlite filename, outside the skill")
    if Path(__file__).resolve().parents[1] in target.resolve().parents:
        raise ValueError("keep the database outside the skill")
    with closing(sqlite3.connect(":memory:")) as db:
        ingest(db, manifest)
        # Reserve a fresh filename only after validation. Never replace an existing file.
        target.touch(exist_ok=False)
        with closing(sqlite3.connect(target)) as out:
            db.backup(out)
            if out.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("snapshot integrity failure")
        return stats(db)


def stats(db):
    return [dict(id=k, role=role, rows=n, characters=size, marked_rows=marked)
            for k, role, n, size, marked in db.execute("""
            SELECT id,role,count(*),sum(length(text)),sum(marks!='[]')
            FROM files JOIN lines ON id=doc GROUP BY id,role ORDER BY id""")]


def verify(db):
    stale = []
    for key, path, sha in db.execute(
            "SELECT id,path,sha FROM files UNION ALL SELECT '@manifest',manifest,sha FROM meta"):
        try:
            if digest(read(path)) != sha:
                stale.append(key)
        except (OSError, ValueError):
            stale.append(key)
    if stale:
        raise ValueError("changed or missing inputs, build a new snapshot: " + ", ".join(stale))
    return {"sources_unchanged": True}


def search(db, term, doc=None, limit=10, marked=False, context=0):
    if not term.strip() or limit < 1 or not 0 <= context <= 5:
        raise ValueError("need a search term, positive limit and 0..5 context rows")
    query = """SELECT doc,n,kind,text,marks FROM lines
               WHERE instr(folded,?) AND (? IS NULL OR doc=?) AND (?=0 OR marks!='[]')
               ORDER BY doc,n LIMIT ?"""
    result = []
    for key, n, kind, text, marks in db.execute(query, (fold(term), doc, doc, marked, limit)):
        row = dict(doc=key, n=n, kind=kind, text=text, marks=json.loads(marks))
        if context:
            for direction, op, order in (("before", "<", "DESC"), ("after", ">", "ASC")):
                values = db.execute(f"SELECT n,text FROM lines WHERE doc=? AND n{op}? ORDER BY n {order} LIMIT ?",
                                    (key, n, context)).fetchall()
                row[direction] = sorted(values)
        result.append(row)
    return result


def evidence(db, term="", aliases=()):
    result = []
    for key, status, statement, gap in db.execute("SELECT * FROM claims ORDER BY id"):
        edges = [dict(id=i, stance=s, origin=o, title=t, locator=l, note=n)
                 for i, s, o, t, l, n in db.execute("""
                 SELECT id,stance,origin,title,locator,note FROM links JOIN sources ON source=id
                 WHERE claim=? ORDER BY id""", (key,))]
        haystack = fold(" ".join([key, statement, gap] + [v for e in edges for v in e.values()]))
        if not any(fold(t) in haystack for t in (term, *aliases) if t.strip()) and (term.strip() or aliases):
            continue
        origins = {e["origin"] for e in edges if e["stance"] == "supports"}
        result.append(dict(id=key, status=status, statement=statement, gap=gap,
                           support_origins=len(origins), links=edges))
    return result


def citations(db, key, start, end, ref_start):
    """Audit separate [n] references, never infer their evidentiary value."""
    if not 1 <= start <= end < ref_start:
        raise ValueError("expected first <= last < bibliography start")
    definitions, used, unknown = {}, {}, []
    for n, text in db.execute("SELECT n,text FROM lines WHERE doc=? ORDER BY n", (key,)):
        if n >= ref_start:
            match = re.match(r"^\s*\[(\d+)\]", text)
            if match:
                definitions.setdefault(int(match[1]), []).append(n)
        if start <= n <= end:
            for token in re.findall(r"\[([^\]\n]+)\]", text):
                if re.fullmatch("[0-9]+", token):
                    used.setdefault(int(token), []).append(n)
                else:
                    unknown.append([n, token])
    if not definitions or not used:
        raise ValueError("no numeric references or no definitions, check ranges")
    return dict(used=len(used), definitions=len(definitions),
                unresolved={k: used[k] for k in sorted(used.keys()-definitions.keys())},
                unused=sorted(definitions.keys()-used.keys()),
                duplicate={k: v for k, v in definitions.items() if len(v) > 1},
                unparsed=unknown)


def compare(db, left, right, reading=False):
    def fetch(key):
        data = db.execute("SELECT n,text,marks FROM lines WHERE doc=? ORDER BY n", (key,)).fetchall()
        if not data:
            raise ValueError("unknown document " + key)
        return data
    a, b = fetch(left), fetch(right)
    def key(r):
        if not reading:
            return r[1]
        return re.sub(r"\[\^[^\]]+\]|\[\d+\]|^#+\s*|\s+", "", r[1])
    match = difflib.SequenceMatcher(None, list(map(key, a)), list(map(key, b)), autojunk=False)
    blocks = []
    for op, i, j, k, m in match.get_opcodes():
        if op != "equal":
            blocks.append(dict(op=op, left=[r[0] for r in a[i:j]], right=[r[0] for r in b[k:m]],
                               before=[r[1] for r in a[i:j]], after=[r[1] for r in b[k:m]]))
    return blocks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    for op in ("build", "stats", "verify", "search", "claims", "diff", "marks", "citations", "profile"):
        child = sub.add_parser(op)
        child.add_argument("db", type=Path)
        if op == "build":
            child.add_argument("manifest")
        if op in ("claims", "search"):
            child.add_argument("term", nargs="?", default="")
        if op == "claims":
            child.add_argument("--also", action="append", default=[])
        if op == "search":
            child.add_argument("--doc")
            child.add_argument("--limit", type=int, default=10)
            child.add_argument("--marked", action="store_true")
            child.add_argument("--context", type=int, default=0)
        if op == "diff":
            child.add_argument("left")
            child.add_argument("right")
            child.add_argument("--reading", action="store_true")
        if op == "profile":
            child.add_argument("doc")
            child.add_argument("first", type=int)
            child.add_argument("last", type=int)
        if op == "citations":
            child.add_argument("doc")
            child.add_argument("bounds", nargs=3, type=int, metavar="N")
    args = parser.parse_args()
    if args.cmd == "build":
        return build(args.manifest, args.db)
    uri = args.db.resolve(strict=True).as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        verify(db)
        if args.cmd == "verify":
            return {"inputs_unchanged": True, "scope": "local files and manifest only"}
        if args.cmd == "stats":
            return stats(db)
        if args.cmd == "search":
            return search(db, args.term, args.doc, args.limit, args.marked, args.context)
        if args.cmd == "claims":
            return evidence(db, args.term, args.also)
        if args.cmd == "diff":
            return compare(db, args.left, args.right, args.reading)
        if args.cmd == "profile":
            return profile(db, args.doc, args.first, args.last)
        if args.cmd == "citations":
            return citations(db, args.doc, *args.bounds)
        return [dict(doc=d, n=n, spans=json.loads(m), text=t)
                for d, n, m, t in db.execute(
                    "SELECT doc,n,marks,text FROM lines WHERE marks!='[]' ORDER BY doc,n")]


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        print(json.dumps(main(), ensure_ascii=False, indent=2))
    except (OSError, ValueError, TypeError, AttributeError, KeyError, BadZipFile,
            ParseError, sqlite3.Error) as exc:
        sys.exit(f"error: {exc}")
