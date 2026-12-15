"""Tests for jp-address-normalizer (address skill ONLY).

Run:  python3 test_server.py
No dependencies: tests the core logic directly and the stdlib-only
MCP stdio transport via subprocess (FORCE_STDLIB=1).
"""
import json
import os
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from server import normalize_japanese_address  # noqa: E402


class TestNormalizeAddress(unittest.TestCase):
    def test_fullwidth_postcode_and_prefecture(self):
        r = normalize_japanese_address("１００－０００１ 東京都千代田区千代田１－１")
        self.assertTrue(r["ok"])
        self.assertEqual(r["postcode"], "100-0001")
        self.assertEqual(r["prefecture"], "東京都")
        self.assertTrue(r["has_postcode"])
        self.assertTrue(r["has_prefecture"])
        # full-width digits converted, spaces removed, postcode removed
        self.assertEqual(r["normalized"], "東京都千代田区千代田1-1")

    def test_no_postcode(self):
        r = normalize_japanese_address("大阪府大阪市北区梅田３丁目１-１")
        self.assertTrue(r["ok"])
        self.assertIsNone(r["postcode"])
        self.assertFalse(r["has_postcode"])
        self.assertEqual(r["prefecture"], "大阪府")

    def test_empty_input(self):
        r = normalize_japanese_address("")
        self.assertFalse(r["ok"])
        self.assertIn("error", r)


class TestStdioProtocol(unittest.TestCase):
    def test_initialize_list_call_roundtrip(self):
        env = dict(os.environ, FORCE_STDLIB="1")
        proc = subprocess.Popen(
            [sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "server.py")],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, text=True, env=env,
        )
        try:
            def rpc(obj):
                proc.stdin.write(json.dumps(obj) + "\n")
                proc.stdin.flush()
                return json.loads(proc.stdout.readline())

            init = rpc({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                        "params": {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "test", "version": "0"}}})
            self.assertEqual(init["result"]["serverInfo"]["name"], "jp-address-normalizer")

            # notification: no response expected, send and continue
            proc.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n")
            proc.stdin.flush()

            listed = rpc({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
            names = [t["name"] for t in listed["result"]["tools"]]
            self.assertEqual(names, ["normalize_japanese_address"])

            called = rpc({"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                          "params": {"name": "normalize_japanese_address",
                                     "arguments": {"address": "１５０-０００１ 東京都渋谷区神宮前１丁目"}}})
            payload = json.loads(called["result"]["content"][0]["text"])
            self.assertTrue(payload["ok"])
            self.assertEqual(payload["postcode"], "150-0001")
            self.assertEqual(payload["prefecture"], "東京都")
        finally:
            proc.stdin.close()
            proc.wait(timeout=10)
            proc.stdout.close()
            proc.stderr.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
