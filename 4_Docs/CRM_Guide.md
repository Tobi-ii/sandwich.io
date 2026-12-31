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

Unknown or missing plans map safely to **Starter**. In this build the
Enterprise extras are **stubbed only**: the Customers page shows a notice
that no messages are sent. Live WhatsApp/SMS/email sending, scheduling/logs,
multi-outlet roles and POS/receipt linkage are future work.

## 4. Growth tools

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
- **Consented CSV:** download a CSV of consented customers. The caption states
  how many were exported and how many were excluded for missing/withdrawn
  consent.
- **Notes & tags:** internal notes and comma-separated tags per customer,
  saved to the customer record and audit history.

## 5. Data handling

- Customer data lives in the local SQLite database (`2_Data\sandwich.db`),
  which is git-ignored. Never commit the database, real customer data or
  screenshots showing customer details.
- The CRM tables are created automatically on startup; existing databases gain
  the `restaurant.slug` column and CRM tables via a safe migration.
- No customer data is sent to any external service and no messages are sent
  automatically.
