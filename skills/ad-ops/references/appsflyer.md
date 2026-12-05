# Install attribution: SKAdNetwork and AppsFlyer

Read this file when you connect attribution, when a network shows zero installs, or when a partner says the app is "not verified".

## How install credit works on iOS

- **With no tracking prompt (ATT), device matching does not work.** No partner can connect an install to an ad click by device. Do not wait for it.
- **SKAdNetwork (SKAN)** is Apple's own postback. It arrives 24 to 72 hours after the install, at campaign level, with no user. This is the only install credit that a network gets for users who gave no consent.
- **One SDK owns the SKAN conversion values.** With an MMP, point the app's attribution report endpoint at the MMP and turn off SKAN reporting in each network SDK.
- **Apple's first-time downloads** are the true total. Apple also shows the app that opened the store page (the referrer), with rows under 5 hidden. See `reads.md`.

## AppsFlyer setup

1. Add the app in the dashboard. Record the dev key as a build setting, not in code.
2. Add the SDK. The "Strict" variant collects no advertising identifier. Start it in release builds only.
3. Set the SKAN report endpoint in `Info.plist` to AppsFlyer's endpoint.
4. In SKAN Conversion Studio, define the conversion values. The event picker lists only the events that AppsFlyer has received, so the first schema can use sessions and you remap it after the first real events arrive. The studio sets a revenue default that is of no use for an app with no revenue.
5. Activate each partner (next section).
6. Update the privacy policy and the App Store privacy label.

Pricing at the time of writing: a free allowance of attributed installs in the first year, then a price for each attributed install. Tell the user the current terms before they commit.

## Partner activation

**Meta.** Activate with the Meta app id. Leave in-app event postbacks off when Meta's own SDK sends the events. To make Meta decode AppsFlyer's SKAN values, change the SKAN method in Meta Events Manager to the partner integration. That change pauses running ads for 72 hours when the fine values change. Do it at an app release, with the user's yes, and not while the old app version still sets values with Meta's schema.

**TikTok** (an "Advanced SRN" partner). Each of these must be true:

- "Activate partner" is on.
- The TikTok App ID field holds the id from TikTok Events Manager. The field is a tag input. Type the id and press Enter, then save, then reload the page to confirm that it stayed.
- "Advanced Data Sharing" is on. When it is off, TikTok gets nothing for users with no ATT consent.
- The install postback is set to all media sources, including organic.
- In TikTok Events Manager, the preferred connection method is the MMP.

**X.** The user accepts X's measurement terms and signs in with the X account that owns the ads account. The integration then shows as active for that ads account.

## The app-level switch that blocks each partner

App Settings holds "Aggregated Advanced Privacy". When it is on, it overrides each partner's privacy setting, and users with no ATT consent produce no postback to partners that did not win the install. Partner verification then cannot complete. Turning it off has an App Store policy consequence, so the user makes the decision. After it is off, each partner's own privacy setting becomes changeable, and some default to on.

Look at this switch first when each partner shows zero.

## How to prove that sends work

- **Valid proof:** the partner shows receipt. TikTok Events Manager shows MMP events above zero or "Verified". X shows the install tag as verified. An API answers accepted.
- **Not valid proof:** AppsFlyer Raw Data Export, Postbacks. That report excludes SRN partners, unattributed partner postbacks and organic users. It reads zero whether the sends work or not.
- **Fast proof that the SDK reports:** Raw Data Export, User acquisition (organic), Installs. The row count shows on the page with no download. The main dashboards lag an hour or more.
- **A deterministic test for TikTok:** the TikTok Events API accepts a test event with a test code and shows it in Events Manager in seconds. A test-mode event does not verify the app, but it proves the token and the app id.

## When the settings are correct and the partner still shows zero

1. Check the date of the partner's chart against the time of your last change. A chart that ends before the change proves nothing.
2. Open a ticket with the partner, not only with the MMP. Ask one question: did you receive an event for this app id, and why did it not count?
3. Ask the MMP to trace one named install to the partner with the response code.
4. Do not trust an in-product AI assistant's reading of the settings. Read the settings page yourself.

In our case both tickets were necessary, and the partner's support team fixed verification on its side.

## Reads from AppsFlyer

AppsFlyer is one more source. It does not replace a network's own numbers for spend, clicks and views. Show AppsFlyer installs next to each network's installs and next to Apple's downloads.
