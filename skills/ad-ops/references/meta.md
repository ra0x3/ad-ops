# Meta: Instagram, Facebook and Threads

Build campaigns, ad sets, video uploads, creatives and ads through the Marketing API from start to end. Do not hand the work back to the user for Ads Manager. Read with `scripts/meta-ads.py` (`--by platform` splits Instagram from Threads, `--by placement` splits feed, reels and stories).

## Choices to put to the user

- Creative file, and the thumbnail frame for a video.
- Primary text and headline. Show the exact words.
- Call-to-action button. "Learn More" is a default, and a default is a choice.
- Destination link and its tracking tags.
- Objective and optimization goal.
- Audience: locations, ages, languages, interests, and each Advantage+ automation on or off.
- Placements and devices, and whether Threads runs.
- Budget, where the budget sits, start and end with the time zone written out.
- Attribution window.

## Defaults that have paid for themselves

Offer these as the recommendation. The user still picks.

- **iOS only for an iPhone app.** `user_os: ["iOS"]` with `device_platforms: ["mobile"]`. With no OS limit, Android took 17% of spend in one campaign, and those people cannot install.
- **Manual placements.** Name the Instagram positions. The account-level placement controls can exclude only Audience Network, Marketplace and the right column. There is no account switch for Stories, so control Stories on each ad set.
- **Exclude people who already installed**, when the audience exists.
- **A 1-day click window** for web conversions, so view-through conversions do not count.

## Facts about the API

- **Ad text cannot change on a creative.** Make a new creative and point the ad at it. The ad goes back to review.
- **Meta forces Advantage detailed targeting on** for the Landing Page Views and Link Clicks goals. The API rejects one field that turns it off (error 1870197) and silently drops another. Read the ad set back and tell the user the true state.
- **A start time that has passed cannot move** (error 1487057). If the user approved a scheduled start, Meta must hold the schedule in the ad set's `start_time`. If that is not possible, stop and ask.
- **A copied ad set makes a new ad**, and a new ad goes to review even with an approved creative.
- **Threads is a placement** on the same ad account. Meta requires the Instagram feed beside it: `publisher_platforms: ["instagram", "threads"]`, `instagram_positions: ["stream"]`, `threads_positions: ["threads_stream"]`.
- **A website campaign needs the pixel in the ad's tracking specs.** If it is absent, Meta attributes zero conversions and shows no error.
- **Feed shows a full 9:16 video.** The "Watch more" bar covers the bottom of the frame in Feed and Reels, so keep text out of that area.

## Links and tags

- Put attribution in the creative's `url_tags`: `utm_source`, `utm_medium=paid_social`, `utm_campaign`, `utm_content`, and `utm_placement={{placement}}`.
- Give each ad set its own `utm_campaign` when a downstream token is made from it.
- Meta URL-encodes a macro at delivery. If `utm_content={{ad.name}}` feeds a lookup on the landing page, the ad name must be one lowercase word with no spaces. "Bears Video" arrives as `Bears%20Video` and the lookup fails with no error. Read the name back after each create or rename.
- Use one hostname in each link. A second hostname is a second origin and a second visitor identity.

## Install campaigns

- The objective is app promotion with SKAN for an app with no tracking prompt.
- Meta credits iOS installs only from SKAN postbacks. In the raw insights each install is a `skan_click` action. Installs for a new campaign appear after 3 to 5 days.
- SKAN is campaign level. Installs for one ad in a shared campaign are Meta's estimate.
- Meta's count is well short of Apple's. In one 5-day read Meta credited 39 installs while Apple's downloads showed about 103 above the baseline. Report by Apple's count. See `reads.md`.

## Review and rejection

- New ads and edited creatives go to review. Plan a day.
- If review rejects an ad for a restricted category, tell the user the stated reason. One possible response is a higher age floor. The user decides.

## Before you call a build complete

Read back and compare: campaign objective, ad set optimization goal, budget and its level, start and end in the account's time zone, ages, locations, `user_os`, each placement position, the Advantage settings, the creative's text, the link, the tags, the button, and the status (paused).
