# Setup: from no accounts to a measured first campaign

Do the steps in this order. Each later step needs an output of an earlier step. Write each identifier and each env variable name to `.claude/ad-ops/accounts.md` as you get it.

## Contents

1. What the user must have
2. The measurement decision
3. Meta
4. TikTok
5. X
6. Apple Ads
7. App Store Connect key for download reports
8. Env variable names
9. Done means proven

## 1. What the user must have

- An app that is live in the App Store. The numeric App Store id and the bundle id.
- A public privacy policy URL. Meta also asks for a terms URL and a data deletion URL. One page can serve all three.
- A business email, a payment card, and a verified website domain.
- A person at the keyboard for sign-in, identity checks, payment and legal terms.

## 2. The measurement decision

Make this decision before any SDK work, because it sets what each platform can see.

- **Does the app show Apple's tracking prompt (ATT)?** If it does not, no network can match a device to an ad. The only install credit comes from Apple's SKAdNetwork (SKAN) postbacks, which arrive 24 to 72 hours late and at campaign level.
- **Which party owns the SKAN conversion values?** Only one SDK can set them. If two SDKs try, the values are wrong for both. Choose one owner and turn SKAN reporting off in each other SDK.
- **Is a mobile measurement partner (MMP) necessary?** X requires an approved MMP for app-install campaigns. TikTok's own SDK showed zero events for days in our case, and the MMP connection was the one that TikTok verified. Meta works with its own SDK alone. If the user wants X or TikTok installs, plan for an MMP such as AppsFlyer. See `appsflyer.md`.
- **Start each ads SDK in release builds only.** Debug runs then do not count as installs.
- **Each new SDK changes the privacy policy and the App Store privacy label.** Tell the user at the time, not at release.

## 3. Meta

Sequence:

1. Business portfolio (business.facebook.com). The user creates it and adds the payment method.
2. Ad account, Facebook page, and the linked Instagram account.
3. Developer app (developers.facebook.com/apps). Add the iOS platform with the bundle id and the App Store id. Turn on automatic logging of in-app events.
4. Add the Facebook SDK to the app (FacebookCore is sufficient). Set the app id and the client token as build settings.
5. Publish the developer app to Live mode. It needs the privacy, terms and deletion URLs. In development mode the Marketing API refuses to create ad creatives (error subcode 1885183), so the campaign work stops here until the app is Live.
6. One system user in Business settings, with the ad account, page and app assigned. Generate one token that does not expire, with `ads_management`, `ads_read` and `business_management`.
7. In Events Manager, open the app, then Settings, then Apple's SKAdNetwork. Configure events with "Use Facebook SDK to Manage SKAdNetwork" when Meta's SDK owns the values. Use the custom or partner option only when an MMP owns them.

Traps:

- Creation of a system user caused an automated account lock one time. Create one system user and keep it.
- The SKAN configuration step stays greyed until Meta receives events from the SDK on a real install. This is expected. Install postbacks do not depend on this schema. The schema maps post-install values only.
- Events Manager shows "update your SDK" until a build with the SDK is live in the store.
- A change to the fine conversion values pauses running ads for 72 hours. Events Manager shows this warning at the review step. Tell the user before you apply it.
- "Last received" in Events Manager lags more than an hour. To prove ingestion faster, run a release build and look for a success response from the install event.

## 4. TikTok

Sequence:

1. Business Center and an ad account (ads.tiktok.com). The user sets billing.
2. Events Manager asks for a one-time identity check. The user does it.
3. In Events Manager, add the iOS app as a data source. This gives the TikTok App ID. Keep it. The MMP needs it.
4. Developer app for the Marketing API (business-api.tiktok.com/portal/apps). Set a redirect URL on the user's domain. Request the scopes for ad account, ads, audience, reporting, measurement, creative and app. Approval came the same day in our case.
5. The user authorizes the developer app for the advertiser. Exchange the code for a long-lived token. Send it in the `Access-Token` header.
6. Link the TikTok account that the ads will run as (the identity).

Traps:

- The app secret shows one time.
- The ad group refuses creation with "The selected app has not been verified" (code 40002) until TikTok receives real install events for the app. Verification of the MMP connection, the SDK connection and the Events API are independent.
- In the MMP, an empty TikTok App ID field is a documented cause of "not verified". See `appsflyer.md`.
- If verification does not come after the settings are correct, open a TikTok support ticket from Events Manager (Report an issue, category App ownership and verification). In our case the support team verified the app in two days after the settings alone did not.

## 5. X

Sequence:

1. Ads account at ads.x.com with a funding source. The user adds the card.
2. Developer app at console.x.com under the same X account.
3. Request Ads API access with the form at docs.x.com (Ads API access). Access is for each developer app.
4. Create the four OAuth 1.0a values: consumer key, consumer secret, access token, access token secret. The token's user must be an admin of the ads account.
5. In the MMP, activate the X integration. The user accepts X's mobile measurement terms and signs in with the X account that owns the ads account.

Traps:

- The funding source can show an old description such as "no payment method has been set up yet" after the card is added. Trust the `able_to_fund` field, not the description.
- The app event tag for installs stays "unverified" until X receives an install from the MMP.

## 6. Apple Ads

Sequence:

1. Account at ads.apple.com with the app linked.
2. Account Settings, then API. Create an API user. Generate an EC private key on the user's machine and upload the public half. Record the client id, team id, key id and org id.
3. The "client secret" is a JWT that you sign with the private key (ES256). Exchange it for an access token with scope `searchadsorg`.
4. Use the Apple Ads Platform API v1. Apple turns off the Campaign Management API v5 on 2027-01-26.

Traps:

- The API shows no billing state. Card status, invoices and spending limits are in the web UI only.
- Placement eligibility is read-only. See `apple-ads.md`.

## 7. App Store Connect key for download reports

This key gives Apple's own install counts, which are the ground truth for each read.

1. App Store Connect, Users and Access, Integrations, App Store Connect API. Create a key with a sales or reports role. Record the key id and the issuer id. The `.p8` file downloads one time.
2. Create one ONGOING analytics report request for the app (`POST /v1/analyticsReportRequests`). Reports start to appear a day or two later.
3. `ad-ops appstore downloads --since <date>` reads "App Downloads Standard" and "App Downloads Detailed".

## 8. Env variable names

The `ad-ops` command reads these from the environment, then from `.env` and `.env.dev` in the current folder.

| Platform | Variables |
|---|---|
| Meta | `FACEBOOK_MARKETING_API_TOKEN`, optional `META_ADS_API_VERSION` |
| TikTok | `TIKTOK_ADS_ACCESS_TOKEN`, plus `TIKTOK_ADS_APP_ID` and `TIKTOK_ADS_APP_SECRET` for the token exchange |
| X | `X_ADS_CONSUMER_KEY`, `X_ADS_CONSUMER_SECRET`, `X_ADS_ACCESS_TOKEN`, `X_ADS_ACCESS_TOKEN_SECRET` |
| Apple Ads | `APPLE_ADS_CLIENT_ID`, `APPLE_ADS_TEAM_ID`, `APPLE_ADS_KEY_ID`, `APPLE_ADS_ORG_ID`, `APPLE_ADS_PRIVATE_KEY_PATH` or `APPLE_ADS_PRIVATE_KEY` |
| App Store Connect | `APPLE_ASC_KEY_ID`, `APPLE_ASC_ISSUER_ID`, `APPLE_ASC_PRIVATE_KEY`, `APPLE_APP_ID` |
| AppsFlyer | The SDK dev key is a build setting in the app. An API token is necessary only for API reads. |

Keep private keys outside the repository. Confirm that git ignores each env file.

## 9. Done means proven

For each platform, setup is complete when all three are true:

1. A read-only API call returns the account (`ad-ops <tool> account`).
2. One real install from a release or TestFlight build shows on the platform as received.
3. `accounts.md` holds the identifiers and the variable names, and the log has the dated proof.
