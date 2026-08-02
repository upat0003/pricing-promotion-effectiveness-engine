# Data Catalogue

Authoritative list of datasets in the pricing and promotion effectiveness
engine, their layer, owner and sensitivity. Column-level detail lives in
`docs/data_dictionary.md`; this catalogue is the "what exists and who owns
it" index a new analyst or auditor should start from.

| Dataset | Layer | Grain | Owner | Sensitivity | Refresh |
|---|---|---|---|---|---|
| products, categories | Bronze/Silver/Gold | 1 row per SKU / category | Merchandising | Internal | Weekly |
| stores | Bronze/Silver/Gold | 1 row per store | Store Operations | Internal | On change |
| customers | Bronze/Silver/Gold | 1 row per customer | CRM / Loyalty | **Confidential (PII)** | Daily |
| prices | Bronze/Silver/Gold | 1 row per product price change | Pricing | Internal | On change |
| costs | Bronze/Silver/Gold | 1 row per product cost change | Finance | Confidential | On change |
| promotions | Bronze/Silver/Gold | 1 row per promotion | Trade Marketing | Internal | Weekly |
| markdowns | Bronze/Silver/Gold | 1 row per markdown event | Category Management | Internal | Weekly |
| competitor_prices | Bronze/Silver | 1 row per product/competitor/date | Competitive Intelligence | Internal | Weekly |
| inventory | Bronze/Silver | 1 row per product/store/week | Supply Chain | Internal | Weekly |
| transactions | Bronze/Silver/Gold | 1 row per basket line | POS / Ecommerce | **Confidential (PII via customer_id)** | Daily |
| campaign_exposure | Bronze/Silver | 1 row per customer/campaign | Marketing Science | **Confidential (PII)** | Per campaign |
| coupons | Bronze/Silver | 1 row per coupon issued | Marketing Science | Confidential | Per campaign |
| sales_outcomes | Bronze/Silver | 1 row per product/store/week | Finance (POS extract) | Internal | Daily |
| margins | Bronze/Silver | 1 row per product/store/week | Finance | Confidential | Weekly |
| gold_promotion_performance, gold_cannibalisation_report | Gold (feature) | 1 row per promotion / promotion-sibling | Pricing Analytics | Internal | Per pipeline run |
| powerbi/data/*.csv | Serving | Dashboard-ready extracts | Pricing Analytics | Internal (aggregated) | Per pipeline run |

## Critical data elements (CDEs)

Fields whose error directly changes a pricing or promotion decision, and
therefore carry the tightest data-quality rules (see
`governance/data_quality_rules.yml`):

- `transactions.unit_price_paid`, `transactions.quantity` - revenue and margin roll up from these
- `costs.unit_cost` - drives every margin and elasticity calculation
- `promotions.discount_depth_pct`, `promotions.approval_status` - drives guardrail checks
- `campaign_exposure.group` (treatment/control) - drives uplift model validity
- `products.category_id` - drives elasticity segmentation

## Business glossary

| Term | Definition |
|---|---|
| Baseline units | Estimated units that would have sold without a promotion, taken from the four weeks immediately before it started |
| Incremental units | Actual units sold during a promotion minus baseline units |
| Promotion ROI | Incremental gross margin divided by promotion cost (margin given up on non-incremental units) |
| Cannibalisation | Sales lost by a category sibling because a related product was promoted instead |
| Price elasticity | Percentage change in units sold for a 1% change in price |
| CATE | Conditional average treatment effect - the customer-level uplift a targeting model predicts |
| Guardrail | A hard operating limit (margin floor, discount ceiling, fairness dispersion) that a recommendation must satisfy before auto-approval |
| Override | A category manager's decision not to action a recommendation, captured with a reason code |
