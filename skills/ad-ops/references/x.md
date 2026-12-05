# X

Use the X Ads API with OAuth 1.0a signing. Read with `scripts/x-ads.py` (`billing` shows the funding source).

## Vocabulary

X calls an ad group a **line item** and an ad a **promoted post**. Use the user's words in reports and X's words in API calls.

## Build sequence for an install campaign

1. Upload the video with the v2 media upload endpoint (category for ads video). Add it to the media library. A 9:16 video is accepted on app cards.
2. Create a video app card with the install button, the country and the App Store id.
3. Create an ad-only post that carries the card and the primary text.
4. Create the campaign, paused, on the funding source.
5. Create the line item, paused: app installs objective and goal, automatic bid, placement on X only when the user does not want the audience network.
6. Add the targeting: operating system, country, age range, minimum OS version.
7. Attach the post to the line item as a promoted post. Read its approval state.

## Rules that shape the build

- **X no longer allows a campaign-level budget.** Set budget optimization to line item and put the daily budget on the line item.
- **Age ranges are fixed buckets.** 18 to 49 is the nearest to 18 to 40.
- **The OS version list has gaps**, and the operator must be "greater than or equal". Pick the nearest lower listed version and tell the user.
- **Install campaigns need an approved MMP.** See `appsflyer.md`. The install event tag stays unverified until X receives an install, and X then optimizes with no signal.

## Pause and resume

Pause the campaign and leave the line item active. The campaign is then the one switch, and a resume of the campaign alone starts delivery.

## Billing reads

A funding source can keep an old description that says no payment method exists. The fields that matter are the active state, `able_to_fund`, and the list of reasons that it cannot fund. Do not report a missing card from the description.

## Reads

X reports its own install attributions, after an engagement and after a view. For an app with no tracking prompt these stay near zero. Measure X by Apple's count of downloads that came from the X app, and report X's own number beside it. See `reads.md`.
