# Sourced 2.0 test build

## Practice

Apply 009–012 in order on a fresh Phase 1 database. Applicant already has 012. Never re-run an applied migration.
Open an approved draft in Resume Studio and select Start practice. Save my answer stores only the selected answer and prompt. Up to 100 answers are kept per draft across revisions. Delete old answers to free space. Self-practice and the static sample review use no credits and no cloud inference. The balance is read-only. Leave INTERVIEW_CHAT_URL and INTERVIEW_TOKEN unset. No live AI debit or monthly grant is implemented.

## Monthly sandbox

Razorpay is a test adapter only. This is disabled by default and refuses live keys. Use an isolated preview API and a test account only. Set VITE_BILLING_SANDBOX=true on the web preview and direct its API requests to that preview backend. The current Vercel rewrite targets production, so use a separate preview rewrite or run locally. Set SOURCED_BILLING_MODE=test, BILLING_TEST_USERS (comma-separated test account UUIDs), RAZORPAY_KEY_ID (test), RAZORPAY_KEY_SECRET and RAZORPAY_MONTHLY_PLAN on the API only. Never commit secrets.
The test plan must recur every month. The demo creates 12 test cycles, redirects to hosted test checkout, and rechecks payment and ownership at the provider before allowing custom layouts. An account reference alone grants nothing. Sample reviews remain available to everyone.

Before charging, implement verified webhooks, durable subscription binding, renewals, refunds, cancellation, monthly quotas, atomic usage deductions and purchase restoration. Review provider terms and Play Billing before distributing paid features. Never enable the web sandbox in Android.

## Android development

The android directory contains a Trusted Web Activity project for sourcedres.vercel.app. It loads the deployed web app. The provisional package is app.sourcedres.mobile. Use JDK 17, Gradle 8.13 and Android SDK 36. Run gradle :app:assembleDebug from android. Configure signing outside Git. Publish the actual signing certificate fingerprint in /.well-known/assetlinks.json for the final application ID and verify on a device. Until verification, expect a browser toolbar. No signing keys, APK or Play release are included.
