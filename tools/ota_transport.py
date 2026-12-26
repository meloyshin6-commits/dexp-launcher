"""Read-only HTTPS range comparison for a local Android A/B OTA ZIP."""
import argparse
from http.client import HTTPSConnection, HTTPException
import json
from os.path import samestat
from pathlib import Path
import ssl
from struct import unpack_from
import sys
from urllib.parse import urlsplit
from zipfile import BadZipFile, ZipFile

from review_ota import review

SAMPLE = 4096
TIMEOUT = 10
MAX_URL = 8192


def destination(url):
    if (not url or len(url) > MAX_URL or not url.isascii() or not url.isprintable()
            or any(c in url for c in " #\\")):
        raise ValueError
    parts = urlsplit(url)
    if parts.scheme != "https" or not parts.hostname or parts.username is not None or parts.port == 0:
        raise ValueError
    return parts.hostname, parts.port or 443, (parts.path or "/") + (
        "?" + parts.query if parts.query else "")


def payload_span(stream, total):
    # The local header's extra field can differ in length from the central directory's.
    with ZipFile(stream) as archive:
        member = archive.getinfo("payload.bin")
    stream.seek(member.header_offset)
    header = stream.read(30)
    if len(header) != 30 or header[:4] != b"PK\x03\x04":
        raise ValueError
    flags, method = unpack_from("<HH", header, 6)
    nlen, extra = unpack_from("<HH", header, 26)
    if method or flags & 1 or nlen != len(b"payload.bin") or stream.read(nlen) != b"payload.bin":
        raise ValueError
    start = stream.tell() + extra
    if not 0 < member.file_size <= total - start:
        raise ValueError
    return start, member.file_size


def match_range(endpoint, context, first, expected, total):
    host, port, path = endpoint
    last = first + len(expected) - 1
    # http.client makes a single request. Never follow redirects or forward credentials.
    conn = HTTPSConnection(host, port, timeout=TIMEOUT, context=context)
    try:
        conn.request("GET", path, headers={"Range": f"bytes={first}-{last}",
                                          "Accept-Encoding": "identity"})
        with conn.getresponse() as response:
            if response.status != 206:
                return "expected HTTP 206"
            h = response.headers
            if h.get_all("Content-Range") != [f"bytes {first}-{last}/{total}"]:
                return "incorrect Content-Range"
            if h.get_all("Content-Length") != [str(len(expected))]:
                return "incorrect Content-Length"
            enc = h.get_all("Content-Encoding", ["identity"])
            if len(enc) != 1 or enc[0].lower() != "identity" or "Transfer-Encoding" in h:
                return "unexpected transfer or content encoding"
            if response.read(len(expected) + 1) != expected:
                return "sample does not match local payload"
    finally:
        conn.close()


def probe(path, device, url):
    result = {"installation_allowed": False, "samples_match": False,
              "scope": "payload.bin ranges inside remote ZIP only",
              "remote_zip_verified": False, "samples": [], "blocks": []}
    # Only fixed diagnostics leave this function. Transport exceptions may contain URL tokens.
    error = "invalid HTTPS destination"
    try:
        endpoint = destination(url)
        error = "local OTA review failed"
        path = Path(path)
        if not device or not path.is_file() or path.is_symlink():
            raise ValueError
        original = path.stat()
        info = review(path, device)
        if info["blocks"] or not info["hashes_match"]:
            raise ValueError
        total = info["file_bytes"]
        with path.open("rb") as stream:
            start, size = payload_span(stream, total)
            result.update(zip_bytes=total, payload_offset=start, payload_bytes=size)
            ranges = [(0, min(size, SAMPLE))]
            if size > SAMPLE:
                tail = max(SAMPLE, size - SAMPLE)
                ranges.append((tail, size - tail))
            samples = []
            for offset, count in ranges:
                stream.seek(start + offset)
                sample = stream.read(count)
                if len(sample) != count:
                    raise ValueError
                samples.append((start + offset, sample))
        current = path.stat()
        if (not samestat(original, current) or original.st_mtime_ns != current.st_mtime_ns
                or current.st_size != total):
            raise ValueError
        error = "HTTPS request or TLS validation failed"
        context = ssl.create_default_context()
        for first, expected in samples:
            failure = match_range(endpoint, context, first, expected, total)
            result["samples"].append({"zip_offset": first, "length": len(expected),
                                      "matches": failure is None})
            if failure:
                result["blocks"].append(failure)
                return result
        result["samples_match"] = True
    except (OSError, ValueError, HTTPException, BadZipFile, KeyError, EOFError, RuntimeError):
        result["blocks"].append(error)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--device", required=True)
    parser.add_argument("--url-stdin", action="store_true", required=True,
                        help="Read one HTTPS URL for the ZIP from standard input")
    args = parser.parse_args()
    report = probe(args.archive, args.device, sys.stdin.readline(MAX_URL + 2).rstrip("\r\n"))
    print(json.dumps(report, indent=2))
    raise SystemExit(2 if report["blocks"] else 0)
