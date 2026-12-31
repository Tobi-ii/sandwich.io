# M9 — CRM improvements (product refinement)

Verified on 2026-12-31. This refines the M8 CRM layer; it does not change the
39 analytics measures, the 95% cost gate, upload handling, or dashboard
behaviour. M4 4.3, M6 and M7 remain in their prior states.

## Test command

```powershell
python -m pytest -q
python -m compileall -q 1_Scripts 3_App
```

Result: **96 passed** (89 prior + 7 new messaging/outreach/UX tests).

## Delivered

| Area | Result | Evidence |
|---|---|---|
| Plan | Pass — dated plan written | `C:\Users\USER\.opencode\plan\crm_improvements_plan.md` (Date added: 2026-12-31) |
| Customer refresh | Pass — Customers page has **Refresh customers** and loaded-at caption; new QR signups appear after refresh | `3_App/crm_views.py`, `test_crm_ui_template_switching_refresh_passport_and_batch` |
| CRM website copy | Pass — Home hero/features, Pricing and Workspace mention CRM/customer capture; no false automation claim | `3_App/app.py` |
| Assemble loader | Pass — `loader_html/loading(..., mode="assemble")` renders assemble mode; CRM uses assemble, analytics keeps split | `3_App/loader.py`, `3_App/theme.py`, `test_loader_assemble_mode_markup_and_css` |
| Template preview | Pass — preview container keyed by template/segment/customer; switching template updates message (welcome/win-back/birthday) | `3_App/crm_views.py`, `test_crm_ui_template_switching_refresh_passport_and_batch` |
| Side passport panel | Pass — selected customer renders in side passport card on desktop; stacks on mobile; sticky desktop CSS | `3_App/crm_views.py`, `3_App/theme.py`, `test_crm_ui_template_switching_refresh_passport_and_batch` |
| Batch outreach | Pass — consent-filtered batch preview by template/segment/channel; WhatsApp/mailto links; outreach CSV; provider-backed send only when configured; confirmation required; sent/failed/skipped counts shown | `1_Scripts/crm.py`, `1_Scripts/messaging.py`, `3_App/crm_views.py`, `test_build_outreach_filters_consent_and_uses_live_codes`, `test_email_batch_sends_skips_and_records_failures`, `test_twilio_whatsapp_and_sms_payloads_and_errors` |
| Message log | Pass — tenant-scoped `message_log` table; send/skip/fail attempts logged; tenant isolation and validation enforced | `1_Scripts/sqlite_store.py`, `1_Scripts/storage.py`, `test_message_log_is_persistent_tenant_scoped_and_validated` |
| Analytics regression | Pass — full suite green | 96 passed |

## Provider configuration (optional)

Direct send requires credentials outside the repo (env vars or Streamlit secrets):

- Email/SMTP: `SANDWICH_SMTP_HOST`, `SANDWICH_SMTP_PORT`, `SANDWICH_SMTP_USER`, `SANDWICH_SMTP_PASSWORD`, `SANDWICH_SMTP_FROM`, optional `SANDWICH_SMTP_STARTTLS` / `SANDWICH_SMTP_SSL`.
- WhatsApp/SMS (Twilio): `SANDWICH_TWILIO_ACCOUNT_SID`, `SANDWICH_TWILIO_AUTH_TOKEN`, `SANDWICH_TWILIO_WHATSAPP_FROM`, `SANDWICH_TWILIO_SMS_FROM`.

Without config, the UI does not send; it offers setup guidance plus copy/open/CSV fallbacks.

## Not included

Scheduled/automated campaigns, delivery webhooks/receipts, multi-outlet/team roles, POS/receipt linkage, advanced rules. These remain deferred.
