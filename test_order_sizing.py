import unittest
import sys
import types

ccxt_stub = types.SimpleNamespace(binance=lambda *args, **kwargs: types.SimpleNamespace(set_sandbox_mode=lambda enabled: None))
sys.modules.setdefault('ccxt', ccxt_stub)
from binanceFutures import get_order_reference_price
from order_sizing import calculate_qty_from_percent, get_available_balance, get_quote_currency


class OrderSizingTest(unittest.TestCase):
    def test_get_quote_currency_from_slash_symbol(self):
        self.assertEqual(get_quote_currency('BTC/USDT'), 'USDT')

    def test_get_quote_currency_from_joined_symbol(self):
        self.assertEqual(get_quote_currency('ETHBUSD'), 'BUSD')

    def test_calculate_qty_from_percent_uses_free_quote_balance(self):
        balance = {'USDT': {'free': 1000}}

        qty = calculate_qty_from_percent(balance, 'BTC/USDT', 25000, 10)

        self.assertAlmostEqual(qty, 0.004)

    def test_calculate_qty_from_percent_supports_ccxt_free_map(self):
        balance = {'free': {'USDT': 500}}

        qty = calculate_qty_from_percent(balance, 'ETH/USDT', 2000, 25)

        self.assertAlmostEqual(qty, 0.0625)

    def test_get_available_balance_does_not_fall_back_when_free_is_zero(self):
        balance = {'USDT': {'free': 0, 'total': 1000}}

        self.assertEqual(get_available_balance(balance, 'USDT'), 0)

    def test_calculate_qty_from_percent_rejects_invalid_percent(self):
        with self.assertRaises(ValueError):
            calculate_qty_from_percent({'USDT': {'free': 1000}}, 'BTC/USDT', 25000, 101)

    def test_get_order_reference_price_uses_numeric_limit_price(self):
        reference_price = get_order_reference_price({'type': 'Limit', 'price': '25000'}, 26000)

        self.assertEqual(reference_price, 25000)

    def test_get_order_reference_price_rejects_invalid_limit_price(self):
        with self.assertRaises(ValueError):
            get_order_reference_price({'type': 'Limit', 'price': '0'}, 26000)


if __name__ == '__main__':
    unittest.main()
