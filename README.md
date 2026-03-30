# Signal Scorer — Gate.io API Service

REST API for Gate.io market data and account management.

## Endpoints

### Public (no auth)
- `GET /` — Service status
- `GET /api/health` — Health check
- `GET /api/tickers` — All tickers (filter: `?pairs=BTC_USDT,ETH_USDT`)
- `GET /api/ticker/<pair>` — Single ticker
- `GET /api/ohlcv/<pair>` — Candlesticks (`?interval=1h&limit=100`)
- `GET /api/orderbook/<pair>` — Order book
- `GET /api/trades/<pair>` — Recent trades

### Authenticated
- `GET /api/balance` — All balances (`?currency=USDT` for single)
- `GET /api/balance/<currency>` — Single currency balance
- `GET /api/orders` — Open orders

### Trading (blocked in dry-run)
- `POST /api/orders` — Place order (403 in dry-run)
- `DELETE /api/orders/<id>` — Cancel order (403 in dry-run)

## Environment Variables
- `GATEIO_API_KEY` — Gate.io API key
- `GATEIO_API_SECRET` — Gate.io API secret
- `DRY_RUN` — `true` (default) blocks orders, `false` enables live trading
- `PORT` — Server port (default: 8080)
