#!/usr/bin/env python3
"""Read X ad campaigns from the shell or from an agent.

Read-only: account, billing, campaigns, ad groups (X calls them line items), ads (promoted
posts) and reports over the X Ads API. Run ``x-ads.py --help`` for the commands.

Requests are signed with OAuth 1.0a from X_ADS_CONSUMER_KEY, X_ADS_CONSUMER_SECRET,
X_ADS_ACCESS_TOKEN and X_ADS_ACCESS_TOKEN_SECRET in the environment, falling back to
``.env.dev`` and then ``.env`` in the current directory. The ad account is discovered from the token unless
``--account`` names one. Report dates are inclusive and in the ad account's time zone, and
every number adds up both placements (X itself and the X Audience Platform). ``link_clicks``
are clicks to a website or app store, and ``ctr``, ``cpc`` and ``cpm`` are computed from them.
``installs`` are X's own post-engagement plus post-view install attributions.
"""

from __future__ import annotations

import argparse
import base64
import datetime as dt
import hashlib
import hmac
import json
import os
import secrets
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from decimal import Decimal
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

ROOT = Path.cwd()
HOST = "https://ads-api.x.com/12"
TIMEOUT = 60
RETRIES = 3
SPAN = 7
BATCH = 20
PLACEMENTS = ("ALL_ON_TWITTER", "PUBLISHER_NETWORK")
GROUPS = "ENGAGEMENT,BILLING,MOBILE_CONVERSION"
MICRO = Decimal(1_000_000)
LEVELS = {
    "account": "ACCOUNT",
    "campaign": "CAMPAIGN",
    "adgroup": "LINE_ITEM",
    "ad": "PROMOTED_TWEET",
}
COLUMNS = {
    "account": ["id", "name", "status", "timezone", "created"],
    "billing": ["id", "type", "description", "status", "able_to_fund", "currency", "funded", "limit"],
    "campaigns": ["id", "name", "status", "daily_budget", "total_budget", "start", "end", "created"],
    "adgroups": ["id", "name", "campaign_id", "status", "objective", "goal", "bid_strategy", "bid",
                 "placements", "start", "end"],
    "ads": ["id", "post_id", "adgroup_id", "status", "approval", "created"],
}
_dotenv: dict[str, str] | None = None


class XError(Exception):
    pass


def env(name: str, default: str = "") -> str:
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
    return _dotenv.get(name) or default


def keys() -> tuple[str, str, str, str]:
    names = ("X_ADS_CONSUMER_KEY", "X_ADS_CONSUMER_SECRET", "X_ADS_ACCESS_TOKEN", "X_ADS_ACCESS_TOKEN_SECRET")
    found = [env(name) for name in names]
    if missing := [name for name, value in zip(names, found) if not value]:
        raise XError(f"{', '.join(missing)} not set")
    return found[0], found[1], found[2], found[3]


def escape(value: str) -> str:
    return urllib.parse.quote(value, safe="~")


def signed(url: str, params: dict[str, str]) -> str:
    """The OAuth 1.0a header for a GET of ``url`` with ``params`` as its query."""
    consumer, consumer_secret, token, token_secret = keys()
    oauth = {
        "oauth_consumer_key": consumer,
        "oauth_nonce": secrets.token_hex(16),
        "oauth_signature_method": "HMAC-SHA1",
        "oauth_timestamp": str(int(time.time())),
        "oauth_token": token,
        "oauth_version": "1.0",
    }
    pairs = sorted((escape(k), escape(v)) for k, v in {**params, **oauth}.items())
    base = "&".join(["GET", escape(url), escape("&".join(f"{k}={v}" for k, v in pairs))])
    key = f"{escape(consumer_secret)}&{escape(token_secret)}".encode()
    oauth["oauth_signature"] = base64.b64encode(hmac.new(key, base.encode(), hashlib.sha1).digest()).decode()
    return "OAuth " + ", ".join(f'{escape(k)}="{escape(v)}"' for k, v in oauth.items())


def problem(err: urllib.error.HTTPError) -> str:
    try:
        errors = json.loads(err.read().decode()).get("errors") or []
    except (ValueError, OSError):
        errors = []
    return "; ".join(f"{e.get('code', '')} {e.get('message', '')}".strip() for e in errors) or f"http {err.code}"


def get(path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
    """GET one API path and return the whole body, retrying rate limits and server errors."""
    url = f"{HOST}/{path}"
    query = {k: str(v) for k, v in (params or {}).items()}
    for attempt in range(RETRIES + 1):
        request = urllib.request.Request(
            f"{url}?{urllib.parse.urlencode(query)}" if query else url,
            headers={"Authorization": signed(url, query)},
        )
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
                return json.load(response)
        except urllib.error.HTTPError as err:
            if err.code not in {429, 500, 502, 503, 504} or attempt == RETRIES:
                raise XError(f"{path}: {problem(err)}") from None
        except urllib.error.URLError as err:
            if attempt == RETRIES:
                raise XError(f"{path}: network error: {err.reason}") from None
        time.sleep(2**attempt * 5)
    raise XError("unreachable")


def pages(path: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    params: dict[str, Any] = {"count": 1000, "with_deleted": "true"}
    while True:
        body = get(path, params)
        rows.extend(body.get("data") or [])
        if not body.get("next_cursor"):
            return rows
        params["cursor"] = body["next_cursor"]


def account(chosen: str) -> dict[str, Any]:
    if chosen:
        return get(f"accounts/{chosen}").get("data") or {}
    found = [row for row in pages("accounts") if not row.get("deleted")]
    if len(found) != 1:
        raise XError(f"token sees {len(found)} ad accounts; pass --account")
    return found[0]


def money(micros: Any) -> str:
    return "" if micros in (None, "") else f"{Decimal(str(micros)) / MICRO:.2f}"


def day(stamp: Any) -> str:
    return str(stamp)[:10] if stamp else ""


def status(row: dict[str, Any]) -> str:
    return "DELETED" if row.get("deleted") else row.get("entity_status", "")


def list_account(acct: dict[str, Any]) -> list[dict[str, Any]]:
    return [{
        "id": acct.get("id", ""),
        "name": acct.get("name", ""),
        "status": acct.get("approval_status", ""),
        "timezone": acct.get("timezone", ""),
        "created": day(acct.get("created_at")),
    }]


def list_billing(acct: dict[str, Any]) -> list[dict[str, Any]]:
    return [{
        "id": row.get("id", ""),
        "type": row.get("type", ""),
        "description": row.get("description", ""),
        "status": status(row),
        "able_to_fund": row.get("able_to_fund", ""),
        "currency": row.get("currency", ""),
        "funded": money(row.get("funded_amount_local_micro")),
        "limit": money(row.get("credit_limit_local_micro")),
    } for row in pages(f"accounts/{acct['id']}/funding_instruments")]


def list_campaigns(acct: dict[str, Any]) -> list[dict[str, Any]]:
    return [{
        "id": row.get("id", ""),
        "name": row.get("name", ""),
        "status": status(row),
        "daily_budget": money(row.get("daily_budget_amount_local_micro")),
        "total_budget": money(row.get("total_budget_amount_local_micro")),
        "start": day(row.get("start_time")),
        "end": day(row.get("end_time")),
        "created": day(row.get("created_at")),
        "funding_id": row.get("funding_instrument_id", ""),
    } for row in pages(f"accounts/{acct['id']}/campaigns")]


def list_adgroups(acct: dict[str, Any]) -> list[dict[str, Any]]:
    return [{
        "id": row.get("id", ""),
        "name": row.get("name", ""),
        "campaign_id": row.get("campaign_id", ""),
        "status": status(row),
        "objective": row.get("objective", ""),
        "goal": row.get("goal", ""),
        "bid_strategy": row.get("bid_strategy", ""),
        "bid": money(row.get("bid_amount_local_micro")),
        "placements": ",".join(row.get("placements") or []),
        "start": day(row.get("start_time")),
        "end": day(row.get("end_time")),
    } for row in pages(f"accounts/{acct['id']}/line_items")]


def list_ads(acct: dict[str, Any]) -> list[dict[str, Any]]:
    return [{
        "id": row.get("id", ""),
        "post_id": row.get("tweet_id", ""),
        "adgroup_id": row.get("line_item_id", ""),
        "status": status(row),
        "approval": row.get("approval_status", ""),
        "created": day(row.get("created_at")),
    } for row in pages(f"accounts/{acct['id']}/promoted_tweets")]


def window(args: argparse.Namespace, zone: ZoneInfo) -> tuple[dt.date, dt.date]:
    """Inclusive account-local dates; ``--days N`` is today plus the N-1 days before."""
    if args.until and not args.since:
        raise XError("--until needs --since")
    if args.since:
        try:
            since = dt.date.fromisoformat(args.since)
            until = dt.date.fromisoformat(args.until) if args.until else since
        except ValueError:
            raise XError("dates must be YYYY-MM-DD") from None
        if until < since:
            raise XError("--until is before --since")
        return since, until
    if args.days < 1:
        raise XError("--days must be at least 1")
    today = dt.datetime.now(zone).date()
    return today - dt.timedelta(days=args.days - 1), today


def series(value: Any) -> list[int]:
    """One metric's daily values; install metrics come split by attribution type."""
    if isinstance(value, dict):
        parts = [series(value.get(key)) for key in ("post_engagement", "post_view")]
        return [sum(day) for day in zip(*[part for part in parts if part])] if any(parts) else []
    return [int(v or 0) for v in value or []]


def entities(acct: dict[str, Any], level: str) -> dict[str, str]:
    """Every id at a report level with the name a row shows for it."""
    if level == "account":
        return {acct["id"]: acct.get("name", "")}
    if level == "campaign":
        return {row["id"]: row["name"] for row in list_campaigns(acct)}
    if level == "adgroup":
        return {row["id"]: row["name"] for row in list_adgroups(acct)}
    return {row["id"]: f"post {row['post_id']}" for row in list_ads(acct)}


def report(args: argparse.Namespace, acct: dict[str, Any]) -> list[dict[str, Any]]:
    """Spend, delivery and installs. X serves daily stats 7 days and 20 ids per request,
    one placement at a time, so spans, batches and placements are summed here."""
    zone = ZoneInfo(acct.get("timezone") or "UTC")
    since, until = window(args, zone)
    names = entities(acct, args.level)
    ids = list(names)
    totals: dict[tuple[str, str], dict[str, int]] = {}
    def midnight(when: dt.date) -> dt.datetime:
        return dt.datetime.combine(when, dt.time(), zone)

    start = since
    while start <= until and ids:
        stop = min(until, start + dt.timedelta(days=SPAN - 1))
        while midnight(stop + dt.timedelta(days=1)).timestamp() - midnight(start).timestamp() > SPAN * 86400:
            stop -= dt.timedelta(days=1)
        for offset in range(0, len(ids), BATCH):
            for placement in PLACEMENTS:
                body = get(f"stats/accounts/{acct['id']}", {
                    "entity": LEVELS[args.level],
                    "entity_ids": ",".join(ids[offset:offset + BATCH]),
                    "start_time": midnight(start).isoformat(),
                    "end_time": midnight(stop + dt.timedelta(days=1)).isoformat(),
                    "granularity": "DAY",
                    "metric_groups": GROUPS,
                    "placement": placement,
                })
                for entity in body.get("data") or []:
                    for segment in entity.get("id_data") or []:
                        metrics = segment.get("metrics") or {}
                        for n in range((stop - start).days + 1):
                            when = str(start + dt.timedelta(days=n)) if args.daily else f"{since}..{until}"
                            bucket = totals.setdefault((when, entity["id"]), {})
                            for key in ("billed_charge_local_micro", "impressions", "engagements",
                                        "clicks", "url_clicks", "app_clicks", "mobile_conversion_installs"):
                                values = series(metrics.get(key))
                                bucket[key] = bucket.get(key, 0) + (values[n] if n < len(values) else 0)
        start = stop + dt.timedelta(days=1)
    out: list[dict[str, Any]] = []
    for (when, ident), m in sorted(totals.items()):
        spend = Decimal(m["billed_charge_local_micro"]) / MICRO
        impressions, links, installs = m["impressions"], m["url_clicks"] + m["app_clicks"], m["mobile_conversion_installs"]
        if args.level != "account" and not (spend or impressions):
            continue
        item: dict[str, Any] = {"date": when}
        if args.level != "account":
            item["id"] = ident
            item["name"] = names.get(ident, "")
        item.update({
            "spend": f"{spend:.2f}",
            "impressions": impressions,
            "engagements": m["engagements"],
            "clicks": m["clicks"],
            "link_clicks": links,
            "ctr": f"{Decimal(100 * links) / impressions:.2f}" if impressions else "0.00",
            "cpc": f"{spend / links:.2f}" if links else "",
            "cpm": f"{spend * 1000 / impressions:.2f}" if impressions else "",
            "installs": installs,
            "cost_per_install": f"{spend / installs:.2f}" if installs else "",
        })
        out.append(item)
    return sorted(out, key=lambda row: (row["date"], row.get("name", "")))


def table(rows: list[dict[str, Any]], order: list[str] | None = None) -> str:
    if not rows:
        return "(no rows)"
    columns = order or list(rows[0])
    cells = [[str(row.get(col, "")) for col in columns] for row in rows]
    widths = [max(len(col), *(len(line[i]) for line in cells)) for i, col in enumerate(columns)]
    lines = ["  ".join(col.ljust(widths[i]) for i, col in enumerate(columns))]
    lines += ["  ".join(cell.ljust(widths[i]) for i, cell in enumerate(line)) for line in cells]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="x-ads.py",
        description="Read X ad campaigns. Nothing here changes an ad.",
        epilog="examples:\n  x-ads.py billing\n  x-ads.py report --level ad --days 7"
               "\n  x-ads.py report --since 2026-11-20 --daily --json",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--account", default="", help="ad account id")
    parser.add_argument("--json", action="store_true", help="raw JSON output, for agents")
    sub = parser.add_subparsers(dest="command", required=True)
    leaves = [sub.add_parser(name, help=f"list {name}") for name in COLUMNS]
    reports = sub.add_parser("report", help="spend, delivery and installs")
    for leaf in [*leaves, reports]:
        leaf.add_argument("--json", action="store_true", default=argparse.SUPPRESS,
                          help="raw JSON output, for agents")
    reports.add_argument("--level", default="campaign", choices=list(LEVELS))
    reports.add_argument("--days", type=int, default=7, help="today plus the N-1 days before")
    reports.add_argument("--since", help="YYYY-MM-DD, account time zone, inclusive")
    reports.add_argument("--until", help="YYYY-MM-DD, inclusive, defaults to --since")
    reports.add_argument("--daily", action="store_true", help="one row per day")
    args = parser.parse_args()

    try:
        acct = account(args.account)
        listers = {"account": list_account, "billing": list_billing, "campaigns": list_campaigns,
                   "adgroups": list_adgroups, "ads": list_ads}
        rows = report(args, acct) if args.command == "report" else listers[args.command](acct)
    except XError as err:
        print(f"x-ads: {err}", file=sys.stderr)
        return 1
    print(json.dumps(rows, indent=2) if args.json else table(rows, COLUMNS.get(args.command)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
