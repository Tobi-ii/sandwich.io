# SANDWICH_VERTICALS.md

**Industry verticals and the industry-configuration layer.**

Companion to `SANDWICH_PRODUCT_ROADMAP.md`. The roadmap defines the destination and the phases; this file defines how Sandwich expands beyond its initial vertical without becoming six separate products.

---

## 1. Core thesis

Sandwich is **not** limited to restaurants. Restaurants are the starting market, not the boundary of the product.

The underlying problem Sandwich addresses is broader: businesses generate enormous amounts of operational, financial, sales and customer data, but often lack the intelligence to turn that data into better decisions.

Restaurants are an excellent first use case because they have:

- Frequent transactions.
- Multiple products and services.
- Operating expenses and complex cost structures.
- Inventory and wastage.
- Repeat customers.
- Daily operational decisions.
- Often fragmented POS and accounting systems.

But the same fundamental problems exist in other industries.

---

## 2. Potential verticals

| # | Vertical | Examples | Key intelligence needs |
|---|---|---|---|
| 01 | Food & Hospitality (initial) | Restaurants, cafés, bars, pubs, bakeries, hotels, catering, food trucks | Menu/ingredient margins, waste, repeat visits. |
| 02 | Retail & Commerce | Supermarkets, convenience stores, fashion/electronics retailers, wholesalers, distributors | Sales, margins, stock movement, purchasing, retention. |
| 03 | Personal & Professional Services | Salons, spas, barbershops, gyms, wellness centres, repair businesses, professional services | Bookings, service profitability, frequency, employee performance, retention. |
| 04 | Accommodation & Leisure | Hotels, guesthouses, resorts, event venues, entertainment | Occupancy, bookings, revenue per available room, operating costs, customer behaviour. |
| 05 | Distribution & Supply | Wholesalers, distributors, warehouses, supply businesses | Inventory turnover, supplier performance, margins, fulfilment, logistics costs. |
| 06 | Digital & E-commerce | Online stores, subscription businesses, direct-to-consumer brands | Acquisition costs, conversion, lifetime value, recurring revenue, retention. |

---

## 3. Architectural distinction — one platform, not six products

I would **not** build six separate products under the Sandwich name. I would build **one business intelligence platform with industry-specific configurations.**

```
SANDWICH — Business Intelligence Platform (one platform, multiple industries)

Shared engines:    Analytics · Financial Intelligence · Customer Intelligence
                   Marketing · Operations · Group Management

Industry layer:    Restaurants · Retail · Hotels · Services · Distribution · E-commerce
```

The engines are shared. The metrics, workflows, integrations and terminology change according to the industry.

| Capability | Restaurant | Retail | Hotel |
|---|---|---|---|
| Revenue | Food and beverage sales | Product sales | Room and service revenue |
| Profitability | Menu margins | Product margins | Department margins |
| Inventory | Ingredients | Merchandise | Consumables |
| Customers | Diners | Shoppers | Guests |
| Operations | Kitchen and service | Stock and checkout | Occupancy and housekeeping |
| Marketing | Return visits | Repeat purchases | Repeat bookings |

Not every industry needs every capability. A hotel needs occupancy intelligence; a restaurant needs menu-cost intelligence. The platform must support those differences without forcing identical dashboards on everyone.

---

## 4. Caution

Do not attempt to serve all these industries in the first release. That would dilute the product and make the analytics engine unnecessarily complicated.

**Prove the architecture with Fraiche (restaurants), make it reusable, then expand into the next vertical based on actual customer demand.**

The ambition is to build a platform that can understand different kinds of businesses — not merely a better restaurant dashboard.

---

## 5. Relationship to the roadmap

- `SANDWICH_PRODUCT_ROADMAP.md` is the authoritative product roadmap. It defers to `PRD.md` for measure definitions.
- This file (`SANDWICH_VERTICALS.md`) defines the vertical-expansion strategy and the industry-configuration layer.
- Vertical expansion is a **Planned/Exploratory** capability, not Current scope. It does not override the M0–M7 execution plan.
- The 39-measure parity requirement is the Phase 1 (restaurant) baseline. Future verticals will get their own parity baselines, defined when that vertical is approved.

---

## 6. Status legend (same as roadmap)

- **Current** — exists and has been verified.
- **Planned** — approved for a future phase.
- **Exploratory** — potential capability requiring research or validation.
- **Out of scope** — explicitly not being developed at present.

Vertical expansion is currently **Exploratory** for verticals beyond restaurants and **Planned** for the industry-configuration layer itself (Phase 2+).
