"""Download only the public TX68 6521 ATV reference ZIP, never extract or run it."""
import argparse
from contextlib import contextmanager
from hashlib import sha256
from http.client import HTTPSConnection, HTTPException
import json
import os
from pathlib import Path
import re
import ssl
from tempfile import NamedTemporaryFile
from urllib.parse import urlencode, urljoin, urlsplit

SOURCE = "https://disk.yandex.ru/d/ESEyfibn30SpfQ"
NAME = "sbx_tanix_tx68_6521_atv_12_17.zip"
API = "https://cloud-api.yandex.net/v1/disk/public/resources"
QUERY = urlencode({"public_key": SOURCE, "path": "/" + NAME})
MAX_BYTES = 1_350_000_000
MAX_JSON = 128 * 1024


def check(ok):
    if not ok:
        raise ValueError


@contextmanager
def response(url, limit):
    """Validate each hop before opening a connection. Never carry cookies or credentials."""
    context = ssl.create_default_context()
    for _ in range(5):
        check(isinstance(url, str) and 0 < len(url) <= 16384 and url.isascii()
              and url.isprintable() and not any(c in url for c in " #\\"))
        u = urlsplit(url)
        check(u.scheme == "https" and re.fullmatch(
            r"(?:[a-z0-9-]+\.)*yandex\.(?:ru|net|com)(?::443)?", u.netloc.lower()))
        target = (u.path or "/") + ("?" + u.query if u.query else "")
        conn = HTTPSConnection(u.hostname, 443, timeout=30, context=context)
        try:
            conn.request("GET", target, headers={"Accept-Encoding": "identity"})
            with conn.getresponse() as r:
                if r.status in (301, 302, 303, 307, 308):
                    locations = r.headers.get_all("Location", [])
                    check(len(locations) == 1 and locations[0])
                    url = urljoin(url, locations[0])
                    continue
                check(r.status == 200)
                lengths = r.headers.get_all("Content-Length", [])
                check(not lengths or (len(lengths) == 1 and lengths[0].isdigit()
                                      and int(lengths[0]) <= limit))
                check(r.headers.get_all("Content-Encoding", ["identity"]) == ["identity"])
                yield r
                return
        finally:
            conn.close()
    raise ValueError


def api(suffix):
    with response(API + suffix + "?" + QUERY, MAX_JSON) as r:
        data = r.read(MAX_JSON + 1)
    check(len(data) <= MAX_JSON)
    value = json.loads(data)
    check(isinstance(value, dict))
    return value


def fetch(target: Path):
    """Check remote metadata, then publish a verified local file without overwriting."""
    stage = "destination"
    try:
        check(not target.exists() and not target.is_symlink() and target.parent.is_dir())
        stage = "public metadata"
        meta = api("")
        check(meta.get("name") == NAME and meta.get("type") == "file")
        size = meta.get("size")
        digest = meta.get("sha256")
        check(type(size) is int and 0 < size <= MAX_BYTES)
        check(isinstance(digest, str) and re.fullmatch("[a-fA-F0-9]{64}", digest))
        stage = "public download link"
        link = api("/download")
        check(link.get("method") == "GET" and not link.get("templated"))
        stage = "HTTPS transport"
        count, actual = 0, sha256()
        with NamedTemporaryFile(dir=target.parent) as tmp:
            with response(link.get("href"), size) as r:
                length = r.headers.get("Content-Length")
                check(length is None or int(length) == size)
                while True:
                    data = r.read(min(1024 * 1024, size - count + 1))
                    if not data:
                        break
                    count += len(data)
                    check(count <= size)
                    actual.update(data)
                    tmp.write(data)
            stage = "ZIP size, header or SHA-256"
            tmp.seek(0)
            check(count == size and tmp.read(4) == b"PK\x03\x04"
                  and actual.hexdigest() == digest.lower())
            stage = "destination"
            os.link(tmp.name, target)
        return {"name": NAME, "sha256": actual.hexdigest(), "bytes": count}
    except (OSError, HTTPException, ValueError, RecursionError, OverflowError):
        # HTTP/JSON errors and signed download URLs may carry short-lived credentials.
        raise ValueError("TX68 reference check failed: " + stage) from None


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("target", type=Path)
    args = cli.parse_args()
    try:
        print(json.dumps(fetch(args.target)))
    except ValueError as err:
        cli.exit(2, str(err) + "\n")
