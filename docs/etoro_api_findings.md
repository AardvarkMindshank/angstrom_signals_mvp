# eToro trading API: what the demo lab has shown (rule book for trade plans)

Tests run with Angus in Admin → Demo trading lab, on the demo account. Each finding says when it was seen.

## Keys and connection (6 Dec 2026)
- Headers: x-api-key (eToro's public key), x-user-key (the key you create), x-request-id (a new UUID per call).
- The IP allowlist takes single IPv4 addresses only (no ranges such as 74.220.52.0/24). Our data service runs on
  Render, whose outbound address isn't fixed: leave the allowlist empty, or buy a dedicated Render IP for real money.
- A refused key comes back as 401/403; the lab now shows eToro's own words.

## Opening (6 Dec 2026)
- Market buy of $50 BTC (instrument 100000) at 1×: HTTP 200, order 398714005, filled at once (crypto trades 24/7);
  the position got a different number (3654293886). eToro files API trades under "Manual Trades": MarketNavi must
  keep its own record of what it placed (plan, request ID, order ID, position ID).
- A new position with no stop shows stopLossRate 0.01 and takeProfitRate 0 (eToro's "none").

## Stop-loss and take-profit (6 Dec 2026, BTC long, 1×)
- Changes (PATCH position) answer 202 Accepted with an operationId: queued, not done. Always re-read the position.
- Take-profit is a price and is kept exactly (46,000 → 46,000.00).
- Stop-loss is a price, but it can't be closer than 10% to the CURRENT price: 38,000 (13% away) was kept exactly;
  42,000 became 39,483.76 and 41,000 became 39,527.37, each 90% of the price at that moment. eToro moves a too-close
  stop to the limit without refusing it. The limit may differ by instrument, leverage and side (not yet tested).
- Rule for plans: after any order or change, re-read the position; if the stop or target isn't what the plan asked
  for, stop and tell the member, with the risk in money at the actual stop. Later: warn before sending.

## Trailing stop (6 Dec 2026)
- PATCH with stopLossType "trailing" and a stop rate: 202, then the stop follows the price up at a fixed distance
  (set at 38,000 with BTC near 43,890; minutes later it read 38,004.24 as BTC edged up). The position reports it as
  trailing (isTslEnabled); eToro's screen draws the SL box dashed. It only moves up for a long.

## Sending the same order twice (6 Dec 2026)
- eToro's documentation says x-request-id is "required for idempotency", but a $50 BTC buy resent with the same
  request ID opened a SECOND position (orders 398716006 and 398716007, positions 3654293987 and 3654293991, both
  200). eToro does not protect against a repeated order.
- Confirmed in the log: both sends carried request ID 20029c10-a3ee-4740-bb1c-4dab4bb884a3, eToro echoed it as
  referenceId on both, and still created two orders with different order IDs and tokens.
- GET orders:lookup?referenceId=… finds an order sent with a request ID. With two orders sharing one reference it can
  only show one of them: another reason never to reuse a request ID.
- Rule for plans: never resend an order. If an answer is lost, look the request ID up first; only if eToro has no
  order for it may a new order (with a new request ID) be sent. One order per plan step, recorded before sending.

## Closing (6 Dec 2026; fixed by eToro 18 Dec 2026)
- **18 Dec 2026, eToro's reply to Angus:** the close is fixed. POST
  /api/v1/trading/execution/demo/market-close-orders/positions/{positionId} with InstrumentID and, optionally,
  UnitsToDeduct (none = the whole position). The lab now sends exactly that; ExternalOperationData is no longer sent.
  The notes below are the history.
- POST market-close-orders/positions/{id} with InstrumentID and UnitsToDeduct was refused: 400 "ExternalOperationData
  should be not null or maximum 150 chars". The field isn't in eToro's documentation; it is now sent (a short label
  with our request ID). Still refused, in every shape: as text (any casing, with or without our request ID, in the
  body or the address), and as an object ("Unexpected character … while parsing value: {", so it IS a text field).
  Looks like a fault on eToro's side for demo closes.
- The v2 unified order endpoint with action "close" and positionIds is refused by design: "Only open action is
  currently supported. close action will be available in a future release"; sell/buyToCover and positionIds likewise.
- So, today, the API cannot close a demo position directly. Exits that work: stop-loss and take-profit (both set
  through the API).
- "Close now" with a take-profit below the current price of a long (43,840 with BTC near 43,960, position
  3654293987): 202 accepted, but the position kept no target at all: eToro silently dropped it. A 202 is not success.

## Opening with stop and target in one go (6 Dec 2026)
- $50 BTC buy with stopLossRate 39,000 (about 11% below), stopLossType fixed, takeProfitRate 46,000: 200, order
  398714021, opened at 44,009.68 with SL 39,000.00 and TP 46,000.00 exactly. A plan can open a protected position in
  one step (within the 10% stop rule).
- The same with stopLossRate 42,000 (too close): 200, order 398714023, opened at 44,023.50 with SL 39,618.22, i.e.
  10% below the price at the time (about 44,020). The 10% rule applies at opening too, again silently: the answer
  doesn't say the stop was moved. Plans must re-read the position after opening.
- Trailing stops: eToro's screen also shows the current trailed level once refreshed (38,137.22 on the first
  position), matching the API.

## Still to test
- Partial and full close; market-if-touched order
  and cancel; a stock order while the market is shut; opening with stop and target in one go; the limit on a short
  and with leverage.
