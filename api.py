"""
Signal Scorer — Gate.io REST API Service
Exposes Gate.io market data + account info as a clean REST API.
Dry-run mode: orders are blocked, only read operations allowed.
"""

import os
import logging
from datetime import datetime

from flask import Flask, jsonify, request
from gate_client import GateClient

# ── Config ─────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format='[%(asctime)s] [%(levelname)s] %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger(__name__)

app = Flask(__name__)

DRY_RUN = os.getenv('DRY_RUN', 'true').lower() == 'true'
client = GateClient()

# ── Health ─────────────────────────────────────────────
@app.route('/')
def index():
    return jsonify({
        'service': 'signal-scorer-api',
        'status': 'running',
        'mode': 'dry-run' if DRY_RUN else 'live',
        'authenticated': bool(client.api_key and client.api_secret),
        'timestamp': datetime.utcnow().isoformat()
    })

@app.route('/api/health')
def health():
    return jsonify({'status': 'ok'})

# ── Market Data (public, no auth needed) ───────────────
@app.route('/api/tickers')
def tickers():
    """Get all tickers or filter by ?pairs=BTC_USDT,ETH_USDT"""
    pairs = request.args.get('pairs', '')
    if pairs:
        results = []
        for pair in pairs.split(','):
            ticker = client.get_ticker(pair.strip())
            if ticker:
                results.append(ticker)
        return jsonify(results)
    return jsonify(client.get_tickers())

@app.route('/api/ticker/<pair>')
def ticker(pair):
    """Get single ticker: /api/ticker/BTC_USDT"""
    data = client.get_ticker(pair.upper())
    if data:
        return jsonify(data)
    return jsonify({'error': f'Pair {pair} not found'}), 404

@app.route('/api/ohlcv/<pair>')
def ohlcv(pair):
    """Get candlestick data: /api/ohlcv/BTC_USDT?interval=1h&limit=100"""
    interval = request.args.get('interval', '1h')
    limit = int(request.args.get('limit', 100))
    data = client.get_ohlcv(pair.upper(), interval, limit)
    return jsonify(data)

@app.route('/api/orderbook/<pair>')
def orderbook(pair):
    """Get order book: /api/orderbook/BTC_USDT?limit=10"""
    limit = int(request.args.get('limit', 10))
    data = client.get_order_book(pair.upper(), limit)
    if data:
        return jsonify(data)
    return jsonify({'error': 'Failed to fetch order book'}), 500

@app.route('/api/trades/<pair>')
def trades(pair):
    """Get recent trades: /api/trades/BTC_USDT?limit=50"""
    limit = int(request.args.get('limit', 50))
    data = client.get_trades(pair.upper(), limit)
    return jsonify(data)

# ── Account (auth required) ────────────────────────────
@app.route('/api/balance')
def balance():
    """Get all balances or single currency: /api/balance?currency=USDT"""
    if not client.api_key:
        return jsonify({'error': 'API credentials not configured'}), 401

    currency = request.args.get('currency', '')
    if currency:
        data = client.get_balance(currency.upper())
        if data:
            return jsonify(data)
        return jsonify({'error': f'Currency {currency} not found'}), 404

    return jsonify(client.get_balances())

@app.route('/api/balance/<currency>')
def balance_currency(currency):
    """Get balance: /api/balance/USDT"""
    if not client.api_key:
        return jsonify({'error': 'API credentials not configured'}), 401

    data = client.get_balance(currency.upper())
    if data:
        return jsonify(data)
    return jsonify({'error': f'Currency {currency} not found'}), 404

# ── Orders (blocked in dry-run) ────────────────────────
@app.route('/api/orders', methods=['GET'])
def orders():
    """List open orders: /api/orders?pair=BTC_USDT"""
    if not client.api_key:
        return jsonify({'error': 'API credentials not configured'}), 401

    pair = request.args.get('pair', None)
    return jsonify(client.get_open_orders(pair))

@app.route('/api/orders', methods=['POST'])
def place_order():
    """Place order — BLOCKED in dry-run mode."""
    if DRY_RUN:
        return jsonify({
            'error': 'Orders blocked in dry-run mode',
            'mode': 'dry-run',
            'hint': 'Set DRY_RUN=false to enable live trading'
        }), 403

    if not client.api_key:
        return jsonify({'error': 'API credentials not configured'}), 401

    data = request.json
    required = ['pair', 'side', 'amount']
    if not data or not all(k in data for k in required):
        return jsonify({'error': f'Missing required fields: {required}'}), 400

    result = client.place_order(
        pair=data['pair'],
        side=data['side'],
        amount=float(data['amount']),
        price=float(data.get('price', 0)) if data.get('price') else None,
        order_type=data.get('type', 'limit')
    )
    if result:
        return jsonify(result), 201
    return jsonify({'error': 'Order placement failed'}), 500

@app.route('/api/orders/<order_id>', methods=['DELETE'])
def cancel_order(order_id):
    """Cancel order — BLOCKED in dry-run mode."""
    if DRY_RUN:
        return jsonify({'error': 'Order cancellation blocked in dry-run mode'}), 403

    pair = request.args.get('pair', '')
    if not pair:
        return jsonify({'error': 'Missing required parameter: pair'}), 400

    success = client.cancel_order(order_id, pair)
    return jsonify({'cancelled': success})

# ── Run ────────────────────────────────────────────────
if __name__ == '__main__':
    port = int(os.getenv('PORT', 8080))
    logger.info(f"Starting Signal Scorer API on port {port} (dry_run={DRY_RUN})")
    app.run(host='0.0.0.0', port=port, debug=False)
