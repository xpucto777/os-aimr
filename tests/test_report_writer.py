"""Unit tests for atomic report writer and retention."""

import os
import tempfile
import unittest

from src.opnsense.scripts.OPNsense.Aili.engine.report_writer import (
    REPORT_CATEGORIES,
    apply_retention,
    ensure_report_dirs,
    list_reports,
    write_atomic_report,
)


class TestReportWriter(unittest.TestCase):
    def test_writes_atomic_triplet_and_escapes_html(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ensure_report_dirs(tmp)
            for cat in REPORT_CATEGORIES:
                self.assertTrue(os.path.isdir(os.path.join(tmp, cat)))

            paths = write_atomic_report(
                tmp,
                "security",
                "sec_20261213",
                {
                    "generated_at": "2026-12-13T09:00:00Z",
                    "severity": "high",
                    "summary": "<script>alert(1)</script>",
                },
            )
            self.assertTrue(os.path.isfile(paths["json"]))
            self.assertTrue(os.path.isfile(paths["txt"]))
            self.assertTrue(os.path.isfile(paths["html"]))
            self.assertTrue(os.path.isfile(os.path.join(tmp, "security", "latest.json")))

            with open(paths["html"], "r", encoding="utf-8") as fh:
                html_text = fh.read()
            self.assertNotIn("<script>", html_text)
            self.assertIn("&lt;script&gt;", html_text)

    def test_rejects_path_traversal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                write_atomic_report(tmp, "security", "../escape", {"summary": "bad"})
            with self.assertRaises(ValueError):
                write_atomic_report(tmp, "invalid_cat", "ok_id", {"summary": "bad"})

    def test_list_and_retention(self) -> None:
        import time
        base_ts = time.time() - 100
        with tempfile.TemporaryDirectory() as tmp:
            for i in range(5):
                write_atomic_report(tmp, "summary", f"rep_{i}", {"summary": f"s{i}"})
                os.utime(os.path.join(tmp, "summary", f"rep_{i}.json"), (base_ts + i, base_ts + i))

            listed = list_reports(tmp, "summary", limit=10)
            self.assertEqual(len(listed), 5)
            self.assertEqual(listed[0]["report_id"], "rep_4")

            removed = apply_retention(tmp, max_age_days=9999, max_reports_per_category=2)
            self.assertEqual(removed, 9)  # 3 old triplets * 3 files
            self.assertEqual(len(list_reports(tmp, "summary", limit=10)), 2)
            self.assertTrue(os.path.isfile(os.path.join(tmp, "summary", "latest.json")))


if __name__ == "__main__":
    unittest.main()
