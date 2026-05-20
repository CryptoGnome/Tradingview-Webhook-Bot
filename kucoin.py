import json
import random
import string

import ccxt


def build_exchange(config_path='config.json'):
    with open(config_path) as config_file:
        config = json.load(config_file)

    kucoin_config = config['EXCHANGES']['KUCOIN']
    exchange = ccxt.kucoin({
        'apiKey': kucoin_config['API_KEY'],
        'secret': kucoin_config['API_SECRET'],
        'password': kucoin_config['API_PASSPHRASE'],
    })

    if kucoin_config.get('TESTNET') and hasattr(exchange, 'set_sandbox_mode'):
        exchange.set_sandbox_mode(True)

    return exchange


class Bot:

    def __init__(self, exchange_override=None):
        self.exchange = exchange_override or build_exchange()

    def create_client_oid(self):
        suffix = ''.join(random.choices(string.ascii_uppercase + string.digits, k=12))
        return 'tvwhb-' + suffix

    def _order_params(self):
        return {
            'clientOid': self.create_client_oid()
        }

    def _available_base_balance(self, symbol):
        base_currency = symbol.split('/')[0]
        balance = self.exchange.fetch_balance()
        free_balances = balance.get('free', {})

        if base_currency in free_balances:
            return float(free_balances[base_currency])

        if base_currency in balance and isinstance(balance[base_currency], dict):
            return float(balance[base_currency].get('free', 0))

        return 0

    def close_position(self, symbol):
        amount = self._available_base_balance(symbol)

        if amount <= 0:
            print("No KuCoin spot balance available to close.")
            return

        self.exchange.create_order(
            symbol,
            'market',
            'sell',
            amount,
            price=None,
            params=self._order_params()
        )

    def run(self, data):
        if data['close_position'] == 'True':
            print("Closing KuCoin spot balance")
            self.close_position(data['symbol'])
            return {
                'status': 'success'
            }

        if 'cancel_orders' in data:
            print("Cancelling KuCoin orders")
            self.exchange.cancel_all_orders(symbol=data['symbol'])

        if 'type' in data:
            print("Placing KuCoin order")
            order_type = data['type'].lower()
            side = data['side'].lower()
            amount = float(data['qty'])
            price = float(data['price']) if order_type == 'limit' and 'price' in data else None

            self.exchange.create_order(
                data['symbol'],
                order_type,
                side,
                amount,
                price=price,
                params=self._order_params()
            )

        return {
            'status': 'success'
        }
