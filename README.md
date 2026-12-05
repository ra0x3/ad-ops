# ad-ops

A Claude skill that runs paid app-install advertising for a mobile app, from zero accounts to a measured campaign.

Most ad plugins start after the hard part. They expect ad accounts, API access and a data export. `ad-ops` starts before that:

1. **Setup.** Claude creates the ad and developer accounts with you, gets API access, tells you where each key goes, and connects install attribution.
2. **Operate.** Claude builds, edits, pauses and turns on campaigns through the platform APIs and the live dashboards. You approve each choice.
3. **Read.** Claude reports spend, delivery and installs, and reconciles each network against Apple's own download counts.

Platforms: Meta (Instagram, Facebook, Threads), TikTok, X, Apple Ads, AppsFlyer and App Store Connect.

The knowledge comes from real campaigns for an iOS app that shows no tracking prompt: the settings that silently block attribution, the review rejections and how the appeals went, the API fields that change without an error, and the reason a network shows zero installs while Apple shows downloads.

## Install

Claude Code:

```
/plugin install ad-ops --marketplace ra0x3/ad-ops
```

claude.ai: download `ad-ops-<version>.zip` from the latest release and upload it in Settings, Skills.

## Use

Ask in plain words:

- "Set up TikTok ads for my app. I have no accounts yet."
- "Build an install campaign on Meta at $30 a day. Show me each choice first."
- "TikTok shows zero installs. Why?"
- "What did the ads do this week?"

The browser work needs [Claude in Chrome](https://claude.com/chrome) with you signed in to each platform.

## How it treats your money and your keys

- You decide each choice: creative, words, audience, budget, and each turn-on or pause. Claude does the manual work.
- Each campaign is built paused, read back, and shown to you before it runs.
- You copy each secret into your own env file. The skill records variable names only.
- Each read and each change goes to a dated log in your project.

## The ad-ops command

The skill holds knowledge only. Reports from the command line come from a small read-only tool in this repository, which you install one time. It uses the Python standard library and nothing else.

```
uv tool install git+https://github.com/ra0x3/ad-ops
```

or `pipx install git+https://github.com/ra0x3/ad-ops`.

```
ad-ops meta insights --level ad --days 7
ad-ops tiktok report --level ad --days 7
ad-ops x report --level ad --days 7
ad-ops appstore downloads --since 2026-12-01
```

It reads your keys from the environment, then from `.env` and `.env.dev` in the folder where you run it. It cannot change an ad. The variable names are in `plugin/skills/ad-ops/references/setup.md`.

## What is in the box

```
plugin/                      the Claude plugin: text only
  skills/ad-ops/
    SKILL.md                 operating rules and the route to each file
    references/setup.md      accounts, API access, keys, in order
    references/appsflyer.md  SKAdNetwork, AppsFlyer, and proof that sends work
    references/meta.md       Instagram, Facebook, Threads
    references/tiktok.md
    references/x.md
    references/apple-ads.md
    references/reads.md      how to read spend and installs
ad_ops/                      the ad-ops command
```

## Scope

Built and proven on iOS install campaigns. The platform facts were checked in late 2026 and platforms change often. Ad platforms restrict automated access to their sites, so the skill uses official APIs where keys exist and works in your own browser session for the rest. You are responsible for each platform's terms.

## License

MIT
