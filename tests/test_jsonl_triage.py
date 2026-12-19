import contextlib
import io
import json
import unittest
from unittest.mock import patch

from jsonl_triage import load_events, main, parse_timestamp, select_events, write_csv

class JsonlTriageTests(unittest.TestCase):
    def test_parses_z_and_naive_as_utc(self):
        a = parse_timestamp("2026-12-18T10:00:00Z", line_no=1)
        b = parse_timestamp("2026-12-18T10:00:00", line_no=1)
        self.assertEqual(a, b)
        self.assertEqual("2026-12-18T10:00:00+00:00", a.isoformat())

    def test_sorts_and_normalizes_offsets(self):
        rows = [
            json.dumps({"timestamp": "2026-12-18T11:00:00+01:00", "level": "warn", "service": "api", "msg": "slow"}),
            json.dumps({"timestamp": "2026-12-18T09:00:00Z", "severity": "info", "source": "worker", "message": "ready"}),
        ]
        events = select_events(load_events(rows))
        self.assertEqual(["ready", "slow"], [e.message for e in events])
        self.assertEqual([9, 10], [e.timestamp.hour for e in events])

    def test_inclusive_filter_bounds(self):
        rows = [json.dumps({"timestamp": f"2026-12-18T{hour:02}:00:00Z", "message": str(hour)}) for hour in (8, 9, 10)]
        events = load_events(rows)
        start = parse_timestamp("2026-12-18T09:00:00Z", line_no=1)
        end = parse_timestamp("2026-12-18T09:00:00Z", line_no=1)
        self.assertEqual(["9"], [e.message for e in select_events(events, start=start, end=end)])

    def test_blank_lines_and_custom_time_field(self):
        events = load_events(["\n", json.dumps({"at": "2026-01-01T00:00:00Z", "message": "x"})], time_field="at")
        self.assertEqual(1, len(events))

    def test_invalid_json_shape_or_timestamp_has_line_number(self):
        for data, part in [(["{bad"], "line 1"), (["[]"], "line 1"), ([json.dumps({"timestamp": "bad"})], "invalid ISO-8601")]:
            with self.subTest(data=data), self.assertRaisesRegex(ValueError, part):
                load_events(data)

    def test_rejects_reversed_range(self):
        a = parse_timestamp("2026-01-02T00:00:00Z", line_no=1)
        b = parse_timestamp("2026-01-01T00:00:00Z", line_no=1)
        with self.assertRaisesRegex(ValueError, "later"):
            select_events([], start=a, end=b)

    def test_csv_quotes_message(self):
        event = load_events([json.dumps({"timestamp": "2026-01-01T00:00:00Z", "message": "hello, world"})])[0]
        out = io.StringIO()
        write_csv([event], out)
        self.assertIn('"hello, world"', out.getvalue())

    def test_cli_reads_stdin_and_returns_csv(self):
        inp, out = io.StringIO(json.dumps({"timestamp": "2026-01-01T00:00:00Z", "message": "ok"}) + "\n"), io.StringIO()
        with patch("sys.stdin", inp), contextlib.redirect_stdout(out):
            code = main([])
        self.assertEqual(0, code)
        self.assertIn("timestamp,severity,source,message", out.getvalue())
        self.assertIn("ok", out.getvalue())

if __name__ == "__main__":
    unittest.main()
