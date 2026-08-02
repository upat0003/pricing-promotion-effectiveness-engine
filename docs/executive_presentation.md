# Executive Presentation

## One-slide summary

**The problem**: 85% of promotions in the sample analysed return less
incremental margin than the discount they cost - but aggregate margin
reporting looks healthy, so the inefficiency has stayed invisible.

**The solution**: a causal elasticity model, a customer uplift model and a
rules-based recommendation engine that separate genuine incremental sales
from discounting that would have happened anyway, with guardrails and an
audit trail built in from day one.

**The evidence**: the causal model recovers the true price elasticity to
within 0.065 on average (vs 0.904 for a naive regression that gets the sign
wrong in half the categories); the uplift model identifies a top-decile
customer segment with 15.9% predicted incremental response vs a 9.3%
campaign average.

## Slide-by-slide narrative

1. **The problem in one chart** - Pricing Executive Overview: 42.5% gross
   margin, 0.49x average promotion ROI, 85% ineffective promotions.
2. **Why the naive approach fails** - Price Elasticity: baseline model
   wrong-signed in 5/10 categories; the two-way fixed-effects model fixes
   it.
3. **Where the money is being spent** - Promotion ROI and Margin Impact:
   $41.1k discount spend, $11.7k incremental margin, $29.4k given up on
   units that would have sold anyway.
4. **What "genuinely incremental" means** - Incremental Uplift: baseline
   vs actual units during a promotion window, by promo mechanic.
5. **Who actually responds to being targeted** - Customer Response: Gold
   tier customers respond 2.8x more strongly than Bronze; top-decile
   targeting captures disproportionate value.
6. **What to do about it this week** - Recommendation Review: 178 products
   assessed, 100 high-priority actions, each with a plain-language reason.
7. **How this stays inside guardrails** - Governance and Guardrails: 0
   high-severity breaches, full audit trail, 42 registered experiments all
   statistically significant.

## Five-minute walkthrough script

> "Let me show you a real problem this business has: we run promotions
> constantly, but we've never had a reliable way to tell which ones are
> actually making us money.
>
> Start here, on the executive page. Gross margin looks fine - 42.5%,
> comfortably above target. But look at promotion ROI: 49 cents of
> incremental margin for every dollar of discount. And 85% of the 400
> promotions we evaluated ran below break-even. That's the gap between
> 'margin looks healthy' and 'we're leaving money on the table' - and it's
> been invisible because nobody was measuring incrementality properly.
>
> Here's why it was invisible. This is the naive way most teams estimate
> price sensitivity - just regress sales on price. Look at this: the sign
> is wrong in half our categories. Higher price appears to correlate with
> higher sales, which makes no economic sense - it's confounded by
> seasonality and promotional timing. This page over here is the fix: a
> two-way fixed-effects model that controls for the product's own baseline
> and the calendar. Same data, correct sign in all ten categories, and
> within about six hundredths of the true elasticity we know we simulated.
>
> Now the uplift side. Not every customer responds the same way to being
> targeted. Gold-tier loyalty customers respond almost three times as
> strongly as Bronze. If we target our top decile by predicted uplift
> instead of blasting everyone, we get 16% incremental response instead of
> 9% - for a fraction of the contact cost.
>
> Put it together and you get this page: 178 products assessed, 100 flagged
> high priority, each with a plain-language reason tied straight back to the
> ROI and elasticity numbers - not a black box.
>
> And finally, none of this runs without guardrails. Every recommendation
> is checked against a margin floor and a discount ceiling before it can
> auto-approve. Every override a category manager makes is logged with a
> reason. Every marketing campaign is run as a real randomised experiment,
> not just eyeballed - and all 42 we ran this period were statistically
> significant.
>
> That's the pitch: turn 'we think this promotion worked' into 'here's the
> incremental margin it generated, here's the guardrail it passed, and
> here's who approved it.'"
