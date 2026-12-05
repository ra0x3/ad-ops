# Reads: spend, delivery and installs

## The sources and what each can know

| Source | Knows | Does not know |
|---|---|---|
| Network API (Meta, TikTok, X) | Spend, views, clicks, watch time. Installs only from SKAN, late and short. | The true install total. |
| Apple downloads (`scripts/appstore.py`) | True first-time downloads for each UTC day. The app that opened the store page. | Which campaign or ad. Rows under 5 are hidden. |
| Apple Ads API | Taps, installs and search terms for search ads. | Other networks. |
| MMP (AppsFlyer) | Installs that it attributed, SKAN postbacks that it decoded. | Device matches for users with no tracking consent. |

No source is the full picture. Show them side by side. Do not subtract one from another to make a clean split, because the sources overlap.

## Run the reads

```
python3 <skill>/scripts/meta-ads.py insights --level ad --days 7 --json
python3 <skill>/scripts/tiktok-ads.py report --level ad --days 7 --json
python3 <skill>/scripts/x-ads.py report --level ad --days 7 --json
python3 <skill>/scripts/appstore.py downloads --since YYYY-MM-DD --json
```

Run each from the project folder. Each script reads its keys from the environment, then from `.env` and `.env.dev` in that folder. If the keys are in a different file, load that file into the environment first. `accounts.md` says where each key is.

**Choose the days.**

- `--days 7` includes today, which is a partial day. For a comparison with Apple, pass `--since` and `--until` with full days.
- Apple's data is one to two days late. If the newest day is absent, say so. Do not report it as zero.
- Each network reports in its ad account's time zone (`<script> account` shows it). Apple reports in UTC. Say which days you compare.

**Find what you need.**

- A campaign's start date and status: `<script> campaigns`. You need the start date for the five-day rule.
- People reached on Meta: `insights --level account`. Reach for separate ads cannot be added, because one person can see two ads.
- Meta installs for an install campaign: add `--ad-setting`. The default counts a 1-day click window, which credits zero for SKAN installs.
- An empty list from a report means no delivery in those days. It is not an error.
- Two ads can have the same name. In the written report, tell them apart by campaign or by start date.

**What a network's install number is.** The network gets Apple's SKAN install postback because it is the ad network that showed the ad. This is true even when a different SDK owns the conversion values. The number is real, late, and lower than the true count.

**The App Store script** needs `APPLE_APP_ID` (the numeric App Store id) and the three `APPLE_ASC_*` keys. Its metrics for each day:

| Metric | Meaning |
|---|---|
| `downloads` | All first-time downloads. The true total. |
| `search`, `browse` | The person found the app in App Store search or in the store's own pages. |
| `web` | A web page opened the store page. |
| `apps` | A different app opened the store page. Ad installs from social apps are here. |
| `other` | Each source type that is not one of the four above. |
| `app:<bundle id>` | Downloads where that app opened the store page. Rows under 5 are hidden, so the sum is less than `apps`. |
| `detail` | A marker that the detailed report exists for that day. |

## Rules for installs

- **Under five days old: installs are pending.** Lead with delivery and creative signals: spend against budget, click rate, cost for each click, cost for each thousand views, frequency, watch time. Add Apple's daily referrer downloads. Do not call a campaign dead, and do not recommend a pause on installs, before day five.
- **Use Apple's count for the install column.** Put the network's own installs in a side column.
- **Apple cannot split by campaign.** To estimate one new ad's installs, take Apple's downloads for each day after the start, minus the average of the days before the start. Build the baseline from full days of the earlier setup. Remove launch-day spikes and the downloads that Apple credits to other networks. Show spend for each day in both windows.
- **Apple's referrer count is a floor.** Apple hides rows under 5 and adds noise. An app can be absent with 5 or more.
- **Apple restates days.** The newest report for a day wins. A count can change days later.
- **Apple shows a campaign token only after 5 first-time downloads**, and not before 24 hours. Do not promise campaign-level App Store numbers for a small campaign.
- **Network clicks are not store visits.** One network counted 17 times more clicks than Apple counted page views from that network's app.

## Answer in plain words first

The user asks a business question. Answer it in this order, in sentences:

1. What happened: people reached and what they did.
2. What it cost.
3. What is broken, if anything.
4. The one decision, if one exists.

Keep identifiers, raw field names and definitions out of the chat answer. Put them in the written report. If the user asks for a table, give the table first.

## Written report for a campaign

Use the same rows, names and order in each report, so that campaigns compare.

- **Header:** campaign name, dates with time zone, targeting, budget.
- **Definitions:** one plain line for each row, in the row order.
- **Stats as a funnel.** Each row is a share of the row above:
  1. Clicked the ad
  2. Reached the page (or the store page)
  3. Page loaded
  4. Took an intentional action
  5. Tapped Download
  6. Installed or signed up
- **Cost:** total, and cost for each row that matters.
- Add one sentence such as "of each 100 clicks, 8 tapped Download".
- Explain the gap between clicks and visitors.
- Do not name a row with a negative ("No ..."). Do not use a term that the Definitions do not define.
- Do not add retention rows to a report made in the first 24 hours.
- Keep one version of a report. Change inside its structure. Do not restructure a report that the user knows unless they ask.

## Spend rules

- Report spend against the cap or budget first for search ads. See `apple-ads.md`.
- When delivery changes sharply at a constant budget (views fall, cost for each thousand views rises), say so. It can mean that the network has no conversion signal to optimize on.
- State small counts as counts. Do not make a rate or a sweeping claim from a handful of events.
