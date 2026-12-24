import base64
import io
import json
import sys
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import pandas as pd

from src.analyzer import analyze, answer_question, load_table
from src.report import html_report, markdown_report
from src.sample_data import make_sample
from src.server import Handler


class AnalyzerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.df = make_sample(400)
        cls.result = analyze(cls.df, "sample.csv")

    def test_sample_shape(self):
        self.assertEqual(len(self.df), 400)
        self.assertIn("revenue_sar", self.df.columns)

    def test_result_credit_and_shape(self):
        self.assertEqual(self.result["developer"], "Abdalmahmoud Adil Alnoor Suliman")
        self.assertEqual(self.result["rows"], 400)
        self.assertGreater(self.result["columns"], 5)

    def test_profiles_types(self):
        types = {p["name"]: p["type"] for p in self.result["profiles"]}
        self.assertEqual(types["revenue_sar"], "numeric")
        self.assertEqual(types["city"], "categorical")
        self.assertEqual(types["date"], "datetime")

    def test_numeric_stats(self):
        p = next(p for p in self.result["profiles"] if p["name"] == "revenue_sar")
        self.assertGreater(p["mean"], 0)
        self.assertLessEqual(p["min"], p["median"])
        self.assertLessEqual(p["median"], p["max"])

    def test_quality_score_range(self):
        q = self.result["quality"]
        self.assertGreaterEqual(q["score"], 0)
        self.assertLessEqual(q["score"], 100)
        self.assertTrue(q["notes_en"] and q["notes_ar"])

    def test_insights_bilingual(self):
        self.assertGreaterEqual(len(self.result["insights"]), 2)
        for ins in self.result["insights"]:
            self.assertTrue(ins["en"] and ins["ar"])

    def test_correlations_sorted(self):
        rs = [abs(c["r"]) for c in self.result["correlations"]]
        self.assertEqual(rs, sorted(rs, reverse=True))

    def test_charts_present(self):
        charts = self.result["charts"]
        for key in ("histogram", "bar", "scatter", "trend"):
            self.assertIn(key, charts)

    def test_load_csv(self):
        df = load_table("x.csv", b"a,b\n1,2\n3,4\n")
        self.assertEqual(df.shape, (2, 2))

    def test_load_excel(self):
        buf = io.BytesIO()
        pd.DataFrame({"a": [1, 2], "b": ["x", "y"]}).to_excel(buf, index=False)
        df = load_table("x.xlsx", buf.getvalue())
        self.assertEqual(df.shape, (2, 2))

    def test_load_rejects_unknown(self):
        with self.assertRaises(ValueError):
            load_table("x.pdf", b"%PDF")

    def test_arabic_csv(self):
        df = load_table("x.csv", "المدينة,المبيعات\nالرياض,100\nجدة,200\n".encode())
        self.assertEqual(list(df.columns), ["المدينة", "المبيعات"])

    def test_duplicates_detected(self):
        df = pd.DataFrame({"a": [1, 1, 2], "b": [3, 3, 4]})
        self.assertEqual(analyze(df)["quality"]["duplicate_rows"], 1)

    def test_ask_average_english(self):
        ans = answer_question(self.df, "average revenue_sar")
        self.assertTrue(ans["ok"])
        self.assertAlmostEqual(ans["value"], round(float(self.df["revenue_sar"].mean()), 6), places=4)

    def test_ask_total_by_city(self):
        ans = answer_question(self.df, "total revenue_sar by city")
        self.assertTrue(ans["ok"])
        self.assertEqual(ans["group_by"], "city")
        self.assertTrue(ans["rows"])

    def test_ask_arabic(self):
        ans = answer_question(self.df, "متوسط revenue_sar")
        self.assertTrue(ans["ok"])

    def test_ask_count(self):
        ans = answer_question(self.df, "how many rows")
        self.assertEqual(ans["value"], 400)

    def test_ask_unparseable(self):
        ans = answer_question(self.df, "tell me a story")
        self.assertFalse(ans["ok"])

    def test_ask_non_numeric(self):
        ans = answer_question(self.df, "average city")
        self.assertFalse(ans["ok"])


class ReportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = analyze(make_sample(200), "sample.csv")

    def test_markdown_credit(self):
        md = markdown_report(self.result, "en")
        self.assertIn("Abdalmahmoud Adil Alnoor Suliman", md)
        self.assertIn("Key insights", md)

    def test_markdown_arabic(self):
        md = markdown_report(self.result, "ar")
        self.assertIn("تقرير تحليل البيانات", md)
        self.assertIn("Abdalmahmoud Adil Alnoor Suliman", md)

    def test_html_report_rtl_and_credit(self):
        page = html_report(self.result, "ar")
        self.assertIn('dir="rtl"', page)
        self.assertIn("Abdalmahmoud Adil Alnoor Suliman", page)


class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def _get(self, path):
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}{path}") as r:
            return r.status, r.read().decode()

    def _post(self, path, body):
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}",
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req) as r:
            return r.status, r.read().decode()

    def test_health_credit(self):
        status, body = self._get("/api/health")
        self.assertEqual(status, 200)
        self.assertIn("Abdalmahmoud Adil Alnoor Suliman", body)

    def test_homepage_credit(self):
        status, body = self._get("/")
        self.assertEqual(status, 200)
        self.assertIn("Abdalmahmoud Adil Alnoor Suliman", body)
        self.assertIn("عبدالمحمود عادل النور سليمان", body)

    def test_sample_endpoint(self):
        status, body = self._get("/api/sample")
        data = json.loads(body)
        self.assertEqual(status, 200)
        self.assertEqual(data["rows"], 1500)

    def test_analyze_upload(self):
        body = {"filename": "x.csv",
                "content_base64": base64.b64encode(b"a,b\n1,x\n2,y\n3,x\n").decode()}
        status, text = self._post("/api/analyze", body)
        self.assertEqual(json.loads(text)["rows"], 3)

    def test_ask_sample(self):
        status, text = self._post("/api/ask", {"sample": True, "question": "total revenue_sar by city"})
        self.assertTrue(json.loads(text)["ok"])

    def test_report_endpoint(self):
        status, text = self._post("/api/report", {"sample": True, "lang": "ar", "format": "md"})
        self.assertIn("Abdalmahmoud Adil Alnoor Suliman", text)


if __name__ == "__main__":
    unittest.main()
