"""NEPSE Smart Money Concepts toolkit.

Turns the floorsheet + broker-summary archive into:

* daily OHLCV candles (exact on timestamped days, flagged proxies on backfilled days)
* Smart Money Concepts structure indicators (via ``smartmoneyconcepts``)
* broker accumulation / distribution flow metrics
* a combined daily watchlist report

This is research tooling, not investment advice.
"""

__version__ = "0.1.0"
