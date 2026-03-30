"""
Gate.io Spot Trading API Client (REST v4)
Standalone client for Signal Scorer service.
"""

import os
import time
import hmac
import hashlib
import json
import logging
from typing import Optional, List, Dict, Any

import requests

logger = logging.getLogger(__name__)

BASE_URL = 'https://api.gateio.ws/api/v4'


class GateClient:
    """Gate.io API client for spot trading (read-only in dry-run mode)."""

    def __init__(self, api_key: str = None, api_secret: str = None):
        self.api_key = api_key or os.getenv('GATEIO_API_KEY', '')
        self.api_secret = api_secret or os.getenv('GATEIO_API_SECRET', '')
        self.session = requests.Session()

        if not self.api_key or not self.api_secret:
            logger.warning("API credentials not set — running in public-only mode.")

    def _sign_request(self, method: str, path: str, query_string: str = '', body: str = '') -> Dict[str, str]:
        timestamp = str(int(time.time()))
        body_hash = hashlib.sha512(body.encode('utf-8')).hexdigest()
        sign_string = f"{method.upper()}\n{path}\n{query_string}\n{body_hash}\n{timestamp}"
        signature = hmac.new(
            self.api_secret.encode('utf-8'),
            sign_string.encode('utf-8'),
            hashlib.sha512
        ).hexdigest()
        return {
            'KEY': self.api_key,
            'SIGN': signature,
            'Timestamp': timestamp,
            'Content-Type': 'application/json'
        }

    def _request(self, method: str, endpoint: str, params: Dict = None,
                 json_data: Dict = None, retries: int = 3, auth: bool = True) -> Optional[Any]:
        url = f"{BASE_URL}{endpoint}"
        query_string = ''
        body = ''

        if params:
            query_string = '&'.join([f"{k}={v}" for k, v in params.items()])
            if query_string:
                url = f"{url}?{query_string}"

        if json_data:
            body = json.dumps(json_data, separators=(',', ':'))

        headers = {}
        if auth and self.api_key and self.api_secret:
            headers = self._sign_request(method, endpoint, query_string, body)

        for attempt in range(retries):
            try:
                response = self.session.request(
                    method=method, url=url, headers=headers,
                    json=json_data if json_data else None, timeout=30
                )
                if response.status_code == 429:
                    retry_after = int(response.headers.get('Retry-After', 5))
                    logger.warning(f"Rate limited. Waiting {retry_after}s")
                    time.sleep(retry_after)
                    continue
                response.raise_for_status()
                if response.status_code == 204:
                    return None
                return response.json()
            except requests.exceptions.RequestException as e:
                logger.error(f"Request failed (attempt {attempt + 1}/{retries}): {e}")
                if attempt < retries - 1:
                    time.sleep(2 ** attempt)
                else:
                    raise

    # === Public Endpoints (no auth needed) ===

    def get_tickers(self) -> List[Dict]:
        return self._request('GET', '/spot/tickers', auth=False) or []

    def get_ticker(self, pair: str) -> Optional[Dict]:
        data = self._request('GET', '/spot/tickers', params={'currency_pair': pair}, auth=False)
        return data[0] if data else None

    def get_ohlcv(self, pair: str, interval: str = '1h', limit: int = 100) -> List:
        params = {'currency_pair': pair, 'interval': interval, 'limit': limit}
        return self._request('GET', '/spot/candlesticks', params=params, auth=False) or []

    def get_order_book(self, pair: str, limit: int = 10) -> Optional[Dict]:
        params = {'currency_pair': pair, 'limit': limit}
        return self._request('GET', '/spot/order_book', params=params, auth=False)

    def get_trades(self, pair: str, limit: int = 50) -> List[Dict]:
        params = {'currency_pair': pair, 'limit': limit}
        return self._request('GET', '/spot/trades', params=params, auth=False) or []

    # === Account Endpoints (auth required) ===

    def get_balances(self) -> List[Dict]:
        return self._request('GET', '/spot/accounts') or []

    def get_balance(self, currency: str) -> Optional[Dict]:
        data = self.get_balances()
        for account in data:
            if account['currency'].upper() == currency.upper():
                return {
                    'currency': account['currency'],
                    'available': float(account['available']),
                    'locked': float(account['locked']),
                    'total': float(account['total'])
                }
        return None

    # === Order Endpoints (auth required, blocked in dry-run) ===

    def place_order(self, pair: str, side: str, amount: float,
                    price: float = None, order_type: str = 'limit') -> Optional[Dict]:
        json_data = {
            'currency_pair': pair,
            'side': side,
            'type': order_type,
            'amount': str(amount),
        }
        if order_type == 'limit' and price:
            json_data['price'] = str(price)
        return self._request('POST', '/spot/orders', json_data=json_data)

    def cancel_order(self, order_id: str, pair: str) -> bool:
        try:
            self._request('DELETE', f'/spot/orders/{order_id}',
                          params={'currency_pair': pair})
            return True
        except Exception as e:
            logger.error(f"Failed to cancel order {order_id}: {e}")
            return False

    def get_open_orders(self, pair: str = None) -> List[Dict]:
        params = {}
        if pair:
            params['currency_pair'] = pair
        return self._request('GET', '/spot/orders', params=params) or []

    def get_order_status(self, order_id: str, pair: str) -> Optional[Dict]:
        return self._request('GET', f'/spot/orders/{order_id}',
                             params={'currency_pair': pair})
