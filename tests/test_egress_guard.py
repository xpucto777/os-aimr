"""Tests for the Aimr egress guard."""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src", "opnsense", "scripts", "OPNsense", "Aimr"))

from egress_guard import EgressBlockedError, EgressGuard  # noqa: E402


class TestOfflineMode(unittest.TestCase):
    def test_offline_blocks_everything(self):
        guard = EgressGuard(mode="offline")
        for url in ("http://192.168.1.10:11434/api/tags", "https://example.com"):
            with self.assertRaises(EgressBlockedError):
                guard.validate_url(url)
            self.assertFalse(guard.is_allowed(url))


class TestSchemeValidation(unittest.TestCase):
    def test_non_http_scheme_blocked(self):
        guard = EgressGuard(mode="restricted_external", allowed_endpoints=["ftp://10.0.0.1:21"])
        with self.assertRaises(EgressBlockedError):
            guard.validate_url("ftp://10.0.0.1/file")

    def test_missing_host_blocked(self):
        guard = EgressGuard(mode="restricted_external", allowed_endpoints=["http://x:80"])
        with self.assertRaises(EgressBlockedError):
            guard.validate_url("http:///path")


class TestLanOnlyMode(unittest.TestCase):
    def setUp(self):
        self.guard = EgressGuard(
            mode="lan_only",
            allowed_endpoints=["http://192.168.1.10:11434", "http://127.0.0.1:8080"],
        )

    def test_private_ip_allowed(self):
        self.assertEqual(self.guard.validate_url("http://192.168.1.10:11434/api/tags"), ("192.168.1.10", 11434))

    def test_loopback_allowed(self):
        self.assertTrue(self.guard.is_allowed("http://127.0.0.1:8080/x"))

    def test_public_ip_in_allowlist_still_blocked(self):
        guard = EgressGuard(mode="lan_only", allowed_endpoints=["http://93.184.216.34:443"])
        with self.assertRaises(EgressBlockedError):
            guard.validate_url("https://93.184.216.34/")

    def test_hostname_not_ip_literal_blocked(self):
        guard = EgressGuard(mode="lan_only", allowed_endpoints=["http://nas.local:80"])
        with self.assertRaises(EgressBlockedError):
            guard.validate_url("http://nas.local/")

    def test_origin_outside_allowlist_blocked(self):
        with self.assertRaises(EgressBlockedError):
            self.guard.validate_url("http://192.168.1.10:9999/x")


class TestRestrictedExternalMode(unittest.TestCase):
    def setUp(self):
        self.guard = EgressGuard(
            mode="restricted_external",
            allowed_endpoints=["https://api.example.com:443"],
        )

    def test_exact_origin_allowed(self):
        host, port = self.guard.validate_url("https://api.example.com/v1/chat")
        self.assertEqual((host, port), ("api.example.com", 443))

    def test_default_port_normalization(self):
        guard = EgressGuard(mode="restricted_external", allowed_endpoints=["http://example.com:80"])
        self.assertFalse(guard.is_allowed("https://example.com"))  # https -> 443 not in list
        self.assertTrue(guard.is_allowed("http://example.com/path"))  # http -> 80 matches

    def test_different_path_same_origin_allowed(self):
        self.assertTrue(self.guard.is_allowed("https://api.example.com/other"))


if __name__ == "__main__":
    unittest.main()
