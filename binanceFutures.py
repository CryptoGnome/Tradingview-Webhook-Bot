from binance_bot import BinanceBot, create_binance_exchange


exchange = create_binance_exchange("BINANCE-FUTURES", "future")


class Bot(BinanceBot):
    def __init__(self):
        super().__init__(exchange, "future")
