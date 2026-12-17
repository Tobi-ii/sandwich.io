# SANDWICH UI/UX IMPLEMENTATION BLUEPRINT

**Document type:** Product design and implementation specification  
**Product:** Sandwich  
**Initial vertical:** Restaurant analytics  
**Current implementation:** Streamlit analytics application  
**Status:** Design specification — implementation subject to existing project milestones

---

## 1. Objective

Transform the existing Sandwich interface from a functional analytics prototype into a polished, coherent business intelligence application.

The redesign must improve:

- Visual hierarchy and readability.
- Navigation and information architecture.
- Data upload and validation experience.
- Dashboard comprehension.
- Filter usability.
- Chart presentation.
- Financial data transparency.
- Consistency across all screens.

The interface should communicate that Sandwich is a business intelligence product, not simply a CSV uploader with charts.

### Core product experience

The user should be able to:

1. Upload business data.
2. Understand whether the data is valid.
3. Identify issues requiring attention.
4. Supply missing financial information.
5. Explore business performance.
6. Understand what the available data does and does not establish.

### Non-negotiable implementation constraints

1. Preserve all existing analytics calculations.
2. Preserve the authoritative 39-measure definitions in `PRD.md`.
3. Do not change revenue, cost allocation, profitability or gating logic for presentation purposes.
4. Do not weaken duplicate detection or data-quality validation.
5. Do not silently discard invalid records.
6. Do not modify frozen input files.
7. Do not introduce unsupported financial metrics.
8. Do not expose raw JSON or internal processing objects as the primary user experience.
9. Do not introduce CRM, marketing or multi-tenancy functionality into this implementation.
10. Do not interrupt the existing M0–M7 milestone sequence.

The UI redesign must be a presentation and interaction improvement over the existing analytical engine.

---

# 2. Design direction

## 2.1 Product personality

Sandwich should feel:

- Intelligent.
- Clear.
- Dependable.
- Modern.
- Professional.
- Approachable.

It should not feel:

- Like a generic Streamlit application.
- Like an accounting spreadsheet.
- Like a restaurant ordering application.
- Overly decorative or colourful.
- Like a complicated enterprise ERP.

The design should prioritise comprehension over decoration.

## 2.2 Visual design system

### Colour palette

Use a restrained single-accent design system.

| Token | Suggested value | Usage |
|---|---|---|
| Primary text | `#252A35` | Headings and important figures |
| Secondary text | `#667085` | Descriptions and supporting labels |
| Main background | `#FFFFFF` | Main application surface |
| Secondary background | `#F7F8FA` | Sidebar and grouped surfaces |
| Border | `#E5E7EB` | Dividers and component outlines |
| Brand accent | `#D94B42` | Primary actions and active states |
| Success | `#16845B` | Successful validation |
| Warning | `#B7791F` | Incomplete or uncertain data |
| Error | `#C03939` | Blocking errors |
| Chart neutral | `#8A9AAF` | Ordinary chart series |
| Chart highlight | `#D94B42` | Meaningful highlighted observations |

The accent colour is provisional. Keep it centralised in design tokens so it can be changed without modifying individual components.

Do not use the accent colour on every component.

### Colour usage rules

- Most surfaces should remain neutral.
- Accent colour should identify active navigation, primary actions and selected meaningful chart observations.
- Red must not automatically mean a negative financial result.
- Green must not imply profitability unless the underlying data supports it.
- Warning states must be visually distinct from errors.
- Never communicate status through colour alone; always include text or an icon.

### Typography

Use a modern sans-serif font such as Inter, if supported by the existing application environment.

| Element | Suggested size | Weight |
|---|---:|---|
| Page title | 28–32px | 650–700 |
| Section heading | 18–20px | 600 |
| KPI value | 30–36px | 500–600 |
| KPI label | 13–14px | 400–500 |
| Body text | 14–15px | 400 |
| Supporting text | 12–13px | 400 |
| Navigation | 14px | 500 |

Use consistent line heights and avoid excessively bold text.

### Spacing

Adopt a consistent 4px-based spacing scale.

- 4px: compact icon spacing.
- 8px: related elements.
- 12px: compact component spacing.
- 16px: normal component spacing.
- 24px: section spacing.
- 32px: major content separation.
- 40–48px: page-level spacing.

### Surfaces

Use:

- White or near-white backgrounds.
- Subtle borders.
- Small corner radii, approximately 8–12px.
- Minimal shadows.
- Consistent card padding.

Avoid turning every piece of information into a card. Cards should group information that belongs together.

---

# 3. Application layout

## 3.1 Desktop layout

The desktop application should have three primary structural areas:

1. Application navigation.
2. Main content.
3. Contextual filtering.

Recommended arrangement:

- A compact navigation sidebar or top-level navigation system.
- A flexible main content area.
- Filters accessible through a collapsible panel or drawer.

Do not permanently dedicate a large percentage of the screen to filters.

### Recommended dimensions

| Element | Target |
|---|---|
| Navigation sidebar | 220–240px |
| Main content | Flexible |
| Main content maximum width | 1440px |
| Main horizontal padding | 32px |
| Main vertical padding | 24–32px |
| Filter drawer | 300–340px |
| KPI grid | Four columns on wide desktop |

The application must adapt to smaller screens without horizontal overflow.

## 3.2 Application header

The header should contain:

- Sandwich logo and wordmark.
- Current workspace or business name, when available.
- Current page context.
- Filter access.
- Relevant account or application controls.

The Sandwich symbol should be the two triangular halves of a diagonally cut sandwich, with the wordmark centred underneath in the standalone brand lockup.

Do not use the logo as a large decorative element on every page.

## 3.3 Navigation structure

For the current restaurant analytics application, use:

1. Overview
2. Sales
3. Products
4. Trading
5. Payments
6. Profitability

Mapping from existing pages:

| Existing navigation | New navigation |
|---|---|
| Overview | Overview |
| Sales | Sales |
| Menu | Products |
| Trading | Trading |
| Payments | Payments |
| Profit | Profitability |
| Dish Focus | Products, with a relevant focused view |

Do not remove analytical functionality simply because a navigation label changes.

All existing functionality must remain accessible.

Use a clear active state. Navigation should not depend on colour alone.

---

# 4. Screen 01 — Data upload

## Purpose

Make it obvious what data the user should provide, how to provide it and what will happen next.

The current upload screen is too sparse and exposes too little guidance.

## 4.1 Page structure

Recommended layout:

**Page heading**

Import your business data

Supporting text:

Upload a supported sales export to begin understanding your business performance.

**Step indicator**

1. Upload
2. Validate
3. Complete business information
4. Explore

The step indicator should reflect actual application progress, not pretend that a step has completed.

**Data source selection**

Separate the source system from the data type.

Example:

- Source system: QuickBooks.
- Data type: Sales transactions.

The application must only display supported source/data combinations.

Do not imply that every QuickBooks export is automatically a POS export.

The interface must accurately describe the supported input schema and the actual processing performed by the loader.

## 4.2 Upload component

Create a prominent upload surface.

Required features:

- Drag-and-drop support where available.
- Browse files action.
- Supported file types.
- Maximum file size.
- Selected filename.
- File size.
- Remove/replace file action.
- Upload progress where applicable.

Example copy:

**Upload your sales data**

Drag your CSV file here or browse your computer.

Supported format: CSV

Only display file-size limits that match the actual backend configuration.

## 4.3 Upload states

Implement the following states:

| State | User experience |
|---|---|
| Empty | Upload instructions and supported format |
| Selected | Filename, size and remove option |
| Uploading | Progress indicator |
| Accepted | Confirmation that the file was received |
| Validating | Processing indicator |
| Valid | Validation summary |
| Warning | Data accepted, with issues requiring attention |
| Failed | Clear explanation and recovery action |

Do not confuse successful file reception with successful data validation.

## 4.4 Validation summary

Replace the raw JSON display with a readable validation summary.

Example presentation using the existing 2024 dataset:

- Sales records: 33,222.
- Recorded revenue: ₦99,142,030.
- Receipts: 9,267.
- Trading days: 353.
- Date range: 4 January – 23 December 2024.

These are reference values from the existing screenshot, not hardcoded dashboard values.

The interface must use actual validation results.

### Data quality section

Show:

- Duplicate records detected.
- Missing required fields.
- Invalid dates.
- Unrecognised categories.
- Invalid monetary values.
- Other validation warnings returned by the existing engine.

Each warning should have:

- A clear description.
- Severity.
- Affected record count, where available.
- An explanation.
- An available review or recovery action.

For example:

**18 potential duplicate rows detected**

Some records may represent duplicate transactions. Review the affected records before relying on the resulting analysis.

Do not automatically remove them merely to produce a cleaner dashboard.

### Technical details

Raw JSON may be available inside an expandable developer diagnostics section, but it must not be the primary user-facing presentation.

Do not remove diagnostic information needed for development or troubleshooting.

## 4.5 Next action

After validation, display the next available action.

Examples:

- Review data quality.
- Add operating expenses.
- Add product costs.
- Continue to Overview.

Only show actions supported by the current application state.

---

# 5. Screen 02 — Overview dashboard

## Purpose

The Overview should give the business owner a quick understanding of business performance.

The user should be able to understand the important information within approximately 30–60 seconds.

## 5.1 Page hierarchy

The page should follow this order:

1. Page heading and reporting period.
2. Active filter summary.
3. Key performance indicators.
4. Financial data completeness.
5. Business insights.
6. Revenue trend.
7. Supporting performance breakdowns.

Do not place the most important financial qualification below a large chart.

## 5.2 Header

Example:

**Overview**

Understand how your business performed across the selected period.

Display:

- Reporting period.
- Last successful data refresh, if available.
- Filter control.

## 5.3 KPI cards

Use a responsive four-column KPI grid on wide desktop.

Initial KPIs:

| KPI | Supporting information |
|---|---|
| Revenue | Total recorded sales |
| Receipts | Number of receipts |
| Average ticket | Average revenue per receipt |
| Revenue per trading day | Revenue divided by trading days |

Reference values from the screenshot:

| KPI | Value |
|---|---:|
| Revenue | ₦99,142,030 |
| Receipts | 9,267 |
| Average ticket | ₦10,698 |
| Revenue per trading day | ₦280,856 |

Use the authoritative analytical measures rather than reimplementing calculations in UI code.

### KPI design

Each card should contain:

- Small descriptive label.
- Prominent value.
- Optional comparison with a valid previous period.
- Optional supporting explanation.

Do not invent comparisons.

If comparison data is unavailable, omit the comparison rather than displaying an unsupported percentage.

## 5.4 Financial completeness indicator

This must be prominent.

The existing screenshot reports:

**Cost data incomplete: 0% of revenue costed.**

This qualification must not be buried in ordinary body text.

Create a financial data completeness component.

Example:

**Financial data completeness**

0% of revenue costed

Cost information is currently insufficient to establish profitability.

Display the percentage and a progress indicator where appropriate.

Important:

- Revenue remains visible.
- Cost coverage must use the existing authoritative calculation.
- Profitability must remain gated according to the PRD.
- Do not display estimated profit as verified profit.
- Do not make profit available merely because the UI has a card for it.

The visual component must reflect the actual gating state.

## 5.5 Business insights

Create a section titled:

**What stands out**

Use concise insight cards or rows.

Existing screenshot examples:

- Top dish: Fisherman Soup.
- Best weekday: Saturday.
- Peak hour: 8pm.

Each insight should explain the underlying observation.

Example:

**Saturday is the strongest trading day.**

Saturday records the highest revenue per trading day in the selected period.

Supporting explanation:

Based on recorded sales data. This does not establish the cause of the difference.

Insights must be generated from deterministic, existing analytical results.

Do not introduce speculative AI explanations.

## 5.6 Revenue trend chart

Chart title:

**Revenue per trading day**

Supporting text:

Average revenue generated per trading day across the selected months.

Requirements:

- Display months in chronological order.
- Use consistent currency formatting.
- Include a clear y-axis label.
- Provide tooltips with exact values.
- Use a neutral colour for ordinary observations.
- Highlight the peak month only when the underlying result establishes it.
- Explain why a month is highlighted.
- Support missing months correctly.
- Respect active filters.

Do not sort months by revenue.

For the existing screenshot, September is highlighted as the peak. This should only be retained if the current data and measure confirm that result.

Avoid excessive chart whitespace.

## 5.7 Additional overview sections

Where supported by existing measures, include:

- Revenue by category.
- Sales by day of week.
- Sales by trading hour.
- Top products.
- Payment distribution.

Do not overload the first viewport.

Detailed analysis belongs in the relevant navigation sections.

---

# 6. Screen 03 — Global filtering system

## Purpose

Allow users to control the reporting context without sacrificing the main analytical workspace.

The existing filter sidebar consumes too much space and displays large, visually dominant selected-value chips.

## 6.1 Default behaviour

Filters should be collapsed by default on the Overview.

Provide a visible Filters control showing the number of active filters.

Example:

Filters · 3 active

Clicking it opens a side drawer or collapsible panel.

## 6.2 Supported filter groups

Preserve the existing filter capabilities:

- Month.
- Category.
- Payment.
- Daypart.

Only add additional filters if they already exist and are supported by the analytical model.

## 6.3 Filter interface

Use compact controls:

- Searchable multi-select for categories.
- Searchable multi-select for months where appropriate.
- Multi-select for payment methods.
- Multi-select for dayparts.

Avoid displaying every selected value as a large red chip.

When many values are selected, display a compact summary:

Categories: All 8 selected

or:

Categories: Drinks, Local Meals + 4 more

## 6.4 Filter actions

Provide:

- Apply filters, if the application uses deferred application.
- Clear all.
- Close.
- Clear individual selections.
- Active-filter summary.

The implementation must preserve the current filter semantics and session behaviour.

Do not change how the existing measures interpret filters.

## 6.5 Filter persistence

Filters should remain consistent when navigating between analytical pages, subject to the current application architecture.

A user should not have to reapply the same reporting period on every page.

Avoid stale filters after a new upload or a change in dataset.

---

# 7. Screen 04 — Sales

## Purpose

Allow users to understand sales performance and investigate changes.

Suggested sections:

1. Sales summary.
2. Revenue trend.
3. Revenue by category.
4. Revenue by transaction or receipt.
5. Sales detail table.

### Required interaction

Users should be able to move from a high-level figure to the underlying breakdown where supported.

Example:

Revenue → Month → Category → Product → Transaction.

The actual drill-down must be supported by the available data model.

### Table requirements

- Readable column headers.
- Proper currency formatting.
- Search and sorting where appropriate.
- Pagination for large datasets.
- Clear empty states.
- Consistent date formatting.

Do not load tens of thousands of rows into a visually overwhelming table by default.

---

# 8. Screen 05 — Products

Rename the current Menu and Dish Focus experience into a coherent Products section.

Suggested subsections:

- Product performance.
- Best sellers.
- Underperforming products.
- Category performance.
- Product revenue contribution.

Where cost data exists, show product profitability according to the authoritative measures.

Where cost data is incomplete, show that limitation.

Do not confuse high revenue with high profitability.

Product rankings should use the intended analytical measures and retain their existing definitions.

---

# 9. Screen 06 — Trading

Purpose:

Help business owners understand when the business performs best.

Suggested sections:

- Revenue by weekday.
- Revenue by trading hour.
- Revenue by daypart.
- Trading-day performance.
- Peak trading periods.

Charts should have meaningful labels and consistent scales.

Clearly distinguish:

- Total revenue.
- Average revenue per trading day.
- Number of trading days.

These metrics answer different questions and must not be visually conflated.

---

# 10. Screen 07 — Payments

Purpose:

Understand how customers pay and how recorded payments are distributed.

Suggested sections:

- Revenue by payment method.
- Payment method share.
- Payment trends.
- Payment transaction detail.

Use the actual payment fields and existing measure definitions.

Do not imply successful bank settlement or reconciliation from POS payment records alone.

Where settlement information is unavailable, explain the limitation.

---

# 11. Screen 08 — Profitability

This section must respect the financial completeness and cost-coverage logic in the PRD.

Suggested sections:

- Revenue.
- Cost of goods sold.
- Gross profit.
- Operating expenses.
- Operating profit.
- Net profit, only where supported.
- Product-level profitability.
- Cost coverage.

### Financial data states

Every financial figure should be presented with an appropriate confidence or availability state.

Possible labels:

- Verified.
- Allocated.
- Estimated.
- Incomplete.
- Unavailable.

These labels must reflect actual data provenance and calculation rules.

Do not assign confidence labels arbitrarily.

### Profit gating

Profitability must remain unavailable when the existing gating rules say it is unavailable.

The UI must explain why.

For example:

**Profitability is not yet available.**

Additional cost information is required before Sandwich can calculate a sufficiently supported profitability result.

Never replace an unavailable figure with zero.

Zero and unavailable are not equivalent.

---

# 12. Chart design standards

All charts must follow a consistent presentation system.

### General rules

- Every chart has a descriptive title.
- Add explanatory subtitles where the measure needs clarification.
- Include currency units where applicable.
- Use chronological ordering for time-series charts.
- Use tooltips for precise values.
- Avoid unnecessary legends.
- Avoid 3D charts.
- Avoid excessive gridlines.
- Do not use multiple colours without analytical meaning.
- Highlight only meaningful observations.

### Chart types

| Analytical question | Suggested chart |
|---|---|
| How does revenue change over time? | Line chart |
| Which categories contribute most? | Horizontal bar chart |
| Which products perform best? | Horizontal bar chart |
| How does performance differ by weekday? | Bar chart |
| When is the business busiest? | Hourly bar chart or heatmap |
| How are payments distributed? | Bar chart, or simple share chart |
| How does profitability change? | Line chart, where data supports it |

Use chart types based on the analytical question, not decoration.

---

# 13. Empty, loading and error states

Every page and component must handle the following states:

### Empty state

Explain what is missing and what the user can do next.

Example:

No sales data is available for this period.

Try changing your filters or uploading another supported dataset.

### Loading state

Use restrained progress indicators.

Avoid blocking the entire interface unnecessarily.

### Error state

Explain:

- What failed.
- Whether any data was saved.
- What the user can do next.

Never show an unhandled Python traceback to an ordinary business user.

Keep technical diagnostics available for developers.

### Partial data state

This is especially important.

A dataset can be usable for sales analysis while incomplete for profitability.

The interface must communicate that difference.

Do not treat the entire dataset as invalid simply because one analytical area lacks information.

---

# 14. Responsive behaviour

The application must work across desktop, tablet and mobile widths.

### Desktop

- Full navigation.
- Four-column KPI layout where space allows.
- Collapsible filter drawer.
- Large analytical charts.

### Tablet

- Reduced navigation footprint.
- Two-column KPI layout.
- Filters presented in a drawer.
- Charts resized to fit.

### Mobile

- Compact navigation or menu.
- Single-column KPI cards.
- Full-width charts with readable labels.
- Filters accessible through a dedicated panel.
- Tables horizontally scrollable or presented in a more suitable compact format.

Never allow the filter panel to permanently consume the main viewing area on small screens.

---

# 15. Component architecture

Create reusable presentation components rather than implementing every screen independently.

Suggested component responsibilities:

| Component | Responsibility |
|---|---|
| AppShell | Overall application structure |
| AppNavigation | Navigation and active page |
| PageHeader | Page title and supporting context |
| FilterTrigger | Filter access and active count |
| FilterPanel | Filter selection and actions |
| KpiCard | Metric presentation |
| KpiGrid | Responsive KPI arrangement |
| DataStatus | Data completeness and quality status |
| ValidationSummary | Upload validation results |
| QualityIssue | Individual data-quality issue |
| InsightItem | Deterministic business insight |
| ChartContainer | Consistent chart presentation |
| EmptyState | No-data presentation |
| LoadingState | Processing presentation |
| ErrorState | Error and recovery presentation |
| DataTable | Standardised data tables |

Component names are suggestions. Follow the existing repository conventions where appropriate.

### Separation of concerns

Keep these concerns separate:

1. Analytical calculations.
2. Data validation.
3. Application state.
4. Presentation components.
5. User interaction.

The presentation layer should consume existing calculated results.

It must not independently recreate financial calculations.

---

# 16. Technical implementation instructions

Before making changes, the implementation agent must:

1. Read `AGENTS.md`.
2. Read `PRD.md` in full.
3. Read `README.md`.
4. Inspect the existing application structure.
5. Identify the current page routing and state-management approach.
6. Identify the analytical functions used by each page.
7. Identify the existing validation and error-handling behaviour.
8. Identify the current charting and component libraries.
9. Record which existing UI functionality must be preserved.

Do not assume that the screenshots represent the complete application.

### Implementation approach

Prefer incremental changes.

- Reuse existing analytical outputs.
- Reuse existing filter state where possible.
- Centralise design tokens.
- Build shared components.
- Avoid unnecessary dependencies.
- Avoid introducing a frontend framework rewrite.
- Keep the current application architecture unless there is a documented technical reason to change it.

If the existing Streamlit application can implement the design adequately, retain Streamlit.

Do not migrate to React or another frontend framework as part of this UI redesign.

### Testing

Test:

- Upload acceptance.
- Upload failure.
- Validation warnings.
- Duplicate detection.
- Empty datasets.
- Missing months.
- All filter combinations.
- Filter persistence.
- Currency formatting.
- Large data tables.
- Chart ordering.
- Financial completeness indicators.
- Profitability gating.
- Existing analytical outputs.

Compare analytical outputs before and after the redesign.

They must remain identical for equivalent inputs and filters.

---

# 17. Acceptance criteria

The redesign is complete only when the following conditions are met.

## Visual

- [ ] Consistent typography and spacing.
- [ ] Centralised colour tokens.
- [ ] Consistent navigation.
- [ ] Clear visual hierarchy.
- [ ] No unnecessary decorative elements.
- [ ] Responsive layout.

## Upload and validation

- [ ] Upload instructions are clear.
- [ ] Source system and data type are distinguished.
- [ ] Upload states are visible.
- [ ] Validation results are human-readable.
- [ ] Duplicate warnings remain visible.
- [ ] Raw JSON is not the primary user-facing result.
- [ ] The next action is clear.

## Dashboard

- [ ] KPI hierarchy is clear.
- [ ] Financial completeness is prominent.
- [ ] Charts are chronological where appropriate.
- [ ] Chart units and tooltips are clear.
- [ ] Insights have supporting explanations.
- [ ] Unsupported comparisons are omitted.

## Filters

- [ ] Filters are collapsible.
- [ ] Active-filter count is visible.
- [ ] Selected values do not overwhelm the interface.
- [ ] Clear/reset behaviour works.
- [ ] Filters remain consistent across pages.
- [ ] Existing filter semantics are preserved.

## Analytics integrity

- [ ] All 39 authoritative measures remain unchanged.
- [ ] Existing validation rules remain intact.
- [ ] Revenue calculations remain unchanged.
- [ ] Profitability gating remains unchanged.
- [ ] No silent row drops.
- [ ] Frozen inputs remain untouched.
- [ ] Analytical outputs match the pre-redesign baseline.

---

# 18. Implementation sequence

Implement in this order:

**Phase 1 — Design foundation**
- Establish design tokens.
- Establish application shell.
- Establish navigation.
- Establish typography and spacing.

**Phase 2 — Upload experience**
- Redesign upload page.
- Implement clear upload states.
- Redesign validation summary.
- Preserve diagnostics.

**Phase 3 — Overview**
- Redesign KPI presentation.
- Add financial completeness component.
- Redesign insights.
- Correct chart presentation.

**Phase 4 — Filters**
- Implement collapsible filter experience.
- Improve multi-select presentation.
- Preserve filter semantics.

**Phase 5 — Analytical pages**
- Standardise Sales.
- Standardise Products.
- Standardise Trading.
- Standardise Payments.
- Standardise Profitability.

**Phase 6 — Quality assurance**
- Test responsive behaviour.
- Test application states.
- Compare analytical outputs.
- Verify all acceptance criteria.

Do not begin a later phase if an earlier phase introduces regressions.

---

# 19. Out of scope

This specification does not authorise:

- CRM implementation.
- Marketing automation.
- Multi-location management.
- Multi-tenant SaaS architecture.
- New financial calculations.
- New analytical measures.
- A change to the underlying data model.
- A migration away from Streamlit.
- Changes to the frozen 2024 inputs.
- Changes to M0–M7 milestone requirements.

These remain separate product or engineering decisions.

---

# 20. Final product standard

The finished experience should make a business owner feel that Sandwich has organised their business information and made it easier to understand.

The interface should answer three questions:

1. **What is happening?** — Performance and metrics.
2. **What does the data tell us?** — Insights and explanations.
3. **What needs attention?** — Missing information, risks and opportunities.

The design must never make uncertain information look certain.

The analytical engine establishes the truth. The interface makes that truth understandable.

**Implementation principle: Improve the experience without compromising the integrity of the numbers.**