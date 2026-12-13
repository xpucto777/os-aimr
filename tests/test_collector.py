"""Tests for the Aimr read-only incremental log collector."""

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src",
                                "opnsense", "scripts", "OPNsense", "Aimr"))

from collector.log_collector import (  # noqa: E402
    Checkpoint, LogCollector, RawLogLine, resolve_latest_path)


class CollectorTestBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.log_path = os.path.join(self.tmp.name, "app.log")
        self.ckpt_path = os.path.join(self.tmp.name, "checkpoints.json")

    def write_log(self, text):
        with open(self.log_path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)

    def append_log(self, text):
        with open(self.log_path, "a", encoding="utf-8", newline="\n") as fh:
            fh.write(text)

    def make_collector(self, **kwargs):
        c = LogCollector(self.ckpt_path, **kwargs)
        c.load_checkpoints()
        return c


class TestResolveLatestPath(CollectorTestBase):
    def test_explicit_file(self):
        self.write_log("x")
        self.assertEqual(resolve_latest_path(self.log_path), self.log_path)

    def test_glob_picks_newest_mtime(self):
        old = os.path.join(self.tmp.name, "app.1.log")
        new = os.path.join(self.tmp.name, "app.2.log")
        for p in (old, new):
            with open(p, "w", encoding="utf-8") as fh:
                fh.write("x\n")
        os.utime(old, (0, 0))
        self.assertEqual(resolve_latest_path(os.path.join(self.tmp.name, "*.log")), new)

    def test_no_match_returns_none(self):
        self.assertIsNone(resolve_latest_path(os.path.join(self.tmp.name, "*.nope")))


class TestPollBasics(CollectorTestBase):
    def test_missing_file_returns_empty(self):
        c = self.make_collector()
        self.assertEqual(c.poll_source("app", self.log_path), [])

    def test_first_poll_reads_all_complete_lines(self):
        self.write_log("one\nthree\n")
        c = self.make_collector()
        lines = c.poll_source("app", self.log_path)
        self.assertEqual([l.raw for l in lines], ["one", "three"])
        self.assertEqual([l.line_no for l in lines], [1, 2])
        for l in lines:
            self.assertIsInstance(l, RawLogLine)
            self.assertEqual(l.source, "app")
            self.assertIn("T", l.collected_at)

    def test_partial_traimrng_line_not_consumed(self):
        self.write_log("one\ntwo\npar")
        c = self.make_collector()
        lines = c.poll_source("app", self.log_path)
        self.assertEqual([l.raw for l in lines], ["one", "two"])
        self.append_log("tial\n")
        lines2 = c.poll_source("app", self.log_path)
        self.assertEqual([l.raw for l in lines2], ["partial"])

    def test_no_duplicates_across_appends(self):
        self.write_log("a\nb\n")
        c = self.make_collector()
        first = [l.raw for l in c.poll_source("app", self.log_path)]
        self.append_log("c\nd\n")
        second = [l.raw for l in c.poll_source("app", self.log_path)]
        self.assertEqual(first + second, ["a", "b", "c", "d"])

    def test_max_line_bytes_truncates(self):
        self.write_log("x" * 100 + "\n")
        c = self.make_collector(max_line_bytes=10)
        lines = c.poll_source("app", self.log_path)
        self.assertEqual(len(lines[0].raw), 10)

    def test_max_bytes_per_poll_caps_and_resumes(self):
        self.write_log("l1\nl2\nl3\n")
        c = self.make_collector(max_bytes_per_poll=6)
        first = [l.raw for l in c.poll_source("app", self.log_path)]
        rest = [l.raw for l in c.poll_source("app", self.log_path)]
        self.assertEqual(sorted(first + rest), ["l1", "l2", "l3"])
        self.assertEqual(len(set(first + rest)), 3)


class TestRotationAndTruncation(CollectorTestBase):
    def test_truncation_resets_offset(self):
        self.write_log("a\nb\nc\n")
        c = self.make_collector()
        c.poll_source("app", self.log_path)
        self.write_log("z\n")  # truncate + rewrite (size < offset or same inode)
        lines = c.poll_source("app", self.log_path)
        self.assertEqual([l.raw for l in lines], ["z"])

    def test_inode_change_rereads(self):
        self.write_log("old\n")
        c = self.make_collector()
        c.poll_source("app", self.log_path)
        os.remove(self.log_path)
        self.write_log("fresh1\nfresh2\n")  # new inode on most platforms
        lines = c.poll_source("app", self.log_path)
        self.assertEqual([l.raw for l in lines], ["fresh1", "fresh2"])

    def test_header_fingerprint_change_rereads(self):
        self.write_log("HEADER line here\nbody\n")
        c = self.make_collector()
        c.poll_source("app", self.log_path)
        # Same inode/size class but header rewritten in place.
        with open(self.log_path, "r+b") as fh:
            fh.seek(0)
            fh.write(b"OTHER  line here\nbody\n")
        lines = c.poll_source("app", self.log_path)
        self.assertEqual([l.raw for l in lines], ["OTHER  line here", "body"])


class TestCheckpoints(CollectorTestBase):
    def test_save_and_reload_no_duplicates(self):
        self.write_log("a\nb\n")
        c = self.make_collector()
        c.poll_source("app", self.log_path)
        c.save_checkpoints()
        c2 = self.make_collector()  # fresh instance loads from disk
        self.assertEqual(c2.poll_source("app", self.log_path), [])
        self.append_log("c\n")
        lines = c2.poll_source("app", self.log_path)
        self.assertEqual([l.raw for l in lines], ["c"])

    def test_corrupt_checkpoint_starts_fresh(self):
        with open(self.ckpt_path, "w", encoding="utf-8") as fh:
            fh.write("{not json")
        c = self.make_collector()
        self.assertEqual(c._checkpoints, {})

    def test_checkpoint_fields(self):
        self.write_log("a\n")
        c = self.make_collector()
        c.poll_source("app", self.log_path)
        cp = c._checkpoints["app"]
        self.assertIsInstance(cp, Checkpoint)
        self.assertEqual(len(cp.fingerprint), 64)


class TestPollAll(CollectorTestBase):
    def test_polls_sources_independently(self):
        other = os.path.join(self.tmp.name, "other.log")
        self.write_log("a1\na2\n")
        with open(other, "w", encoding="utf-8", newline="\n") as fh:
            fh.write("b1\n")
        c = self.make_collector()
        lines = c.poll_all({"app": self.log_path, "other": other})
        self.assertEqual([l.raw for l in lines], ["a1", "a2", "b1"])
        # Second poll: nothing new anywhere.
        self.assertEqual(c.poll_all({"app": self.log_path, "other": other}), [])


if __name__ == "__main__":
    unittest.main()






