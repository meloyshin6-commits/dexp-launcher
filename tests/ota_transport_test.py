"""Emulated HTTPS responses only. No network, installer or hardware."""
from email.message import Message
import json
from pathlib import Path
import ssl
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from ota_test import write_fixture
import ota_transport as ota

URL = "https://example.invalid/releases/latest.zip?token=privateToken"


class Transport(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "local.zip"
        write_fixture(self.path, data_len=3 * ota.SAMPLE)
        self.raw = self.path.read_bytes()
        mock = patch.object(ota, "HTTPSConnection")
        self.connect = mock.start()
        self.addCleanup(mock.stop)
        self.conn = self.connect.return_value
        self.conn.getresponse.side_effect = self.response
        self.mutate = lambda r, data: data

    def response(self):
        method, target = self.conn.request.call_args.args
        self.assertEqual((method, target), ("GET", "/releases/latest.zip?token=privateToken"))
        headers = self.conn.request.call_args.kwargs["headers"]
        self.assertEqual(headers["Accept-Encoding"], "identity")
        first, last = map(int, headers["Range"].split("=")[1].split("-"))
        data = self.raw[first:last + 1]
        self.assertTrue(0 < len(data) <= ota.SAMPLE)
        r = MagicMock()
        r.__enter__.return_value = r
        r.status, r.headers = 206, Message()
        r.headers["Content-Range"] = f"bytes {first}-{last}/{len(self.raw)}"
        r.headers["Content-Length"] = str(len(data))
        r.read.return_value = self.mutate(r, data)
        return r

    def check(self, ok=False, url=URL):
        result = ota.probe(self.path, "lab", url)
        self.assertEqual(result["samples_match"], ok)
        self.assertEqual(bool(result["blocks"]), not ok)
        self.assertFalse(result["installation_allowed"] or result["remote_zip_verified"])
        self.assertNotIn("privateToken", json.dumps(result))
        self.assertNotIn("example.invalid", json.dumps(result))
        return result

    def test_two_verified_ranges(self):
        result = self.check(True)
        self.assertEqual(result["payload_offset"], self.raw.index(b"CrAU"))
        self.assertEqual([x["zip_offset"] for x in result["samples"]],
                         [result["payload_offset"],
                          result["payload_offset"] + result["payload_bytes"] - ota.SAMPLE])
        self.assertEqual(self.conn.close.call_count, 2)
        context = self.connect.call_args.kwargs["context"]
        self.assertTrue(context.check_hostname)
        self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
        self.assertEqual(self.path.read_bytes(), self.raw)

    def test_small_payload_and_explicit_identity(self):
        write_fixture(self.path)
        self.raw = self.path.read_bytes()
        self.mutate = lambda r, data: r.headers.add_header("Content-Encoding", "identity") or data
        result = self.check(True)
        self.assertEqual(len(result["samples"]), 1)
        self.assertEqual(result["samples"][0]["length"], result["payload_bytes"])

    def test_redirect_or_ignored_range(self):
        for code in (200, 302, 307, 416):
            self.mutate = lambda r, data: setattr(r, "status", code) or data
            self.check()
        self.assertEqual(self.conn.request.call_count, 4)

    def test_strict_response_headers(self):
        for name, value in (("Content-Length", "0"), ("Content-Range", "bytes 0-1/2")):
            with self.subTest(name=name, value=value):
                self.mutate = lambda r, data: r.headers.replace_header(name, value) or data
                self.check()
        for name, value in (("Content-Encoding", "gzip"), ("Transfer-Encoding", "chunked"),
                            ("Content-Length", str(ota.SAMPLE))):
            with self.subTest(name=name, value=value):
                self.mutate = lambda r, data: r.headers.add_header(name, value) or data
                self.check()
        for name in ("Content-Length", "Content-Range"):
            self.mutate = lambda r, data: r.headers.__delitem__(name) or data
            self.check()

    def test_distinct_second_sample_and_short_read(self):
        self.mutate = lambda r, data: data if data.startswith(b"CrAU") else b"X" * len(data)
        self.assertEqual([x["matches"] for x in self.check()["samples"]], [True, False])
        self.mutate = lambda r, data: data[:-1]
        self.check()

    def test_no_requests_for_bad_url_or_blocked_file(self):
        for url in (URL.replace("https:", "http:"), URL + "#fragment", "https://user@host",
                    "https://bad port", URL + "\r\n", URL + "A" * ota.MAX_URL):
            self.check(url=url)
        for args in ({"damage": -1}, {"device": "other"}, {"extra": "ota-wipe=yes\n"}):
            write_fixture(self.path, **args)
            self.check()
        self.connect.assert_not_called()

    def test_tls_and_timeout_redacted(self):
        for exc in (ssl.SSLError(URL), TimeoutError(URL)):
            self.conn.getresponse.side_effect = exc
            self.check()
        self.assertEqual(self.conn.close.call_count, 2)


if __name__ == "__main__":
    unittest.main()
