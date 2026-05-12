import unittest

from binance_bot import BinanceBot, get_base_currency, get_quote_currency


class FakeExchange:
    def __init__(self):
        self.orders = []
        self.balance = {
            "USDT": {"free": 1000},
            "BTC": {"free": 0.2},
            "free": {"USDT": 1000, "BTC": 0.2},
        }

    def fetch_ticker(self, symbol):
        return {"last": 25000}

    def fetch_balance(self):
        return self.balance

    def amount_to_precision(self, symbol, amount):
        return f"{amount:.6f}"

    def create_order(self, *args, **kwargs):
        self.orders.append((args, kwargs))

    def cancel_all_orders(self, symbol):
        return None

    def fetch_positions(self, symbols):
        return [{"info": {"positionAmt": "0.01"}}]


class BinanceBotTest(unittest.TestCase):
    def test_spot_buy_amount_percent_uses_quote_balance(self):
        bot = BinanceBot(FakeExchange(), "spot")
        qty = bot.resolve_order_qty(
            {
                "symbol": "BTC/USDT",
                "side": "Buy",
                "amount_percent": "25",
            }
        )

        self.assertEqual(qty, 0.01)

    def test_spot_sell_amount_percent_uses_base_balance(self):
        bot = BinanceBot(FakeExchange(), "spot")
        qty = bot.resolve_order_qty(
            {
                "symbol": "BTC/USDT",
                "side": "Sell",
                "amount_percent": "50",
            }
        )

        self.assertEqual(qty, 0.1)

    def test_qty_takes_precedence_over_amount_percent(self):
        bot = BinanceBot(FakeExchange(), "future")
        qty = bot.resolve_order_qty(
            {
                "symbol": "BTC/USDT",
                "side": "Buy",
                "qty": "0.123",
                "amount_percent": "50",
            }
        )

        self.assertEqual(qty, 0.123)

    def test_run_places_spot_market_order_with_percent_and_zero_price(self):
        exchange = FakeExchange()
        bot = BinanceBot(exchange, "spot")

        bot.run(
            {
                "symbol": "BTC/USDT",
                "side": "Buy",
                "type": "Market",
                "amount_percent": "25",
                "price": "0",
                "close_position": "False",
                "order_mode": "None",
            }
        )

        args, kwargs = exchange.orders[0]
        self.assertEqual(args[:4], ("BTC/USDT", "Market", "Buy", 0.01))
        self.assertIn("newClientOrderId", kwargs["params"])

    def test_symbol_currency_helpers_accept_concatenated_symbols(self):
        self.assertEqual(get_base_currency("BTCUSDT"), "BTC")
        self.assertEqual(get_quote_currency("BTCUSDT"), "USDT")


if __name__ == "__main__":
    unittest.main()
