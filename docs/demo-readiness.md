# Demo readiness

The GitHub prototype is offline research only. A signed-in TradeSea Sandbox
Demo does not establish an external connection. No orders are submitted by this
project. TradeSea documents pSpark backtesting and describes automated strategy
deployment as coming soon. Its saved strategy can differ from the chat summary,
so inspect the saved definition before interpreting a backtest.

## Verification needed

1. Ask TradeSea whether external programs may read MNQ data and submit simulated
   orders to the specific Sandbox Demo, and which supported interface applies.
   Ask about simulator isolation, data entitlements, fees and order reconciliation.
2. If Rithmic is the supported route, confirm eligibility with the broker and
   Rithmic. Their API program requires a development kit and may require conformance.
   A TradeSea login alone does not grant API access.
3. Confirm the intended LucidDaily checkout choices. The research defaults use
   the $50K evaluation, $3,000 target, $2,000 MLL, 40% consistency, intraday
   drawdown and DLL enabled at $1,200. The account has not been purchased or
   verified. Consistency, drawdown and DLL are selectable. The 4 mini / 40 micro
   limit is a maximum. This simulator limits itself to one MNQ.
4. Obtain authorized historical and fresh streaming MNQ data, with contract,
   timestamp convention, session calendar and costs verified. Run out-of-sample
   tests before considering a connected demo. The current model has no proven edge.

Do not commit passwords, tokens or account identifiers. Use the provider's
approved credential process and GitHub Secrets where applicable. No live
trading, deployment or API connection is implemented.

## Sources

- [TradeSea pSpark backtesting](https://help.tradesea.ai/en/articles/13930497-pspark-backtesting)
- [TradeSea account connection](https://help.tradesea.ai/en/articles/13669808-connect-account)
- [Rithmic API program](https://www.rithmic.com/products/api-suite/)
- [LucidDaily customization](https://support.lucidtrading.com/en/articles/16033858-luciddaily-customization)
- [LucidDaily evaluation](https://support.lucidtrading.com/en/articles/15996664-luciddaily-evaluation)
- [LucidDaily daily loss limit](https://support.lucidtrading.com/en/articles/16085900-luciddaily-daily-loss-limit)
- [LucidDaily drawdown](https://support.lucidtrading.com/en/articles/15998425-luciddaily-drawdown)

