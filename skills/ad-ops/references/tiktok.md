# TikTok

Use the TikTok Marketing API (`business-api.tiktok.com/open_api/v1.3`) with the `Access-Token` header. Read with `scripts/tiktok-ads.py`.

## Before a campaign can exist

The ad group for an iOS install campaign needs a verified app. See `setup.md` and `appsflyer.md`. Confirm with the app list call that the app shows as verified and that SKAN is allowed before you promise a start date.

## Campaign types

- **Smart+ app campaigns** are the type that TikTok wants. For our iOS app the API refused it and asked for a dedicated campaign, and a flag on the app showed that the advanced dedicated type was not allowed. A support ticket (Ads Manager, Campaign creation, Objective unavailable) is the way to ask why.
- **Manual iOS 14 dedicated campaigns** worked. TikTok stops creation of the legacy manual type by API on 2027-01-01. Check the current documentation before you build.

## Rules that shape the build

- **A campaign-level daily budget has a $50 minimum.** For a smaller budget, set the campaign budget to no limit and put the daily budget on the one ad group.
- **Age groups are fixed buckets** (18-24, 25-34, 35-44). An 18 to 40 audience is not possible. Offer 18 to 44.
- **Choose the TikTok placement only** when the user does not want the partner network (Pangle).
- **The operating system version comes from a list.** Pick the nearest listed value.
- **The identity** is the TikTok account that the ad runs as. Get it from the identities call.
- **An installer exclusion audience** (app activity, install, 180 days) stays not valid while it has no members. Attach it after it becomes valid. Do not block the launch on it.
- **A preview link** comes from the ad preview call before the ad exists. Show it to the user.
- **Send a fixed `request_id`** with each create call, so that a retry cannot make a second object.

## Review and appeal

- Review starts when the campaign and the ad group are enabled.
- The rejection email does not give the reason. The review info calls for the ad and for the ad group do. Read both.
- An automated review rejected a sports app as a prohibited (gambling) industry. It flagged the video and the App Store URL. An appeal in Ads Manager (Ad tab, Review issue, Appeal) was approved in about one day.
- Write the appeal with true statements only. Tell the user what a human reviewer can still see in the app or the video that points the other way.
- If review flags licensed music, tell the user before you change anything.

## What delivery looked like

One campaign at $30 a day shows the pattern to watch for:

- TikTok reported zero installs and zero SKAN installs for the full run, while Apple counted downloads that came from the TikTok app.
- TikTok counted 17 times more clicks than Apple counted store page views from TikTok.
- With no install signal, delivery moved from a low cost per thousand views to a cost 7 times higher, with 85% fewer views for the same budget.
- 95% of viewers left before 6 seconds. The user judged the creative as the cause and paused.

Conclusions for reads: use Apple's referrer count as the truth for TikTok until SKAN arrives, and look at the watch-time numbers before you look at installs.

## Report API limits

- SKAN metrics refuse the hourly dimension.
- Ask for both the SDK install metrics and the SKAN install metrics. They are different numbers.
- Report dates are in the ad account's time zone, which can differ from the user's.

## Pause and resume

The campaign status call disables the campaign. The ad group then shows a "campaign disabled" state and keeps its own setting, so the campaign is the one switch.
