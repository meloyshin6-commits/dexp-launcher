"""Offline public ZIP download fixtures. All HTTPS connections are mocked."""
from email.message import Message
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import ssl
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import fetch_tx68 as tx

URL = "https://downloader.disk.yandex.ru/disk/sample?token=secret123"


def reply(data=b"", status=200, **headers):
    body = BytesIO(json.dumps(data).encode() if isinstance(data, dict) else data)
    body.status, body.headers = status, Message()
    for k, v in headers.items():
        body.headers[k] = v
    return body


class Fetch(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.target = Path(tmp.name) / "test.zip"
        stream = BytesIO()
        with ZipFile(stream, "w") as archive:
            archive.writestr("example.txt", b"test")
        self.data = stream.getvalue()
        self.meta = {"name": tx.NAME, "size": len(self.data), "type": "file",
                     "sha256": sha256(self.data).hexdigest()}
        self.link = {"href": URL, "method": "GET", "templated": False}
        mock = patch.object(tx, "HTTPSConnection")
        self.connect = mock.start()
        self.addCleanup(mock.stop)
        self.conn = self.connect.return_value

    def fail(self, *responses):
        self.connect.reset_mock()
        self.conn.getresponse.side_effect = responses
        with self.assertRaises(ValueError) as exc:
            tx.fetch(self.target)
        self.assertNotIn("secret123", str(exc.exception))
        self.assertFalse(list(self.target.parent.iterdir()))

    def test_success_and_no_overwrite(self):
        self.conn.getresponse.side_effect = [
            reply(self.meta), reply(self.link),
            reply(status=302, Location="https://storage.yandex.net/copy"),
            reply(self.data, **{"Content-Length": str(len(self.data))})]
        result = tx.fetch(self.target)
        self.assertEqual(result, {"name": tx.NAME, "bytes": len(self.data),
                                  "sha256": self.meta["sha256"]})
        self.assertEqual(self.target.read_bytes(), self.data)
        self.assertEqual(self.connect.call_args.args[0], "storage.yandex.net")
        for call in self.connect.call_args_list:
            self.assertEqual(call.kwargs["context"].verify_mode, ssl.CERT_REQUIRED)
            self.assertTrue(call.kwargs["context"].check_hostname)
        for call in self.conn.request.call_args_list[:2]:
            self.assertEqual(parse_qs(urlsplit(call.args[1]).query),
                             {"public_key": [tx.SOURCE], "path": ["/" + tx.NAME]})
        with self.assertRaises(ValueError):
            tx.fetch(self.target)
        self.assertEqual(self.connect.call_count, 4)
        self.assertEqual(self.target.read_bytes(), self.data)

    def test_metadata_before_download(self):
        for bad in [dict(name="other.zip"), dict(type="dir"), dict(size=0),
                    dict(size=1_350_000_001), dict(sha256=None), dict(size=True)]:
            self.fail(reply(dict(self.meta, **bad)))
            self.assertEqual(self.connect.call_count, 1)
        self.fail(reply(b"x" * (tx.MAX_JSON + 1)))

    def test_reject_host_or_redirect_before_connecting(self):
        for bad in ("http://disk.yandex.ru/x", "https://notyandex.ru/x",
                    "https://disk.yandex.ru.invalid/", "https://user@disk.yandex.ru/",
                    "https://disk.yandex.net:8443/", "//example.invalid/"):
            self.fail(reply(self.meta), reply(dict(self.link, href=bad)))
            self.assertEqual(self.connect.call_count, 2)
            self.fail(reply(status=302, Location=bad))
            self.assertEqual(self.connect.call_count, 1)
        self.fail(*(reply(status=307, Location=URL) for _ in range(5)))
        self.assertEqual(self.connect.call_count, 5)

    def test_body_corruption_tls_and_cleanup(self):
        for bad in [reply(self.data[:-1]), reply(self.data + b"x"),
                    reply(self.data[:-1] + b"!"), reply(self.data, status=206),
                    reply(self.data, **{"Content-Length": "42"}),
                    reply(self.data, **{"Content-Encoding": "gzip"}),
                    TimeoutError(URL), ssl.SSLError(URL)]:
            self.fail(reply(self.meta), reply(self.link), bad)
        self.fail(reply(dict(self.meta, sha256="0" * 64)), reply(self.link), reply(self.data))


if __name__ == "__main__":
    unittest.main()
