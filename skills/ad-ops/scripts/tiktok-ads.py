#!/usr/bin/env python3
"""Read TikTok ad campaigns from the shell or from an agent.

Read-only: account, promoted apps, identities, campaigns, ad groups, ads and reports
over the TikTok Marketing API. Run ``tiktok-ads.py --help`` for the commands.

The token comes from TIKTOK_ADS_ACCESS_TOKEN in the environment, falling back to
``.env.dev`` and then ``.env`` in the current directory. The ad account is discovered from the token
unless ``--account`` names one. Report dates are inclusive and in the ad account's
time zone. Installs are reported two ways: ``installs`` from TikTok's own app events
kit and ``skan_installs`` from Apple's SKAdNetwork postbacks, which arrive days late.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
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
HOST = "https://business-api.tiktok.com/open_api/v1.3"
TIMEOUT = 60
RETRIES = 3
TRANSIENT = {40100, 40200, 40201, 50000, 50002, 51000, 51004, 51021, 51022}
SPAN = 30
METRICS = [
    "spend", "impressions", "reach", "frequency", "clicks", "ctr", "cpc", "cpm",
    "app_install", "skan_app_install",
]
LEVELS = {
    "account": ("AUCTION_ADVERTISER", None),
    "campaign": ("AUCTION_CAMPAIGN", "campaign"),
    "adgroup": ("AUCTION_ADGROUP", "adgroup"),
    "ad": ("AUCTION_AD", "ad"),
}
COLUMNS = {
    "account": ["id", "name", "status", "currency", "timezone", "balance"],
    "apps": ["app_id", "name", "store_id", "platform", "skan", "dedicated", "partner"],
    "identities": ["id", "type", "name", "status"],
    "campaigns": ["id", "name", "status", "objective", "type", "budget_mode", "budget", "created"],
    "adgroups": ["id", "name", "campaign_id", "status", "goal", "budget_mode", "budget",
                 "start", "end"],
    "ads": ["id", "name", "adgroup_id", "status", "created"],
}
_dotenv: dict[str, str] | None = None


class TikTokError(Exception):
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


def token() -> str:
    found = env("TIKTOK_ADS_ACCESS_TOKEN")
    if not found:
        raise TikTokError("TIKTOK_ADS_ACCESS_TOKEN is not set")
    return found


def get(path: str, params: dict[str, Any]) -> dict[str, Any]:
    """GET one API path and return its ``data``, retrying transient failures."""
    query = urllib.parse.urlencode({
        key: json.dumps(value) if isinstance(value, (list, dict)) else value
        for key, value in params.items()
    })
    request = urllib.request.Request(f"{HOST}/{path}/?{query}", headers={"Access-Token": token()})
    for attempt in range(RETRIES + 1):
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
                body = json.load(response)
        except urllib.error.HTTPError as err:
            if err.code not in {429, 500, 502, 503, 504} or attempt == RETRIES:
                raise TikTokError(f"{path}: http {err.code}") from None
            time.sleep(2**attempt * 5)
            continue
        except urllib.error.URLError as err:
            if attempt == RETRIES:
                raise TikTokError(f"{path}: network error: {err.reason}") from None
            time.sleep(2**attempt * 5)
            continue
        code = body.get("code")
        if code == 0:
            return body.get("data") or {}
        if code not in TRANSIENT or attempt == RETRIES:
            raise TikTokError(f"{path}: {code} {body.get('message', 'request failed')}")
        time.sleep(2**attempt * 5)
    raise TikTokError("unreachable")


def pages(path: str, params: dict[str, Any], key: str = "list") -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    page = 1
    while True:
        data = get(path, {**params, "page": page, "page_size": 100})
        rows.extend(data.get(key) or [])
        if page >= (data.get("page_info") or {}).get("total_page", 0):
            return rows
        page += 1


def advertiser(chosen: str) -> str:
    if chosen:
        return chosen
    found = get("oauth2/advertiser/get", {
        "app_id": env("TIKTOK_ADS_APP_ID"), "secret": env("TIKTOK_ADS_APP_SECRET"),
    }).get("list") or []
    if len(found) != 1:
        raise TikTokError(f"token sees {len(found)} ad accounts; pass --account")
    return str(found[0]["advertiser_id"])


def info(adv: str) -> dict[str, Any]:
    found = get("advertiser/info", {
        "advertiser_ids": [adv],
        "fields": ["advertiser_id", "name", "status", "currency", "timezone", "balance"],
    }).get("list") or []
    if not found:
        raise TikTokError(f"no ad account {adv}")
    return found[0]


def money(value: Any) -> str:
    return "" if value in (None, "") else f"{Decimal(str(value)):.2f}"


def day(stamp: Any) -> str:
    return str(stamp)[:10] if stamp else ""


def merged(path: str, smart: str, adv: str, key: str) -> list[dict[str, Any]]:
    """Legacy and Upgraded Smart+ objects come from separate endpoints; list each id once."""
    def ident(row: dict[str, Any]) -> str:
        return str(row.get(key) or row.get(f"smart_plus_{key}") or "")

    rows = {ident(row): row for row in pages(path, {"advertiser_id": adv})}
    for row in pages(smart, {"advertiser_id": adv}):
        rows.setdefault(ident(row), {**row, "smart_plus": True})
    return list(rows.values())


def list_account(adv: str) -> list[dict[str, Any]]:
    row = info(adv)
    return [{
        "id": str(row.get("advertiser_id", adv)),
        "name": row.get("name", ""),
        "status": row.get("status", ""),
        "currency": row.get("currency", ""),
        "timezone": row.get("timezone", ""),
        "balance": money(row.get("balance")),
    }]


def list_apps(adv: str) -> list[dict[str, Any]]:
    return [{
        "app_id": row.get("app_id", ""),
        "name": row.get("app_name", ""),
        "store_id": row.get("app_platform_id", ""),
        "platform": row.get("platform", ""),
        "skan": row.get("skan_allowed", ""),
        "dedicated": row.get("advanced_dedicated_campaign_allowed", ""),
        "partner": (row.get("partner") or {}).get("partner_name", ""),
        "tiktok_app_ids": [app.get("tiktok_app_id") for app in row.get("tiktok_apps") or []],
    } for row in get("app/list", {"advertiser_id": adv}).get("apps") or []]


def list_identities(adv: str) -> list[dict[str, Any]]:
    return [{
        "id": row.get("identity_id", ""),
        "type": row.get("identity_type", ""),
        "name": row.get("display_name", ""),
        "status": row.get("available_status", ""),
    } for row in get("identity/get", {"advertiser_id": adv}).get("identity_list") or []]


def list_campaigns(adv: str) -> list[dict[str, Any]]:
    return [{
        "id": str(row.get("campaign_id", "")),
        "name": row.get("campaign_name", ""),
        "status": row.get("operation_status") or row.get("secondary_status", ""),
        "objective": row.get("objective_type", ""),
        "type": "smart+" if row.get("smart_plus") else row.get("campaign_type", ""),
        "budget_mode": row.get("budget_mode", ""),
        "budget": money(row.get("budget")),
        "created": day(row.get("create_time")),
    } for row in merged("campaign/get", "smart_plus/campaign/get", adv, "campaign_id")]


def list_adgroups(adv: str) -> list[dict[str, Any]]:
    return [{
        "id": str(row.get("adgroup_id", "")),
        "name": row.get("adgroup_name", ""),
        "campaign_id": str(row.get("campaign_id", "")),
        "status": row.get("operation_status") or row.get("secondary_status", ""),
        "goal": row.get("optimization_goal", ""),
        "budget_mode": row.get("budget_mode", ""),
        "budget": money(row.get("budget")),
        "start": day(row.get("schedule_start_time")),
        "end": day(row.get("schedule_end_time")),
    } for row in merged("adgroup/get", "smart_plus/adgroup/get", adv, "adgroup_id")]


def list_ads(adv: str) -> list[dict[str, Any]]:
    return [{
        "id": str(row.get("ad_id") or row.get("smart_plus_ad_id", "")),
        "name": row.get("ad_name", ""),
        "adgroup_id": str(row.get("adgroup_id", "")),
        "status": row.get("operation_status") or row.get("secondary_status", ""),
        "created": day(row.get("create_time")),
    } for row in merged("ad/get", "smart_plus/ad/get", adv, "ad_id")]


def window(args: argparse.Namespace, adv: str) -> tuple[dt.date, dt.date]:
    """Inclusive account-local dates; ``--days N`` is today plus the N-1 days before."""
    if args.until and not args.since:
        raise TikTokError("--until needs --since")
    if args.since:
        try:
            since = dt.date.fromisoformat(args.since)
            until = dt.date.fromisoformat(args.until) if args.until else since
        except ValueError:
            raise TikTokError("dates must be YYYY-MM-DD") from None
        if until < since:
            raise TikTokError("--until is before --since")
        return since, until
    if args.days < 1:
        raise TikTokError("--days must be at least 1")
    today = dt.datetime.now(ZoneInfo(info(adv).get("timezone") or "UTC")).date()
    return today - dt.timedelta(days=args.days - 1), today


def report(args: argparse.Namespace, adv: str) -> list[dict[str, Any]]:
    """Spend, delivery and installs. Daily rows are fetched in 30-day spans, TikTok's limit."""
    since, until = window(args, adv)
    level, prefix = LEVELS[args.level]
    dimensions = (["stat_time_day"] if args.daily else []) + ([f"{prefix}_id"] if prefix else [])
    metrics = METRICS + ([f"{prefix}_name"] if prefix else [])
    out: list[dict[str, Any]] = []
    start = since
    while start <= until:
        stop = min(until, start + dt.timedelta(days=SPAN - 1)) if args.daily else until
        params: dict[str, Any] = {
            "advertiser_id": adv, "report_type": "BASIC", "data_level": level,
            "dimensions": dimensions or ["advertiser_id"], "metrics": metrics,
            "start_date": str(start), "end_date": str(stop),
        }
        for row in pages("report/integrated/get", params):
            keys, values = row.get("dimensions") or {}, row.get("metrics") or {}
            spend = Decimal(str(values.get("spend") or 0))
            installs = int(Decimal(str(values.get("app_install") or 0)))
            skan = int(Decimal(str(values.get("skan_app_install") or 0)))
            item: dict[str, Any] = {
                "date": day(keys.get("stat_time_day")) if args.daily else f"{since}..{until}",
            }
            if prefix:
                item["id"] = str(keys.get(f"{prefix}_id", ""))
                item["name"] = values.get(f"{prefix}_name", "")
            item.update({
                "spend": f"{spend:.2f}",
                "impressions": int(values.get("impressions") or 0),
                "reach": int(values.get("reach") or 0),
                "frequency": f"{Decimal(str(values.get('frequency') or 0)):.2f}",
                "clicks": int(values.get("clicks") or 0),
                "ctr": f"{Decimal(str(values.get('ctr') or 0)):.2f}",
                "cpc": f"{Decimal(str(values.get('cpc') or 0)):.2f}",
                "cpm": f"{Decimal(str(values.get('cpm') or 0)):.2f}",
                "installs": installs,
                "cost_per_install": f"{spend / installs:.2f}" if installs else "",
                "skan_installs": skan,
                "cost_per_skan_install": f"{spend / skan:.2f}" if skan else "",
            })
            out.append(item)
        start = stop + dt.timedelta(days=1)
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
        prog="tiktok-ads.py",
        description="Read TikTok ad campaigns. Nothing here changes an ad.",
        epilog="examples:\n  tiktok-ads.py apps\n  tiktok-ads.py report --level ad --days 7"
               "\n  tiktok-ads.py report --since 2026-11-20 --daily --json",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--account", default="", help="advertiser id")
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
        adv = advertiser(args.account)
        listers = {"account": list_account, "apps": list_apps, "identities": list_identities,
                   "campaigns": list_campaigns, "adgroups": list_adgroups, "ads": list_ads}
        rows = report(args, adv) if args.command == "report" else listers[args.command](adv)
    except TikTokError as err:
        print(f"tiktok-ads: {err}", file=sys.stderr)
        return 1
    print(json.dumps(rows, indent=2) if args.json else table(rows, COLUMNS.get(args.command)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
