# M8 — Customer CRM foundation (approved new product layer)

Verified on 2026-12-31 against PRD §6.4, §11.7 and §15 M8 KPIs. This is an
approved new product layer alongside the M0–M7 analytics track; it does not
change the 39 analytics measures, the 95% cost gate, upload handling or the six
dashboard pages. M4 4.3 remains pending and M6 remains blocked pending explicit
user approval.

## Test command

```powershell
python -m pytest -q
```

Result: **89 passed** (77 existing analytics/M0–M5 tests + 12 new CRM tests in
`1_Scripts\tests\test_crm.py`).

## KPI results

| # | KPI | Result | Evidence |
|---|---|---|---|
| 8.1 | Public QR capture | Pass — `?join=fraiche` opens without admin login and shows only the public signup form; valid name/phone/email/birthday/consent creates one customer and one discount code; customer sees the code immediately | `test_crm_ui_public_qr_join_without_login_and_explicit_duplicate`, `test_crm_register_issues_one_time_code_and_persists_restart` |
| 8.2 | Duplicate and consent handling | Pass — normalised duplicate phone raises `DuplicateCustomerError` without changing data; public UI requires explicit **Update my details**, updates fields, keeps the original code and records history; consent required to join; withdrawn consent excluded from CSV and message templates with counted exclusions | `test_crm_duplicate_is_explicit_and_update_keeps_original_code`, `test_crm_consent_required_and_export_excludes_withdrawn`, `test_crm_ui_public_qr_join_without_login_and_explicit_duplicate`, `test_crm_ui_customers_page_tiers_and_manual_redeem` |
| 8.3 | Discount lifecycle | Pass — default 30% offer configurable; issued code stores offer label/percent snapshot; changing offer does not rewrite issued codes; manual redeem marks once and rejects a second redeem; persisted across restart | `test_crm_discount_offer_is_configurable_and_redeems_once`, `test_crm_ui_customers_page_tiers_and_manual_redeem`, `test_crm_register_issues_one_time_code_and_persists_restart` |
| 8.4 | Plan gating | Pass — Starter sees QR/capture/list/search/view/redeem; Growth/Pro adds upcoming birthdays, segments, copyable templates, consented CSV export and notes/tags; Enterprise/Executive shows only a no-send automation stub; unknown/None maps to Starter | `test_crm_plan_tiers_and_aliases`, `test_crm_ui_customers_page_tiers_and_manual_redeem` |
| 8.5 | Tenant isolation | Pass — customers, discount codes and history carry `restaurant_id`; separate tenants using the same phone number remain separate; one tenant cannot read, update or redeem another tenant's rows/codes; slug lookup is tenant-safe | `test_crm_tenant_isolation_by_restaurant_id` |
| 8.6 | Analytics regression | Pass — all 77 prior analytics/M0–M5 tests pass unchanged; measure definitions, 95% gate, CSV/Excel upload and six dashboard pages untouched | Full suite: 89 passed |
| 8.7 | CRM evidence | Pass — this file; no client data, SQLite database or real-figure screenshots committed | `git status` review before commit |

**Gate status:** 8.1–8.7 pass. Enterprise automation, multi-outlet
accounts/roles and POS/receipt linkage remain deferred and are shown only as a
no-send stub.

## Implementation

- `1_Scripts\crm.py` — pure CRM domain rules: plan-tier aliases and feature
  map; name/phone/email/birthday/offer validation; Nigerian/international phone
  normalisation; tag normalisation; birthday helpers (30-day upcoming,
  month list, 29 Feb handling); built-in and tag segments; deterministic
  message templates; consented-only CSV export with explicit exclusion count;
  join URL, slug and ReportLab SVG QR generation. Imports no Streamlit or
  SQLite.
- `1_Scripts\sqlite_store.py` — migration-safe CRM schema (`customers`,
  `discount_codes`, `customer_history`, `restaurant.slug`) and tenant-scoped
  methods for registration/explicit duplicate update, listing/search/tag
  filtering, notes/tags, consent updates, configurable offer, code listing,
  one-time manual redemption and audit history.
- `1_Scripts\storage.py` — storage contract extended with the tenant-scoped
  CRM methods.
- `3_App\app.py` — login-free `?join=<slug>` routing before the admin shell;
  logged-in **Customers** navigation and page; restaurant-scoped store factory;
  public URL resolution (env, Streamlit secret, request host, default
  `https://sandwich-io.streamlit.app`). Existing Home/Analytics/Pricing/Account/
  Workspace routes and six dashboard pages preserved.
- `3_App\crm_views.py` — presentation only: public signup form, duplicate
  confirmation, discount result card, QR/offer panel, customer table/search/
  detail, manual redeem, Growth birthday/segments/templates/CSV/notes-tags and
  Enterprise no-send stub.
- `3_App\theme.py` — public signup and Customers workspace styles, responsive
  at mobile widths, matching existing design tokens.

## Checks run

- `python -m pytest -q 1_Scripts\tests\test_crm.py` → 12 passed.
- `python -m pytest -q` → 89 passed.
- `python -m compileall -q 1_Scripts 3_App` → clean.
- AppTest public join UI and Customers page verified without browser data.

## Not included (future work)

Enterprise live WhatsApp/SMS/email sending, schedules and logs, multi-outlet
accounts/team roles, POS/receipt linkage for favourite meal/spend insights,
advanced automation rules, and per-restaurant login/account separation.
