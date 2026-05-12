import json
import random
import string

try:
    import ccxt
except ImportError:
    ccxt = None


with open("config.json") as config_file:
    config = json.load(config_file)


def get_exchange_config(exchange_name):
    return config["EXCHANGES"].get(exchange_name, {})


def create_binance_exchange(exchange_name, market_type):
    if ccxt is None:
        raise RuntimeError("ccxt is required when Binance exchanges are enabled")

    exchange_config = get_exchange_config(exchange_name)
    exchange = ccxt.binance(
        {
            "apiKey": exchange_config.get("API_KEY", ""),
            "secret": exchange_config.get("API_SECRET", ""),
            "options": {
                "defaultType": market_type,
            },
        }
    )

    if exchange_config.get("TESTNET", False):
        exchange.set_sandbox_mode(True)

    return exchange


def parse_bool(value):
    return str(value).lower() == "true"


def get_percent_value(data):
    for key in ("amount_percent", "qty_percent", "portfolio_percent"):
        value = data.get(key)
        if value not in (None, ""):
            percent = float(value)
            if percent <= 0 or percent > 100:
                raise ValueError(f"{key} must be greater than 0 and less than or equal to 100")
            return percent
    return None


def get_base_currency(symbol):
    if "/" in symbol:
        return symbol.split("/", 1)[0]
    for suffix in ("USDT", "USDC", "BUSD", "BTC", "ETH", "BNB"):
        if symbol.endswith(suffix):
            return symbol[: -len(suffix)]
    return symbol


def get_quote_currency(symbol):
    if "/" in symbol:
        return symbol.split("/", 1)[1].split(":", 1)[0]
    for suffix in ("USDT", "USDC", "BUSD", "BTC", "ETH", "BNB"):
        if symbol.endswith(suffix):
            return suffix
    return "USDT"


class BinanceBot:
    def __init__(self, exchange, market_type):
        self.exchange = exchange
        self.market_type = market_type
        self.clientId = None

    def create_string(self):
        suffix = "".join(random.choices(string.ascii_uppercase + string.digits, k=7))
        self.clientId = "x-40PTWbMI" + suffix

    def format_amount(self, symbol, amount):
        if hasattr(self.exchange, "amount_to_precision"):
            try:
                return float(self.exchange.amount_to_precision(symbol, amount))
            except Exception:
                return float(amount)
        return float(amount)

    def get_last_price(self, symbol):
        return float(self.exchange.fetch_ticker(symbol)["last"])

    def get_balance_free(self, currency):
        balance = self.exchange.fetch_balance()
        if currency in balance and isinstance(balance[currency], dict):
            return float(balance[currency].get("free", 0))
        free_balances = balance.get("free", {})
        return float(free_balances.get(currency, 0))

    def resolve_order_qty(self, data, price=None):
        if data.get("qty") not in (None, ""):
            return self.format_amount(data["symbol"], float(data["qty"]))

        percent = get_percent_value(data)
        if percent is None:
            raise ValueError("Webhook payload must include qty or amount_percent")

        symbol = data["symbol"]
        side = data["side"]
        last_price = float(price or self.get_last_price(symbol))

        if self.market_type == "spot" and side == "Sell":
            balance_currency = data.get("base_asset") or get_base_currency(symbol)
            amount = self.get_balance_free(balance_currency) * (percent / 100)
        else:
            balance_currency = data.get("quote_asset") or get_quote_currency(symbol)
            quote_amount = self.get_balance_free(balance_currency) * (percent / 100)
            amount = quote_amount / last_price

        return self.format_amount(symbol, amount)

    def close_position(self, symbol):
        self.create_string()

        if self.market_type == "spot":
            base_currency = get_base_currency(symbol)
            amount = self.format_amount(symbol, self.get_balance_free(base_currency))
            if amount <= 0:
                print("No spot balance available to close")
                return
            print("Selling spot balance")
            self.exchange.create_order(
                symbol,
                "Market",
                "Sell",
                amount,
                price=None,
                params={"newClientOrderId": self.clientId},
            )
            return

        position = self.exchange.fetch_positions([symbol])[0]["info"]["positionAmt"]
        params = {
            "newClientOrderId": self.clientId,
            "reduceOnly": True,
        }
        if float(position) > 0:
            print("Closing Long Position")
            self.exchange.create_order(symbol, "Market", "Sell", float(position), price=None, params=params)
        else:
            print("Closing Short Position")
            self.exchange.create_order(symbol, "Market", "Buy", -float(position), price=None, params=params)

    def place_entry_order(self, data, quantity, price):
        self.create_string()
        params = {"newClientOrderId": self.clientId}
        if self.market_type == "future":
            params["reduceOnly"] = False

        if data["type"] == "Limit":
            self.exchange.create_order(
                data["symbol"],
                data["type"],
                data["side"],
                quantity,
                price=float(price),
                params=params,
            )
        else:
            self.exchange.create_order(data["symbol"], data["type"], data["side"], quantity, params=params)

    def set_risk(self, symbol, data, stop_loss, take_profit):
        if self.market_type != "future":
            print("Skipping futures-only risk orders for Binance Spot")
            return

        position = self.exchange.fetch_positions([symbol])
        size = abs(float(position[0]["info"]["positionAmt"]))

        if data["order_mode"] == "Both":
            if data["side"] == "Buy":
                self.create_string()
                self.exchange.create_order(
                    symbol,
                    "STOP_MARKET",
                    "Sell",
                    size,
                    params={
                        "newClientOrderId": self.clientId,
                        "reduceOnly": True,
                        "stopPrice": stop_loss,
                    },
                )
                self.create_string()
                self.exchange.create_order(
                    symbol,
                    "TAKE_PROFIT",
                    "Sell",
                    size,
                    params={
                        "newClientOrderId": self.clientId,
                        "reduceOnly": True,
                        "stopPrice": take_profit,
                    },
                )
            else:
                self.create_string()
                self.exchange.create_order(
                    symbol,
                    "STOP_MARKET",
                    "Buy",
                    size,
                    params={
                        "newClientOrderId": self.clientId,
                        "reduceOnly": True,
                        "stopPrice": stop_loss,
                    },
                )
                self.create_string()
                self.exchange.create_order(
                    symbol,
                    "TAKE_PROFIT",
                    "Buy",
                    size,
                    take_profit,
                    params={
                        "newClientOrderId": self.clientId,
                        "reduceOnly": True,
                        "stopPrice": take_profit,
                    },
                )
        elif data["order_mode"] == "Profit":
            if data["side"] == "Buy":
                self.create_string()
                self.exchange.create_order(
                    symbol,
                    "TAKE_PROFIT",
                    "Sell",
                    size,
                    params={
                        "newClientOrderId": self.clientId,
                        "reduceOnly": True,
                        "stopPrice": take_profit,
                    },
                )
            else:
                self.create_string()
                self.exchange.create_order(
                    symbol,
                    "TAKE_PROFIT",
                    "Buy",
                    size,
                    take_profit,
                    params={
                        "newClientOrderId": self.clientId,
                        "reduceOnly": True,
                        "stopPrice": take_profit,
                    },
                )
        elif data["order_mode"] == "Stop":
            if data["side"] == "Buy":
                self.create_string()
                self.exchange.create_order(
                    symbol,
                    "STOP_MARKET",
                    "Sell",
                    size,
                    params={
                        "newClientOrderId": self.clientId,
                        "reduceOnly": True,
                        "stopPrice": stop_loss,
                    },
                )
            else:
                self.create_string()
                self.exchange.create_order(
                    symbol,
                    "STOP_MARKET",
                    "Buy",
                    size,
                    params={
                        "newClientOrderId": self.clientId,
                        "reduceOnly": True,
                        "stopPrice": stop_loss,
                    },
                )

    def run(self, data):
        print(data["close_position"])
        if parse_bool(data["close_position"]):
            print("Closing Position")
            self.close_position(symbol=data["symbol"])
            return {"status": "success"}

        if "cancel_orders" in data:
            print("Cancelling Order")
            self.exchange.cancel_all_orders(symbol=data["symbol"])

        if "type" not in data:
            return {"status": "success"}

        print("Placing Order")
        price = float(data["price"]) if data.get("price") not in (None, "") else 0
        current_price = self.get_last_price(data["symbol"])
        quantity = self.resolve_order_qty(data, price=price or current_price)

        if data["order_mode"] == "Both":
            take_profit_percent = float(data["take_profit_percent"]) / 100
            stop_loss_percent = float(data["stop_loss_percent"]) / 100
            if data["side"] == "Buy":
                take_profit_price = round(current_price + (current_price * take_profit_percent), 2)
                stop_loss_price = round(current_price - (current_price * stop_loss_percent), 2)
            elif data["side"] == "Sell":
                take_profit_price = round(current_price - (current_price * take_profit_percent), 2)
                stop_loss_price = round(current_price + (current_price * stop_loss_percent), 2)

            print("Take Profit Price: " + str(take_profit_price))
            print("Stop Loss Price: " + str(stop_loss_price))

            self.place_entry_order(data, quantity, price)
            self.set_risk(data["symbol"], data, stop_loss_price, take_profit_price)

        elif data["order_mode"] == "Profit":
            take_profit_percent = float(data["take_profit_percent"]) / 100

            if data["side"] == "Buy":
                take_profit_price = round(current_price + (current_price * take_profit_percent), 2)
            elif data["side"] == "Sell":
                take_profit_price = round(current_price - (current_price * take_profit_percent), 2)

            print("Take Profit Price: " + str(take_profit_price))

            self.place_entry_order(data, quantity, price)
            self.set_risk(data["symbol"], data, 0, take_profit_price)

        elif data["order_mode"] == "Stop":
            stop_loss_percent = float(data["stop_loss_percent"]) / 100

            if data["side"] == "Buy":
                stop_loss_price = round(current_price - (current_price * stop_loss_percent), 2)
            elif data["side"] == "Sell":
                stop_loss_price = round(current_price + (current_price * stop_loss_percent), 2)

            print("Stop Loss Price: " + str(stop_loss_price))

            self.place_entry_order(data, quantity, price)
            self.set_risk(data["symbol"], data, stop_loss_price, 0)

        else:
            self.place_entry_order(data, quantity, price)

        return {"status": "success"}
