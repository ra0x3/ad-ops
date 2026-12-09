"""Read an app's App Store first-time downloads from App Store Connect.

Read-only. Daily first-time downloads, split by Apple's source type, come from the
"App Downloads Standard" analytics report. The app a store sheet was opened from
(Instagram, Facebook, TikTok, X, ...) comes from "App Downloads Detailed", where Apple
hides every row under 5 downloads and adds noise, so a per-app count is a floor, an app
can be missing even with 5 or more, and none of it is a split of the total. Dates are
Apple's report dates (UTC). Apple restates days in later reports, including corrections
long after the fact, so the newest report covering a day wins.

Requests are signed with APPLE_ASC_KEY_ID, APPLE_ASC_ISSUER_ID and APPLE_ASC_PRIVATE_KEY
(a PEM; literal \\n is fine) from the environment, falling back to .env.dev and then .env in
the current directory. The app is APPLE_APP_ID, the numeric App Store id.
"""

from __future__ import annotations

import argparse
import base64
import csv
import datetime as dt
import gzip
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT = Path.cwd()
HOST = "https://api.appstoreconnect.apple.com"
APP = ""
STANDARD = "App Downloads Standard"
DETAILED = "App Downloads Detailed"
FIRST = "First-time download"
SOURCES = {
    "App Store search": "search",
    "App Store browse": "browse",
    "Web referrer": "web",
    "App referrer": "apps",
}
TIMEOUT = 60
RETRIES = 3
_dotenv: dict[str, str] | None = None
_token: tuple[str, float] | None = None


class AppStoreError(Exception):
    pass


def env(name: str) -> str:
    """Read a variable from the environment, then from .env.dev, then from .env."""
    global _dotenv
    if value := os.environ.get(name):
        return value
    if _dotenv is None:
        _dotenv = {}
        for path in (ROOT / ".env", ROOT / ".env.dev"):
            if not path.exists():
                continue
            for line in path.read_text().splitlines():
                line = line.strip().removeprefix("export ")
                if not line or line.startswith("#"):
                    continue
                key, _, value = line.partition("=")
                if key:
                    _dotenv[key.strip()] = value.strip().strip("'\"")
    return _dotenv.get(name, "")


def b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def raw_signature(der: bytes) -> bytes:
    """openssl writes ECDSA signatures as DER; a JWT wants r and s as 32 bytes each."""
    at = 3 if der[1] & 0x80 else 2
    parts = []
    for _ in range(2):
        if der[at] != 2:
            raise AppStoreError("unexpected signature encoding from openssl")
        size = der[at + 1]
        parts.append(der[at + 2:at + 2 + size].lstrip(b"\0").rjust(32, b"\0"))
        at += 2 + size
    return parts[0] + parts[1]


def token() -> str:
    """A 20-minute ES256 token, signed with openssl so no crypto package is needed."""
    global _token
    if _token and _token[1] - 60 > time.time():
        return _token[0]
    key_id, issuer, pem = env("APPLE_ASC_KEY_ID"), env("APPLE_ASC_ISSUER_ID"), env("APPLE_ASC_PRIVATE_KEY")
    if not (key_id and issuer and pem):
        raise AppStoreError("APPLE_ASC_KEY_ID, APPLE_ASC_ISSUER_ID and APPLE_ASC_PRIVATE_KEY must be set")
    now = int(time.time())
    header = {"alg": "ES256", "kid": key_id, "typ": "JWT"}
    claims = {"iss": issuer, "iat": now, "exp": now + 1200, "aud": "appstoreconnect-v1"}
    signing = ".".join(b64(json.dumps(part, separators=(",", ":")).encode()) for part in (header, claims))
    pem = pem.replace("\\n", "\n")
    with tempfile.NamedTemporaryFile("w", suffix=".pem") as handle:
        os.chmod(handle.name, 0o600)
        handle.write(pem if pem.endswith("\n") else pem + "\n")
        handle.flush()
        signed = subprocess.run(
            ["openssl", "dgst", "-sha256", "-sign", handle.name],
            input=signing.encode(), capture_output=True, check=False,
        )
    if signed.returncode != 0:
        raise AppStoreError("openssl could not sign with APPLE_ASC_PRIVATE_KEY")
    _token = (f"{signing}.{b64(raw_signature(signed.stdout))}", now + 1200)
    return _token[0]


def reason(err: urllib.error.HTTPError) -> str:
    """Apple's error code and detail, so a failure tells which 403 or 401 it is."""
    try:
        first = (json.loads(err.read()).get("errors") or [{}])[0]
    except (ValueError, OSError, AttributeError):
        return ""
    return ": ".join(str(part) for part in (first.get("code"), first.get("detail")) if part)


def fetch(url: str, signed: bool = True) -> bytes:
    """GET with retries on rate limits, server errors and 403. GETs are safe to repeat.

    Apple sometimes refuses one analytics read with a 403 and accepts the same read a
    moment later, so a 403 gets the same retries. A 403 that stays still fails.
    """
    for attempt in range(RETRIES + 1):
        headers = {"Authorization": f"Bearer {token()}"} if signed else {}
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=TIMEOUT) as response:
                return response.read()
        except urllib.error.HTTPError as err:
            if err.code not in {403, 429, 500, 502, 503, 504} or attempt == RETRIES:
                why = reason(err)
                raise AppStoreError(f"{err.code}{f' {why}' if why else ''} for {url.split('?')[0]}") from None
        except (urllib.error.URLError, TimeoutError, ConnectionError) as err:
            if attempt == RETRIES:
                raise AppStoreError(f"network error: {getattr(err, 'reason', err)}") from None
        time.sleep(2**attempt * 5)
    raise AppStoreError("unreachable")


def api(path: str, params: dict[str, str] | None = None) -> list[dict[str, Any]]:
    """Every page of one API listing."""
    url = f"{HOST}{path}" + (f"?{urllib.parse.urlencode(params)}" if params else "")
    rows: list[dict[str, Any]] = []
    while url:
        body = json.loads(fetch(url))
        rows.extend(body.get("data") or [])
        url = (body.get("links") or {}).get("next") or ""
    return rows


def reports() -> dict[str, str]:
    """Report ids by name from the app's ongoing analytics request."""
    found = [r for r in api(f"/v1/apps/{APP}/analyticsReportRequests")
             if r["attributes"].get("accessType") == "ONGOING"]
    if not found:
        raise AppStoreError("no ONGOING analytics report request for the app")
    ids: dict[str, str] = {}
    for name in (STANDARD, DETAILED):
        for request in found:
            matches = api(f"/v1/analyticsReportRequests/{request['id']}/reports", {"filter[name]": name})
            if matches:
                ids[name] = matches[0]["id"]
                break
        else:
            raise AppStoreError(f"analytics report {name!r} not available")
    return ids


def latest(report: str, since: dt.date, until: dt.date) -> dict[str, list[dict[str, str]]]:
    """First-time download rows per report date, from the newest daily report covering it."""
    listed = api(f"/v1/analyticsReports/{report}/instances", {"filter[granularity]": "DAILY", "limit": "200"})
    window = [i for i in listed if since <= dt.date.fromisoformat(i["attributes"]["processingDate"])]
    found: dict[str, tuple[str, list[dict[str, str]]]] = {}
    for instance in sorted(window, key=lambda i: i["attributes"]["processingDate"]):
        processed = instance["attributes"]["processingDate"]
        days: dict[str, list[dict[str, str]]] = defaultdict(list)
        for segment in api(f"/v1/analyticsReportInstances/{instance['id']}/segments"):
            text = gzip.decompress(fetch(segment["attributes"]["url"], signed=False)).decode()
            for row in csv.DictReader(io.StringIO(text), delimiter="\t"):
                if row.get("App Apple Identifier") == APP:
                    days[row["Date"]].append(row)
        for day, rows in days.items():
            if since.isoformat() <= day <= until.isoformat() and processed >= found.get(day, ("", []))[0]:
                found[day] = (processed, rows)
    return {day: [r for r in rows if r["Download Type"] == FIRST] for day, (_, rows) in found.items()}


def downloads(since: dt.date, until: dt.date) -> list[dict[str, Any]]:
    """One row per day and metric: downloads, search, browse, web, apps, other, then
    detail=1 and app:<bundle id> for every day Apple published the detailed report."""
    ids = reports()
    out: list[dict[str, Any]] = []
    for day, rows in sorted(latest(ids[STANDARD], since, until).items()):
        counts = dict.fromkeys(["downloads", *SOURCES.values(), "other"], 0)
        for row in rows:
            value = int(row["Counts"] or 0)
            counts["downloads"] += value
            counts[SOURCES.get(row["Source Type"], "other")] += value
        out.extend({"date": day, "metric": metric, "value": value} for metric, value in counts.items())
    for day, rows in sorted(latest(ids[DETAILED], since, until).items()):
        apps: dict[str, int] = defaultdict(int)
        for row in rows:
            if row["Source Type"] == "App referrer" and row.get("Source Info"):
                apps[row["Source Info"]] += int(row["Counts"] or 0)
        out.append({"date": day, "metric": "detail", "value": 1})
        out.extend({"date": day, "metric": f"app:{bundle}", "value": value} for bundle, value in sorted(apps.items()))
    return out


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="ad-ops appstore",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command", required=True)
    report = sub.add_parser("downloads", help="first-time downloads per day by source")
    report.add_argument("--since", type=dt.date.fromisoformat, required=True, help="YYYY-MM-DD, UTC")
    report.add_argument("--until", type=dt.date.fromisoformat, help="YYYY-MM-DD, inclusive, defaults to yesterday")
    report.add_argument("--app", help="numeric App Store id, defaults to APPLE_APP_ID")
    report.add_argument("--json", action="store_true", help="raw JSON output, for agents")
    args = parser.parse_args()
    global APP
    APP = args.app or env("APPLE_APP_ID")
    if not APP:
        print("appstore: set APPLE_APP_ID or pass --app with the numeric App Store id", file=sys.stderr)
        return 1
    until = args.until or dt.datetime.now(dt.timezone.utc).date() - dt.timedelta(days=1)
    try:
        rows = downloads(args.since, until)
    except AppStoreError as err:
        print(f"appstore: {err}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(rows, indent=2))
    else:
        for row in rows:
            print(f"{row['date']}  {row['metric']:<28} {row['value']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
