# Business Interview Guide

How to explain this project to a hiring manager or panel focused on
commercial/business outcomes rather than the technical build.

## The 30-second version

"I built a system that tells a retailer which promotions are actually
making them money versus which ones are just discounting sales that would
have happened anyway - and I proved it works by simulating a realistic
retail dataset with a known ground truth, then showing the models recover
that truth."

## Questions you should be ready for

**"What business problem does this solve?"**
Retailers run promotions constantly but usually judge them on "did volume
go up," which can't distinguish incremental sales from cannibalised or
pulled-forward demand. In the sample data, 85% of promotions run below
break-even once you net out what would have sold anyway - that's real
margin being given away without anyone noticing, because aggregate margin
reporting still looks fine.

**"How would you measure the value of this project?"**
Five ways, all tied to a specific baseline and target in `docs/business_case.md`:
promotion ROI (+5-10% relative), gross margin (+2-5pp), ineffective
promotion rate (-10pp), unnecessary discounting (targeted reduction via the
margin-maximising discount recommendation), and pricing decision speed
(same-day auto-approval for low-risk recommendations vs ad hoc manual
review today).

**"Why should a category manager trust a model's recommendation?"**
They don't have to trust it blindly - every recommendation carries a
plain-language rationale tied to the actual ROI and elasticity numbers
behind it, low-priority items auto-approve but everything else needs human
sign-off, and every override is logged with a reason code so the business
can see if a specific rule is routinely being worked around rather than
the model being wrong.

**"What guardrails stop this from making a bad pricing call?"**
A margin floor, a discount ceiling, a promotion ROI floor, and a fairness
check on price dispersion across regions - all defined once in
`configs/config.yml` so operations and governance can change a threshold
without touching model code, all checked automatically before a
recommendation can auto-approve.

**"How do you know the customer targeting isn't wasting marketing spend?"**
Every targeted campaign is run as a proper randomised treatment/control
test, not just a before/after comparison - 42 campaigns were registered as
experiments in the sample period and all 42 were statistically significant
at 95% confidence. The uplift model then finds which customer segments are
worth targeting at all: Gold-tier loyalty customers respond nearly three
times as strongly as Bronze, so the same campaign budget can be
concentrated where it actually moves the needle.

**"What would you tell an executive who says 'our margins already look
fine, why do we need this'?"**
That's exactly the trap the project is built to catch. Margin percentage
can look healthy in aggregate while a material share of the discount
budget is being spent on volume that was never at risk - the two numbers
tell different stories, and only one of them is visible in a standard
finance report.

**"What's the realistic limitation here?"**
The customer-targeting model only has demographic features to work with in
this build (loyalty tier, age, region) - its lift over random targeting is
real but modest, and richer behavioural data would sharpen it further.
That's stated plainly in the model card rather than glossed over, which is
itself part of how I'd want a model presented to a business stakeholder.
