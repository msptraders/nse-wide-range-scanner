# NSE Wide Range Scanner

1. Scans 224 NSE Futures & Options stocks.
2. Uses monthly candles from Yahoo Finance.
3. Target candle is the candle from two months ago.
4. Monthly Range = Target High minus Target Low.
5. Average Range = SMA 10, including the target candle.
6. Alerts when Target Range is greater than 2x Average Range.
7. Runs at 16:00 IST on the last calendar day of each month; manual runs are supported.
8. Add the GitHub secret DISCORD_WEBHOOK_WIDE_RANGE for Discord alerts.
9. Alert history is stored separately in wide_range_alerted.json.
10. To close this repo safely, disable its workflow or archive this repo; the old NSE pivot scanner is independent.
