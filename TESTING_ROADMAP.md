# Testing Roadmap: Product Detail Enrichment

## Overview
- **Goal**: Evaluate whether richer product detail fields in the Shopping/PMax feed drive improvements in revenue, purchases, and efficiency metrics.
- **Primary KPI**: Item revenue & purchases (GA4), supplemented by Shopping/PMax KPIs (impressions, CTR, CPC, ROAS).
- **Statistical Output**: Frequentist (Welch t-test) + Bayesian (credible intervals, P(Test > Control)).

## Phase 1 – Pilot (Month 1)
- **Client**: Kangol
- **Week 1**
  - Finalize attribute enhancements (e.g., materials, use cases, unique selling points).
  - Capture pre-change baselines via existing scripts (`BATCH_ALL_CLIENTS_PRODUCT_GA4.py`).
- **Week 2**
  - Implement feed updates for the test cohort (subset of products).
  - Validate in GMC / confirm daily syncs.
- **Weeks 3–6**
  - Run `PILOT_PRODUCT_DETAIL_ENRICHMENT.py` weekly for updated reports.
  - Monitor Shopping metrics & GA4 outcomes; flag anomalies.
- **End of Month**
  - Assess significance (frequentist + Bayesian).
  - Decide whether to expand to additional clients.

## Phase 2 – Expansion (Months 2–3)
- Prioritize clients with high Shopping/PMax spend and clean feeds (e.g., People’s Choice Beef Jerky, RoyalSwimmingPools.com).
- Stage rollouts sequentially (2–3 clients per month), using learnings from the pilot to fine-tune attribute strategy.
- Document outcomes in a shared tracker (t/p values, Bayesian probabilities, revenue/purchase lifts).

## Phase 3 – Portfolio Rollout (Months 4–5)
- Target remaining clients with suitable volume and feed readiness.
- Integrate automated alerting (optional Slack hook) for statistically significant shifts.
- Prepare executive summary of aggregated impact and recommendations for maintaining enriched fields.













