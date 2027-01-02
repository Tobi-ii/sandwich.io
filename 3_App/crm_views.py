"""Streamlit rendering for the customer CRM (presentation only).

Business rules live in ``1_Scripts/crm.py`` and persistence in
``1_Scripts/sqlite_store.py``. This module only renders the public QR signup
flow and the logged-in Customers workspace.
"""

from __future__ import annotations

import base64
from datetime import date, datetime
import html
import os

import pandas as pd
import streamlit as st

import crm as crm_lib
import currency as currency_lib
from loader import loading
import messaging as messaging_lib
from ui_components import kpi_grid, table_card


def _money(value) -> str:
    try:
        return currency_lib.format_money(float(value or 0))
    except Exception:
        return currency_lib.format_money(0)


def _esc(value) -> str:
    return html.escape("" if value is None else str(value))


def _set_flash(message: str) -> None:
    st.session_state["crm_flash"] = message


def _show_flash() -> None:
    message = st.session_state.pop("crm_flash", None)
    if message:
        st.success(message)


def _load_provider_config(sender_settings: dict | None = None) -> dict:
    try:
        secrets = st.secrets
    except Exception:
        secrets = {}
    base = messaging_lib.load_messaging_config(os.environ, secrets)
    return messaging_lib.apply_sender_overrides(base, sender_settings or {})


def _initials(name: str) -> str:
    parts = [part for part in str(name or "").split() if part]
    return "".join(part[0] for part in parts[:2]).upper() or "?"


def _customer_frame(
    customers: list[dict],
    *,
    include_notes_tags: bool = False,
) -> pd.DataFrame:
    rows = []
    for customer in customers:
        row = {
            "Name": customer.get("name") or "",
            "Phone": customer.get("phone") or "",
            "Email": customer.get("email") or "",
            "Birthday": customer.get("birthday") or "?",
            "Consent": "Yes" if customer.get("consent") else "No",
            "Discount code": customer.get("discount_code") or "?",
            "Discount status": (customer.get("discount_status") or "?").title(),
            "Linked visits": int(customer.get("linked_receipt_count") or 0),
            "Linked spend": _money(customer.get("linked_total_spend") or 0),
        }
        if include_notes_tags:
            row["Notes"] = customer.get("notes") or ""
            row["Tags"] = ", ".join(customer.get("tags") or [])
        rows.append(row)
    columns = [
        "Name", "Phone", "Email", "Birthday", "Consent",
        "Discount code", "Discount status", "Linked visits", "Linked spend",
    ]
    if include_notes_tags:
        columns.extend(["Notes", "Tags"])
    return pd.DataFrame(rows, columns=columns)


def _render_locked(title: str, message: str) -> None:
    st.markdown(
        f'<div class="crm-locked"><div class="crm-locked-title">{_esc(title)}</div>'
        f"<p>{_esc(message)}</p></div>",
        unsafe_allow_html=True,
    )


def render_public_join(restaurant: dict, store, logo_html: str) -> None:
    """Login-free customer capture page opened from the table QR code."""
    ss = st.session_state
    restaurant_id = restaurant["id"]
    restaurant_name = restaurant.get("name") or "our restaurant"
    offer = store.get_discount_offer()

    with st.container(key="join_page"):
        st.markdown(f'<div class="join-brand">{logo_html}</div>', unsafe_allow_html=True)
        st.markdown(
            f'<div class="join-head"><span class="eyebrow-text">Table signup</span>'
            f"<h1>{_esc(restaurant_name)}</h1>"
            f"<p>Join our customer list and get <b>{_esc(offer['label'])}</b> — one time. "
            "No app and no login needed.</p></div>",
            unsafe_allow_html=True,
        )

        success = ss.get("join_success")
        if success and success.get("restaurant_id") == restaurant_id:
            customer = success.get("customer") or {}
            discount = success.get("discount") or {}
            code = discount.get("code") or customer.get("discount_code") or ""
            status = discount.get("status") or customer.get("discount_status") or "issued"
            label = discount.get("offer_label") or customer.get("discount_label") or offer["label"]
            customer_name = customer.get("name") or ""
            if success.get("created", True):
                heading = f"Welcome, {_esc(customer_name)}!"
                note = "Your details are saved for this restaurant. Show the code below to your server."
            elif success.get("updated", False):
                heading = f"Thanks, {_esc(customer_name)} — your details are updated."
                note = "Your existing discount code is below; no second code was issued."
            else:
                heading = f"Thanks, {_esc(customer_name)} — your details are already up to date."
                note = "Your existing discount code is below; no second code was issued."
            if status == "redeemed":
                status_html = (
                    '<div class="join-code-status used">This code has already been redeemed.</div>'
                )
            else:
                status_html = (
                    '<div class="join-code-status ready">Show this code to your server before you order. '
                    "One use only.</div>"
                )
            code_html = (
                f'<div class="join-code">{_esc(code)}</div>' if code
                else '<div class="join-code">—</div>'
            )
            st.markdown(
                f'<div class="join-result"><div class="join-result-title">{heading}</div>'
                f"<p>{_esc(note)}</p>"
                f'<div class="join-offer">{_esc(label)}</div>{code_html}{status_html}</div>',
                unsafe_allow_html=True,
            )
            if st.button("Start another signup", key="join_reset"):
                ss.pop("join_success", None)
                ss.pop("join_pending", None)
                for key in ("join_name", "join_phone", "join_email", "join_birthday", "join_consent"):
                    ss.pop(key, None)
                st.rerun()
            return

        pending = ss.get("join_pending")
        if pending and pending.get("restaurant_id") == restaurant_id:
            st.warning(
                f"We already have a profile for {_esc(pending.get('phone') or 'this phone number')} "
                f"at {_esc(restaurant_name)}. No changes have been made yet. "
                "Updating your details will not issue a second discount code."
            )
            c1, c2 = st.columns(2, gap="small")
            with c1:
                if st.button("Update my details", key="join_update_confirm", type="primary", width="stretch"):
                    try:
                        with loading("Updating your details…", mode="assemble"):
                            result = store.register_customer(
                                **pending["fields"], duplicate_action="update"
                            )
                    except crm_lib.CrmValidationError as exc:
                        st.error(str(exc))
                    else:
                        result["restaurant_id"] = restaurant_id
                        ss["join_success"] = result
                        ss.pop("join_pending", None)
                        st.rerun()
            with c2:
                if st.button("Cancel", key="join_cancel", width="stretch"):
                    ss.pop("join_pending", None)
                    st.rerun()
            return

        with st.form("join_signup_form"):
            name = st.text_input("Your name", key="join_name", placeholder="e.g. Ada Obi")
            phone = st.text_input("Phone number", key="join_phone", placeholder="0801 234 5678")
            email = st.text_input("Email", key="join_email", placeholder="you@example.com")
            birthday = st.text_input(
                "Birthday (optional)", key="join_birthday", placeholder="YYYY-MM-DD"
            )
            consent = st.checkbox(
                "I agree to receive this one-time offer and occasional messages from this "
                "restaurant. I can opt out at any time.",
                key="join_consent",
            )
            submitted = st.form_submit_button("Join & get my discount", type="primary")
        if submitted:
            fields = {
                "name": name,
                "phone": phone,
                "email": email,
                "birthday": birthday,
                "consent": consent,
            }
            try:
                with loading("Saving your signup…", mode="assemble"):
                    result = store.register_customer(**fields, duplicate_action="error")
            except crm_lib.DuplicateCustomerError as exc:
                ss["join_pending"] = {
                    "restaurant_id": restaurant_id,
                    "fields": fields,
                    "phone": exc.existing.get("phone") or fields["phone"],
                }
                st.rerun()
            except crm_lib.CrmValidationError as exc:
                st.error(str(exc))
            except Exception:
                st.error(
                    "We could not save your details just now. Nothing was saved; please try again."
                )
            else:
                result["restaurant_id"] = restaurant_id
                ss["join_success"] = result
                st.rerun()
        st.caption(
            "Your details are stored only for this restaurant and are never shown publicly."
        )


def _render_customer_detail(store, plan: str, selected: dict, user: str, *, sales_df=None, attributions=None) -> None:
    code = selected.get("discount_code") or ""
    status = selected.get("discount_status") or ""
    label = selected.get("discount_label") or ""
    details = [
        ("Phone", selected.get("phone") or "?"),
        ("Email", selected.get("email") or "?"),
        ("Birthday", selected.get("birthday") or "?"),
        ("Joined", selected.get("created_at") or "?"),
    ]
    if code:
        details.append(("Offer", label or "?"))
    if selected.get("discount_redeemed_at"):
        details.append((
            "Redeemed",
            f"{selected.get('discount_redeemed_at')}"
            + (f" by {selected.get('discount_redeemed_by')}" if selected.get("discount_redeemed_by") else ""),
        ))
    if selected.get("notes"):
        details.append(("Notes", selected.get("notes")))
    if selected.get("tags"):
        details.append(("Tags", ", ".join(selected.get("tags") or [])))
    cells = "".join(
        f'<div class="crm-detail-row"><span>{_esc(key)}</span><b>{_esc(value)}</b></div>'
        for key, value in details
    )
    consent_badge = (
        '<span class="crm-passport-badge ok">Consent on</span>'
        if selected.get("consent") else
        '<span class="crm-passport-badge off">No consent</span>'
    )
    if code:
        status_text = status.title() if status else "Issued"
        status_cls = "used" if status == "redeemed" else "ok"
        code_badge = f'<span class="crm-passport-badge {status_cls}">{_esc(code)} ? {_esc(status_text)}</span>'
    else:
        code_badge = '<span class="crm-passport-badge off">No code</span>'
    st.markdown(
        f'<div class="crm-detail-card crm-passport-card">'
        f'<div class="crm-passport-head">'
        f'<div class="crm-passport-name-wrap">'
        f'<div class="crm-passport-kicker">Selected customer</div>'
        f'<div class="crm-detail-title">{_esc(selected.get("name"))}</div>'
        f'</div>'
        f'<div class="crm-passport-badges">{consent_badge}{code_badge}</div>'
        f"</div>"
        f'<div class="crm-passport-rows">{cells}</div>'
        f"</div>",
        unsafe_allow_html=True,
    )

    if crm_lib.feature_enabled(plan, "manual_redeem") and code and status == "issued":
        if st.button(
            f"Mark {code} redeemed",
            key=f"crm_redeem_{selected['id']}",
            type="primary",
        ):
            try:
                redeemed = store.redeem_discount(code, redeemed_by=user or "")
            except crm_lib.DiscountError as exc:
                st.error(str(exc))
            else:
                _set_flash(
                    f"Discount {redeemed['code']} marked redeemed for {selected.get('name')}."
                )
                st.rerun()
    elif code and status == "redeemed":
        st.caption(
            f"Redeemed {selected.get('discount_redeemed_at') or ''}"
            + (f" by {selected.get('discount_redeemed_by')}" if selected.get("discount_redeemed_by") else "")
        )

    if crm_lib.feature_enabled(plan, "notes_tags"):
        with st.form(f"crm_notes_form_{selected['id']}"):
            notes = st.text_area(
                "Internal notes",
                value=selected.get("notes") or "",
                key=f"crm_notes_{selected['id']}",
            )
            tags = st.text_input(
                "Tags (comma separated)",
                value=", ".join(selected.get("tags") or []),
                key=f"crm_tags_{selected['id']}",
            )
            save_notes = st.form_submit_button("Save notes & tags")
        if save_notes:
            try:
                store.update_customer_notes_tags(selected["id"], notes=notes, tags=tags)
            except crm_lib.CrmValidationError as exc:
                st.error(str(exc))
            else:
                st.session_state.pop(f"crm_notes_{selected['id']}", None)
                st.session_state.pop(f"crm_tags_{selected['id']}", None)
                _set_flash(f"Notes and tags saved for {selected.get('name')}.")
                st.rerun()
    else:
        st.caption("Notes and tags are available on Growth and Pro.")

    # ---- Linked purchase history (attributed receipts only) ---------------
    st.markdown('<div class="crm-passport-kicker" style="margin-top:10px;">Purchase history (linked receipts only)</div>', unsafe_allow_html=True)
    links = attributions or []
    history = crm_lib.customer_purchase_history(sales_df, links, customer_id=int(selected["id"]))
    m1, m2, m3 = st.columns(3)
    m1.metric("Linked visits", str(history.get("receipt_count", 0)))
    m2.metric("Total spend", _money(history.get("total_spend", 0.0)))
    avg_ticket = history.get("avg_ticket")
    m3.metric("Avg ticket", _money(avg_ticket) if avg_ticket is not None else "?")
    if history.get("last_visit"):
        st.caption(f"Last linked visit: {history.get('last_visit')}")
    if history.get("top_items"):
        top = ", ".join(f"{i['item_name']} ({_money(i['value'])})" for i in history["top_items"][:3])
        st.caption(f"Top items: {top}")
    if history.get("receipts"):
        hist_df = pd.DataFrame([
            {
                "Date": r.get("sale_date") or "?",
                "Receipt": r.get("receipt_no") or r.get("receipt_key"),
                "Total": _money(r.get("receipt_total")),
                "Items": r.get("line_count", 0),
            }
            for r in history["receipts"][:10]
        ])
        st.dataframe(hist_df, hide_index=True, width="stretch")
    else:
        st.caption("No linked receipts yet. Match a POS receipt to this customer to build purchase history (no guessing).")

    if links:
        with st.expander("Linked receipts / unmatch", expanded=False):
            for link in links[:20]:
                label = f"{link.get('sale_date') or '?'} ? {link.get('receipt_key')} ? {_money(link.get('receipt_total') or 0)} ? {link.get('method')}"
                cols = st.columns([4, 1])
                cols[0].caption(label)
                if cols[1].button("Unmatch", key=f"unmatch_{selected['id']}_{link['id']}"):
                    try:
                        store.unmatch_transaction(int(link["id"]), note="Unmatched from customer passport")
                    except crm_lib.CrmValidationError as exc:
                        st.error(str(exc))
                    else:
                        _set_flash(f"Receipt {link.get('receipt_key')} unlinked from {selected.get('name')}.")
                        st.rerun()


def _render_batch_outreach(store, customers: list[dict], *, restaurant: dict, offer: dict) -> None:
    st.markdown(
        '<div class="crm-section-head"><span class="eyebrow-text">Batch</span>'
        "<h2>Send a batch</h2></div>",
        unsafe_allow_html=True,
    )
    if not customers:
        st.info("Add at least one customer before sending a batch.")
        return

    seg_options = crm_lib.segment_options(customers)
    seg_labels = dict(seg_options)
    seg_keys = [key for key, _ in seg_options]
    b1, b2, b3 = st.columns([1.0, 1.15, 0.85], gap="small")
    with b1:
        batch_template = st.selectbox(
            "Batch template",
            options=list(crm_lib.MESSAGE_TEMPLATES.keys()),
            format_func=lambda key: crm_lib.MESSAGE_TEMPLATES[key]["label"],
            key="crm_outreach_template",
        )
    with b2:
        batch_segment = st.selectbox(
            "Batch segment",
            options=seg_keys,
            format_func=lambda key: seg_labels.get(key, key),
            key="crm_outreach_segment",
        )
    with b3:
        batch_channel = st.selectbox(
            "Channel",
            options=list(crm_lib.OUTREACH_CHANNELS.keys()),
            format_func=lambda key: crm_lib.OUTREACH_CHANNELS[key],
            key="crm_outreach_channel",
        )

    channel_label = crm_lib.OUTREACH_CHANNELS[batch_channel]
    segment_members = crm_lib.segment_customers(
        customers, batch_segment, today=date.today()
    )
    outreach = crm_lib.build_outreach(
        segment_members,
        batch_template,
        restaurant_name=restaurant.get("name") or "our restaurant",
        offer_label=offer["label"],
    )
    recipients = outreach["recipients"]
    missing = outreach["missing_contact"][batch_channel]
    bits = [f"<b>{len(recipients)}</b> consented recipient(s) ready"]
    if outreach["excluded_no_consent"]:
        bits.append(
            f"<b>{outreach['excluded_no_consent']}</b> excluded for missing/withdrawn consent"
        )
    if missing:
        bits.append(f"<b>{missing}</b> missing {channel_label.lower()} contact")
    st.markdown(
        f'<div class="crm-outreach-summary">{" &middot; ".join(bits)}</div>',
        unsafe_allow_html=True,
    )

    if recipients:
        preview_df = pd.DataFrame([
            {
                "Name": row["name"],
                "Phone": row["phone"],
                "Email": row["email"],
                "Discount code": row.get("discount_code") or "—",
            }
            for row in recipients[:10]
        ])
        table_card(
            "Batch preview",
            preview_df,
            caption=f"Showing {len(preview_df)} of {len(recipients)} recipient(s).",
        )
        with st.container(
            key=f"crm_batch_preview_{batch_template}_{batch_segment}_{batch_channel}"
        ):
            st.markdown(
                f'<div class="crm-mini-label">Message preview — '
                f'{_esc(outreach["template_label"])}</div>',
                unsafe_allow_html=True,
            )
            st.code(recipients[0]["message"], language=None)

    csv_export = crm_lib.build_outreach_csv(
        recipients,
        channel=batch_channel,
        restaurant_slug=restaurant.get("slug") or restaurant["id"],
    )
    st.download_button(
        "Download outreach CSV",
        data=csv_export["bytes"],
        file_name=csv_export["filename"],
        mime="text/csv",
        key="crm_outreach_csv",
        disabled=not recipients,
    )

    sender_settings = store.get_message_sender_settings()
    with st.expander("Sender identity (per restaurant)", expanded=False):
        st.caption(
            "Use the restaurant's official sender details. Platform credentials "
            "(SMTP host/login or Twilio account SID/token) stay in deployment secrets."
        )
        with st.form("crm_sender_identity_form"):
            s1, s2 = st.columns(2, gap="small")
            with s1:
                sender_name = st.text_input(
                    "Sender name",
                    value=sender_settings.get("sender_name") or restaurant.get("name") or "",
                    key="crm_sender_name",
                )
                email_from = st.text_input(
                    "Email from",
                    value=sender_settings.get("email_from") or "",
                    key="crm_email_from",
                    placeholder="Fraiche <hello@fraiche.com>",
                )
                reply_to = st.text_input(
                    "Reply-to email (optional)",
                    value=sender_settings.get("reply_to") or "",
                    key="crm_reply_to",
                    placeholder="hello@fraiche.com",
                )
            with s2:
                whatsapp_from = st.text_input(
                    "WhatsApp sender number",
                    value=sender_settings.get("whatsapp_from") or "",
                    key="crm_whatsapp_from",
                    placeholder="whatsapp:+234...",
                )
                sms_from = st.text_input(
                    "SMS sender number (optional)",
                    value=sender_settings.get("sms_from") or "",
                    key="crm_sms_from",
                    placeholder="+234...",
                )
            save_sender = st.form_submit_button("Save sender identity")
        if save_sender:
            saved = store.set_message_sender_settings(
                sender_name=sender_name,
                email_from=email_from,
                reply_to=reply_to,
                sms_from=sms_from,
                whatsapp_from=whatsapp_from,
            )
            sender_settings = saved
            _set_flash("Sender identity saved for this restaurant.")
            st.rerun()
        st.caption(
            "For a demo: set Email from to the restaurant's official email and "
            "WhatsApp sender to the restaurant's approved WhatsApp/Twilio number."
        )

    config = _load_provider_config(sender_settings)
    status = messaging_lib.channel_status(config)[batch_channel]
    if status["configured"]:
        st.success(f"{channel_label} sending ready — {status['detail']}")
    else:
        st.info(
            f"{channel_label} sending is not configured yet. {status['detail']} "
            "You can still use the per-customer links and batch CSV below."
        )

    if recipients:
        with st.expander("Open messages one by one (copy fallback)"):
            for row in recipients[:25]:
                links = []
                if row.get("whatsapp_url"):
                    links.append(f"[WhatsApp]({row['whatsapp_url']})")
                if row.get("mailto_url"):
                    links.append(f"[Email]({row['mailto_url']})")
                st.markdown(
                    f"**{row['name']}** · {row['phone']} · " + " · ".join(links)
                )
            if len(recipients) > 25:
                st.caption(
                    f"{len(recipients) - 25} more recipient(s) are in the downloadable CSV."
                )

    confirmed = st.checkbox(
        f"I confirm these {len(recipients)} customer(s) consented and I want to send this batch now.",
        key="crm_outreach_confirm",
        disabled=not (status["configured"] and recipients),
    )
    send_disabled = not (status["configured"] and recipients and confirmed)
    send_label = f"Send {len(recipients)} via {channel_label}" if recipients else "Send batch"
    if st.button(
        send_label,
        key="crm_outreach_send",
        type="primary",
        width="stretch",
        disabled=send_disabled,
    ):
        try:
            with loading("Bringing your batch together and sending…", mode="assemble"):
                summary = messaging_lib.send_batch(recipients, config, channel=batch_channel)
        except messaging_lib.MessagingError as exc:
            st.error(str(exc))
        else:
            log_errors = 0
            for result in summary["results"]:
                try:
                    store.log_message(
                        result.get("customer_id"),
                        result.get("channel") or batch_channel,
                        batch_template,
                        result.get("recipient") or "",
                        result.get("status") or "failed",
                        provider_id=result.get("provider_id") or "",
                        error=result.get("error") or "",
                    )
                except Exception:
                    log_errors += 1
            message = (
                f"Batch finished: {summary['sent']} sent, {summary['failed']} failed, "
                f"{summary['skipped']} skipped."
            )
            if log_errors:
                message += f" {log_errors} log entry(ies) could not be written."
            _set_flash(message)
            st.session_state["_reset_outreach_confirm"] = True
            st.rerun()

    log_rows = store.list_message_log(limit=20)
    if log_rows:
        names = {customer["id"]: customer["name"] for customer in customers}
        log_df = pd.DataFrame([
            {
                "Time": row.get("created_at") or "",
                "Customer": names.get(row.get("customer_id"), "—"),
                "Channel": crm_lib.OUTREACH_CHANNELS.get(row.get("channel"), row.get("channel") or ""),
                "Template": crm_lib.MESSAGE_TEMPLATES.get(
                    row.get("template_key"), {}
                ).get("label", row.get("template_key") or ""),
                "Recipient": row.get("recipient") or "",
                "Status": (row.get("status") or "").title(),
                "Detail": row.get("provider_id") or row.get("error") or "",
            }
            for row in log_rows
        ])
        st.markdown(
            '<div class="crm-section-head"><span class="eyebrow-text">Audit</span>'
            "<h2>Recent sends</h2></div>",
            unsafe_allow_html=True,
        )
        table_card(
            "Message log",
            log_df,
            caption="Last 20 attempts for this restaurant. Failed and skipped attempts stay visible.",
        )


def _render_receipt_matching(store, *, plan: str | None, user: str, sales_df, customers: list[dict]) -> None:
    st.markdown(
        '<div class="crm-section-head"><span class="eyebrow-text">Receipt matching</span>'
        "<h2>Link receipts to customers</h2></div>",
        unsafe_allow_html=True,
    )
    st.caption(
        "Orders stay in your normal POS/waiter flow. Match a receipt only when a customer is identified "
        "(phone/name lookup). Anonymous sales remain anonymous."
    )
    receipts = crm_lib.receipt_summaries(sales_df)
    source = "session"
    if not receipts:
        try:
            receipts = store.list_receipt_summaries(limit=500)
            source = "stored"
        except Exception:
            receipts = []
    attributions = store.list_transaction_attributions(status="matched")
    coverage = crm_lib.attribution_coverage(receipts, attributions)

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Receipts loaded", str(coverage["total_receipts"]))
    k2.metric("Linked receipts", str(coverage["matched_receipts"] if receipts else len(attributions)))
    k3.metric("Receipt coverage", f"{coverage['receipt_coverage_pct']:.0%}" if receipts else "?")
    k4.metric("Sales coverage", f"{coverage['sales_coverage_pct']:.0%}" if receipts else "?")
    if source == "stored" and receipts:
        st.caption("Showing receipts from the last stored upload (session sales are not loaded).") 
    if not receipts and attributions:
        st.caption("Sales receipts are not loaded in this session, but linked receipt records exist for this restaurant.")

    if not customers:
        st.info("Add customers first, then link receipts to them.")
        return

    matched_keys = {str(a.get("receipt_key")) for a in attributions if a.get("status") == "matched"}
    unmatched = [r for r in receipts if r["receipt_key"] not in matched_keys]
    customer_options = {
        f"{c.get('name') or 'Customer'} ? {c.get('phone') or c.get('email') or c.get('id')}": int(c["id"])
        for c in customers
    }
    receipt_options = {
        f"{r.get('sale_date') or '?'} ? #{r.get('receipt_no')} ? {_money(r.get('receipt_total'))} ({r.get('line_count', 0)} items)": r["receipt_key"]
        for r in unmatched[:300]
    }

    if receipts:
        with st.form("crm_match_receipt_form"):
            left, right = st.columns([1.2, 1.2], gap="small")
            with left:
                receipt_label = st.selectbox(
                    "Unmatched receipt",
                    options=list(receipt_options.keys()) if receipt_options else ["No unmatched receipts"],
                    disabled=not bool(receipt_options),
                    key="crm_match_receipt",
                )
            with right:
                customer_label = st.selectbox(
                    "Customer",
                    options=list(customer_options.keys()),
                    key="crm_match_customer",
                )
            method = st.selectbox(
                "How was the customer identified?",
                options=["manual", "phone_lookup", "qr", "pos_import"],
                format_func=lambda v: {
                    "manual": "Manual (cashier/waiter confirmed)",
                    "phone_lookup": "Phone number lookup",
                    "qr": "QR/customer code",
                    "pos_import": "POS import",
                }[v],
                key="crm_match_method",
            )
            note = st.text_input("Note (optional)", key="crm_match_note", placeholder="e.g. confirmed by phone at checkout")
            submitted = st.form_submit_button("Link receipt to customer", type="primary", disabled=not bool(receipt_options))
        if submitted and receipt_options:
            receipt_key = receipt_options.get(receipt_label)
            customer_id = customer_options.get(customer_label)
            receipt = next((r for r in receipts if r["receipt_key"] == receipt_key), None)
            try:
                result = store.match_transaction(
                    customer_id=int(customer_id),
                    receipt_key=str(receipt_key),
                    receipt_no=None if receipt is None else receipt.get("receipt_no"),
                    sale_date=None if receipt is None else receipt.get("sale_date"),
                    receipt_total=None if receipt is None else receipt.get("receipt_total"),
                    method=method,
                    attributed_by=user or "",
                    note=note,
                )
            except crm_lib.DuplicateAttributionError as exc:
                st.error(str(exc))
            except crm_lib.CrmValidationError as exc:
                st.error(str(exc))
            else:
                if result.get("status") == "already_matched":
                    st.info("That receipt is already linked to this customer.")
                else:
                    _set_flash(f"Receipt {receipt_key} linked to the selected customer.")
                    st.rerun()
    else:
        st.info("No sales receipts are loaded in this session. You can still link a receipt manually by entering its receipt key/number.")

    with st.expander("Manual receipt-key entry (fallback)", expanded=not bool(receipts)):
        with st.form("crm_match_receipt_manual_form"):
            m1, m2 = st.columns(2, gap="small")
            with m1:
                receipt_key = st.text_input("Receipt key (required)", key="crm_manual_receipt_key", placeholder="e.g. 2026-05-01-1042")
                receipt_no = st.text_input("Receipt number (optional)", key="crm_manual_receipt_no")
                sale_date = st.text_input("Sale date (YYYY-MM-DD, optional)", key="crm_manual_sale_date")
            with m2:
                receipt_total = st.text_input("Receipt total (optional)", key="crm_manual_receipt_total")
                customer_label_m = st.selectbox("Customer", options=list(customer_options.keys()), key="crm_manual_match_customer")
                method_m = st.selectbox(
                    "How was the customer identified?",
                    options=["manual", "phone_lookup", "qr", "pos_import"],
                    format_func=lambda v: {
                        "manual": "Manual (cashier/waiter confirmed)",
                        "phone_lookup": "Phone number lookup",
                        "qr": "QR/customer code",
                        "pos_import": "POS import",
                    }[v],
                    key="crm_manual_match_method",
                )
            note_m = st.text_input("Note (optional)", key="crm_manual_match_note", placeholder="e.g. matched from printed receipt")
            submitted_m = st.form_submit_button("Link receipt by key", type="secondary")
        if submitted_m:
            key = (receipt_key or "").strip()
            if not key:
                st.error("Receipt key is required.")
            else:
                total = None
                raw_total = (receipt_total or "").strip()
                if raw_total:
                    try:
                        total = float(raw_total.replace(",", ""))
                    except ValueError:
                        st.error("Receipt total must be a number.")
                        total = "__invalid__"
                if total != "__invalid__":
                    try:
                        result = store.match_transaction(
                            customer_id=int(customer_options[customer_label_m]),
                            receipt_key=key,
                            receipt_no=(receipt_no or "").strip() or None,
                            sale_date=(sale_date or "").strip() or None,
                            receipt_total=total,
                            method=method_m,
                            attributed_by=user or "",
                            note=note_m,
                        )
                    except crm_lib.DuplicateAttributionError as exc:
                        st.error(str(exc))
                    except crm_lib.CrmValidationError as exc:
                        st.error(str(exc))
                    else:
                        if result.get("status") == "already_matched":
                            st.info("That receipt is already linked to this customer.")
                        else:
                            _set_flash(f"Receipt {key} linked to the selected customer.")
                            st.rerun()

    # Auto-suggest from trusted customer phone column (explicit, no guessing)
    if sales_df is not None and len(sales_df) > 0:
        suggestion_pack = crm_lib.suggest_receipt_matches_from_phone(sales_df, customers, existing_attributions=attributions)
        if suggestion_pack.get("column"):
            with st.expander(f"Auto-suggest from phone column ({suggestion_pack['column']})", expanded=bool(suggestion_pack.get("suggestions"))):
                st.caption(
                    "Explicit mapping only: suggestions appear when a receipt's phone matches exactly one known customer. "
                    "No guessing. Review before linking."
                )
                s1, s2, s3 = st.columns(3)
                s1.metric("Ready to link", str(len(suggestion_pack.get("suggestions") or [])))
                s2.metric("Needs review", str(len(suggestion_pack.get("ambiguous") or [])))
                s3.metric("No customer match", str(len(suggestion_pack.get("unmatched") or [])))
                suggestions = suggestion_pack.get("suggestions") or []
                if suggestions:
                    preview = pd.DataFrame([
                        {
                            "Date": s.get("sale_date") or "?",
                            "Receipt": s.get("receipt_no") or s.get("receipt_key"),
                            "Customer": s.get("customer_name") or "",
                            "Phone": s.get("phone") or "",
                            "Total": _money(s.get("receipt_total") or 0),
                        } for s in suggestions[:50]
                    ])
                    st.dataframe(preview, hide_index=True, width="stretch")
                    if st.button(f"Link {min(len(suggestions), 200)} suggested receipts", key="crm_apply_phone_suggestions"):
                        linked = 0
                        errors = []
                        for s in suggestions[:200]:
                            try:
                                result = store.match_transaction(
                                    customer_id=int(s["customer_id"]),
                                    receipt_key=str(s["receipt_key"]),
                                    receipt_no=s.get("receipt_no"),
                                    sale_date=s.get("sale_date"),
                                    receipt_total=s.get("receipt_total"),
                                    method="pos_import",
                                    attributed_by=user or "",
                                    note=f"Auto-suggested from column {suggestion_pack.get('column')}",
                                )
                                if result.get("status") in {"matched", "already_matched"}:
                                    linked += 1
                            except Exception as exc:
                                errors.append(str(exc))
                        if errors:
                            st.warning(f"Linked {linked} receipts. {len(errors)} could not be linked (e.g. already linked).")
                        _set_flash(f"Linked {linked} receipt(s) from phone-column suggestions.")
                        st.rerun()
                else:
                    st.caption("No unambiguous new matches found.")

    with st.expander("Recent matched receipts", expanded=False):
        if not attributions:
            st.caption("No matched receipts yet.")
        else:
            rows = pd.DataFrame([
                {
                    "Date": a.get("sale_date") or "?",
                    "Receipt": a.get("receipt_no") or a.get("receipt_key"),
                    "Customer": a.get("customer_name") or "",
                    "Phone": a.get("customer_phone") or "",
                    "Total": _money(a.get("receipt_total") or 0),
                    "Method": a.get("method") or "",
                    "Linked at": a.get("attributed_at") or "",
                }
                for a in attributions[:50]
            ])
            st.dataframe(rows, hide_index=True, width="stretch")


def render_customers_page(
    store,
    *,
    plan: str | None,
    user: str,
    restaurant: dict,
    public_base_url: str,
    sales_df=None,
) -> None:
    """Logged-in Customers workspace with Starter/Growth gating."""
    ss = st.session_state
    if ss.pop("_reset_outreach_confirm", False):
        ss.pop("crm_outreach_confirm", None)
    _show_flash()
    offer = store.get_discount_offer()
    if not ss.get("crm_loaded_once"):
        with loading("Bringing your customer book together…", mode="assemble"):
            customers = store.list_customers()
        ss["crm_loaded_once"] = True
    else:
        customers = store.list_customers()
    try:
        attributions = store.list_transaction_attributions(status="matched")
    except Exception:
        attributions = []
    receipts_for_metrics = crm_lib.receipt_summaries(sales_df)
    if not receipts_for_metrics:
        try:
            receipts_for_metrics = store.list_receipt_summaries(limit=5000)
        except Exception:
            receipts_for_metrics = []
    receipts_df_for_metrics = pd.DataFrame(receipts_for_metrics)
    if not receipts_df_for_metrics.empty and "receipt_key" in receipts_df_for_metrics.columns:
        sales_for_metrics = receipts_df_for_metrics.rename(columns={"receipt_total": "line_total"})
        if "item_name" not in sales_for_metrics.columns:
            sales_for_metrics["item_name"] = "Receipt"
        if "qty" not in sales_for_metrics.columns:
            sales_for_metrics["qty"] = 1
    else:
        sales_for_metrics = sales_df
    customers = crm_lib.enrich_customers_with_linked_metrics(customers, sales_for_metrics, attributions)
    tier = crm_lib.plan_tier(plan)
    can_growth = crm_lib.feature_enabled(plan, "birthdays")

    st.markdown(
        f'<div class="dash-head"><span class="dash-eyebrow">Customers</span>'
        f'<div class="dash-title">{_esc(restaurant.get("name") or "Restaurant")} customer book</div>'
        f'<p class="dash-sub">{_esc(user)} &middot; {_esc(plan or "Starter")} plan &middot; '
        f"{tier.title()} CRM</p></div>",
        unsafe_allow_html=True,
    )
    refresh_col1, refresh_col2 = st.columns([4.0, 1.2], vertical_alignment="center", gap="small")
    with refresh_col1:
        st.caption(
            f"Loaded at {datetime.now().strftime('%H:%M:%S')}. New QR signups appear after refresh."
        )
    with refresh_col2:
        if st.button("Refresh customers", key="crm_refresh", width="stretch"):
            ss["crm_flash"] = "Customer book refreshed."
            st.rerun()

    total = len(customers)
    consented = sum(1 for customer in customers if customer.get("consent"))
    issued = sum(1 for customer in customers if customer.get("discount_code"))
    redeemed = sum(1 for customer in customers if customer.get("discount_status") == "redeemed")
    kpi_grid(
        [
            {"label": "Customers", "value": str(total), "caption": "Stored for this restaurant"},
            {"label": "Consented", "value": str(consented), "caption": "Marketing consent on file"},
            {"label": "Codes issued", "value": str(issued), "caption": "One-time offers"},
            {
                "label": "Redeemed",
                "value": str(redeemed),
                "caption": f"{redeemed / issued:.0%} of issued" if issued else "No codes yet",
            },
        ],
        columns=4,
    )

    # ---- QR signup and configurable offer (all CRM plans) -----------------
    st.markdown(
        '<div class="crm-section-head"><span class="eyebrow-text">Acquisition</span>'
        "<h2>Table QR &amp; offer</h2></div>",
        unsafe_allow_html=True,
    )
    with st.container(key="crm_qr_card"):
        qr_col, link_col, offer_col = st.columns([0.85, 1.35, 1.1], gap="medium")
        if "crm_public_base_url" not in ss:
            ss["crm_public_base_url"] = public_base_url
        with link_col:
            st.markdown('<div class="crm-mini-label">Signup link</div>', unsafe_allow_html=True)
            base_url = st.text_input(
                "Public app URL",
                key="crm_public_base_url",
                label_visibility="collapsed",
            )
            url = crm_lib.join_url(base_url or public_base_url, restaurant.get("slug") or restaurant["id"])
            st.code(url, language=None)
            st.caption(
                "Print this QR for tables. Customers open the public form without a login "
                "and see their code immediately."
            )
            st.caption(f"Restaurant reference: {restaurant.get('slug') or restaurant['id']}")
        with qr_col:
            qr_svg = ""
            try:
                qr_svg = crm_lib.build_qr_svg(url)
            except Exception:
                st.warning("Could not draw the QR code. Use the signup link instead.")
            if qr_svg:
                encoded = base64.b64encode(qr_svg.encode("utf-8")).decode("ascii")
                st.markdown(
                    f'<div class="qr-box"><img alt="Customer signup QR code" '
                    f'src="data:image/svg+xml;base64,{encoded}"/></div>',
                    unsafe_allow_html=True,
                )
                st.download_button(
                    "Download QR SVG",
                    data=qr_svg.encode("utf-8"),
                    file_name=f"sandwich_{restaurant.get('slug') or 'restaurant'}_qr.svg",
                    mime="image/svg+xml",
                    key="crm_qr_download",
                )
        with offer_col:
            with st.form("crm_offer_form"):
                st.markdown(
                    '<div class="crm-mini-label">One-time offer</div>', unsafe_allow_html=True
                )
                pct = st.number_input(
                    "Discount %",
                    min_value=1.0,
                    max_value=100.0,
                    value=float(offer["percent"]),
                    step=5.0,
                    key="crm_offer_percent",
                )
                label = st.text_input(
                    "Offer label", value=offer["label"], key="crm_offer_label"
                )
                save_offer = st.form_submit_button("Save offer")
            if save_offer:
                try:
                    saved_offer = store.set_discount_offer(float(pct), label)
                except crm_lib.CrmValidationError as exc:
                    st.error(str(exc))
                else:
                    _set_flash(
                        f"Offer saved: {saved_offer['label']}. Existing codes keep their original offer."
                    )
                    st.rerun()

    # ---- Customer book (search/view/redeem = Starter) ---------------------
    st.markdown(
        '<div class="crm-section-head"><span class="eyebrow-text">Customer book</span>'
        "<h2>People who joined</h2></div>",
        unsafe_allow_html=True,
    )
    search = st.text_input(
        "Search customers",
        key="crm_search",
        placeholder="Name, phone, email or discount code",
    )
    filtered = store.list_customers(search=search)
    if not filtered:
        if customers:
            st.info("No customers match that search.")
        else:
            st.info(
                "No customers yet. Share the QR link or signup link to start collecting "
                "customer details and issuing discount codes."
            )
    else:
        book_col, passport_col = st.columns([1.55, 1.0], gap="medium")
        frame = _customer_frame(
            filtered,
            include_notes_tags=crm_lib.feature_enabled(plan, "notes_tags"),
        )
        selected = None
        with book_col:
            with st.container(key="card_table_customers"):
                st.markdown('<div class="chart-title">Customers</div>', unsafe_allow_html=True)
                st.caption(f"{len(filtered)} shown, newest first. Click a row to view details; click it again to close.")
                event = st.dataframe(
                    frame,
                    hide_index=True,
                    width="stretch",
                    on_select="rerun",
                    selection_mode="single-row",
                    key=f"crm_customer_table_{ss.get('crm_table_ver', 0)}",
                )
            selected_rows = []
            try:
                selected_rows = list((event.selection or {}).get("rows") or [])
            except Exception:
                try:
                    selected_rows = list(event.selection.rows)  # type: ignore[attr-defined]
                except Exception:
                    selected_rows = []
            if selected_rows:
                idx = int(selected_rows[0])
                if 0 <= idx < len(filtered):
                    candidate = filtered[idx]
                    prev_id = ss.get("crm_passport_customer_id")
                    if prev_id == candidate.get("id"):
                        ss["crm_passport_customer_id"] = None
                        ss["crm_table_ver"] = ss.get("crm_table_ver", 0) + 1
                        st.rerun()
                    ss["crm_passport_customer_id"] = candidate.get("id")
                    selected = candidate
                else:
                    ss["crm_passport_customer_id"] = None
            else:
                # No active dataframe selection. Clear unless a matching id was
                # explicitly set (used by tests / programmatic selection).
                wanted = ss.get("crm_passport_customer_id")
                if wanted is not None:
                    selected = next((c for c in filtered if c.get("id") == wanted), None)
                    if selected is None:
                        ss["crm_passport_customer_id"] = None
                else:
                    ss["crm_passport_customer_id"] = None

        with passport_col:
            if selected is None:
                st.markdown(
                    '<div class="crm-passport-empty">'
                    '<div class="crm-passport-empty-title">No customer selected</div>'
                    '<p>Click a customer row to view their details here.</p>'
                    '</div>',
                    unsafe_allow_html=True,
                )
            else:
                with st.container(key="crm_passport"):
                    _render_customer_detail(store, plan, selected, user, sales_df=sales_df, attributions=store.list_transaction_attributions(customer_id=selected.get('id')))

    _render_receipt_matching(store, plan=plan, user=user, sales_df=sales_df, customers=customers)
    # ---- Growth features --------------------------------------------------
    if not can_growth:
        _render_locked(
            "Growth CRM features",
            "Birthday reminders, segments, copyable message templates, CSV export and "
            "notes/tags are available on Growth and Pro.",
        )
    else:
        if crm_lib.feature_enabled(plan, "birthdays"):
            st.markdown(
                '<div class="crm-section-head"><span class="eyebrow-text">Retention</span>'
                "<h2>Upcoming birthdays</h2></div>",
                unsafe_allow_html=True,
            )
            upcoming = crm_lib.upcoming_birthdays(customers, today=date.today(), days=30)
            if upcoming:
                df = pd.DataFrame([
                    {
                        "Name": row.get("name") or "",
                        "Birthday": row.get("birthday") or "",
                        "Next birthday": row.get("next_birthday") or "",
                        "Days away": row.get("days_until"),
                        "Phone": row.get("phone") or "",
                        "Email": row.get("email") or "",
                        "Discount code": row.get("discount_code") or "—",
                    }
                    for row in upcoming
                ])
                table_card(
                    "Next 30 days",
                    df,
                    caption=f"{len(upcoming)} customer(s) with a birthday in the next 30 days.",
                )
            else:
                st.info("No customer birthdays in the next 30 days.")

        if crm_lib.feature_enabled(plan, "segments"):
            st.markdown(
                '<div class="crm-section-head"><span class="eyebrow-text">Groups</span>'
                "<h2>Segments</h2></div>",
                unsafe_allow_html=True,
            )
            seg_options = crm_lib.segment_options(customers)
            seg_labels = dict(seg_options)
            seg_keys = [key for key, _ in seg_options]
            selected_segment = st.selectbox(
                "Segment",
                options=seg_keys,
                format_func=lambda key: seg_labels.get(key, key),
                key="crm_segment",
            )
            members = crm_lib.segment_customers(
                customers, selected_segment, today=date.today()
            )
            table_card(
                seg_labels.get(selected_segment, selected_segment),
                _customer_frame(members, include_notes_tags=False),
                caption=f"{len(members)} customer(s) in this segment.",
            )

        if crm_lib.feature_enabled(plan, "message_templates"):
            st.markdown(
                '<div class="crm-section-head"><span class="eyebrow-text">Outreach</span>'
                "<h2>Copyable message templates</h2></div>",
                unsafe_allow_html=True,
            )
            if not customers:
                st.info("Add at least one customer to preview a personalised message.")
            else:
                t1, t2, t3 = st.columns([1.0, 1.15, 1.15], gap="small")
                with t1:
                    template_key = st.selectbox(
                        "Template",
                        options=list(crm_lib.MESSAGE_TEMPLATES.keys()),
                        format_func=lambda key: crm_lib.MESSAGE_TEMPLATES[key]["label"],
                        key="crm_template",
                    )
                with t2:
                    template_segment = st.selectbox(
                        "Segment for message",
                        options=seg_keys,
                        format_func=lambda key: seg_labels.get(key, key),
                        key="crm_template_segment",
                    )
                segment_members = crm_lib.segment_customers(
                    customers, template_segment, today=date.today()
                )
                template_members = [
                    member for member in segment_members if bool(member.get("consent"))
                ]
                excluded_from_message = len(segment_members) - len(template_members)
                chosen = None
                with t3:
                    if not template_members:
                        st.caption(
                            "No consented customers in this segment."
                            + (
                                f" {excluded_from_message} excluded because consent is missing or withdrawn."
                                if excluded_from_message else ""
                            )
                        )
                    else:
                        member_labels = [
                            f'{member["name"]} · {member["phone"]}'
                            for member in template_members
                        ]
                        member_index = st.selectbox(
                            "Customer for message",
                            options=list(range(len(template_members))),
                            format_func=lambda index: member_labels[index],
                            key="crm_template_customer",
                        )
                        chosen = template_members[member_index]
                if excluded_from_message:
                    st.caption(
                        f"{excluded_from_message} customer(s) omitted from message templates "
                        "because consent is missing or withdrawn."
                    )
                if chosen is not None:
                    code = chosen.get("discount_code") or ""
                    status = chosen.get("discount_status") or ""
                    message = crm_lib.render_message(
                        template_key,
                        restaurant_name=restaurant.get("name") or "our restaurant",
                        customer_name=chosen.get("name") or "there",
                        offer_label=chosen.get("discount_label") or offer["label"],
                        discount_code="" if status == "redeemed" else code,
                    )
                    template_label = crm_lib.MESSAGE_TEMPLATES[template_key]["label"]
                    with st.container(
                        key=(
                            f"crm_msg_preview_{template_key}_{template_segment}_"
                            f"{chosen['id']}_{status}"
                        )
                    ):
                        st.markdown(
                            f'<div class="crm-mini-label">Message preview — '
                            f"{_esc(template_label)} (use the copy icon)</div>",
                            unsafe_allow_html=True,
                        )
                        st.code(message, language=None)
                    if status == "redeemed":
                        st.caption(
                            "This customer's code is already redeemed, so the message omits the code."
                        )

            _render_batch_outreach(
                store, customers, restaurant=restaurant, offer=offer
            )

        if crm_lib.feature_enabled(plan, "csv_export"):
            st.markdown(
                '<div class="crm-section-head"><span class="eyebrow-text">Export</span>'
                "<h2>Consented customer CSV</h2></div>",
                unsafe_allow_html=True,
            )
            export = crm_lib.export_customers_csv(
                customers, restaurant_slug=restaurant.get("slug") or restaurant["id"]
            )
            st.caption(
                f"{export['exported']} consented customer(s) ready to export; "
                f"{export['excluded']} excluded because consent is missing or withdrawn."
            )
            st.download_button(
                "Download customers CSV",
                data=export["bytes"],
                file_name=export["filename"],
                mime="text/csv",
                key="crm_csv_download",
                disabled=export["exported"] == 0,
            )

    if crm_lib.feature_enabled(plan, "automation"):
        st.markdown(
            '<div class="crm-stub"><div class="crm-locked-title">Enterprise automation — stubbed</div>'
            "<p>Scheduled campaigns, webhook delivery receipts, multi-outlet roles, "
            "automatic POS API sync and advanced rules are not active in this build. "
            "Batch sends above are manual and user-triggered only.</p></div>",
            unsafe_allow_html=True,
        )
