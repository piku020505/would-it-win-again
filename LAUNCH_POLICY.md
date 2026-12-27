# Launch policy for A/B tests

For a team that has a list of old winners and wants to know which to trust.

| Step | Rule | Evidence |
|---|---|---|
| 1. Split | If the traffic split fails at p below 0.01, don't read the result | 79% of tests failed between 25 June 2013 and 10 January 2014, 2% outside |
| 2. Cheap changes | Ship the leader, even below 95% | +16.9% over an average version, against +2.7% when waiting for 95% |
| 3. Forecast | Book 40% of the measured lead | Winners kept 39% when run again |
| 4. Costly changes | Run the winner again before rollout | 1 in 4 clear winners was behind the second time |
| 5. Size | Plan for the lift you expect, not the traffic you have | A 15% lift on a 1.5% click rate needs about 46,000 views each. A typical version got 3,100 |

## Old winners

- **Drop** any that ran in the broken period.
- **Run again** if the change was costly, or if a forecast depends on it.
- **Keep** the rest live, but cut the claimed lift to 40%.

## What this costs

Rule 2 will ship some versions that are no better. That is fine for a headline and not for a price change, which is why rule 4 exists. Rule 4 doubles the test time for costly changes.

## When to rewrite it

After 20 of your own re-tests. The 40% comes from one news site, and your product will have its own number.
