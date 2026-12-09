# Country Intelligence Upgrade

## Implemented

- Annual World Bank macro history for real GDP growth, CPI inflation, official exchange rates, reserves, current account, external debt and GDP per capita. Indicator observation years are preserved individually. FX history is truncated at detected currency redenominations to avoid comparing unlike currency units.
- Country deal flow for current and prior 12-month periods, disclosed value, disclosure rate, deal-count change, investor home-country appearances, sector mix and cross-border activity.
- Sector opportunity signals comparing each country's recorded deal mix with Africa's recorded deal mix. Relative specialisation is descriptive, not an investment recommendation.
- Political and regulatory monitoring using existing country event and election records. Event volume is not treated as a measure of instability.
- Data coverage reporting for macro indicators, risk components, exchange markets, policy rates, Treasury bills, stablecoin FX, IMF outlook and higher-frequency signals.
- Mechanical risk-score sensitivities, labelled as illustrations rather than forecasts.
- IMF outlook reuse where the existing cached dataset is available.

## Explicit coverage gaps

- Trade is marked unavailable until a validated country-normalised bilateral trade series is ingested.
- Sovereign issuance and maturity schedules, debt-service calendars and domestic/external issuance breakdowns are not yet represented as available.
- No synthetic country attractiveness score is created.
- Missing observations remain missing and are not converted to zero.

## API

GET /api/countries/{code}/intelligence

The endpoint returns macro, capital_flows, opportunities, political, coverage, trade, sovereign_debt, scenarios, imf_outlook and source references. Existing country profile, dashboard and risk endpoints remain unchanged.

## Methodology guardrails

1. Keep retrieval date separate from observation period.
2. Do not add investor-origin appearances as if they were unique transactions or capital amounts.
3. Compare like-for-like windows and expose data coverage.
4. Retain the existing structural risk model and its weights.
5. Do not imply recorded deal counts represent a complete census of market activity.


## Interpretation notes

- Capital-flow windows are two adjacent, equal 365-calendar-day periods, with inclusive start and end dates.
- Investor-origin counts represent one distinct home-country appearance per deal record. Multiple investors from the same country in one deal are not counted individually.
- Country comparison identifies the sector with the highest valid relative-specialisation ratio, not simply the largest raw deal count.
- Risk-score sensitivity rows are illustrative arithmetic changes in score points, not calibrated economic scenarios.
- Recent political-monitoring events are displayed with their available source links; event counts are not a measure of instability.
