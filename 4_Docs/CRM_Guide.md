# Sandwich Customer CRM — owner guide

The CRM layer lets a restaurant capture customer details from a table QR code,
issue a one-time welcome discount, and keep a private customer book for
birthday and offer messages. It sits alongside the existing analytics app; it
does not change any of the 39 dashboard measures or the 95% cost gate.

## Current scope

- **One restaurant in this build:** Fraiche (`restaurant_id = rest_001`,
  public slug `fraiche`).
- **Data is tenant-scoped from day one:** every customer, discount code and
  history row carries a `restaurant_id`. A future restaurant gets its own
  slug, customers, codes and login without mixing records.
- **Demo admin login:** `Frainche` / `resturanttest`. The default demo plan is
  Growth, so all Growth CRM features are visible after sign-in.

## 1. Customer QR signup (no admin login)

1. Sign in and open **Customers** from the top navigation.
2. In **Table QR & offer**, copy the **Signup link** or download the **QR SVG**
   and print it for the tables.
   - Link format: `https://sandwich-io.streamlit.app/?join=fraiche`
   - Change the public app URL in the box if the app is hosted elsewhere.
   - Set `SANDWICH_PUBLIC_URL` (or Streamlit secret `public_url`) to override
     the default base URL.
3. A customer scans the QR, fills in name, phone, email, optional birthday and
   ticks the marketing consent box, then selects **Join & get my discount**.
4. They immediately see their **one-time discount code** and offer label.
   They never see the customer list or any admin screen.
5. If the same phone number is already registered (normalised for comparison),
   the form stops and shows the existing profile. No data changes until the
   customer chooses **Update my details**. An update keeps the original code
   and records an audit entry; no second code is issued.

### Phone and field rules

- Nigerian local numbers such as `0801 234 5678` are normalised to
  `+2348012345678`; explicit international numbers keep their country code.
- Name, phone, email and consent are required; birthday is optional.
- Consent is required to join. Withdrawing consent later keeps the customer
  in the restaurant's record but excludes them from CSV export and message
  templates, with the exclusion counted on screen.

## 2. Discount offer and manual redemption

- Default offer: **30% off your next meal**, one time.
- Edit **Discount %** and **Offer label** in the Customers page and save.
  Existing codes keep the offer label and percent they were issued with.
- To redeem, open a customer in **People who joined** and select
  **Mark CODE redeemed**.
- A code can only be redeemed once; a second attempt is rejected with a clear
  message. Each issue and redemption is recorded in customer history.

## 3. Plan tiers

Plan gating lives in `1_Scripts\crm.py`; the app only renders what the plan
allows. Existing plan names map to CRM tiers:

| App plan | CRM tier | Included CRM features |
|---|---|---|
| Starter (alias Basic) | Starter | QR signup, discount code issue/store, customer list (name, phone, email, birthday, consent), basic search/view, manual redeem |
| Growth (alias Pro) | Growth | Starter plus upcoming birthdays (30 days), segments/groups, copyable message templates, consented CSV export, notes/tags |
| Enterprise (alias Executive) | Enterprise | Growth plus automation, multi-outlet/team roles, POS/receipt linkage and advanced rules |

Unknown or missing plans map safely to **Starter**. The Enterprise-only
automation extras (schedules, delivery webhooks, multi-outlet roles,
POS/receipt linkage, advanced rules) remain **stubbed** in this build.

## 4. Growth tools

- **Refresh:** use **Refresh customers** on the Customers page to pull in new
  QR signups without a full browser refresh.
- **Upcoming birthdays:** customers whose next birthday is within 30 days,
  with days away and contact details. 29 February falls back to 28 February
  in common years.
- **Segments:** All customers, Birthday this month, Upcoming birthdays,
  New in last 30 days, Marketing consented, No birthday on file, plus one
  group per tag in use.
- **Message templates:** welcome, birthday and we-miss-you copyable messages
  personalised with customer name, restaurant and offer. Templates only list
  consented customers; redeemed codes are omitted from generated messages.
  Copy the message with the code block's copy icon and send it manually.
- **Batch outreach:** pick a template, segment and channel (WhatsApp, SMS or
  Email). Sandwich previews the consent-filtered recipients, excludes
  missing/withdrawn consent, offers a batch CSV, and provides per-customer
  WhatsApp/mailto fallbacks.
  - **Direct send (when configured):** tick the consent confirmation and click
    **Send batch**. Sandwich sends only the consented batch and logs every
    sent/failed/skipped attempt in the local message log.
  - **Not configured:** no messages are sent; the page shows setup guidance and
    keeps CSV/click-to-chat/mailto fallbacks.
- **Consented CSV:** download a CSV of consented customers. The caption states
  how many were exported and how many were excluded for missing/withdrawn
  consent.
- **Notes & tags:** internal notes and comma-separated tags per customer,
  saved to the customer record and audit history.

## 5. Provider configuration (optional, for direct send)

Configure credentials outside the repository (environment variables or
Streamlit secrets). Never commit secrets.

- **Email (SMTP):** `SANDWICH_SMTP_HOST`, `SANDWICH_SMTP_PORT` (default 587),
  `SANDWICH_SMTP_USER`, `SANDWICH_SMTP_PASSWORD`, `SANDWICH_SMTP_FROM`,
  optional `SANDWICH_SMTP_STARTTLS` / `SANDWICH_SMTP_SSL`.
- **WhatsApp/SMS (Twilio):** `SANDWICH_TWILIO_ACCOUNT_SID`,
  `SANDWICH_TWILIO_AUTH_TOKEN`, `SANDWICH_TWILIO_WHATSAPP_FROM` (e.g.
  `whatsapp:+...` or `+...`), `SANDWICH_TWILIO_SMS_FROM`.

Equivalent Streamlit secrets are supported as flat keys or `[smtp]` / `[twilio]`
tables.

## 6. Data handling

- Customer data lives in the local SQLite database (`2_Data\sandwich.db`),
  which is git-ignored. Never commit the database, real customer data or
  screenshots showing customer details.
- The CRM tables are created automatically on startup; existing databases gain
  the `restaurant.slug` column and CRM tables via a safe migration.
- No customer data is sent to any external service automatically. Direct batch
  sending only happens when a provider is configured and the signed-in user
  confirms the batch; attempts are recorded in `message_log`.
