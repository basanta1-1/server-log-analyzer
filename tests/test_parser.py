import unittest

from log_analyzer.parser import parse_line, parse_lines

COMBINED = (
    '203.0.113.7 - - [07/Dec/2026:14:03:11 +0900] '
    '"GET /api/products?page=2 HTTP/1.1" 200 1532 "-" "Mozilla/5.0 (Macintosh)" 0.084'
)


class ParseLineTests(unittest.TestCase):
    def test_parses_combined_line_with_response_time(self):
        entry = parse_line(COMBINED)
        self.assertIsNotNone(entry)
        self.assertEqual(entry.ip, "203.0.113.7")
        self.assertEqual(entry.method, "GET")
        self.assertEqual(entry.path, "/api/products?page=2")
        self.assertEqual(entry.endpoint, "/api/products")
        self.assertEqual(entry.status, 200)
        self.assertEqual(entry.status_class, "2xx")
        self.assertEqual(entry.size, 1532)
        self.assertEqual(entry.user_agent, "Mozilla/5.0 (Macintosh)")
        self.assertAlmostEqual(entry.response_time, 0.084)
        self.assertEqual(entry.timestamp.hour, 14)
        self.assertEqual(entry.timestamp.utcoffset().total_seconds(), 9 * 3600)

    def test_response_time_is_optional(self):
        line = COMBINED.rsplit(" ", 1)[0]
        entry = parse_line(line)
        self.assertIsNotNone(entry)
        self.assertIsNone(entry.response_time)

    def test_accepts_common_log_format(self):
        entry = parse_line('192.0.2.1 - alice [07/Dec/2026:01:00:00 +0000] "POST /login HTTP/1.0" 401 -')
        self.assertIsNotNone(entry)
        self.assertEqual(entry.status, 401)
        self.assertEqual(entry.size, 0)
        self.assertEqual(entry.user_agent, "-")

    def test_rejects_malformed_lines(self):
        for line in [
            "",
            "-- log rotated --",
            '203.0.113.9 - - [07/Dec/2026:06:41:02 +0900] "GET /products HTTP/1.1" 200',
            '203.0.113.9 - - [99/Foo/2026:06:41:02 +0900] "GET / HTTP/1.1" 200 10',
        ]:
            with self.subTest(line=line):
                self.assertIsNone(parse_line(line))


class ParseLinesTests(unittest.TestCase):
    def test_counts_malformed_lines_and_skips_blank_ones(self):
        result = parse_lines([COMBINED, "", "garbage", COMBINED])
        self.assertEqual(len(result.entries), 2)
        self.assertEqual(result.total_lines, 3)
        self.assertEqual(result.malformed_lines, [3])


if __name__ == "__main__":
    unittest.main()
