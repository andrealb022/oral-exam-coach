"""Tests for oral-exam-coach. Run from the repo root: python3 -m unittest discover -s tests"""
import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "skills" / "oral-exam-coach" / "scripts" / "coach.py"
EX = ROOT / "examples"
sys.path.insert(0, str(SCRIPT.parent))
import coach  # noqa: E402


def cli(*args, ok=True):
    res = subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True)
    if ok:
        assert res.returncode == 0, res.stdout + res.stderr
        return json.loads(res.stdout)
    return res


class Grades(unittest.TestCase):
    def test_score_weights(self):
        self.assertEqual(coach.score_of({"correctness": 4, "completeness": 4, "terminology": 4, "connections": 4}), 1.0)
        self.assertEqual(coach.score_of({"correctness": 4, "completeness": 0, "terminology": 0, "connections": 0}), 0.4)

    def test_thirty_scale(self):
        self.assertEqual(coach.to_grade(0.5, 30)["label"], "18/30")
        self.assertTrue(coach.to_grade(0.5, 30)["passed"])
        self.assertFalse(coach.to_grade(0.49, 30)["passed"])
        self.assertEqual(coach.to_grade(0.75, 30)["label"], "24/30")
        self.assertEqual(coach.to_grade(0.96, 30)["label"], "29/30")
        self.assertEqual(coach.to_grade(1.0, 30)["label"], "30 e lode")

    def test_ten_scale(self):
        self.assertEqual(coach.to_grade(0.6, 10)["label"], "6/10")
        self.assertEqual(coach.to_grade(0.73, 10)["label"], "7.5/10")
        self.assertFalse(coach.to_grade(0.55, 10)["passed"])


class Progress(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        cli("init", self.dir, "--course", "Basi di dati", "--scale", "30", "--today", "2026-12-01")
        cli("topics", self.dir, EX / "map.json")

    def tearDown(self):
        self.tmp.cleanup()

    def record(self, topic, c, day="2026-12-01", **kw):
        args = ["record", self.dir, "--topic", topic, "--today", day]
        for k, v in zip(coach.CRITERIA, c):
            args += [f"--{k}", v]
        for k, v in kw.items():
            args += [f"--{k}", v]
        return cli(*args)

    def test_init_is_idempotent(self):
        self.assertEqual(cli("init", self.dir, "--course", "X", "--scale", "10")["status"], "exists")

    def test_topics_need_sources(self):
        bad = self.dir / "bad.json"
        bad.write_text(json.dumps({"topics": [{"id": "a", "title": "A"}]}))
        res = cli("topics", self.dir, bad, ok=False)
        self.assertEqual(res.returncode, 1)
        self.assertIn("source", res.stdout)

    def test_weak_topics_come_back_first(self):
        self.record("normalizzazione", (2, 1, 2, 1), gaps="3NF vs BCNF")
        self.record("transazioni", (4, 4, 4, 3))
        nxt = cli("next", self.dir, "--today", "2026-12-03", "--n", "4")
        ids = [t["id"] for t in nxt["ask"]]
        self.assertEqual(ids[0], "normalizzazione")
        self.assertEqual(nxt["ask"][0]["last_gaps"], "3NF vs BCNF")
        self.assertLess(ids.index("modello-relazionale"), ids.index("transazioni") + 1)

    def test_good_answers_space_out(self):
        r1 = self.record("indici", (4, 4, 4, 4))
        r2 = self.record("indici", (4, 4, 4, 4), day="2026-12-02")
        self.assertEqual((r1["box"], r2["box"]), (1, 2))
        self.assertEqual(r2["next_due"], "2026-12-05")
        nxt = cli("next", self.dir, "--today", "2026-12-03", "--n", "4")
        self.assertIn("not due", next(t for t in nxt["ask"] if t["id"] == "indici")["reason"])

    def test_bad_answer_resets_box(self):
        self.record("indici", (4, 4, 4, 4))
        self.assertEqual(self.record("indici", (1, 1, 1, 0), day="2026-12-02")["box"], 0)

    def test_close_grades_today_and_compares(self):
        self.record("normalizzazione", (3, 2, 3, 1))
        self.record("transazioni", (4, 4, 3, 3))
        s1 = cli("close", self.dir, "--gaps", "3NF", "--today", "2026-12-01")
        self.assertEqual(s1["grade"]["label"], "24/30")
        self.assertEqual(s1["weakest_criterion"], "connections")
        self.record("normalizzazione", (4, 4, 4, 3), day="2026-12-04")
        s2 = cli("close", self.dir, "--today", "2026-12-04")
        self.assertEqual(s2["previous"]["grade"], "24/30")
        status = cli("status", self.dir, "--today", "2026-12-04")
        self.assertEqual(len(status["sessions"]), 2)
        self.assertEqual(status["coverage"], 0.5)

    def test_close_without_records_fails(self):
        self.assertNotEqual(cli("close", self.dir, "--today", "2026-12-09", ok=False).returncode, 0)

    def test_unknown_topic(self):
        self.assertNotEqual(cli("record", self.dir, "--topic", "nope", "--correctness", "1", "--completeness", "1",
                                "--terminology", "1", "--connections", "1", ok=False).returncode, 0)

    def test_new_map_keeps_progress(self):
        self.record("indici", (4, 4, 4, 4))
        out = cli("topics", self.dir, EX / "map.json")
        self.assertEqual(out["kept_progress"], 1)


class Flashcards(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_apkg_structure(self):
        out = self.dir / "deck.apkg"
        res = cli("cards", self.dir, EX / "cards.json", "--format", "apkg", "--out", out, "--deck", "Basi di dati")
        self.assertEqual(res["cards"], 13)
        with zipfile.ZipFile(out) as z:
            self.assertEqual(sorted(z.namelist()), ["collection.anki2", "media"])
            z.extract("collection.anki2", self.dir)
        con = sqlite3.connect(self.dir / "collection.anki2")
        self.assertEqual(con.execute("select count(*) from notes").fetchone()[0], 13)
        self.assertEqual(con.execute("select count(*) from cards").fetchone()[0], 13)
        decks = json.loads(con.execute("select decks from col").fetchone()[0])
        self.assertIn("Basi di dati::Normalizzazione", {d["name"] for d in decks.values()})
        flds = con.execute("select flds from notes limit 1").fetchone()[0].split("\x1f")
        self.assertEqual(len(flds), 4)
        con.close()

    def test_guids_are_stable(self):
        a, b = self.dir / "a.apkg", self.dir / "b.apkg"
        for p in (a, b):
            cli("cards", self.dir, EX / "cards.json", "--format", "apkg", "--out", p, "--deck", "D")
        guids = []
        for p in (a, b):
            with zipfile.ZipFile(p) as z:
                z.extract("collection.anki2", self.dir / p.stem)
            con = sqlite3.connect(self.dir / p.stem / "collection.anki2")
            guids.append(sorted(r[0] for r in con.execute("select guid from notes")))
            con.close()
        self.assertEqual(guids[0], guids[1])

    def test_imports_in_real_anki_if_available(self):
        try:
            from anki.collection import Collection, ImportAnkiPackageRequest
            from anki.import_export_pb2 import ImportAnkiPackageOptions
        except ImportError:
            self.skipTest("anki package not installed")
        out = self.dir / "deck.apkg"
        cli("cards", self.dir, EX / "cards.json", "--format", "apkg", "--out", out, "--deck", "Basi di dati")
        col = Collection(str(self.dir / "c.anki2"))
        req = ImportAnkiPackageRequest(package_path=str(out), options=ImportAnkiPackageOptions())
        self.assertEqual(len(col.import_anki_package(req).log.new), 13)
        self.assertEqual(len(col.import_anki_package(req).log.new), 0)      # re-import: no duplicates
        self.assertEqual(col.note_count(), 13)
        col.close()

    def test_html_is_offline_and_escaped(self):
        cards = self.dir / "c.json"
        cards.write_text(json.dumps({"cards": [{"topic": "T", "front": "</script><b>x</b>", "back": "y",
                                                "source": "s"}]}))
        out = self.dir / "f.html"
        cli("cards", self.dir, cards, "--format", "html", "--out", out, "--deck", "D", "--lang", "en")
        text = out.read_text(encoding="utf-8")
        self.assertIn("Content-Security-Policy", text)
        self.assertNotIn("</script><b>", text)
        self.assertNotRegex(text, r"<(script|link)[^>]+src=")

    def test_cards_need_sources(self):
        cards = self.dir / "c.json"
        cards.write_text(json.dumps([{"front": "a", "back": "b"}]))
        res = cli("cards", self.dir, cards, "--format", "html", "--out", self.dir / "x.html", ok=False)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("missing source", res.stderr)


if __name__ == "__main__":
    unittest.main()
