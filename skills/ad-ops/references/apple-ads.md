# Apple Ads (search ads in the App Store)

Use the Apple Ads Platform API v1 (`api.ads.apple.com/v1`). Apple turns off the Campaign Management API v5 on 2027-01-26. Authentication is in `setup.md`.

## What the API cannot do

- **No billing state.** Card status, invoices and account spending limits show in the web UI only.
- **No bid history.** Record each bid change in the log with a UTC time, or the cause of a delivery change is lost.
- **No bid suggestion** in many accounts. The suggested bid field can be empty for each keyword.
- **Placement eligibility is read-only.** You cannot force a new evaluation.

## Placements

- Apple limits some app categories to Search Results. A stale category record can keep an app limited after the category is corrected. The eligibility rows then show an adult minimum age that is not the app's age rating. Do not report that number as the rating.
- If eligibility does not change, the only path is a request to Apple Ads support through the contact form. The user approves the wording.
- An iPhone-only app cannot run on iPad. That is permanent.
- Today tab and product page placements also need a custom product page.

## Why a campaign serves nothing

Zero impressions is a different result from low spend. Work through these in order:

1. **Status.** Campaign and ad group running, no serving state reasons, the default ad valid.
2. **Dates.** An ad group has its own end date. If you extend only the campaign, the ad group still stops.
3. **Bid.** Apple applies a relevance gate and then the bid. A zero cannot tell the two apart. In one account nothing served below about $1.80 for each tap, for head terms and for long-tail terms equally.
4. **Match type.** In that account, exact match produced no impressions for months while Search Match and broad match served. Do not assume that exact match delivers.
5. **Billing.** Check the web UI last. An unbilled balance alone is invoice lag, not a hold.

Use a control to separate causes: resume one campaign that served before, with no changes, and read it after 24 hours. If the control serves, the account is healthy and the new campaigns' settings are the cause.

Change one variable at a time. A launch that changed bid, match type, Search Match and budget together could not be diagnosed.

## Structure that reads cleanly

- One campaign for discovery with Search Match on.
- One campaign for named terms. Put the named terms as negatives in discovery, so that the two campaigns do not compete and each read stays separate.
- Add negatives as soon as an accidental term appears, for example a search for a different app with a similar name.
- Do not use a league or brand name in App Store metadata without the right to use it.

## How to read Apple Ads

- **Lead with spend against the cap**, for each campaign and each ad group. A cap that is set above the expected spend measures the available volume. An underspend is the answer to "how much volume exists at this price". It is not a failure, and it is not a reason to lower the cap.
- **Report a targeted-only cut.** Remove installs from accidental and name-collision searches fully. In one read, 11 of 18 installs came from one accidental term, and the blended cost for each install hid that the targeted terms did little. The hidden low-volume bucket counts as targeted.
- **Wait for finalized days.** Give a head term one full UTC day at zero and a long-tail term three days before you change it.
- **A zero-impression arm gives no information.** Design each test so that it produces some data.
- Use intervals, not point values, for tap-through and conversion rates on small counts.

## Changes

Each change (negative, bid, budget, pause) goes to the log in the same session with a UTC time, what you left alone, and the expected effect.
