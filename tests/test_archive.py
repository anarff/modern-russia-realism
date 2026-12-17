import io
import json
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import archive as a
import blind
import sources


class Lab(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.target = self.root / "试读 #1.sqlite"
        self.demo = ROOT / "examples/pushkin.json"
        self.input = self.root / "list.json"
        self.cfg = json.loads(self.demo.read_text(encoding="utf-8"))
        self.cfg["documents"] = []
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)

    def write(self):
        self.input.write_text(json.dumps(self.cfg), encoding="utf-8")

    def ingest(self):
        self.write()
        a.ingest(self.db, self.input)

    def text(self, key, data, **opts):
        (self.root / key).write_text(data, encoding="utf-8")
        self.cfg["documents"].append(dict(id=key, role="test", path=key, format="text", **opts))

    def test_demo(self):
        a.ingest(self.db, self.demo)
        self.assertEqual(a.search(self.db, "普希金")[0]["n"], 1)
        self.assertEqual(a.search(self.db, "ШУТЛИВО", context=1)[0]["after"][0][0], 3)
        self.assertEqual(a.search(self.db, "ПУШКИНСКАЯ")[0]["n"], 3)
        self.assertEqual(a.search(self.db, "%"), [])
        self.assertEqual(a.evidence(self.db, "机场")[0]["support_origins"], 2)
        self.assertTrue(any(x["stance"] == "challenges" for x in a.evidence(self.db, "replace")[0]["links"]))

    def test_docx_offsets(self):
        buf = io.BytesIO()
        with ZipFile(buf, "w") as z:
            z.writestr("word/document.xml", """<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
<w:body><w:p/><w:p><w:r><w:t>甲</w:t></w:r>
<w:r><w:rPr><w:color w:val="0066cc"/></w:rPr><w:t>书</w:t></w:r>
<w:r><w:rPr><w:color w:val="0066CC"/></w:rPr><w:t>签</w:t></w:r>
<w:r><w:tab/><w:t>乙</w:t></w:r></w:p></w:body></w:document>""")
        self.assertEqual(list(sources.docx(buf.getvalue(), "0066CC")),
                         [(2, "paragraph", "甲书签\t乙", [[1, 3]])])

    def test_revisions_fail_closed(self):
        buf = io.BytesIO()
        with ZipFile(buf, "w") as z:
            z.writestr("word/document.xml", """<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:ins/></w:p></w:body></w:document>""")
        with self.assertRaises(ValueError):
            list(sources.docx(buf.getvalue(), ""))

    def test_fingerprint(self):
        self.text("稿", "乙", sha256="invalid")
        self.write()
        with self.assertRaises(ValueError):
            a.build(self.input, self.target)
        self.assertFalse(self.target.exists())

    def test_no_clobber(self):
        a.build(self.demo, self.target)
        original = self.target.read_bytes()
        with self.assertRaises(ValueError):
            a.build(self.demo, self.target)
        self.assertEqual(original, self.target.read_bytes())

    def test_private_location(self):
        with self.assertRaises(ValueError):
            a.build(self.demo, ROOT / "private.sqlite")

    def test_stale_text(self):
        self.text("a", "甲")
        self.ingest()
        a.verify(self.db)
        (self.root / "a").write_text("乙", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "changed"):
            a.verify(self.db)

    def test_stale_manifest(self):
        self.ingest()
        self.input.write_text("{}", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "@manifest"):
            a.verify(self.db)

    def test_lines(self):
        self.text("a", "甲\n\n乙\n#尾\n丙", first=2, stop_before=["#尾"])
        self.ingest()
        self.assertEqual(a.search(self.db, "乙")[0]["n"], 3)
        self.assertEqual(a.stats(self.db)[0]["rows"], 1)

    def test_reading_is_opt_in(self):
        self.text("a", "标题\n甲[1]\n乙")
        self.text("b", "标题\n甲[^a]\n丙")
        self.ingest()
        self.assertEqual(a.compare(self.db, "a", "b")[0]["left"], [2, 3])
        self.assertEqual(a.compare(self.db, "a", "b", True)[0]["before"], ["乙"])
        with self.assertRaises(ValueError):
            a.compare(self.db, "x", "b")

    def test_citation_gaps(self):
        self.text("a", "有[1][3][2-4]\n[1] A\n[1] B\n[4] C")
        self.ingest()
        r = a.citations(self.db, "a", 1, 1, 2)
        self.assertEqual(r["unresolved"], {3:[1]})
        self.assertEqual(r["duplicate"], {1:[2,3]})
        self.assertEqual(r["unused"], [4])
        self.assertEqual(r["unparsed"], [[1, "2-4"]])

    def test_orphan(self):
        self.cfg["claims"][0]["links"][0]["source"] = "absent"
        with self.assertRaises(sqlite3.IntegrityError):
            self.ingest()

    def test_one_origin(self):
        self.cfg["sources"][-1]["origin"] = self.cfg["sources"][-2]["origin"]
        self.ingest()
        self.assertEqual(a.evidence(self.db, "symbol")[0]["support_origins"], 1)

    def test_without_support(self):
        self.cfg["claims"][0]["links"][0]["stance"] = "context"
        with self.assertRaises(ValueError):
            self.ingest()

    def test_open_needs_gap(self):
        self.cfg["claims"][2]["gap"] = ""
        with self.assertRaises(ValueError):
            self.ingest()

    def test_profile(self):
        self.text("a", "引导\n谁？[123]\n他。\n备注")
        self.ingest()
        p = a.profile(self.db, "a", 2, 3)
        self.assertEqual((p["characters"], p["median_segment"], p["question_records"]), (4, 2, [2]))

    def test_demo_retrieval(self):
        import bench
        report = bench.run()["counts"]
        self.assertGreater(report["linked"]["hits"], report["statement"]["hits"])
        self.assertEqual(report["linked"]["extra"], 0)
        self.assertEqual(report["expanded"], dict(hits=9, missed=0, extra=0))

    def test_review_roundtrip(self):
        cases = blind.load(ROOT / "evals/cases.json")
        x = {c["id"]:"x" for c in cases}
        y = {c["id"]:"y" for c in cases}
        out = self.root / "review"
        with self.assertRaises(ValueError):
            blind.blind(cases, x, {}, out)
        blind.blind(cases, x, y, out)
        with self.assertRaises(FileExistsError):
            blind.blind(cases, x, y, out)
        with self.assertRaises(ValueError):
            blind.score(out)
        key = blind.load(out/"key.json")
        sheet = {k:dict(choice="A" if v["A"]=="first" else "B", why="checked") for k,v in key.items()}
        (out/"scores.json").write_text(json.dumps(sheet),encoding="utf-8")
        self.assertEqual(blind.score(out)["first"], len(cases))


if __name__ == "__main__":
    unittest.main()
