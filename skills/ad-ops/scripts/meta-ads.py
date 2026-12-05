#!/usr/bin/env python3
"""Read Meta (Facebook, Instagram and Threads) ad campaigns from the shell or from an agent.

Read-only: account, campaigns, ad sets, ads and insights over the Marketing API.
Run ``meta-ads.py --help`` for the commands.

The token comes from FACEBOOK_MARKETING_API_TOKEN in the environment, falling back
to ``.env`` and then ``.env.dev`` in the current directory. The ad account is discovered from the
token unless ``--account`` names one. Optional: META_ADS_API_VERSION (default v24.0).
Insight dates are inclusive and in the ad account's time zone, and conversions use a
1-day click attribution window so view-through conversions never count.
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

ROOT = Path.cwd()
HOST = "https://graph.facebook.com"
VERSION = "v24.0"
TIMEOUT = 60
RETRIES = 3
TRANSIENT = {1, 2, 4, 17, 32, 613, 80000, 80003, 80004}
CONVERSIONS = {
    "landing_page_views": ("landing_page_view", "omni_landing_page_view"),
    "view_content": ("offsite_conversion.fb_pixel_view_content", "omni_view_content"),
    "registrations": (
        "offsite_conversion.fb_pixel_complete_registration",
        "omni_complete_registration",
    ),
    "installs": ("mobile_app_install", "omni_app_install"),
}
INSIGHTS = (
    "date_start,date_stop,campaign_id,campaign_name,adset_id,adset_name,ad_id,ad_name,"
    "spend,impressions,reach,frequency,clicks,inline_link_clicks,ctr,cpc,cpm,actions"
)
COLUMNS = {
    "account": ["id", "name", "status", "currency", "timezone", "spent"],
    "campaigns": ["id", "name", "status", "effective", "objective", "daily", "lifetime",
                  "start", "stop"],
    "adsets": ["id", "name", "campaign_id", "status", "effective", "goal", "daily",
               "lifetime", "start", "end"],
    "ads": ["id", "name", "adset_id", "status", "effective", "creative_id", "start", "end"],
}
BREAKDOWNS = {"platform": "publisher_platform", "placement": "publisher_platform,platform_position"}
_dotenv: dict[str, str] | None = None


class MetaError(Exception):
    pass


def env(name: str, default: str = "") -> str:
    """Read a variable from the environment, then from .env, then from .env.dev."""
    global _dotenv
    if value := os.environ.get(name):
        return value
    if _dotenv is None:
        _dotenv = {}
        for path in (ROOT / ".env.dev", ROOT / ".env"):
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
    found = env("FACEBOOK_MARKETING_API_TOKEN")
    if not found:
        raise MetaError("FACEBOOK_MARKETING_API_TOKEN is not set")
    return found


def get(path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
    """GET one Graph API path, retrying transient failures. GETs are safe to repeat."""
    query = {**(params or {}), "access_token": token()}
    url = f"{HOST}/{env('META_ADS_API_VERSION', VERSION)}/{path}?{urllib.parse.urlencode(query)}"
    for attempt in range(RETRIES + 1):
        try:
            with urllib.request.urlopen(url, timeout=TIMEOUT) as response:
                return json.load(response)
        except urllib.error.HTTPError as err:
            body = err.read().decode(errors="replace")
            try:
                error = json.loads(body).get("error", {})
            except ValueError:
                error = {"message": body[:300]}
            transient = (
                err.code in {429, 500, 502, 503, 504}
                or error.get("is_transient")
                or error.get("code") in TRANSIENT
            )
            if not transient or attempt == RETRIES:
                raise MetaError(
                    f"{err.code} {error.get('type', '')} {error.get('code', '')}: "
                    f"{error.get('message', 'request failed')}"
                ) from None
            wait = err.headers.get("Retry-After")
            time.sleep(float(wait) if wait and wait.isdigit() else 2**attempt * 5)
        except urllib.error.URLError as err:
            if attempt == RETRIES:
                raise MetaError(f"network error: {err.reason}") from None
            time.sleep(2**attempt * 5)
    raise MetaError("unreachable")


def pages(path: str, params: dict[str, Any]) -> list[dict[str, Any]]:
    """Follow cursor paging. The ``next`` URL carries the token, so it is never printed."""
    rows: list[dict[str, Any]] = []
    params = {**params, "limit": 500}
    while True:
        page = get(path, params)
        rows.extend(page.get("data", []))
        after = page.get("paging", {}).get("cursors", {}).get("after")
        if not after or not page.get("paging", {}).get("next"):
            return rows
        params = {**params, "after": after}


def account(chosen: str) -> str:
    if chosen:
        return chosen if chosen.startswith("act_") else f"act_{chosen}"
    found = pages("me/adaccounts", {"fields": "id"})
    if len(found) != 1:
        raise MetaError(f"token sees {len(found)} ad accounts; pass --account")
    return found[0]["id"]


def dollars(minor: Any) -> str:
    if minor in (None, ""):
        return ""
    return f"{Decimal(str(minor)) / 100:.2f}"


def budget(minor: Any) -> str:
    """Meta reports an unused budget as "0", so zero here means none set, not $0.00."""
    return "" if minor in (None, "", "0") else dollars(minor)


def day(stamp: Any) -> str:
    return str(stamp)[:10] if stamp else ""


def list_account(act: str) -> list[dict[str, Any]]:
    row = get(act, {"fields": "id,name,account_status,currency,timezone_name,amount_spent"})
    return [{
        "id": row["id"],
        "name": row.get("name", ""),
        "status": row.get("account_status"),
        "currency": row.get("currency", ""),
        "timezone": row.get("timezone_name", ""),
        "spent": dollars(row.get("amount_spent")),
    }]


def list_campaigns(act: str) -> list[dict[str, Any]]:
    fields = ("id,name,status,effective_status,objective,daily_budget,lifetime_budget,"
              "start_time,stop_time")
    return [{
        "id": row["id"],
        "name": row.get("name", ""),
        "status": row.get("status", ""),
        "effective": row.get("effective_status", ""),
        "objective": row.get("objective", ""),
        "daily": budget(row.get("daily_budget")),
        "lifetime": budget(row.get("lifetime_budget")),
        "start": day(row.get("start_time")),
        "stop": day(row.get("stop_time")),
    } for row in pages(f"{act}/campaigns", {"fields": fields})]


def list_adsets(act: str) -> list[dict[str, Any]]:
    fields = ("id,name,campaign_id,status,effective_status,optimization_goal,daily_budget,"
              "lifetime_budget,start_time,end_time")
    return [{
        "id": row["id"],
        "name": row.get("name", ""),
        "campaign_id": row.get("campaign_id", ""),
        "status": row.get("status", ""),
        "effective": row.get("effective_status", ""),
        "goal": row.get("optimization_goal", ""),
        "daily": budget(row.get("daily_budget")),
        "lifetime": budget(row.get("lifetime_budget")),
        "start": day(row.get("start_time")),
        "end": day(row.get("end_time")),
    } for row in pages(f"{act}/adsets", {"fields": fields})]


def ad_link(creative: dict[str, Any]) -> str:
    """The destination an ad sends people to, wherever this creative type keeps it."""
    story = creative.get("object_story_spec") or {}
    video_cta = (story.get("video_data") or {}).get("call_to_action") or {}
    return (
        creative.get("link_url")
        or (story.get("link_data") or {}).get("link")
        or (video_cta.get("value") or {}).get("link")
        or ""
    )


def list_ads(act: str) -> list[dict[str, Any]]:
    fields = ("id,name,adset_id,status,effective_status,ad_schedule_start_time,ad_schedule_end_time,"
              "campaign{id,name,objective,start_time,stop_time},"
              "creative{id,url_tags,link_url,object_story_spec{link_data{link},video_data{call_to_action}}}")
    return [{
        "id": row["id"],
        "name": row.get("name", ""),
        "adset_id": row.get("adset_id", ""),
        "campaign_id": (row.get("campaign") or {}).get("id", ""),
        "campaign": (row.get("campaign") or {}).get("name", ""),
        "objective": (row.get("campaign") or {}).get("objective", ""),
        "campaign_start": (row.get("campaign") or {}).get("start_time", ""),
        "campaign_stop": (row.get("campaign") or {}).get("stop_time", ""),
        "status": row.get("status", ""),
        "effective": row.get("effective_status", ""),
        "creative_id": (row.get("creative") or {}).get("id", ""),
        "url_tags": (row.get("creative") or {}).get("url_tags", ""),
        "link": ad_link(row.get("creative") or {}),
        "start": day(row.get("ad_schedule_start_time")),
        "end": day(row.get("ad_schedule_end_time")),
    } for row in pages(f"{act}/ads", {"fields": fields})]


def window(args: argparse.Namespace, act: str) -> tuple[str, str]:
    """Inclusive account-local dates; ``--days N`` is today plus the N-1 days before."""
    if args.until and not args.since:
        raise MetaError("--until needs --since")
    if args.since:
        try:
            since = dt.date.fromisoformat(args.since)
            until = dt.date.fromisoformat(args.until) if args.until else since
        except ValueError:
            raise MetaError("dates must be YYYY-MM-DD") from None
        if until < since:
            raise MetaError("--until is before --since")
        return str(since), str(until)
    if args.days < 1:
        raise MetaError("--days must be at least 1")
    zone = get(act, {"fields": "timezone_offset_hours_utc"}).get("timezone_offset_hours_utc", 0)
    today = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=float(zone))).date()
    return str(today - dt.timedelta(days=args.days - 1)), str(today)


def count(actions: list[dict[str, Any]], names: tuple[str, ...]) -> Decimal:
    """First alias that reports wins, so omni_ totals never double-count the pixel ones."""
    found = {row.get("action_type"): row.get("value") for row in actions or []}
    for name in names:
        if found.get(name) is not None:
            return Decimal(str(found[name]))
    return Decimal(0)


def insights(args: argparse.Namespace, act: str) -> list[dict[str, Any]]:
    since, until = window(args, act)
    params: dict[str, Any] = {
        "level": args.level,
        "fields": INSIGHTS,
        "time_range": json.dumps({"since": since, "until": until}),
    }
    if getattr(args, "ad_setting", False):
        params["use_unified_attribution_setting"] = "true"
    else:
        params["action_attribution_windows"] = json.dumps(["1d_click"])
        params["action_report_time"] = "mixed"
    if args.daily:
        params["time_increment"] = 1
    if args.by:
        params["breakdowns"] = BREAKDOWNS[args.by]
    out = []
    for row in pages(f"{act}/insights", params):
        spend = Decimal(row.get("spend") or 0)
        item: dict[str, Any] = {"date": row["date_start"] if args.daily else f"{since}..{until}"}
        if args.level != "account":
            item["id"] = row.get(f"{args.level}_id", "")
            item["name"] = row.get(f"{args.level}_name", "")
        if args.by:
            item["platform"] = row.get("publisher_platform", "")
        if args.by == "placement":
            item["position"] = row.get("platform_position", "")
        item.update({
            "spend": f"{spend:.2f}",
            "impressions": int(row.get("impressions") or 0),
            "reach": int(row.get("reach") or 0),
            "frequency": f"{Decimal(row.get('frequency') or 0):.2f}",
            "clicks": int(row.get("clicks") or 0),
            "link_clicks": int(row.get("inline_link_clicks") or 0),
            "ctr": f"{Decimal(row.get('ctr') or 0):.2f}",
            "cpc": f"{Decimal(row.get('cpc') or 0):.2f}",
            "cpm": f"{Decimal(row.get('cpm') or 0):.2f}",
        })
        for key, names in CONVERSIONS.items():
            value = count(row.get("actions", []), names)
            item[key] = int(value)
            item[f"cost_per_{key}"] = f"{spend / value:.2f}" if value else ""
        out.append(item)
    return out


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
        prog="meta-ads.py",
        description="Read Meta ad campaigns. Nothing here changes an ad.",
        epilog="examples:\n  meta-ads.py campaigns\n  meta-ads.py insights --level ad --days 7"
               "\n  meta-ads.py insights --since 2026-10-08 --daily --json"
               "\n  meta-ads.py insights --level ad --days 7 --by platform",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--account", default="", help="ad account id, act_ prefix optional")
    parser.add_argument("--json", action="store_true", help="raw JSON output, for agents")
    sub = parser.add_subparsers(dest="command", required=True)
    leaves = [sub.add_parser(name, help=f"list {name}")
              for name in ("account", "campaigns", "adsets", "ads")]
    report = sub.add_parser("insights", help="spend, delivery and conversions")
    for leaf in [*leaves, report]:
        leaf.add_argument("--json", action="store_true", default=argparse.SUPPRESS,
                          help="raw JSON output, for agents")
    report.add_argument("--level", default="campaign", choices=["account", "campaign", "adset", "ad"])
    report.add_argument("--days", type=int, default=7, help="today plus the N-1 days before")
    report.add_argument("--since", help="YYYY-MM-DD, account time zone, inclusive")
    report.add_argument("--until", help="YYYY-MM-DD, inclusive, defaults to --since")
    report.add_argument("--daily", action="store_true", help="one row per day")
    report.add_argument("--by", choices=list(BREAKDOWNS),
                        help="split rows by platform (instagram, threads, ...) or by placement")
    report.add_argument("--ad-setting", action="store_true",
                        help="count conversions with each ad set's own attribution setting, as Ads "
                             "Manager does (SKAdNetwork for iOS install campaigns) instead of 1-day click")
    args = parser.parse_args()

    try:
        act = account(args.account)
        listers = {"account": list_account, "campaigns": list_campaigns,
                   "adsets": list_adsets, "ads": list_ads}
        rows = insights(args, act) if args.command == "insights" else listers[args.command](act)
    except MetaError as err:
        print(f"meta-ads: {err}", file=sys.stderr)
        return 1
    print(json.dumps(rows, indent=2) if args.json else table(rows, COLUMNS.get(args.command)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
