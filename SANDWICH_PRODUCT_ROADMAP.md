# SANDWICH_PRODUCT_ROADMAP.md

**Where Sandwich is going, and how the current product evolves into that vision.**

| Document | Responsibility |
|---|---|
| `PRD.md` | What the current product must do and its acceptance criteria. |
| `AGENTS.md` | How an agent must work on the project. |
| `SANDWICH_PRODUCT_ROADMAP.md` | Where Sandwich is going and how the current product evolves into that vision. |
| `README.md` | Project orientation, structure and how to get started. |
| `SANDWICH_VERTICALS.md` | Industry verticals and the industry-configuration layer (restaurants as initial vertical, not the boundary). |

**Status legend (used throughout):**
- **Current** — exists and has been verified.
- **Planned** — approved for a future phase.
- **Exploratory** — potential capability requiring research or validation.
- **Out of scope** — explicitly not being developed at present.

A feature appearing in the long-term vision does **not** mean it is approved for immediate development. This document protects the current build from scope creep while ensuring today's engineering decisions do not make tomorrow's SaaS architecture unnecessarily difficult.

---

## 1. Vision & product philosophy

Sandwich should feel like a restaurant's **operating intelligence centre** — not just another dashboard showing how much money came in.

Every module answers a different business question, but they all work together:

- **Analytics** tells the owner what is happening.
- **Profitability** tells them whether the business is actually making money.
- **Operations** tells them where money and resources are being lost.
- **CRM** tells them who their customers are.
- **Marketing** helps them bring customers back and generate more sales.
- **Group Management** tells owners of multiple locations how the entire business is performing.

### The core loop

**Detect → Understand → Decide → Act → Measure.**

Example: Analytics detects Tuesday revenue declining 18% over four weeks → Profitability shows the effect on expected monthly operating profit → Customer intelligence finds 240 regular Tuesday customers who stopped visiting → Marketing launches a Tuesday-only offer to that segment → Analytics tracks redemptions and returning revenue → Overview reports whether Tuesday performance recovered.

### Eight owner outcomes

1. Understand how much money the restaurant makes.
2. Understand where the money goes.
3. Know which products and services are profitable.
4. Know who their customers are.
5. Communicate with those customers.
6. Bring customers back.
7. Compare performance across locations.
8. Make better decisions using the information Sandwich collects.

### Foundation principle

The **analytics and financial engine is the foundation**. Customer intelligence and marketing build on top of it. These capabilities create a compelling product because Sandwich will not merely tell restaurants what happened — it will help them understand what to do next.

---

## 2. The Sandwich experience — seven modules + shared platform

**Seven user-facing modules** (what restaurant owners interact with):

| # | Module | Purpose |
|---|---|---|
| 01 | **Overview** | Health of the entire business — the command centre. |
| 02 | **Analytics** | Sales, products, customers, trends. |
| 03 | **Profitability & Costs** | What the business actually earns and spends. |
| 04 | **Operations** | Inventory, waste, operational efficiency. |
| 05 | **Customers & CRM** | Understanding, acquiring and retaining customers. |
| 06 | **Marketing** | Turning customer intelligence into measurable revenue. |
| 07 | **Locations & Groups** | Managing multiple restaurants as one business. |

**Five internal engines** (underlying business capabilities that power the modules):

| Engine | Responsibility |
|---|---|
| Analytics Engine | Revenue, profit, costs, inventory and performance. |
| CRM Engine | Customers, visits, spending and preferences. |
| Marketing Engine | Campaigns, promotions and automated messaging. |
| Group Management | Multiple branches and consolidated reporting. |
| Shared data & intelligence infrastructure | Security, integrations, billing, permissions, automation. |

The seven modules are not seven independent backends. They are views over the five engines. The roadmap must not imply one service per screen.

**Shared platform capabilities** (behind the modules, not top-level navigation):

| Component | Responsibility |
|---|---|
| Data connections | Connect POS and accounting systems. |
| Data ingestion | Import CSV, Excel and API data. |
| Data validation | Detect missing, duplicated and inconsistent records. |
| Data processing | Clean and standardise incoming information. |
| Data warehouse | Store historical restaurant data. |
| Analytics engine | Calculate all business metrics consistently. |
| Reporting | Generate downloadable and scheduled reports. |
| Notifications | Deliver important alerts. |
| Authentication | Secure login and account management. |
| Permissions | Control what each user can access. |
| Tenant isolation | Keep every restaurant's data separate. |
| Audit logs | Record important account and data actions. |
| Billing | Manage subscriptions and usage. |
| Internationalisation | Support different currencies, taxes, dates and regions. |
| Integrations | Connect messaging, payments and external systems. |

**Navigation principle:** keep the interface simple. One top-level list (Overview, Analytics, Profitability & Costs, Operations, Customers & CRM, Marketing, Locations & Groups) plus Account (Data connections, Reports, Settings). Each module opens its own workspace with contextual filters, reports and drill-downs. Avoid dozens of top-level menu items.

---

## 3. Module detail

### 01 — Overview (the restaurant's command centre)

**Purpose:** Give the owner an immediate understanding of how the business is performing. First screen after login.

**Questions answered:** How much money did we make today/this week/this month? Are we doing better than last month? Are we actually profitable? What needs attention? What changed since the last visit?

**Sections:** Revenue (today/weekly/monthly), Profit (gross/operating where data supports), Expenses (total + movements), Orders (count), Average order value, Best performers, Underperformers, Alerts, Business insights.

**UX:** A clean executive briefing. Not 40 charts on one screen. Understandable in under a minute. Every major finding links to the relevant module.

### 02 — Analytics (understanding what is happening)

**Purpose:** Turn raw transactions into useful business intelligence. The analytical engine of Sandwich.

**A. Sales analytics** — revenue by day/week/month/year/hour/weekday/payment method/order type/location; transaction volume; average order value; growth/decline.

**B. Product & menu analytics** — best-sellers, top revenue generators, highest profit contribution, declining demand, frequently-purchased-together, time-of-day sellers, candidates for removal/repricing. A product that sells the most is not necessarily the product that makes the most money — make this distinction obvious.

**C. Demand & trend analytics** — slow weekdays, seasonal months, spending direction, declining popularity, sales declining despite rising transaction volume. Eventually demand forecasting (Exploratory).

**D. Payment & transaction analytics** — cash/card/transfer, discrepancies, duplicates, voids/refunds, unusual patterns, reconciliation differences between POS and accounting.

**UX:** An analyst sitting beside the owner. Every chart answers a question. Every major finding has a path to underlying transactions. Drill-down: revenue declined → Tuesday declined → beverage sales declined → inspect products and transactions.

### 03 — Profitability & Costs (understanding the money)

**Purpose:** Establish whether the restaurant is genuinely making money. Revenue ≠ profit.

**A. Revenue & income** — food, beverages, other income, discounts, refunds, taxes/service charges. Distinguish gross from net sales.

**B. Cost of goods sold** — ingredient costs, beverage costs, total COGS, gross profit.

**C. Operating expenses** — salaries/wages, rent, electricity/fuel, internet, logistics, repairs, marketing, security, cleaning, other overheads. Support categories, recurring expenses, manual entries, imported accounting records.

**D. Profit analysis** — revenue, gross profit, operating expenses, operating profit, net profit (where sufficient accounting info); gross margin, operating margin, profit per product/category/location, profit trends.

**E. Cost allocation & data confidence** — show whether a figure is Verified (from actual records), Calculated (from agreed allocation), Estimated (from incomplete information), or Not yet available. Example: "71 menu items have sufficient cost information covering ~80% of recorded menu revenue." Honesty over completeness.

**UX:** A financial controller explaining actual economics. Make assumptions visible, not hidden.

### 04 — Operations (understanding how the restaurant runs)

**Purpose:** Help the restaurant manage the resources and activities behind its sales.

**A. Inventory management** — ingredients/stock items, opening/closing stock, received, consumed, adjustments, reorder levels, stock valuation, suppliers.

**B. Purchasing & suppliers** — purchase history, supplier prices, price changes, supplier performance, frequency, outstanding orders, cost comparisons. Price changes flow into profitability to show margin effects.

**C. Waste & stock loss** — spoilage, expired, damaged, preparation waste, unexplained differences, waste cost over time.

**D. Operational efficiency** — sales per employee, labour cost % of revenue, sales per operating hour, preparation time, fulfilment time, peak-hour demand, product availability (where data exists).

**E. Stock-to-sales intelligence** — compare expected consumption (from sales) with purchased and remaining stock; highlight unexplained differences. **Requires inventory and purchasing data — a POS sales export alone cannot establish actual stock levels or wastage.**

**UX:** An operations manager's control panel.

### 05 — Customers & CRM (understanding who buys)

**Purpose:** Give restaurants ownership and understanding of customer relationships. Moves Sandwich from reporting tool to customer intelligence platform.

**A. Customer database** — per-restaurant profiles: name, phone, email, birthday, first/last visit, total visits, total spending, average spend, favourite category. Collected only with appropriate notice and consent.

**B. Customer acquisition (QR)** — QR codes on tables, receipts, packaging, flyers, promos. Customer scans → mobile page → registers → receives voucher (e.g. complimentary appetizer). Sandwich creates a profile. Consent and marketing preferences captured.

**C. Customer intelligence** — visit frequency, average/total lifetime spending, customer lifetime value, preferred products/visit periods, recency, retention, repeat purchase rate.

**D. Customer segmentation** — automatic groups (new, frequent, high-value, dormant 30 days, weekend spenders, beverage-heavy, birthdays) plus custom segments.

**Matching note:** QR-registration data and POS transaction data are different sources. Sandwich needs a reliable matching mechanism (consented phone/email or loyalty IDs).

**UX:** A digital customer book with meaningful history, not a spreadsheet of phone numbers.

### 06 — Marketing (turning intelligence into revenue)

**Purpose:** Allow restaurants to act on the intelligence Sandwich has collected.

**A. Campaign management** — birthday, welcome, win-back, weekend promotions, new menu announcements, special offers, loyalty campaigns.

**B. Audience selection** — pick an existing segment or build one (e.g. "visited ≥5 times, usually weekdays, not in last 21 days").

**C. Campaign builder** — choose type → select audience → write message → choose channel → review → schedule/send → monitor. Channels: WhatsApp, SMS, email. Requires official messaging providers, consent and opt-out handling; messaging charges transparent and potentially billed separately.

**D. Campaign analytics** — sent, delivered, opened (where supported), clicked, redeemed, returning customers, associated revenue. Distinguish attributed revenue from genuinely incremental revenue via control groups/comparisons (Exploratory).

**UX:** A marketing assistant that understands the restaurant's actual customers.

### 07 — Locations & Groups (managing multiple restaurants)

**Purpose:** Help restaurant groups manage several locations from one account.

**A. Group overview** — consolidated revenue, expenses, profitability, orders, customer activity, product performance, operational indicators.

**B. Location comparison** — side-by-side metrics per branch (revenue, orders, average order, operating margin). Identify best and worst performers.

**C. Shared management** — compare menu performance across branches, track price differences, compare supplier costs, monitor labour costs, consolidated expenses, customer retention, branch-level alerts.

**D. Permissions** — group owner (all), finance manager (financials), branch manager (their branch), marketing manager (customer/campaign), analyst (permitted reporting).

**UX:** A headquarters dashboard. Understand the whole group, then drill into a branch without losing context.

---

## 4. Capability gap table

| Capability | Current workspace | Future requirement | Module |
|---|---|---|---|
| Sales analytics | Specified | Complete | 02 |
| Profitability analysis | Specified | Complete | 03 |
| Expense intelligence | Specified | Complete | 03 |
| Inventory intelligence | Needs clarification | Full module | 04 |
| Customer CRM | Missing | Customer profiles and history | 05 |
| QR customer acquisition | Missing | Registration and lead capture | 05 |
| Marketing automation | Missing | WhatsApp, email and SMS | 06 |
| Customer segmentation | Missing | Behaviour-based segments | 05 |
| Loyalty programmes | Missing | Rewards and promotions | 06 |
| Multi-location management | Needs clarification | Restaurant groups | 07 |
| Subscription management | Missing | Basic, Standard and Pro | Platform |
| Internationalisation | Missing | Multi-currency and regional support | Platform |

---

## 5. Architecture

### Five engines + shared infra

(See Section 2.) The analytics engine must be designed so it can be **lifted out and reused** by the SaaS platform without a rewrite. Today's Fraiche implementation is the seed of that engine.

### Tenant isolation (non-negotiable)

Every restaurant must have its own **logically isolated** data environment, even when several share underlying infrastructure. Sandwich must never allow one restaurant to see another's customers, financial records or reports.

### Intelligence layer (evolving capability, not an eighth module)

The intelligence layer **connects** the five engines and eventually produces evidence-backed explanations and recommendations. It must distinguish:

- **Established facts** — directly supported by data.
- **Correlations** — observed co-movement, not proof of causation.
- **Hypotheses** — plausible explanations requiring further evidence.

It must never present an explanation as proven without sufficient evidence.

Example: Sandwich detects falling beverage sales, checks whether ingredient availability changed, examines customer purchasing behaviour, and identifies possible contributing factors — without asserting causation prematurely.

---

## 6. Two-track reality & phases

**Track A — Fraiche analytics (current):** M0–M7, Streamlit, 39-measure parity, single restaurant, 2024 baseline.

**Track B — SaaS platform (future):** multi-tenant, CRM, marketing, groups, i18n.

The current workspace is the *analytical brain* of Sandwich. Track A's analytics engine becomes a reusable component of Track B — not a rewrite.

### Phases

| Phase | Name | Scope |
|---|---|---|
| Phase 1 | Fraiche analytics implementation | M0–M7 as defined in PRD.md. |
| Phase 2 | Reusable analytics engine | Lift the analytics engine out of the Fraiche app into a reusable component. |
| Phase 3 | Multi-tenant SaaS infrastructure | Accounts, auth, subscriptions, permissions, cloud deployment, tenant isolation. |
| Phase 4 | CRM and customer acquisition | Customer records, QR acquisition, profiles, history, segmentation. |
| Phase 5 | Marketing automation | Campaign builder, official messaging integrations, automation, measurement. |
| Phase 6 | Multi-location and international expansion | Groups, consolidated reporting, regional config, broader integrations. |

### Development sequence (do not skip or reorder)

1. **Core Analytics** — Fraiche data ingestion, validation, reproducible metrics, dashboard, reporting, financial calculations.
2. **Profitability & Costs** — reliable COGS, expense allocation, margins, profit calculations.
3. **SaaS Foundation** — multi-tenant architecture, accounts, authentication, subscriptions, permissions, cloud deployment.
4. **Data Integrations** — repeatable connections to POS and accounting systems, starting with systems customers actually use.
5. **CRM** — customer records, QR acquisition, profiles, customer history, segmentation.
6. **Marketing** — campaign builder, official messaging integrations, automation, campaign measurement.
7. **Operations** — inventory, procurement, supplier costs, stock movements, wastage.
8. **Groups & Internationalisation** — multi-location management, consolidated reporting, regional configuration, broader integrations.

### Rule: do not interrupt M0–M7

The larger product roadmap guides direction; it does not interrupt the Fraiche build. No CRM before M2 parity. No premature multi-tenancy. No analytics rewrite.

---

## 6.5 Verticals (summary)

Restaurants are the **initial vertical**, not the boundary of the product. Sandwich is a modular business intelligence platform with an industry-configuration layer supporting future verticals (retail, hospitality, services, distribution, e-commerce).

Full detail: see `SANDWICH_VERTICALS.md`. Vertical expansion is **Exploratory** beyond restaurants and does not override the M0–M7 execution plan.

## 7. Non-negotiables carried forward

These are credibility foundations that survive into the SaaS. They are not optional and not Phase-1-only.

1. **Revenue is `SUM(line_total)`.** Never sum `receipt_total`.
2. **Profit is blank below 95% cost coverage.** Blank is correct; zero is a lie.
3. **A blank `unit_cost` is uncosted, not zero.**
4. **Never silently drop rows.** Count and explain every exclusion.
5. **Do not change a measure definition** without updating `PRD.md` and `0_Inputs\golden_2024.json` in the same change.
6. **Do not commit client data, the SQLite database, or screenshots with real figures.**
7. **Phase 0 is Streamlit only.** No React, auth, billing, or multi-tenancy in Phase 0.
8. **One colour per chart, peak highlighted.** No rainbow palettes, no internal chart scrollbars.
9. **Insights are deterministic.** No LLM-generated numbers in Phase 0.
10. **All calculations live in `1_Scripts\`; `3_App\` renders only.**
11. **39-measure parity** must be achieved before the analytics engine is considered validated.

---

## 8. Technical-spec additions

Cross-cutting concerns that Phase 3+ must satisfy fully, but whose **hooks** (lineage metadata, audit events, permission checks) should be designed in during Phases 1–2 so they are not bolted on later.

- **Data lineage** — knowing where every reported number originated.
- **Data quality monitoring** — identifying missing, duplicated or inconsistent transactions.
- **Reconciliation** — comparing processed results against source records.
- **Role-based access** — owner, manager, analyst permissions.
- **Audit logs** — recording changes to costs and financial assumptions.
- **Backup and recovery procedures.**
- **Performance testing** with larger datasets.
- **Deployment and update strategy.**

These matter especially once the product handles multiple restaurants' financial information.

---

## 9. Product principles and design philosophy

Every future module must follow these:

1. **Evidence before recommendations.** Show the data that supports any claim.
2. **Financial accuracy before visual sophistication.** Correct numbers beat pretty charts.
3. **No invented or unsupported metrics.** If it cannot be computed from available data, it is not shown (or is shown as unavailable).
4. **Every important insight is traceable to underlying data.**
5. **Customer data belongs to the restaurant that collected it.**
6. **Automation must be transparent and controllable.** No black-box actions.
7. **International expansion must not compromise local accounting accuracy.**

---

## 10. Intelligence layer and cross-module workflows

(See Section 5.) The intelligence layer connects information across the platform and eventually produces evidence-backed explanations and recommendations. It connects sales, costs, inventory, customers and marketing outcomes.

It must distinguish established facts from correlations and hypotheses, and must never present an explanation as proven without sufficient evidence.

---

## 11. Commercial readiness and launch criteria

A working analytics engine is not automatically a commercially deployable SaaS product. Before Sandwich becomes a commercial SaaS product, the following must exist:

- Tenant isolation and security testing.
- Subscription and billing management.
- Onboarding and self-service setup.
- Data import and integration reliability.
- Customer support and error reporting.
- Usage monitoring and infrastructure costs.
- Privacy, consent and data deletion processes.
- Documentation and operational ownership.

---

## 12. PRD relationship

- `PRD.md` remains the **authoritative source** for all 39 measure definitions.
- All 39 measures must achieve parity before the analytics engine is considered validated.
- Future implementations must preserve those definitions unless a formally documented change is approved (updating `PRD.md` and `0_Inputs\golden_2024.json` in the same change).
- **No roadmap decision can silently override the PRD.** The two documents must never become competing specifications.

---

## 13. What we will NOT do now

- No CRM before M2 parity.
- No premature multi-tenancy.
- No analytics rewrite.
- No React, auth, billing or multi-tenancy in Phase 0.
- No interruption of M0–M7.
- No client data (2025/2026) read, copied or summarised unless explicitly requested.
- No modification of frozen inputs to make tests pass.

---

## 14. Notes on figures

All currency figures in this document (e.g. ₦5,000,000 revenue, ₦2.8M gross profit) are **illustrative — fictional figures, not Fraiche data**. They exist to convey product behaviour, not to report real results. Real figures must never be committed to the repository.

---

*This document describes the destination. It does not destabilise the work already underway.*
