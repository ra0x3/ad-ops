"""The ``ad-ops`` command: one read-only report tool for each platform."""

from __future__ import annotations

import importlib
import sys

from ad_ops import __version__

TOOLS = {
    "meta": "Meta (Instagram, Facebook, Threads) campaigns and insights",
    "tiktok": "TikTok campaigns and reports",
    "x": "X campaigns, billing and reports",
    "appstore": "Apple first-time downloads by source",
}


def usage() -> str:
    lines = ["usage: ad-ops <tool> [options]", "", "Read-only. Nothing here changes an ad.", "", "tools:"]
    lines += [f"  {name:<10}{text}" for name, text in TOOLS.items()]
    lines += ["", "Run ``ad-ops <tool> --help`` for the commands of one tool."]
    return "\n".join(lines)


def main() -> int:
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help"):
        print(usage())
        return 0
    if args[0] == "--version":
        print(__version__)
        return 0
    if args[0] not in TOOLS:
        print(f"ad-ops: unknown tool {args[0]!r}\n\n{usage()}", file=sys.stderr)
        return 2
    sys.argv = [f"ad-ops {args[0]}", *args[1:]]
    return importlib.import_module(f"ad_ops.{args[0]}").main()


if __name__ == "__main__":
    raise SystemExit(main())
