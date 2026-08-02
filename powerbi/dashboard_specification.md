# Power BI Dashboard Specification

8 pages, each following the same interaction contract: colour-coded legend
under every chart, labelled axes, one hover-tooltip callout anchored to a
data point, a cross-filter highlight on a selected mark, and a persistent
filter-chip row (Period / Model version / Region) in place of a static date
label. Reproducible mockups are rendered by `powerbi/Templates/render_mockups.py`
into `powerbi/Screenshots/` (clean) and `powerbi/Mockups/` (numbered
callouts) from `powerbi/Templates/pages.json`.

| # | Page | Primary question | Key visuals | Drill-through target |
|---|---|---|---|---|
| 1 | Pricing Executive Overview | Is pricing and promotion activity creating or destroying value? | Revenue/margin trend, category margin vs target, top action queue | Category Performance (page 5, filtered) |
| 2 | Promotion ROI | Which promotions pay for their own discount? | ROI distribution by band, ROI trend by month, best/worst promo types | Recommendation Review (filtered to selected promo type) |
| 3 | Incremental Uplift | How many sales would have happened anyway? | Actual vs baseline units, uplift by promo type, negative-uplift list | Promotion ROI (filtered to selected promotion) |
| 4 | Margin Impact | Where is discounting giving away margin for nothing? | Margin given up vs won by category, margin curve by discount depth | Price Elasticity (filtered to selected category) |
| 5 | Price Elasticity | How much does demand move with price, and can we trust it? | Elasticity by category heatmap, baseline vs advanced model accuracy donut | Margin Impact (filtered to selected category) |
| 6 | Customer Response | Which customers respond to being targeted? | Uplift by tier/age heatmap, treatment vs control donut, decile curve | Recommendation Review (customer segment context) |
| 7 | Recommendation Review | What should a category manager act on this week? | Priority action table, recommended vs actual discount, decision mix | Governance and Guardrails (filtered to selected decision) |
| 8 | Governance and Guardrails | Are decisions staying inside approved limits? | Breach register table, exception volume by rule, ownership bars | Data quality exception detail |

## Filters (persistent, all pages)

- **Period**: rolling 12 months / quarter / custom - implemented as a chip,
  removable, defaulting to "Latest 12mo".
- **Model version**: pins the dashboard to a specific `model_registry`
  version (default: latest causal elasticity model), so a stakeholder can
  compare "what the board saw last quarter" against current numbers.
- **Region**: All AU / VIC / NSW / QLD / SA / WA / TAS / ACT.

## Alert thresholds surfaced on-page

Each KPI card's colour follows the thresholds in `powerbi/dax_measures.md`
(green/amber/red equivalents mapped to this project's lime/amber/red
palette) - a category manager should never need to open a tooltip to know
whether a number is fine, borderline or urgent.

## Tooltip pages

Every chart's hover tooltip resolves to the metric's entry in
`docs/metrics_catalogue.md` so the same definition, threshold and owner
appears whether a user hovers a KPI card, a chart mark, or looks the metric
up in the catalogue directly.

## Mobile layout note

Pages 1 (Executive Overview) and 7 (Recommendation Review) get a
single-column mobile layout: KPI cards stack vertically, the primary
decision visual moves above the secondary chart, and the narrative card
moves to the bottom. The remaining 6 pages are desktop/tablet-oriented
analytical views not optimised for phone screens, consistent with how most
retail analytics teams actually consume this kind of detail.

## Executive vs operational narrative

- **Executive narrative** (pages 1, 4, 8): "is this creating or destroying
  value, and are we inside our limits" - minimal chart types, heavy KPI
  emphasis.
- **Operational narrative** (pages 2, 3, 5, 6, 7): "which specific
  promotion/product/customer segment needs action this week" - table and
  ranked-list heavy, built for a working session rather than a board pack.
