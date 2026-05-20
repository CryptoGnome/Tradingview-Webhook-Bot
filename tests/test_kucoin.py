import unittest

from kucoin import Bot


class FakeKuCoinExchange:

    def __init__(self, balance=None):
        self.balance = balance or {'free': {'BTC': 0}}
        self.orders = []
        self.cancelled_symbols = []

    def fetch_balance(self):
        return self.balance

    def create_order(self, symbol, order_type, side, amount, price=None, params=None):
        order = {
            'symbol': symbol,
            'type': order_type,
            'side': side,
            'amount': amount,
            'price': price,
            'params': params or {},
        }
        self.orders.append(order)
        return order

    def cancel_all_orders(self, symbol=None):
        self.cancelled_symbols.append(symbol)
        return []


class KuCoinBotTest(unittest.TestCase):

    def test_places_market_order_with_ccxt_values(self):
        exchange = FakeKuCoinExchange()
        bot = Bot(exchange_override=exchange)

        result = bot.run({
            'symbol': 'BTC/USDT',
            'type': 'Market',
            'side': 'Buy',
            'qty': '0.25',
            'close_position': 'False',
        })

        self.assertEqual({'status': 'success'}, result)
        self.assertEqual(1, len(exchange.orders))
        self.assertEqual('market', exchange.orders[0]['type'])
        self.assertEqual('buy', exchange.orders[0]['side'])
        self.assertEqual(0.25, exchange.orders[0]['amount'])
        self.assertIsNone(exchange.orders[0]['price'])
        self.assertTrue(exchange.orders[0]['params']['clientOid'].startswith('tvwhb-'))

    def test_places_limit_order_with_price(self):
        exchange = FakeKuCoinExchange()
        bot = Bot(exchange_override=exchange)

        bot.run({
            'symbol': 'ETH/USDT',
            'type': 'Limit',
            'side': 'Sell',
            'qty': '1.5',
            'price': '2500.25',
            'close_position': 'False',
        })

        self.assertEqual(1, len(exchange.orders))
        self.assertEqual('limit', exchange.orders[0]['type'])
        self.assertEqual('sell', exchange.orders[0]['side'])
        self.assertEqual(1.5, exchange.orders[0]['amount'])
        self.assertEqual(2500.25, exchange.orders[0]['price'])

    def test_cancels_orders_before_optional_new_order(self):
        exchange = FakeKuCoinExchange()
        bot = Bot(exchange_override=exchange)

        bot.run({
            'symbol': 'BTC/USDT',
            'cancel_orders': 'True',
            'close_position': 'False',
        })

        self.assertEqual(['BTC/USDT'], exchange.cancelled_symbols)
        self.assertEqual([], exchange.orders)

    def test_close_position_sells_available_base_balance(self):
        exchange = FakeKuCoinExchange(balance={'free': {'BTC': '0.75'}})
        bot = Bot(exchange_override=exchange)

        bot.run({
            'symbol': 'BTC/USDT',
            'close_position': 'True',
        })

        self.assertEqual(1, len(exchange.orders))
        self.assertEqual('BTC/USDT', exchange.orders[0]['symbol'])
        self.assertEqual('market', exchange.orders[0]['type'])
        self.assertEqual('sell', exchange.orders[0]['side'])
        self.assertEqual(0.75, exchange.orders[0]['amount'])

    def test_close_position_skips_when_no_base_balance(self):
        exchange = FakeKuCoinExchange(balance={'free': {'BTC': '0'}})
        bot = Bot(exchange_override=exchange)

        bot.run({
            'symbol': 'BTC/USDT',
            'close_position': 'True',
        })

        self.assertEqual([], exchange.orders)


if __name__ == '__main__':
    unittest.main()
