---
name: paywall-decision-review
description: Decide whether to ship, hold, or roll back a paywall or pricing change, using net revenue per visitor, cohort maturity, and guardrail metrics instead of raw conversion lift. Use when reviewing a paywall A/B test, a price change, a trial-length change, or a paywall rollout that someone wants to call early.
tags: [pricing, paywall, experimentation, subscriptions, product-analytics, mobile, revenue]
---

## Overview

Paywall tests get called wrong in two directions. Teams ship a 3% conversion lift that was noise and lose money for a quarter. Or they sit on a real win for six weeks because nobody trusted the dashboard.

This skill forces one decision, backed by money. It converts every result into net revenue per paywall viewer, checks whether the cohort is old enough to read, checks the guardrails that paywall tests usually break, and then returns ship, hold, or roll back with the dollar figure attached.

The core move: conversion rate is not the metric. Net revenue per paywall viewer is. A variant that lifts trial starts 18% and drops trial-to-paid 6 points is a wash, and a wash that ships is still a cost.

## Usage

Use it when:

- A paywall A/B test has run and somebody wants a call on it.
- A price change is proposed, raised, lowered, localized, or moved between tiers.
- Trial length, hard paywall versus soft paywall, or onboarding placement is changing.
- A rollout is live at 10% or 50% and you need a hold-or-expand decision.
- Revenue moved after a release and nobody knows which change caused it.
- You are writing the pre-registration doc before a test starts, which is the best time to use this.

Do not use it when:

- You have fewer than 2 weeks of data on a trial-based product. Read the inputs section, collect, come back.
- The change is cosmetic and gated behind no measurement. Fix the instrumentation first.
- The question is tax, store compliance, or refund law. Ask a human who owns that.
- You only have conversion-rate screenshots and no revenue, refund, or churn numbers. The skill will tell you what is missing rather than guess.

## Inputs to collect first

Per variant, at minimum:

- Paywall viewers (the denominator, deduplicated by user).
- Purchases or trial starts, split by product and price point.
- Trial-to-paid rate, and the date the last cohort entered.
- Gross revenue and net proceeds after store cut, refunds, and chargebacks.
- Refund rate and refund window status.
- Renewal or 30-day retention for cohorts old enough to have one.
- Test start date, traffic split, and assignment unit.
- How many times results were checked before today. This one matters.

Store cut as of early 2025: Apple takes 30%, dropping to 15% after a subscriber's first paid year, or 15% from day one under the Small Business Program (under $1M proceeds per year). Google takes 15% on subscriptions. Confirm current terms before putting a number in a doc, since both change.

## Process

1. **Restate the decision.** Name the variant, the traffic percentage, the dates, and what action is on the table. If the proposal is "it looks good, let's ship," write down what "good" was supposed to mean before the test ran.

2. **Compute net revenue per paywall viewer (RPV) per arm.**
   `RPV = (payers x net price per payer) / paywall viewers`
   Net price is list price minus store cut minus refunds. For trials, payers means post-trial payers, not trial starts. Report RPV to three decimals and the absolute dollar delta over the measured traffic.

3. **Check cohort maturity.** A trial cohort is readable at trial length plus 7 days, which covers billing retries and the early refund spike. Apple retries failed renewals for up to 60 days, so first-renewal numbers before day 45 are soft. If the newest cohort is not mature, say which part of the result is still unreadable and when it becomes readable. Do not average mature and immature cohorts.

4. **Check the sample.** Rule of thumb for 80% power at a 5% two-sided test, per arm:
   `n ≈ 16 x p x (1 - p) / d²` for a conversion rate p and an absolute lift d.
   `n ≈ 16 x σ² / Δ²` for revenue per visitor.
   Example: baseline 3% conversion, want to detect +0.5pp, so n ≈ 16 x 0.03 x 0.97 / 0.000025 ≈ 18,600 per arm. If the test has 4,000 per arm, the test could never have answered the question, and the number on the dashboard is mostly variance.

5. **Penalize peeking.** Ask how many times the result was checked. Checking daily and stopping on a win pushes the false-positive rate well past 5%, often above 20%. If the test was stopped the day it turned green, treat the effect size as inflated and require a confirmation run or a wider interval.

6. **Run the guardrails.** Any red here outranks a revenue win:
   - Refund rate up more than 1pp, or refund count up in absolute terms.
   - Trial-to-paid down while trial starts are up. This is the classic fake win.
   - Day-30 retention or first-renewal rate down.
   - Support contacts or 1-star reviews mentioning billing, up week over week.
   - Crash-free rate or paywall load failures worse on the variant.
   - Entitlement checked client-side only. Receipts must be validated server-side, or your "conversion" includes people who did not pay.
   - Price shown differs from price charged in any locale.

7. **Apply the decision rule.**
   - **Ship** when the RPV interval excludes zero in the right direction, every guardrail is flat or better, the cohort is mature, and the sample met the pre-registered size. State the annualized dollar figure and the rollout steps.
   - **Hold** when direction is good but the interval crosses zero, the cohort is young, or the win came from a stopped-early peek. Give the exact date or sample count at which the call can be made.
   - **Roll back** when RPV is down past the loss threshold, any guardrail is red, or the variant breaks pricing display, entitlement, or restore-purchases. Roll back first, diagnose second.

8. **Price-change math, when the test is a price move.** Revenue per visitor changes by `(1 + p) x (1 - c) - 1`, where p is the price increase and c is the conversion drop. A 20% price rise survives up to a 16.7% conversion drop before it loses money, and that ignores retention. Check renewal rate on the higher price before calling it, because churn shows up one billing cycle late.

9. **Write the one-paragraph call.** Decision, dollar effect, what would change the decision, and the next checkpoint date. No hedging stacks.

## Worked example

Control: 10,000 paywall viewers, 350 trial starts, 44% trial-to-paid, $59.99 annual, 30% store cut.
Variant: 10,000 paywall viewers, 412 trial starts, 38% trial-to-paid, same price.

Trial starts are up 17.7%, which is what the slide said. Payers: 154 versus 157. Net revenue: $6,467 versus $6,593. RPV: $0.647 versus $0.659, a 1.9% lift on about 155 payers per arm. The interval on that spans roughly plus or minus 11%, so the honest read is flat.

Call: hold. The variant is not worse, and the trial-start lift is real, so the next test should attack trial-to-paid directly, for example by keeping the new paywall and restoring the old trial reminder. Shipping this one buys a rounding error and burns a test slot.

## Prompt

Paste this, fill the brackets, and attach the numbers.


You are reviewing a paywall or pricing change and must return one decision:
SHIP, HOLD, or ROLL BACK. Money is the tiebreaker, not conversion rate.

CONTEXT
- Product: [app / service, business model, platforms]
- Change under test: [paywall layout / price / trial length / placement]
- Variants and traffic split: [control X%, variant Y%]
- Test window: [start date] to [end date]
- Pre-registered success metric and threshold, if any: [state it, or say "none"]
- Times the result was checked before today: [n]
- Store terms in effect: [commission %, small business program yes/no]

DATA (per variant)
[paste: paywall viewers, trial starts, purchases, trial-to-paid, gross revenue,
net proceeds, refund rate, day-30 retention or first-renewal rate, crash/load
failures, support contacts]

DO THIS
1. Compute net revenue per paywall viewer for each arm. Show the arithmetic.
   Net = list price minus store cut minus refunds. Post-trial payers only.
2. State the absolute dollar delta over measured traffic and the annualized
   figure at full rollout. Label the annualized number an estimate.
3. Check cohort maturity: trial length + 7 days minimum, + 45 days before
   trusting first renewal. Name any cohort too young to read.
4. Check power: n per arm ≈ 16 p (1 - p) / d² for rates, 16 σ² / Δ² for RPV.
   Say whether the test could ever have detected the observed effect.
5. If the test was stopped on a green day, widen the interval and say so.
6. Run every guardrail: refund rate, trial-to-paid versus trial starts,
   retention, renewal, support volume, crash and paywall load failures,
   server-side receipt validation, price display versus price charged by
   locale. Any red guardrail outranks a revenue win.
7. For price changes, test (1 + p)(1 - c) - 1 and report the conversion drop
   the price rise can absorb before it loses money.
8. List what data is missing and what it would change. Do not fill gaps with
   assumptions. If a number is unavailable, say the decision is blocked on it.

OUTPUT
- DECISION: SHIP / HOLD / ROLL BACK, one line.
- MONEY: net revenue per viewer per arm, delta, confidence interval,
  annualized estimate.
- WHY: three to five bullets, each tied to a number.
- GUARDRAILS: pass/fail per item, with the value.
- WHAT WOULD FLIP THIS: the specific result that changes the decision.
- NEXT CHECK: a date or a sample count, not "soon".
- MISSING DATA: list, or "none".

Rules: no recommendation without a dollar figure. Conversion lift alone is
never enough to ship. If the cohort is immature or the sample is underpowered,
the answer is HOLD with a date, not a guess. If any guardrail is red, the
answer is ROLL BACK even when revenue is up.


## Common traps

- **Trial starts as the win metric.** Easier trials pull in weaker intent. Always pair with trial-to-paid.
- **Mixing cohorts.** Week-1 users have had 30 days to churn, week-4 users have had 2. Averaging them hides the drop.
- **Gross revenue on the slide.** Store cut and refunds take 30% to 35% off the top and do not take it evenly across price points.
- **Client-side assignment.** If the variant lives in the app binary, a roll back needs a release and review. Serve paywall config from the server so roll back is a config flip.
- **Novelty.** A new paywall often lifts for 5 to 7 days on existing users. Read new-user cohorts separately.
- **One global price.** Local purchasing power moves conversion far more than layout. Test price by market, not worldwide.
- **No pre-registration.** Writing the success threshold after seeing the data is how every test becomes a win.

## Adapting this skill

Swap the guardrail list for your own incident history. If billing support tickets have burned you before, promote that guardrail to the top. Keep the rule that the decision needs a dollar figure, since that is the part that stops bad ships.
