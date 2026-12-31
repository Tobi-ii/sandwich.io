"""Streamlit rendering for the customer CRM (presentation only).

Business rules live in ``1_Scripts/crm.py`` and persistence in
``1_Scripts/sqlite_store.py``. This module only renders the public QR signup
flow and the logged-in Customers workspace.
"""

from __future__ import annotations

import base64
from datetime import date
import html

import pandas as pd
import streamlit as st

import crm as crm_lib
from ui_components import kpi_grid, table_card


def _esc(value) -> str:
    return html.escape("" if value is None else str(value))


def _set_flash(message: str) -> None:
    st.session_state["crm_flash"] = message


def _show_flash() -> None:
    message = st.session_state.pop("crm_flash", None)
    if message:
        st.success(message)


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
            "Birthday": customer.get("birthday") or "—",
            "Consent": "Yes" if customer.get("consent") else "No",
            "Discount code": customer.get("discount_code") or "—",
            "Discount status": (customer.get("discount_status") or "—").title(),
        }
        if include_notes_tags:
            row["Notes"] = customer.get("notes") or ""
            row["Tags"] = ", ".join(customer.get("tags") or [])
        rows.append(row)
    columns = [
        "Name", "Phone", "Email", "Birthday", "Consent",
        "Discount code", "Discount status",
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


def _render_customer_detail(store, plan: str, selected: dict, user: str) -> None:
    code = selected.get("discount_code") or ""
    status = selected.get("discount_status") or ""
    label = selected.get("discount_label") or ""
    details = [
        ("Phone", selected.get("phone") or "—"),
        ("Email", selected.get("email") or "—"),
        ("Birthday", selected.get("birthday") or "—"),
        ("Marketing consent", "Yes" if selected.get("consent") else "No"),
        ("Joined", selected.get("created_at") or "—"),
        ("Discount", f"{code} · {status.title()}" if code else "No code"),
    ]
    if code:
        details.append(("Offer", label or "—"))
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
    st.markdown(
        f'<div class="crm-detail-card"><div class="crm-detail-title">{_esc(selected.get("name"))}</div>'
        f"{cells}</div>",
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


def render_customers_page(
    store,
    *,
    plan: str | None,
    user: str,
    restaurant: dict,
    public_base_url: str,
) -> None:
    """Logged-in Customers workspace with Starter/Growth gating."""
    ss = st.session_state
    _show_flash()
    offer = store.get_discount_offer()
    customers = store.list_customers()
    tier = crm_lib.plan_tier(plan)
    can_growth = crm_lib.feature_enabled(plan, "birthdays")

    st.markdown(
        f'<div class="dash-head"><span class="dash-eyebrow">Customers</span>'
        f'<div class="dash-title">{_esc(restaurant.get("name") or "Restaurant")} customer book</div>'
        f'<p class="dash-sub">{_esc(user)} &middot; {_esc(plan or "Starter")} plan &middot; '
        f"{tier.title()} CRM</p></div>",
        unsafe_allow_html=True,
    )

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
        table_card(
            "Customers",
            _customer_frame(
                filtered,
                include_notes_tags=crm_lib.feature_enabled(plan, "notes_tags"),
            ),
            caption=f"{len(filtered)} shown, newest first.",
        )
        labels = [f'{customer["name"]} · {customer["phone"]}' for customer in filtered]
        selected_index = st.selectbox(
            "View customer",
            options=list(range(len(filtered))),
            format_func=lambda index: labels[index],
            key="crm_selected_customer",
        )
        selected = filtered[selected_index]
        _render_customer_detail(store, plan, selected, user)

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
                    st.markdown(
                        '<div class="crm-mini-label">Message preview (use the copy icon)</div>',
                        unsafe_allow_html=True,
                    )
                    st.code(message, language=None)
                    if status == "redeemed":
                        st.caption(
                            "This customer's code is already redeemed, so the message omits the code."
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
            "<p>Automated WhatsApp/SMS/email sending, schedules, logs, opt-out handling, "
            "multi-outlet roles, POS/receipt linkage and advanced rules are not active in "
            "this build. No messages are sent.</p></div>",
            unsafe_allow_html=True,
        )
