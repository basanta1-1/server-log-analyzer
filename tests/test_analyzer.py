import unittest
from pathlib import Path

from log_analyzer.analyzer import analyze_file, percentile, summarize
from log_analyzer.parser import parse_lines
from log_analyzer.report import render_html, render_text

LINES = [
    '10.0.0.1 - - [07/Dec/2026:10:00:00 +0900] "GET / HTTP/1.1" 200 100 "-" "ua" 0.010',
    '10.0.0.1 - - [07/Dec/2026:10:05:00 +0900] "GET /products?page=2 HTTP/1.1" 200 100 "-" "ua" 0.020',
    '10.0.0.2 - - [07/Dec/2026:10:10:00 +0900] "GET /products HTTP/1.1" 404 50 "-" "ua" 0.030',
    '10.0.0.2 - - [07/Dec/2026:12:00:00 +0900] "POST /api/checkout HTTP/1.1" 503 0 "-" "ua" 2.000',
    "not a log line",
]

SAMPLE_LOG = Path(__file__).resolve().parent.parent / "sample_access.log"


class PercentileTests(unittest.TestCase):
    def test_percentile(self):
        self.assertIsNone(percentile([], 50))
        self.assertEqual(percentile([5], 95), 5)
        self.assertEqual(percentile([1, 2, 3, 4], 50), 2.5)
        self.assertEqual(percentile([1, 2, 3, 4, 5], 100), 5)


class SummarizeTests(unittest.TestCase):
    def setUp(self):
        self.summary = summarize(parse_lines(LINES), source="test.log")

    def test_totals(self):
        totals = self.summary["totals"]
        self.assertEqual(totals["requests"], 4)
        self.assertEqual(totals["malformed_lines"], 1)
        self.assertEqual(totals["unique_ips"], 2)
        self.assertEqual(totals["unique_endpoints"], 3)

    def test_status_counts(self):
        status = self.summary["status"]
        self.assertEqual(status["classes"], {"2xx": 2, "3xx": 0, "4xx": 1, "5xx": 1})
        self.assertEqual(status["errors_4xx"], 1)
        self.assertEqual(status["errors_5xx"], 1)
        self.assertEqual(status["error_rate"], 0.5)

    def test_query_strings_are_grouped_by_endpoint(self):
        top = self.summary["top_endpoints"][0]
        self.assertEqual(top["endpoint"], "/products")
        self.assertEqual(top["requests"], 2)
        self.assertEqual(top["errors"], 1)

    def test_top_ips_and_error_endpoints(self):
        ips = {row["ip"]: row for row in self.summary["top_ips"]}
        self.assertEqual(ips["10.0.0.2"]["errors_4xx"], 1)
        self.assertEqual(ips["10.0.0.2"]["errors_5xx"], 1)
        endpoints = [row["endpoint"] for row in self.summary["top_error_endpoints"]]
        self.assertEqual(sorted(endpoints), ["/api/checkout", "/products"])

    def test_response_times_in_ms(self):
        timing = self.summary["response_time"]
        self.assertEqual(timing["samples"], 4)
        self.assertEqual(timing["max_ms"], 2000.0)
        self.assertEqual(timing["p50_ms"], 25.0)

    def test_timeline_fills_empty_hours(self):
        points = self.summary["timeline"]["points"]
        self.assertEqual([p["label"][-5:] for p in points], ["10:00", "11:00", "12:00"])
        self.assertEqual([p["requests"] for p in points], [3, 0, 1])
        self.assertEqual([p["errors"] for p in points], [1, 0, 1])

    def test_empty_log(self):
        summary = summarize(parse_lines([]))
        self.assertEqual(summary["totals"]["requests"], 0)
        self.assertEqual(summary["status"]["error_rate"], 0.0)
        self.assertEqual(summary["timeline"]["points"], [])


class ReportTests(unittest.TestCase):
    def test_html_report_escapes_script_tags_from_log_paths(self):
        line = '10.0.0.1 - - [07/Dec/2026:10:00:00 +0900] "GET /</script><script>alert(1)</script> HTTP/1.1" 404 0'
        html = render_html(summarize(parse_lines([line])))
        self.assertNotIn("</script><script>alert(1)", html)
        self.assertIn("window.__LOG_SUMMARY__", html)

    def test_sample_log_runs_end_to_end(self):
        summary = analyze_file(SAMPLE_LOG)
        self.assertGreater(summary["totals"]["requests"], 1000)
        self.assertGreater(summary["status"]["errors_5xx"], 0)
        self.assertIn("Top endpoints", render_text(summary))


if __name__ == "__main__":
    unittest.main()
